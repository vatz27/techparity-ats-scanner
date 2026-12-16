"""Resume writing help: Claude when it is the configured scan engine (SCAN_ENGINE=claude with ANTHROPIC_API_KEY),
the rule engine otherwise or whenever Claude fails. Results are suggestions: nothing is saved until the user accepts.
"""

import copy
import json
import logging
import re

from pydantic import BaseModel

from app.ai.claude import AIUnavailable, structured_call
from app.config import settings
from app.studio import rules, skill_list
from app.studio.catalog import infer_level
from app.studio.readiness import achievement_lines, dicts
from app.studio.text import lines_of, plain, plain_data

log = logging.getLogger(__name__)

SYSTEM = (
    "You are the resume writing assistant inside Skora, writing like a senior recruiter and professional resume "
    "writer. Write polished, confident, concise professional English that reads naturally to recruiters and parses "
    "cleanly in applicant tracking systems: no buzzword padding, no clichés such as 'results-driven' or 'go-getter', "
    "no first person ('I', 'my'), no emojis. Never invent facts, employers, dates, numbers or skills the person has "
    "not given, and keep every number they wrote. Where a figure would make a line stronger but none was given, "
    "write a [placeholder] such as [X%] or [N users] for the person to fill in. Start every experience bullet with "
    "a strong past-tense action verb (Led, Built, Automated, Reduced…), say what was done, how, and the result, keep "
    "each bullet to one sentence under 30 words, and fix spelling and grammar."
)
SUMMARY_PROMPT = (
    "Write the professional summary for this resume as ONE polished paragraph of 50–90 words (3–4 sentences), in "
    "implied first person (no 'I'). Open with the title and years of experience, then the core expertise and "
    "technologies, then one or two concrete achievements taken from the resume (keep their numbers), and close with "
    "the value they bring to the next role. If the current summary has good facts, keep them. Career level: {level}."
)


def claude_enabled() -> bool:
    """Writing help uses Claude whenever an API key is set, even when scans use the free semantic engine."""
    return settings.anthropic_key_set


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
        after, mode = _summary(data)
        return {"before": plain(data.get("summary")), "after": after, "mode": mode, "tip": rules.summary_tip(data)}

    if kind == "bullets":
        exp = dicts(data.get("experience"))
        if index is None or not 0 <= index < len(exp):
            raise ValueError("Choose an experience entry to improve")
        entry = exp[index]
        before = lines_of(entry.get("bullets"))
        if not before:
            raise ValueError("Add a bullet to this experience first")
        out = _call(
            SYSTEM,
            f"Improve these resume bullets for the role '{plain(entry.get('role'))}' at "
            f"'{plain(entry.get('company'))}'. Return the same number of bullets in the same order."
            "\n\nBullets:\n" + "\n".join(f"- {b}" for b in before),
            _Bullets,
        )
        ok = out is not None and len(out.bullets) == len(before)
        after = out.bullets if ok else [rules.improve_bullet(b) for b in before]
        return {"before": before, "after": after, "mode": "claude" if ok else "rules"}

    if kind == "skills":
        have = {s.lower() for s in lines_of(data.get("skills"))}
        out = _call(
            SYSTEM,
            "Suggest up to 12 skills to add to the skills list: first the tools, technologies and methods the resume "
            "already mentions in its experience, projects or certifications but doesn't list, then ones this person "
            "very likely has judging only from that work. Use their standard names. Do not repeat listed skills."
            "\n\nResume JSON:\n" + _resume_json(data),
            _Skills,
        )
        own = skill_list.suggest(data)
        suggested = out.skills if out else own["found"]
        after = [s for s in dict.fromkeys(plain(x).strip() for x in suggested) if s and s.lower() not in have]
        return {
            "before": lines_of(data.get("skills")),
            "after": after[: skill_list.MAX_SUGGESTED],
            "mode": "claude" if out else "rules",
            "reasons": own["reasons"],
            "related": [s for s in own["related"] if s not in after],
            "role": own["role"],
        }

    if kind == "fix_all":
        fixed = rules.fix_data(copy.deepcopy(data))
        modes = set()
        words = len(plain(fixed.get("summary")).split())
        if not rules.SUMMARY_MIN <= words <= rules.SUMMARY_MAX:
            fixed["summary"], summary_mode = _summary(fixed)
            modes.add(summary_mode)
        if len(lines_of(fixed.get("skills"))) < 8:
            # Only skills the resume itself names: never ones the person may not have.
            fixed["skills"] = lines_of(fixed.get("skills")) + rules.mentioned_skills(fixed)[:8]
        exps = dicts(fixed.get("experience"))
        for e in exps:
            # A role with fewer than 3 achievements: a bullet holding several sentences becomes one bullet each.
            if len(achievement_lines(e)) < 3:
                e["bullets"] = [part for b in lines_of(e.get("bullets")) for part in _sentences(b)]
        payload = [{"role": plain(e.get("role")), "bullets": lines_of(e.get("bullets"))} for e in exps]
        prompt = (
            "Improve every experience bullet in this resume. Keep the same number of experiences and the same number "
            "of bullets in each, in order. Lines that are labels (such as 'Client: Acme' or 'Environment: AWS') stay "
            "exactly as written.\n\n" + json.dumps(payload, ensure_ascii=False)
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
        if exps:
            modes.add("claude" if ok else "rules")
        return {"before": data, "after": fixed, "mode": "claude" if modes == {"claude"} else "rules"}
    raise ValueError("Unknown improvement")


def _summary(data: dict) -> tuple[str, str]:
    """(summary, mode): Claude's paragraph, or the rule writer's when Claude isn't configured or fails."""
    prompt = SUMMARY_PROMPT.format(level=infer_level(data)) + "\n\nResume JSON:\n" + _resume_json(data)
    out = _call(SYSTEM, prompt, _Summary)
    if out is not None and out.summary.strip():
        return out.summary.strip(), "claude"
    return rules.improve_summary(data), "rules"


def _sentences(bullet: str) -> list[str]:
    """ "Built X. Cut Y by 20%." as two bullets; a single sentence stays as it is."""
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z])", plain(bullet).strip()) if p.strip()]
    return parts if len(parts) > 1 and all(len(p.split()) >= 3 for p in parts) else [plain(bullet).strip()]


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
    org: str
    link: str
    role: str
    start: str
    end: str
    current: bool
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


def extract_resume(text: str, links: list[str] | None = None) -> tuple[dict, str]:
    """Structured resume data from resume text: (data, "claude" | "rules"). links are the URLs the file carries behind
    its text; a LinkedIn or GitHub one fills that contact field when the text doesn't show it."""
    out = _call(
        "You convert resumes into structured JSON accurately. Dates are YYYY-MM or YYYY, empty if unknown.",
        "Extract this resume into the JSON structure. Copy the person's own wording; do not add anything "
        "that is not in the text. Use empty strings or empty lists for missing fields. A project's org is the client "
        'or organisation it was done for; projects listed under a job ("Project #1: ...", "Client: ...") go in '
        "projects too. personal.location is the person's city or region and personal.linkedin their LinkedIn URL."
        "\n\n<resume>\n" + text[:60000] + "\n</resume>",
        _Resume,
    )
    if out is not None:
        data = rules.blank_data()
        data.update(out.model_dump())
        if data["level"] not in ("Fresher", "Experienced", "Manager", "Director & Executive"):
            data["level"] = infer_level(data)
        rules.links_into(data["personal"], links or [])
        return skill_list.limit(data), "claude"
    data = rules.parse_resume_text(text)
    rules.links_into(data["personal"], links or [])
    return skill_list.limit(data), "rules"


def cover_letter(data: dict, company: str, role: str) -> dict:
    out = _call(
        SYSTEM,
        f"Write a concise cover letter (180–260 words) for the role '{role or 'the open role'}' at "
        f"'{company or '[Company]'}' using only facts from this resume. Plain text, no markdown."
        f"\n\n{_resume_json(data)}",
        _Letter,
    )
    if out is not None and out.text.strip():
        return {"text": out.text.strip(), "mode": "claude"}
    return {"text": rules.cover_letter(data, company, role), "mode": "rules"}
