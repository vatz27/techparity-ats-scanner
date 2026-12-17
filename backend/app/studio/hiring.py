"""Hiring Hub (employer side): JD review in the Hiring shape, rules-based JD enhancement, machine-applicable fixes and
Suggested profiles (job-seeker resumes that are open to employers, plus the employer's own pool)."""

import html
import logging
import re

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine import jd_quality, techkb
from app.models import HiringJob, Resume, TalentResume, User, pool_row_of
from app.studio import ai, fit
from app.studio.catalog import match_roles_for_job
from app.studio.rules import parse_resume_text
from app.studio.text import html_to_text, plain, render_text, sanitize_html, text_to_html

log = logging.getLogger(__name__)


def _esc(text: str) -> str:
    return html.escape(text, quote=False)


SEVERITY = {"high": "high", "medium": "med", "med": "med", "low": "low"}
ENHANCED_HEADINGS = ("What you'll do", "What you'll bring (must have)", "Nice to have", "What we offer")
_TERM_CATEGORY = {term.name: term.category for term in techkb.TERMS}
_PHRASE = r"(?<![A-Za-z]){}(?![A-Za-z])"
MAX_PROFILES = 100
STRONG_FIT = 80
EMAIL_SKILL_WORDS = 3
# Template text left in a JD, e.g. "[Add the salary range, benefits and working pattern]".
_PLACEHOLDER = re.compile(r"\[(?:add|insert|enter|tbd|todo)\b[^\]]*\]", re.I)


def is_heading(line: str) -> bool:
    """A JD section heading such as "Requirements" or "What you'll bring (must have)"."""
    text = line.strip().rstrip(":")
    if not text or len(text) > 60 or len(text.split()) > 7 or text.endswith("."):
        return False
    if text in ENHANCED_HEADINGS:
        return True
    return any(re.search(rx, text, re.I) for rx in jd_quality.SECTION_RE.values())


def jd_text_of(jd_html: str) -> str:
    return html_to_text(jd_html)


def html_of(text: str) -> str:
    return text_to_html(text, is_heading)


# ---------------------------------------------------------------- review


def shared_review(jd_text: str, title: str | None, location: str = "") -> dict:
    """engine/jd_quality.review plus the checks both JD reviewers share (Hiring Hub and Talent Match), so a JD gets
    the same suggestions in both: the location check knows the job's own location, and [placeholders] are flagged."""
    base = jd_quality.review(jd_text, title)
    suggestions, strengths = list(base["suggestions"]), list(base["strengths"])
    places = [p.strip() for p in location.split(",") if p.strip()]
    found = next((i for i, s in enumerate(suggestions) if s["id"] == "location"), None)
    if found is not None and places:
        if any(re.search(_PHRASE.format(re.escape(p)), jd_text, re.I) for p in places):
            suggestions.pop(found)  # e.g. the title line already says "· Chennai, India"
            strengths.append("Location is stated")
        elif not suggestions[found]["fixes"]:
            suggestions[found] = {**suggestions[found], "fixes": [{"op": "append", "to": f"Location: {location}"}]}
    placeholders = list(dict.fromkeys(m.group(0) for m in _PLACEHOLDER.finditer(jd_text)))
    if placeholders:
        suggestions.append(
            {
                "id": "placeholders",
                "severity": "high",
                "title": "Fill in the [placeholders]",
                "desc": "The JD still has template text in square brackets. Replace it with the real details, or "
                "remove it, before you post.",
                "evidence": "\n".join(placeholders[:5]),
                "fixes": [],
            }
        )
    quality = max(10, 100 - sum(jd_quality.SEVERITY_COST[s["severity"]] for s in suggestions))
    return {**base, "suggestions": suggestions, "strengths": strengths, "quality": quality}


def review(job: HiringJob) -> dict:
    """The Hiring review of a job's JD, built on shared_review (deterministic, no AI)."""
    jd = job.jd_text or ""
    base = shared_review(jd, job.role, job.location)
    skills = list(base["skills"])
    for extra in (s.strip() for s in (job.skills or "").split(",")):
        if extra and extra.lower() not in {s.lower() for s in skills}:
            skills.append(extra)
    categories: dict[str, list[str]] = {}
    for skill in skills:
        categories.setdefault(_TERM_CATEGORY.get(skill, "Other"), []).append(skill)
    suggestions = []
    for item in base["suggestions"]:
        evidence = item.get("evidence")
        evidence = [e for e in evidence.split("\n") if e] if isinstance(evidence, str) else list(evidence or [])
        suggestions.append(
            {
                "id": item["id"],
                "severity": SEVERITY.get(item["severity"], "low"),
                "title": item["title"],
                "desc": item["desc"],
                "evidence": evidence,
                "fixes": list(item.get("fixes") or []),
            }
        )
    role_skills = list(dict.fromkeys(skills + fit.extract_skills(f"{job.role}\n{jd}")))
    return {
        "quality": base["quality"],
        "level": base["level"],
        "years": base["years_required"] if base["years_required"] is not None else job.years,
        "words": len(jd.split()),
        "skills": skills,
        "categories": [{"name": name, "skills": names} for name, names in categories.items()],
        "suggestions": suggestions,
        "strengths": base["strengths"],
        "roles": match_roles_for_job(job.role, role_skills),
        "tailored_jd": base["tailored_jd"],
        "mode": "rules",
    }


# ---------------------------------------------------------------- fixes


def _strip_bullet(line: str) -> tuple[str, str]:
    match = jd_quality.BULLET_RE.match(line)
    return (match.group(0), line[match.end() :]) if match else ("", line)


def _same_case(found: str, replacement: str) -> str:
    return replacement[:1].upper() + replacement[1:] if found[:1].isupper() else replacement


def _dedupe(line: str) -> str:
    """ "rockstar ninja" both become "skilled": keep one of the repeated words."""
    return re.sub(r"\b(\w+)(?:\s+\1\b)+", r"\1", line, flags=re.I)


def apply_fixes(jd_text: str, suggestions: list[dict], ids: list[str]) -> str:
    """Applies the fixes of the chosen suggestions (all when `ids` is empty) to the JD text."""
    chosen = [s for s in suggestions if not ids or s["id"] in ids]
    lines = (jd_text or "").replace("\r", "").split("\n")
    for suggestion in chosen:
        for fix in suggestion.get("fixes") or []:
            op, find, to = fix.get("op"), (fix.get("find") or "").strip(), (fix.get("to") or "").strip()
            if op == "prepend" and to:
                lines = [*to.split("\n"), *lines]
            elif op == "append" and to:
                lines = [*lines, "", *to.split("\n")]
            elif op == "line" and find:
                hits = sum(1 for line in lines if _strip_bullet(line.strip())[1].strip() == find)
                out, kept = [], False
                for line in lines:
                    prefix, body = _strip_bullet(line.strip())
                    if body.strip() != find:
                        out.append(line)
                    elif to:
                        out.append(prefix + to)
                    elif hits > 1 and not kept:  # a repeated line: keep its first copy
                        out.append(line)
                        kept = True
                lines = out
            elif op == "word" and find:
                pattern = re.compile(_PHRASE.format(re.escape(find)), re.I)
                if to:
                    lines = [_dedupe(pattern.sub(lambda m, to=to: _same_case(m.group(0), to), line)) for line in lines]
                else:  # no neutral rewording (an age or gender condition): the line goes
                    lines = [line for line in lines if not pattern.search(line)]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


# ---------------------------------------------------------------- enhance

_NICE_INLINE = re.compile(
    r"^(?:nice[- ]to[- ]have|good[- ]to[- ]have|preferred|bonus(?: points)?)\s*[:\-–]\s*(.+)$", re.I
)
_MUST_INLINE = re.compile(r"^(?:must[- ]haves?|required|requirements?)\s*[:\-–]\s*(.+)$", re.I)


class _Enhanced(BaseModel):
    jd_html: str


def _neutral(lines: list[str]) -> list[str]:
    out = []
    for line in lines:
        cleaned = jd_quality._neutral(line)
        cleaned = _dedupe((cleaned or "").strip().rstrip(";"))
        if cleaned:
            out.append(cleaned[:1].upper() + cleaned[1:])
    return list(dict.fromkeys(out))


def _rules_enhance(role: str, location: str, jd_html: str, skills: list[str], years: int | None) -> str:
    text = html_to_text(jd_html)
    secs = jd_quality.sections(text)
    intro = secs.get("intro", []) + secs.get("about", [])
    resp_raw = secs.get("responsibilities", [])
    req_raw = secs.get("requirements", [])
    nice: list[str] = list(secs.get("nice", []))
    must: list[str] = []
    for line in req_raw + resp_raw + intro:
        if m := _NICE_INLINE.match(line):
            nice.append(m.group(1))
    resp = [jd_quality._rewrite(x) or x for x in resp_raw if not _NICE_INLINE.match(x) and not _MUST_INLINE.match(x)]
    for line in req_raw + resp_raw + intro:
        if _NICE_INLINE.match(line):
            continue
        if m := _MUST_INLINE.match(line):
            must.append(m.group(1))
        elif line in req_raw:
            must.append(jd_quality._rewrite(line) or line)
    intro = [x for x in intro if not _NICE_INLINE.match(x) and not _MUST_INLINE.match(x)]
    # Inline "Must have 6 years of C#" lines in the intro read as requirements once rewritten.
    moved = [x for x in intro if re.match(r"^(?:must|should) (?:have|possess)\b", x, re.I)]
    must += [jd_quality._rewrite(x) or x for x in moved]
    intro = [x for x in intro if x not in moved and x.strip().lower() != role.strip().lower()]
    stated = " ".join(must).lower()
    if years and not re.search(r"\d+\s*\+?\s*(?:years?|yrs?)", stated):
        must.insert(0, f"{years}+ years of relevant experience")
    missing_skills = [s for s in skills if s and not re.search(_PHRASE.format(re.escape(s.lower())), text.lower())]
    if missing_skills:
        must.append("Hands-on experience with " + ", ".join(missing_skills))
    if not must:
        found = jd_quality.skills_in(f"{role}\n{text}")[:6]
        must = [f"Hands-on experience with {', '.join(found)}"] if found else ["[Add 4–6 must-have skills]"]

    intro_lines = _neutral(intro)[:3] or [f"We're hiring a {role} to join our team."]
    offer = _neutral(secs.get("benefits", []))[:8] or ["[Add the salary range, benefits and working pattern]"]
    sections = [
        ("What you'll do", _neutral(resp)[:10] or ["[Add 4–6 day-to-day responsibilities]"]),
        ("What you'll bring (must have)", _neutral(must)[:10]),
        ("Nice to have", _neutral(nice)[:6]),
        ("What we offer", offer),
    ]
    title = f"<b>{_esc(role)}</b>" + (f" · {_esc(location)}" if location else "")
    parts = [f"<p>{title}</p>", *(f"<p>{_esc(x)}</p>" for x in intro_lines)]
    for heading, items in sections:
        if not items:
            continue
        parts.append(f"<p><b>{_esc(heading)}</b></p>")
        parts.append("<ul>" + "".join(f"<li>{_esc(x)}</li>" for x in items) + "</ul>")
    meta = _neutral([x for x in secs.get("meta", []) if not re.match(r"location\s*:", x, re.I)])
    parts += [f"<p>{_esc(x)}</p>" for x in meta]
    return "".join(parts)


def enhance(role: str, location: str, jd_html: str, skills: list[str], years: int | None) -> tuple[str, str]:
    """(jd_html, mode): the JD in clear sections with biased wording removed; Claude when configured."""
    text = html_to_text(jd_html)
    out = ai._call(
        "You are an expert recruiter who rewrites job descriptions so they are clear, inclusive and easy to match.",
        f"Target role: {role}\nLocation: {location or 'not given'}\nYears: {years or 'not given'}\n"
        f"Key skills: {', '.join(skills) or 'not given'}\n\nJob description:\n{text[:12000]}\n\n"
        "Rewrite it as simple HTML (only <p>, <b>, <ul>, <li>) with a title line, a short intro, then the sections "
        '"What you\'ll do", "What you\'ll bring (must have)", "Nice to have" and "What we offer". '
        "Remove biased or exclusionary wording. Keep every fact and never invent salary, benefits or company "
        "details: write [placeholders] for anything missing.",
        _Enhanced,
    )
    if out is not None and out.jd_html.strip():
        return sanitize_html(out.jd_html), "claude"
    return _rules_enhance(role, location, jd_html, skills, years), "rules"


# ---------------------------------------------------------------- suggested profiles


def _personal(data: dict) -> dict:
    personal = data.get("personal") if isinstance(data, dict) else None
    return personal if isinstance(personal, dict) else {}


def _pool_rows(db: Session, owner: User) -> list[TalentResume]:
    from app.routers.talent import _pool  # purges expired rows first

    return _pool(db, owner)


def platform_candidates(db: Session, owner: User) -> list[tuple[Resume, User]]:
    """Job-seeker resumes on Skora that are open to employers (never any other resume), the employer's own
    excluded."""
    query = (
        select(Resume, User)
        .join(User, Resume.owner_id == User.id)
        .where(Resume.open_to_employers.is_(True), User.is_active.is_(True), Resume.owner_id != owner.id)
    )
    return [(r, u) for r, u in db.execute(query) if u.is_job_seeker]


def resume_email(resume: Resume) -> str:
    """Only the email written on the resume: never the seeker's sign-in email."""
    return plain(_personal(resume.data).get("email")).strip().lower()


def fit_label(score: int) -> str:
    """The employer bands Talent Match uses (80 / 65 / 50)."""
    return "Strong" if score >= STRONG_FIT else "Good" if score >= 65 else "Stretch" if score >= 50 else "Low"


def match_text(job: HiringJob) -> str:
    """The JD text a job is scored with; Talent Match opened from the job scores the same text."""
    return (job.jd_text or "").strip()


def _scores(jd: str, resume_text: str, required: int | None, resume_years: float) -> dict:
    """Fit from the Talent Match engine (fit.match_scan, cached), so a person and job show one number everywhere.
    Raises fit.EngineNotReady when the local engine isn't ready."""
    from app.routers.talent import evidence, years_summary

    metrics = fit.match_scan(jd, resume_text)
    matched, equivalents, missing = evidence(metrics)
    years = years_summary(metrics, resume_years, required)
    return {
        "fit": metrics["overall"],
        "label": fit_label(metrics["overall"]),
        "matched": matched,
        "partial": [{"skill": need, "via": tool} for tool, need in equivalents],
        "missing": missing,
        "total_years": round(float(years["total"]), 1),
        "relevant_years": round(float(years["relevant"]), 1),
    }


def score_profiles(db: Session, owner: User, job: HiringJob) -> list[dict]:
    """Suggested profiles for a job, best fit first, and the job's ranked / strong / best_fit updated."""
    jd = match_text(job)
    required = jd_quality.review(jd, job.role)["years_required"]
    pool = _pool_rows(db, owner)
    profiles: list[dict] = []
    best_platform: dict[int, dict] = {}
    pool_copies: dict[int, int] = {}  # user id -> the pool row that is the same person
    for resume, user in platform_candidates(db, owner):
        data = resume.data if isinstance(resume.data, dict) else {}
        scores = _scores(jd, render_text(data), required, 0.0)
        current = best_platform.get(user.id)
        if current and current["fit"] >= scores["fit"]:
            continue
        personal = _personal(data)
        email = resume_email(resume)
        name = plain(personal.get("name")).strip() or user.name
        row = pool_row_of(pool, user.id, email or None, name)
        pool_copies.pop(user.id, None)
        if row is not None:
            pool_copies[user.id] = row.id
        best_platform[user.id] = {
            "key": f"platform:{resume.id}",
            "source": "platform",
            "name": name,
            "headline": plain(personal.get("headline")).strip(),
            "location": plain(personal.get("location")).strip(),
            "email": email or None,
            **scores,
            "contacted": bool(row and row.job_id == job.id),
        }
    profiles += best_platform.values()
    copies = set(pool_copies.values())
    for row in pool:
        if row.id in copies:
            continue  # the same person on the platform: their own resume is the one shown
        data = parse_resume_text(row.resume_text)
        personal = _personal(data)
        headline = plain(personal.get("headline")).strip() or next(
            (plain(e.get("role")) for e in data.get("experience", []) if plain(e.get("role")).strip()), ""
        )
        profiles.append(
            {
                "key": f"pool:{row.id}",
                "source": "pool",
                "name": row.name,
                "headline": headline,
                "location": plain(personal.get("location")).strip(),
                "email": row.email,
                **_scores(jd, row.resume_text, required, row.total_years),
                "contacted": row.job_id == job.id,
            }
        )
    profiles.sort(key=lambda p: (-p["fit"], p["name"].lower(), p["key"]))
    profiles = profiles[:MAX_PROFILES]
    job.ranked = len(profiles)
    job.strong = sum(1 for p in profiles if p["fit"] >= STRONG_FIT)
    job.best_fit = profiles[0]["fit"] if profiles else None
    db.commit()
    return profiles


def find_profile(db: Session, owner: User, job: HiringJob, key: str) -> dict | None:
    """One profile by its key, for the email action; None when it isn't one this employer may contact."""
    kind, _, raw_id = key.partition(":")
    if not raw_id.isdigit():
        return None
    item_id = int(raw_id)
    jd = match_text(job)
    required = jd_quality.review(jd, job.role)["years_required"]
    if kind == "pool":
        row = next((r for r in _pool_rows(db, owner) if r.id == item_id), None)
        if row is None:
            return None
        matched = _scores(jd, row.resume_text, required, row.total_years)["matched"]
        return {"source": "pool", "row": row, "name": row.name, "email": row.email, "matched": matched}
    if kind == "platform":
        match = next(((r, u) for r, u in platform_candidates(db, owner) if r.id == item_id), None)
        if match is None:
            return None
        resume, user = match
        data = resume.data if isinstance(resume.data, dict) else {}
        return {
            "source": "platform",
            "resume": resume,
            "user": user,
            "name": plain(_personal(data).get("name")).strip() or user.name,
            "email": resume_email(resume),
            "matched": _scores(jd, render_text(data), required, 0.0)["matched"],
        }
    return None


def join_list(items: list[str]) -> str:
    """ "a, b and c", like the email preview (lib/hiring.ts joinList)."""
    if len(items) <= 1:
        return items[0] if items else ""
    return f"{', '.join(items[:-1])} and {items[-1]}"


def matched_skills(matched: list[str], role: str) -> str:
    """{matched_skills} in outreach email: the first three matched skills (short names, not whole requirement lines),
    else the role, so the sentence never has an empty gap. Same rule as lib/hiring.ts fillTemplate."""
    skills = [m for m in matched if len(m.split()) <= EMAIL_SKILL_WORDS]
    return join_list(skills[:3]) or role


def fill(template: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        template = template.replace("{" + key + "}", value)
    return template
