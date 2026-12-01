"""Resume writing help: Claude when it is the configured scan engine (SCAN_ENGINE=claude with ANTHROPIC_API_KEY),
the rule engine otherwise or whenever Claude fails. Results are suggestions: nothing is saved until the user accepts.
"""

import copy
import json
import logging

from pydantic import BaseModel

from app.ai.claude import AIUnavailable, structured_call
from app.config import settings
from app.studio import rules
from app.studio.catalog import infer_level
from app.studio.readiness import dicts
from app.studio.text import lines_of, plain, plain_data

log = logging.getLogger(__name__)

SYSTEM = (
    "You are the resume writing assistant inside TechParity. Write clear, professional English suited to recruiters "
    "and applicant tracking systems. Never invent facts, employers, dates, numbers or skills the person has not given, "
    "and keep every number they wrote. Where a figure would make a line stronger but none was given, write a "
    "[placeholder] such as [X%] or [N users] for the person to fill in. Start experience bullets with a strong "
    "past-tense action verb, keep each bullet under 30 words, and fix spelling and grammar."
)


def claude_enabled() -> bool:
    return settings.scan_engine == "claude" and settings.anthropic_key_set


def _call[T: BaseModel](system: str, user: str, schema: type[T]) -> T | None:
    if not claude_enabled():
        return None
    try:
        parsed, _ = structured_call(system, user, schema)
        return parsed
    except AIUnavailable as exc:
        log.warning("Claude unavailable, using rules: %s", exc)
    except Exception:  # any SDK surprise falls back to rules rather than failing the request
        log.exception("Claude call failed, using rules")
    return None


def _resume_json(data: dict) -> str:
    return json.dumps(plain_data(data), ensure_ascii=False, sort_keys=True)[:30000]


class _Summary(BaseModel):
    summary: str


class _Bullets(BaseModel):
    bullets: list[str]


class _Skills(BaseModel):
    skills: list[str]


class _Experience(BaseModel):
    bullets: list[str]


class _AllBullets(BaseModel):
    experiences: list[_Experience]


class _Letter(BaseModel):
    text: str


def improve(kind: str, data: dict, index: int | None) -> dict:
    """{before, after, mode}. Raises ValueError for a bad experience index."""
    if kind == "summary":
        out = _call(SYSTEM, f"Rewrite the professional summary (35–90 words, 2–4 sentences) for this resume. Career "
                            f"level: {infer_level(data)}.\n\nResume JSON:\n{_resume_json(data)}", _Summary)  # fmt: skip
        after = out.summary if out else rules.improve_summary(data)
        return {"before": plain(data.get("summary")), "after": after, "mode": "claude" if out else "rules"}

    if kind == "bullets":
        exp = dicts(data.get("experience"))
        if index is None or not 0 <= index < len(exp):
            raise ValueError("Choose an experience entry to improve")
        entry = exp[index]
        before = lines_of(entry.get("bullets"))
        if not before:
            raise ValueError("Add a bullet to this experience first")
        out = _call(SYSTEM, f"Improve these resume bullets for the role '{plain(entry.get('role'))}' at "
                            f"'{plain(entry.get('company'))}'. Return the same number of bullets in the same order."
                            "\n\nBullets:\n" + "\n".join(f"- {b}" for b in before), _Bullets)  # fmt: skip
        ok = out is not None and len(out.bullets) == len(before)
        after = out.bullets if ok else [rules.improve_bullet(b) for b in before]
        return {"before": before, "after": after, "mode": "claude" if ok else "rules"}

    if kind == "skills":
        have = {s.lower() for s in lines_of(data.get("skills"))}
        out = _call(SYSTEM, "Suggest up to 8 additional skills this person very likely has, judging only from their "
                            "experience, projects and education. Do not repeat existing skills.\n\nResume JSON:\n"
                            + _resume_json(data), _Skills)  # fmt: skip
        suggested = out.skills if out else rules.suggest_skills(data)
        after = [s for s in dict.fromkeys(plain(x).strip() for x in suggested) if s and s.lower() not in have][:8]
        return {"before": lines_of(data.get("skills")), "after": after, "mode": "claude" if out else "rules"}

    if kind == "fix_all":
        fixed = rules.fix_data(copy.deepcopy(data))
        exps = dicts(fixed.get("experience"))
        payload = [{"role": plain(e.get("role")), "bullets": lines_of(e.get("bullets"))} for e in exps]
        prompt = (
            "Improve every experience bullet in this resume. Keep the same number of experiences and the same number "
            "of bullets in each, in order.\n\n" + json.dumps(payload, ensure_ascii=False)
        )
        out = _call(SYSTEM, prompt, _AllBullets) if exps else None
        ok = (
            out is not None
            and len(out.experiences) == len(exps)
            and all(len(o.bullets) == len(p["bullets"]) for o, p in zip(out.experiences, payload, strict=True))
        )
        for i, e in enumerate(exps):
            bullets = payload[i]["bullets"]
            e["bullets"] = out.experiences[i].bullets if ok else [rules.improve_bullet(b) for b in bullets]
        return {"before": data, "after": fixed, "mode": "claude" if ok else "rules"}
    raise ValueError("Unknown improvement")


class _Personal(BaseModel):
    name: str
    headline: str
    email: str
    phone: str
    location: str
    website: str
    linkedin: str
    github: str


class _Job(BaseModel):
    role: str
    company: str
    location: str
    start: str
    end: str
    current: bool
    bullets: list[str]


class _Education(BaseModel):
    degree: str
    school: str
    start: str
    end: str
    score: str


class _Project(BaseModel):
    name: str
    role: str
    desc: str
    responsibilities: list[str]
    skills: list[str]


class _Cert(BaseModel):
    name: str
    issuer: str
    year: str


class _Resume(BaseModel):
    domain: str
    level: str
    personal: _Personal
    summary: str
    experience: list[_Job]
    education: list[_Education]
    skills: list[str]
    projects: list[_Project]
    certifications: list[_Cert]
    languages: list[str]
    achievements: list[str]


def extract_resume(text: str) -> tuple[dict, str]:
    """Structured resume data from resume text: (data, "claude" | "rules")."""
    out = _call("You convert resumes into structured JSON accurately. Dates are YYYY-MM or YYYY, empty if unknown.",
                "Extract this resume into the JSON structure. Copy the person's own wording; do not add anything "
                "that is not in the text. Use empty strings or empty lists for missing fields.\n\n<resume>\n"
                + text[:60000] + "\n</resume>", _Resume)  # fmt: skip
    if out is not None:
        data = rules.blank_data()
        data.update(out.model_dump())
        for project in data["projects"]:
            project.update({"link": "", "start": "", "end": "", "current": False})
        if data["level"] not in ("Fresher", "Experienced", "Manager", "Director & Executive"):
            data["level"] = infer_level(data)
        return data, "claude"
    return rules.parse_resume_text(text), "rules"


def cover_letter(data: dict, company: str, role: str) -> dict:
    out = _call(SYSTEM, f"Write a concise cover letter (180–260 words) for the role '{role or 'the open role'}' at "
                        f"'{company or '[Company]'}' using only facts from this resume. Plain text, no markdown."
                        f"\n\n{_resume_json(data)}", _Letter)  # fmt: skip
    if out is not None and out.text.strip():
        return {"text": out.text.strip(), "mode": "claude"}
    return {"text": rules.cover_letter(data, company, role), "mode": "rules"}
