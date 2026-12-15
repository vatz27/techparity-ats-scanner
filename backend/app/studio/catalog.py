"""Job-role catalogue, career-level inference, role matching and completeness (ported from Profiletemplate)."""

import json
import re
from datetime import date
from pathlib import Path

from app.studio.readiness import dicts
from app.studio.text import lines_of, plain, plain_data

LEVELS = ["Fresher", "Experienced", "Manager", "Director & Executive"]
DOMAINS = [
    "Technology",
    "Engineering",
    "Finance",
    "Healthcare",
    "Creative & Design",
    "Sales & Marketing",
    "HR & Operations",
    "Academic",
    "Legal & Consulting",
    "Education",
]

# (title, domain, level, skills) for every role in the catalogue.
ROLES: list[tuple[str, str, str, list[str]]] = [
    (title, domain, level, skills)
    for title, domain, level, skills in json.loads((Path(__file__).parent / "data" / "roles.json").read_text("utf-8"))
]
SKILL_DICT = sorted({s for r in ROLES for s in r[3]})
DIRECTOR_RE = re.compile(
    r"\b(director|vp|vice president|head of|chief|cxo|ceo|cto|cfo|coo|cmo|founder|president|partner)\b", re.I
)
MANAGER_RE = re.compile(r"\b(manager|lead|principal|supervisor|architect)\b", re.I)


def _bounded(pattern: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z])" + re.escape(pattern) + r"(?![A-Za-z])", re.I)


def _month_index(value: object, default_month: int) -> int | None:
    """'2019-03' or '2019' as year * 12 + month."""
    match = re.match(r"(\d{4})(?:-(\d{1,2}))?", str(value or ""))
    return int(match[1]) * 12 + min(max(int(match[2] or default_month), 1), 12) if match else None


def years_experience(data: dict) -> int:
    """Whole years worked: the roles' months from start to end, overlaps once. A role with no end is current."""
    today = date.today()
    now = today.year * 12 + today.month
    spans = []
    for e in dicts(data.get("experience")):
        start = _month_index(e.get("start"), 1)
        if start is None:
            continue
        last = None if e.get("current") else _month_index(e.get("end"), 12)
        spans.append((start, now if last is None else min(last + 1, now)))
    months, covered = 0, 0
    for start, end in sorted(spans):
        months += max(0, end - max(start, covered))
        covered = max(covered, end)
    return months // 12


def picked_levels(data: dict) -> list[str]:
    """The career levels picked in the builder: one, or several stored as "Experienced, Manager"."""
    return [x for x in (p.strip() for p in str(data.get("level") or "").split(",")) if x in LEVELS]


def infer_level(data: dict) -> str:
    """The picked level (the most senior when several are picked), else one read from titles and years."""
    picked = picked_levels(data)
    if picked:
        return max(picked, key=LEVELS.index)
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    titles = " ".join(
        [plain(personal.get("headline"))] + [plain(e.get("role")) for e in dicts(data.get("experience"))[:2]]
    )
    yrs = years_experience(data)
    if DIRECTOR_RE.search(titles) and yrs >= 8:
        return "Director & Executive"
    if MANAGER_RE.search(titles) and yrs >= 4:
        return "Manager"
    if yrs < 2:
        return "Fresher"
    return "Experienced"


def match_roles(data: dict, top: int = 8) -> list[dict]:
    """Catalogue roles ranked by how many of their skills the resume lists (or mentions), plus title, domain and
    level fit: [{title, domain, level, pct, matched, missing}]."""
    mine = {s.lower() for s in lines_of(data.get("skills"))}
    text = str(plain_data(data)).lower()
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    head = plain(personal.get("headline")).lower()
    level = infer_level(data)
    out = []
    for title, domain, lvl, skills in ROLES:
        got, matched, missing = 0.0, [], []
        for skill in skills:
            if skill.lower() in mine:
                got += 1
                matched.append(skill)
            elif _bounded(skill).search(text):
                got += 0.6
                matched.append(skill)
            else:
                missing.append(skill)
        pct = got / len(skills) * 80
        if any(len(w) > 3 and w in head for w in re.split(r"\W+", title.lower())):
            pct += 10
        if domain == data.get("domain"):
            pct += 4
        if lvl == level:
            pct += 6
        out.append(
            {
                "title": title,
                "domain": domain,
                "level": lvl,
                "pct": min(98, round(pct)),
                "matched": matched,
                "missing": missing,
            }
        )
    out.sort(key=lambda r: -r["pct"])
    return out[:top]


def match_roles_for_job(role: str, skills: list[str], top: int = 8) -> list[dict]:
    """Catalogue roles for a job description (employer side): its skills and title against each role."""
    have = {s.lower() for s in skills}
    words = {w for w in re.split(r"\W+", role.lower()) if len(w) > 2}
    out = []
    for title, domain, lvl, rskills in ROLES:
        matched = [
            s for s in rskills if s.lower() in have or any(s.lower() in h or h in s.lower() for h in have if len(h) > 2)
        ]
        pct = len(matched) / len(rskills) * 80
        title_words = {w for w in re.split(r"\W+", title.lower()) if len(w) > 2}
        if words and title_words:
            pct += 20 * len(words & title_words) / len(title_words)
        out.append(
            {
                "title": title,
                "domain": domain,
                "level": lvl,
                "pct": min(98, round(pct)),
                "matched": matched,
                "missing": [s for s in rskills if s not in matched],
            }
        )
    out.sort(key=lambda r: -r["pct"])
    return [r for r in out[:top] if r["pct"] > 0]


def completeness(data: dict) -> int:
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    parts = [
        plain(personal.get("name")).strip(),
        plain(personal.get("email")).strip(),
        plain(personal.get("phone")).strip(),
        plain(personal.get("headline")).strip(),
        plain(data.get("summary")).strip(),
        dicts(data.get("experience")) or ("Fresher" in picked_levels(data) and dicts(data.get("projects"))),
        dicts(data.get("education")),
        len(lines_of(data.get("skills"))) >= 5,
        dicts(data.get("projects")) or dicts(data.get("certifications")),
        lines_of(data.get("languages")),
    ]
    return round(sum(1 for x in parts if x) / len(parts) * 100)


def find_keywords(text: str) -> list[str]:
    return [s for s in SKILL_DICT if _bounded(s).search(text)]
