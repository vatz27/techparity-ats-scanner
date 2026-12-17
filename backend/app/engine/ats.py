"""The Keyword ATS view: what an applicant tracking system checks, as one score with its parts.

Real ATS tools don't only count keywords. They weigh must-have terms (often as knock-out filters), the job title,
required years / degrees / certifications, whether keywords appear in the work history or only in a skills list,
and whether the file parses cleanly. Each part is 0-100; the score is their weighted mean over the parts that apply
to this job (a job with no soft-skill requirements has no soft-skill part, and the others are rescaled).

The title and format parts come from Resume health, which runs after the scan (services._with_health). Before that,
for example in triage or the eval, the score uses the requirement-based parts only.
"""

import re

# assess.py imports this module, so its names (CREDIT, WEIGHT, keyword_pattern) are read at call time.
from app.engine import assess as _assess

# Weights of each part (sum to 100 when every part applies).
WEIGHTS = {
    "keywords": 35,
    "must_keywords": 15,
    "qualifications": 15,
    "title": 10,
    "placement": 10,
    "format": 10,
    "soft_skills": 5,
}
LABELS = {
    "keywords": "Hard-skill keywords",
    "must_keywords": "Must-have keywords",
    "qualifications": "Required experience & education",
    "title": "Job title match",
    "placement": "Keywords in work history",
    "format": "Readable format",
    "soft_skills": "Soft skills",
}
# Blend of the overall match: what a recruiter credits and what an ATS sees.
OVERALL_WEIGHTS = {"recruiter": 0.7, "ats": 0.3}

SKILL_KINDS = {"skill", "tool", "domain_knowledge", "certification"}
QUALIFICATION_KINDS = {"experience", "education", "certification"}
_STATUS_SCORE = {"pass": 1.0, "warn": 0.5, "fail": 0.0}


def _status(row: dict) -> str:
    return row.get("status") or row.get("ai_status") or "missing"


def _label(row: dict) -> str:
    """Scan rows have a label; report bullets keep it as their first term's name."""
    return row.get("label") or (row.get("terms") or [{}])[0].get("name") or row["text"]


def _weighted_share(rows: list[dict], hit) -> float:
    weight = _assess.row_weight
    return 100 * sum(weight(r) for r in rows if hit(r)) / (sum(weight(r) for r in rows) or 1)


def literal_in_role(row: dict, lines: list[str], ranges: list[tuple[int, int]]) -> bool:
    """Whether the requirement's literal keyword appears on a line inside a dated role (not only skills/summary)."""
    if not row.get("literal") or not ranges:
        return False
    pattern = _assess.keyword_pattern(row["literal"])
    last = len(lines) - 1
    return any(pattern.search(lines[i]) for start, end in ranges for i in range(start, min(end, last) + 1))


def role_ranges(roles: list[dict]) -> list[tuple[int, int]]:
    return [(r["line"], r["end_line"]) for r in roles]


def _part(part_id: str, score: float, detail: str) -> dict:
    return {
        "id": part_id,
        "label": LABELS[part_id],
        "weight": WEIGHTS[part_id],
        "score": round(score),
        "detail": detail,
    }


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _row_parts(rows: list[dict]) -> list[dict]:
    parts = []
    skills = [r for r in rows if r["kind"] in SKILL_KINDS and r.get("keywords")]
    if skills:
        found = [r for r in skills if r.get("literal")]
        parts.append(
            _part(
                "keywords",
                _weighted_share(skills, lambda r: bool(r.get("literal"))),
                f"Word for word: {len(found)} of {_plural(len(skills), 'job term')} (must-haves count double).",
            )
        )
    musts = [r for r in rows if r["importance"] == "must" and r.get("keywords") and r["kind"] != "soft_skill"]
    if musts:
        found, total = _assess.asks([r for r in musts if r.get("literal")]), _assess.asks(musts)
        missing = [_label(r) for r in musts if not r.get("literal")][:4]
        detail = f"{found} of {_plural(total, 'must-have term')} found."
        if missing:
            detail += f" Not found: {', '.join(missing)}{'…' if total - found > 4 else '.'}"
        parts.append(_part("must_keywords", _weighted_share(musts, lambda r: bool(r.get("literal"))), detail))
    quals = [r for r in rows if r["kind"] in QUALIFICATION_KINDS]
    if quals:
        met = sum(_status(r) in ("met", "equivalent") for r in quals)
        parts.append(
            _part(
                "qualifications",
                100 * sum(_assess.CREDIT[_status(r)] for r in quals) / len(quals),
                f"{met} of {_plural(len(quals), 'requirement')} on years, degree or certification met.",
            )
        )
    found = [r for r in rows if r.get("literal") and r["kind"] in SKILL_KINDS]
    if found and any("literal_in_role" in r for r in found):
        in_role = sum(bool(r.get("literal_in_role")) for r in found)
        detail = (
            f"In a role: {in_role} of {_plural(len(found), 'matched keyword')}; the rest only in skills or summary."
        )
        parts.append(_part("placement", 100 * in_role / len(found), detail))
    soft = [r for r in rows if r["kind"] == "soft_skill" and r.get("keywords")]
    if soft:
        hit = sum(bool(r.get("literal")) for r in soft)
        detail = f"{hit} of {_plural(len(soft), 'soft-skill term')} named."
        parts.append(_part("soft_skills", 100 * hit / len(soft), detail))
    return parts


def _health_parts(health: dict) -> list[dict]:
    checks = health.get("checks", [])
    parts = []
    title = next((c for c in checks if c["id"] == "title_match"), None)
    if title:
        detail = re.sub(r"\s+", " ", title["detail"])
        share = title.get("score", 100 * _STATUS_SCORE.get(title["status"], 0.5))  # older reports have no score
        parts.append(_part("title", share, detail))
    readable = [c for c in checks if c.get("group") == "parse"]
    if readable:
        score = 100 * sum(_STATUS_SCORE.get(c["status"], 0.5) for c in readable) / len(readable)
        issues = [c["label"] for c in readable if c["status"] != "pass"]
        detail = f"Passing: {len(readable) - len(issues)} of {_plural(len(readable), 'format check')}." + (
            f" To fix: {', '.join(issues[:4])}." if issues else ""
        )
        parts.append(_part("format", score, detail))
    return parts


def breakdown(rows: list[dict], health: dict | None = None) -> dict:
    """metrics.ats: {score, parts}. `rows` are scan rows or report bullets (status or ai_status)."""
    parts = _row_parts(rows) + (_health_parts(health) if health else [])
    total = sum(p["weight"] for p in parts)
    score = round(sum(p["weight"] * p["score"] for p in parts) / total) if total else 0
    order = list(WEIGHTS)
    return {"score": score, "parts": sorted(parts, key=lambda p: order.index(p["id"]))}


def overall(recruiter_match: float, ats_score: float, domain_cap: int, evidence_cap: int | None) -> int:
    blended = OVERALL_WEIGHTS["recruiter"] * recruiter_match + OVERALL_WEIGHTS["ats"] * ats_score
    return min(domain_cap, evidence_cap or 100, round(blended))
