"""Resume writing help: Claude when ANTHROPIC_API_KEY is set, the rule engine otherwise or whenever Claude fails.
Results are suggestions: nothing is saved until the user accepts. Names and contact details are not sent, and text
with a number or technology the person never wrote is thrown away (_invented) for the rule engine's version.
"""

import copy
import json
import logging
import re

from pydantic import BaseModel

from app.ai.claude import AIUnavailable, structured_call
from app.ai.privacy import mask_contacts
from app.config import settings
from app.engine.scan import find_terms
from app.studio import rules, skill_list
from app.studio.catalog import infer_level
from app.studio.readiness import achievement_lines, dicts
from app.studio.text import lines_of, plain, plain_data

log = logging.getLogger(__name__)

# Someone is watching a spinner, and the rule engine answers at once, so Claude gets this long.
TIMEOUT_SECONDS = 45.0
_CONTACTS = ("name", "email", "phone", "website", "linkedin", "github")
_PLACEHOLDER = re.compile(r"\[[^\]]*\]")
_SIGNATURE = "[Your name]"
# "Mentored two juniors" is how a resume says "helped two juniors": a better word, not a new claim.
_REWORDING = "mentoring"
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

SYSTEM = (
    "You are the resume writing assistant inside Skora, writing like a senior recruiter and professional resume "
    "writer. Write polished, confident, concise professional English that reads naturally to recruiters and parses "
    "cleanly in applicant tracking systems: no buzzword padding, no clichés such as 'results-driven' or 'go-getter', "
    "no first person ('I', 'my'), no emojis. Never invent facts, employers, dates, numbers or skills the person has "
    "not given, and keep every number they wrote. Never work out a new figure from theirs, "
    "and never add ownership, scale, reliability, quality or business results they did not state. Where a figure "
    "would make a line stronger but none was given, write a [placeholder] such as [X%] or [N users] for the "
    "person to fill in. Start every experience bullet with "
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
        parsed, _ = structured_call(system, user, schema, timeout=TIMEOUT_SECONDS, quick=True)
        return parsed
    except AIUnavailable as exc:
        log.warning("Claude unavailable, using rules: %s", exc)
    except Exception:  # any SDK surprise falls back to rules rather than failing the request
        log.exception("Claude call failed, using rules")
    return None


def _resume_json(data: dict) -> str:
    """The resume as Claude sees it: without the person's name and contact details."""
    clean = plain_data(data)
    personal = clean.get("personal") if isinstance(clean.get("personal"), dict) else {}
    clean["personal"] = {key: value for key, value in personal.items() if key not in _CONTACTS}
    text = json.dumps(clean, ensure_ascii=False, sort_keys=True)
    return mask_contacts(text, plain(personal.get("name")))[:30000]


def _numbers(text: str) -> set[str]:
    return {number.replace(",", "") for number in _NUMBER.findall(text)}


def _invented(source: str, written: str) -> bool:
    """Whether `written` has a number or a technology that `source` doesn't. A [placeholder] is for the person to fill
    in, so it isn't a claim; a technology they wrote in lower case ("sql") is theirs."""
    written = _PLACEHOLDER.sub(" ", written)
    had = find_terms(source)
    new = [hit.spelling for term, hit in find_terms(written).items() if term not in had and term != _REWORDING]
    named = [re.search(rf"(?<!\w){re.escape(spelling)}(?!\w)", source, re.I) for spelling in new]
    return bool(_numbers(written) - _numbers(source)) or not all(named)


def _shown(skill: str, resume: str) -> bool:
    terms = find_terms(skill).keys()
    return skill.lower() in resume.lower() or (bool(terms) and terms <= find_terms(resume).keys())


def _bullets_kept(before: list[str], after: list[str]) -> tuple[list[str], bool]:
    """Claude's bullets, with the rule engine's for any that claims something new; and whether any of them stayed."""
    made_up = [not new.strip() or _invented(old, new) for old, new in zip(before, after, strict=True)]
    bullets = [
        rules.improve_bullet(old) if bad else new.strip() for old, new, bad in zip(before, after, made_up, strict=True)
    ]
    return bullets, not all(made_up)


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
            "\n\nBullets:\n" + mask_contacts("\n".join(f"- {b}" for b in before), _name(data)),
            _Bullets,
        )
        if out is not None and len(out.bullets) == len(before):
            after, ok = _bullets_kept(before, out.bullets)
        else:
            after, ok = [rules.improve_bullet(b) for b in before], False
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
        listed = [s for s in dict.fromkeys(plain(x).strip() for x in (out.skills if out else own["found"])) if s]
        # Claude's guesses at what the person "very likely has" are offered as related, never as found in the resume.
        resume = _resume_json(data)
        guessed = [s for s in listed if out and not _shown(s, resume)]
        after = [s for s in listed if s.lower() not in have and s not in guessed]
        return {
            "before": lines_of(data.get("skills")),
            "after": after[: skill_list.MAX_SUGGESTED],
            "mode": "claude" if out else "rules",
            "reasons": own["reasons"],
            "related": [
                s for s in dict.fromkeys([*own["related"], *guessed]) if s not in after and s.lower() not in have
            ],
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
        bullets = [b for p in payload for b in p["bullets"]]
        prompt = (
            "Improve every experience bullet in this resume. Keep the same number of experiences and the same number "
            "of bullets in each, in order. Lines that are labels (such as 'Client: Acme' or 'Environment: AWS') stay "
            "exactly as written.\n\n" + mask_contacts(json.dumps(payload, ensure_ascii=False), _name(data))
        )
        out = _call(SYSTEM, prompt, _AllBullets) if bullets else None
        ok = (
            out is not None
            and len(out.experiences) == len(exps)
            and all(len(o.bullets) == len(p["bullets"]) for o, p in zip(out.experiences, payload, strict=True))
        )
        kept = False
        for i, e in enumerate(exps):
            own = payload[i]["bullets"]
            if ok:
                e["bullets"], one_kept = _bullets_kept(own, out.experiences[i].bullets)
                kept = kept or one_kept
            else:
                e["bullets"] = [rules.improve_bullet(b) for b in own]
        if bullets:
            modes.add("claude" if kept else "rules")
        return {"before": data, "after": fixed, "mode": "claude" if modes == {"claude"} else "rules"}
    raise ValueError("Unknown improvement")


def _name(data: dict) -> str:
    personal = data.get("personal")
    return plain(personal.get("name")) if isinstance(personal, dict) else ""


def _facts(data: dict) -> str:
    """Everything Claude may write from: the resume, and the years its dates add up to."""
    return f"Years of experience: {rules.years_experience(data)}\n\nResume JSON:\n{_resume_json(data)}"


def _summary(data: dict) -> tuple[str, str]:
    """(summary, mode): Claude's paragraph, or the rule writer's when Claude isn't configured or fails."""
    facts = _facts(data)
    prompt = SUMMARY_PROMPT.format(level=infer_level(data)) + "\n\n" + facts
    out = _call(SYSTEM, prompt, _Summary)
    if out is not None and out.summary.strip() and not _invented(facts, out.summary):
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
    its text; a LinkedIn or GitHub one fills that contact field when the text doesn't show it. The contact details are
    read here and kept back from Claude."""
    read = rules.parse_resume_text(text)
    contacts = {key: read["personal"].get(key, "") for key in _CONTACTS}
    out = _call(
        "You convert resumes into structured JSON accurately. Dates are YYYY-MM or YYYY, empty if unknown.",
        "Extract this resume into the JSON structure. Copy the person's own wording; do not add anything "
        "that is not in the text. Use empty strings or empty lists for missing fields. A project's org is the client "
        'or organisation it was done for; projects listed under a job ("Project #1: ...", "Client: ...") go in '
        "projects too. personal.location is the person's city or region. Contact details were taken out: leave those "
        "fields empty."
        "\n\n<resume>\n" + mask_contacts(text[:60000], contacts["name"]) + "\n</resume>",
        _Resume,
    )
    if out is not None:
        data = rules.blank_data()
        data.update(out.model_dump())
        data["personal"].update(contacts)
        if data["level"] not in ("Fresher", "Experienced", "Manager", "Director & Executive"):
            data["level"] = infer_level(data)
        rules.links_into(data["personal"], links or [])
        return skill_list.limit(data), "claude"
    rules.links_into(read["personal"], links or [])
    return skill_list.limit(read), "rules"


def cover_letter(data: dict, company: str, role: str) -> dict:
    facts = _facts(data)
    out = _call(
        SYSTEM,
        f"Write a concise cover letter (180–260 words) for the role '{role or 'the open role'}' at "
        f"'{company or '[Company]'}' using only facts from this resume. Plain text, no markdown. End with "
        f"'Sincerely,' and then '{_SIGNATURE}' on its own line.\n\n{facts}",
        _Letter,
    )
    if out is not None and out.text.strip() and not _invented(f"{role} {company} {facts}", out.text):
        personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
        contact = " · ".join(x for key in ("email", "phone") if (x := plain(personal.get(key)).strip()))
        signed = "\n".join(x for x in (_name(data).strip() or _SIGNATURE, contact) if x)
        return {"text": out.text.strip().replace(_SIGNATURE, signed), "mode": "claude"}
    return {"text": rules.cover_letter(data, company, role), "mode": "rules"}
