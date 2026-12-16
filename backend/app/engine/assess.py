"""Shared by every requirement-based engine (Claude and the local semantic engine).

An engine produces one row per JD requirement:
    {id, text, label, kind, importance, keywords, status, evidence, resume_equivalent, reason, literal, evidence_line}
and these functions turn the rows into scores and the report payload. Keeping the maths here means
both engines score identically and the eval compares them fairly.
"""

import re
import time
import unicodedata
from bisect import bisect_right
from collections import defaultdict
from statistics import mean

from app.engine import ats
from app.engine.categories import category_scores, row_category
from app.engine.scan import NOT_A_SHORT_NAME, case_sensitive
from app.engine.scan import seniority as seniority_signals

CREDIT = {"met": 1.0, "equivalent": 0.8, "partial": 0.5, "missing": 0.0}
YEARS_CAP, YEARS_CAP_JUNIOR = 55, 70
# "duty": asked only under the job's responsibilities, beside a list of requirements of its own.
WEIGHT = {"must": 2.0, "duty": 1.0, "nice": 1.0}
DOMAIN_CAP = {"same": 100, "adjacent": 75, "different": 35}
MIN_QUOTE_CHARS = 4

KIND_LABEL = {
    "skill": "Skills",
    "tool": "Tools & platforms",
    "domain_knowledge": "Domain knowledge",
    "experience": "Experience",
    "education": "Education",
    "certification": "Certifications",
    "soft_skill": "Soft skills",
}
MERGEABLE_KINDS = {"skill", "tool", "domain_knowledge", "certification"}
EXPERIENCE_KINDS = {"experience", "education", "certification"}
DOMAIN_EXPLANATION = {
    "same": "No cap: the resume is in the same field as the job.",
    "adjacent": "Scores are capped at 75 for an adjacent field because recruiters weigh in-field experience.",
    "different": "Scores are capped at 35 for a different field because most requirements will not transfer.",
}
# Statuses where the candidate has the requirement in some form (everything but missing).
HAS_IT = {"met", "equivalent", "partial"}
# The report's three-state chips: met -> exact, equivalent/partial -> implicit, missing -> missing.
CHIP_STATUS = {"met": "exact", "equivalent": "implicit", "partial": "implicit", "missing": "missing"}

_TRANSLATE = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "‐": "-", "•": " ", " ": " "})


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_TRANSLATE).lower()
    return re.sub(r"\s+", " ", text).strip()


def quote_in_resume(quote: str, normalized_resume: str) -> bool:
    q = normalize(quote).strip(" .,;:-\"'")
    return len(q) >= MIN_QUOTE_CHARS and q in normalized_resume


def quote_line(quote: str, resume_text: str) -> int | None:
    """Index in resume_text.splitlines() of the line where a verified quote starts (quotes may span lines)."""
    q = normalize(quote).strip(" .,;:-\"'")
    starts, lines, offset = [], [], 0
    for index, line in enumerate(resume_text.splitlines()):
        text = normalize(line)
        if text:
            starts.append((offset, index))
            lines.append(text)
            offset += len(text) + 1
    found = " ".join(lines).find(q) if len(q) >= MIN_QUOTE_CHARS else -1
    if found < 0:
        return None
    return starts[bisect_right([start for start, _ in starts], found) - 1][1]


def keyword_pattern(keyword: str) -> re.Pattern[str]:
    """The keyword as a whole word, any spacing between its words. Short all-letter keywords (Go, R, ML) are
    case-sensitive and not the start of an everyday compound ("Go-to-market", "R&D"); "c#" or "k8s" match in any case.
    A word-like keyword of 3+ characters ending in a letter also matches its plural written in the keyword's own casing
    ("API" in "12 REST APIs", "Pipeline" in "Pipelines", but not "Excel" in "excels"). Shorter or symbol-ending
    keywords (C, R, Go, C#, C++) never take a plural, so "Go" is not found in "Gos"."""
    word = re.escape(keyword).replace(r"\ ", r"\s+")
    if len(keyword) >= 3 and keyword[-1].isalpha():
        word = rf"(?:{word}|(?-i:{word})e?s)"
    if case_sensitive(keyword):
        return re.compile(rf"(?<![A-Za-z0-9+#]){word}(?![A-Za-z0-9+#]){NOT_A_SHORT_NAME}")
    return re.compile(rf"(?<![A-Za-z0-9+#]){word}(?![A-Za-z0-9+#])", re.IGNORECASE)


def literal_hit(keywords: list[str], resume_text: str) -> str | None:
    """The first keyword that appears verbatim in the resume: what a plain keyword-matching ATS would see."""
    for keyword in keywords:
        keyword = keyword.strip()
        if len(keyword) >= 2 and keyword_pattern(keyword).search(resume_text):
            return keyword
    return None


def row_weight(row: dict) -> float:
    """What a requirement weighs. "Go or Python" is one ask: its rows (`choices` of them) share one weight."""
    return WEIGHT[row["importance"]] / (row.get("choices") or 1)


def asks(rows: list[dict]) -> int:
    """How many things the rows ask for, alternatives counted once."""
    return round(sum(1 / (r.get("choices") or 1) for r in rows))


def as_met(rows: list[dict], index: int) -> list[dict]:
    """The rows as if this requirement were met, and with it the other choices on its line."""
    row = rows[index]
    together = {r["id"] for r in rows if (r.get("choices") or 1) > 1 and r["text"] == row["text"]}
    chosen = {row["id"]} | (together if (row.get("choices") or 1) > 1 else set())

    def met(r: dict) -> dict:
        keyword = r["literal"] or (r["keywords"][0] if r["keywords"] else r["label"])
        # Check-in adds the bullet under a role, so the keyword lands in the work history.
        return {**r, "status": "met", "literal": keyword, "literal_in_role": True}

    return [met(r) if r["id"] in chosen else r for r in rows]


def years_cap(rows: list[dict]) -> int | None:
    """The most a resume scores when less than half the required years are shown: recruiters and ATS filters both treat
    years as a first check. Softer for a job asking only a year, which newcomers do apply to."""
    short = [r["years"] for r in rows if r["importance"] == "must" and r["status"] == "missing" and r.get("years")]
    if not short:
        return None
    return YEARS_CAP_JUNIOR if max(short) <= 1 else YEARS_CAP


def score_rows(rows: list[dict], domain_fit: str, evidence_cap: int | None = None, health: dict | None = None) -> dict:
    """Scores from the rows. Overall is capped by domain fit and, for a resume with no roles, by `evidence_cap`.
    With `health` (Resume health), the ATS view also weighs the job title and readable-format parts."""
    total_weight = sum(row_weight(r) for r in rows) or 1
    requirement_match = round(100 * sum(row_weight(r) * CREDIT[r["status"]] for r in rows) / total_weight)
    musts = [r for r in rows if r["importance"] == "must"]
    must_met, must_total = asks([r for r in musts if r["status"] in ("met", "equivalent")]), asks(musts)
    keyworded = [r for r in rows if r["keywords"]]
    exact_wording = round(100 * sum(bool(r["literal"]) for r in keyworded) / len(keyworded)) if keyworded else 0
    experience_rows = [r for r in rows if r["kind"] in EXPERIENCE_KINDS]
    experience_fit = (
        round(100 * mean(CREDIT[r["status"]] for r in experience_rows)) if experience_rows else requirement_match
    )
    # Without `health` the ATS view uses the requirements alone; services re-scores once Resume health ran.
    ats_score = ats.breakdown(rows, health)["score"]
    cap, short_years = DOMAIN_CAP[domain_fit], years_cap(rows)
    shown_cap = min(evidence_cap or 100, short_years or 100)
    return {
        "overall": ats.overall(requirement_match, ats_score, cap, shown_cap),
        "ats": ats_score,
        "requirement_match": requirement_match,
        "must_coverage": round(100 * must_met / must_total) if must_total else 100,
        "must_met": must_met,
        "must_total": must_total,
        "exact_wording": exact_wording,
        "experience_fit": experience_fit,
        "domain_cap": cap,
        "evidence_cap": evidence_cap,
        "years_cap": short_years,
        "recruiter": min(cap, shown_cap, requirement_match),
    }


def wording_risk(rows: list[dict]) -> list[str]:
    """Requirements the candidate has but a keyword ATS can't see: none of the job's keywords is in the resume."""
    return [r["id"] for r in rows if r["status"] in HAS_IT and r["keywords"] and not r["literal"]]


def _term(row: dict) -> dict:
    return {
        "id": row["id"],
        "name": row["label"],
        "category": KIND_LABEL[row["kind"]],
        "status": CHIP_STATUS[row["status"]],
        "found_as": row["evidence"][0] if row["evidence"] else None,
        "via_alias": False,
        "via_term": row["resume_equivalent"] or ("partial evidence" if row["status"] == "partial" else None),
        "mergeable": row.get("mergeable", row["kind"] in MERGEABLE_KINDS),
        "merge_term": row["keywords"][0] if row["keywords"] else row["label"],
    }


def _competencies(rows: list[dict]) -> list[dict]:
    by_kind: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        by_kind[row["kind"]].append(CREDIT[row["status"]])
    return [
        {"category": KIND_LABEL[kind], "score": round(100 * mean(by_kind[kind])), "terms": len(by_kind[kind])}
        for kind in KIND_LABEL
        if kind in by_kind
    ]


def rows_from_bullets(bullets: list[dict]) -> list[dict]:
    """The scan rows back from the report bullets (they keep every field the scoring reads)."""
    return [{**b, "status": b["ai_status"], "label": b["terms"][0]["name"]} for b in bullets]


LISTED_REASON = (
    "Only listed in the block Auto-Merge added: a keyword filter finds the word, but no role or project shows it."
)


def credit_listed(metrics: dict, resume_text: str, keywords: str) -> dict:
    """The scan of a resume without its Auto-Merge block (see merge.split_merged), with the block's `keywords` counted
    where they count: the ATS finds the words. The requirements stay missing, so the recruiter view and the must-haves
    met don't move, and Truth Guard flags the claims."""
    import numpy as np

    from app.engine.gain import gains
    from app.engine.lift import lift_plan
    from app.engine.semantic.parse import parse_resume
    from app.engine.truth import credibility

    bullets, listed = [], set()
    for bullet in metrics["bullets"]:
        names = bullet["keywords"] or [bullet["terms"][0]["name"]]
        hit = None if bullet["literal"] else literal_hit(names, keywords)
        if hit:
            bullet = {**bullet, "literal": hit}
            if bullet["ai_status"] == "missing":
                bullet["reason"] = LISTED_REASON
                listed.add(bullet["id"])
        bullets.append(bullet)
    rows, domain, cap = rows_from_bullets(bullets), metrics["domain"], metrics["evidence_cap"]
    scores = score_rows(rows, domain["fit"], cap)
    metrics = {
        **metrics,
        "overall": scores["overall"],
        "keyword_exactness": scores["exact_wording"],
        "missing": [
            {**term, "listed": True, "mergeable": False} if term["id"] in listed else term
            for term in metrics["missing"]
        ],
        "bullets": bullets,
        "ats": ats.breakdown(rows),
        "views": {**metrics["views"], "ats": scores["ats"]},
        "wording_risk": wording_risk(rows),
        "recommendations": [
            {**r, "title": r["title"].replace(" not found", " not shown in a role or project")}
            if listed and r["kind"] == "missing"
            else r
            for r in metrics["recommendations"]
        ],
        "gaps": gains(rows, domain["fit"], cap),
        "lift": lift_plan(rows, domain, resume_text, cap),
    }
    if "credibility" in metrics:
        copied = [f for f in metrics["credibility"]["flags"] if f["kind"] == "jd_copy"]
        result = credibility(rows, parse_resume(resume_text), np.zeros((0, 0)), {})
        flags = sorted([*result["flags"], *copied], key=lambda f: f["kind"] == "legacy_block")
        metrics["credibility"] = {**result, "flags": flags}
    return metrics


def build_metrics(
    rows: list[dict],
    *,
    engine: str,
    engine_version: str,
    model: str,
    domain: dict,
    recommendations: list[dict],
    resume_text: str,
    started: float,
    evidence_cap: int | None = None,
    extra: dict | None = None,
) -> dict:
    """The report payload. Uses the rule engine's keys too, so the dashboard works for every engine."""
    from app.engine.gain import gains  # gain.py builds on score_rows, so it is imported here, not at the top
    from app.engine.interview import interview_prep
    from app.engine.lift import lift_plan
    from app.engine.semantic.parse import parse_resume

    # Engines that only know the row (Claude) get their category here: a Tech KB term, else the kind's label.
    rows = [{**row, "category": row.get("category") or row_category(row, KIND_LABEL[row["kind"]])} for row in rows]
    # Whether each found keyword sits in a dated role (the ATS's "keywords in work history").
    lines = resume_text.splitlines()
    resume_map = (extra or {}).get("resume_map")
    if resume_map is None:
        cv = parse_resume(resume_text)
        ranges = [(r.line, r.end_line) for r in [*cv.roles, *cv.undated]]
    else:
        ranges = ats.role_ranges([*resume_map["roles"], *resume_map["undated"]])
    rows = [{**row, "literal_in_role": ats.literal_in_role(row, lines, ranges)} for row in rows]
    scores = score_rows(rows, domain["fit"], evidence_cap)
    senior_score, signals = seniority_signals(resume_text)
    terms = [_term(row) for row in rows]
    return {
        "engine": engine,
        "engine_version": engine_version,
        "model": model,
        "overall": scores["overall"],
        "stack_parity": scores["requirement_match"],
        "keyword_exactness": scores["exact_wording"],
        "seniority": scores["experience_fit"],
        "must_coverage": scores["must_coverage"],
        "jd_term_count": len(rows),
        "matched": [t for t in terms if t["status"] == "exact"],
        "implicit": [t for t in terms if t["status"] == "implicit"],
        "missing": [t for t in terms if t["status"] == "missing"],
        "bullets": [
            {
                "id": row["id"],
                "text": row["text"],
                "score": round(100 * CREDIT[row["status"]]),
                "terms": [{"name": row["label"], "status": CHIP_STATUS[row["status"]]}],
                "importance": row["importance"],
                "choices": row.get("choices", 1),
                "kind": row["kind"],
                "years": row.get("years"),
                "category": row["category"],
                "keywords": row["keywords"],
                "mergeable": row.get("mergeable", row["kind"] in MERGEABLE_KINDS),
                "ai_status": row["status"],
                "evidence": row["evidence"],
                "evidence_line": row.get("evidence_line"),
                "resume_equivalent": row["resume_equivalent"],
                "reason": row["reason"],
                "literal": row["literal"],
                "literal_in_role": row["literal_in_role"],
                "equivalence_source": row.get("equivalence_source"),
            }
            for row in rows
        ],
        "ats": ats.breakdown(rows),
        "views": {
            "ats": scores["ats"],
            "recruiter": scores["recruiter"],
            "must_met": scores["must_met"],
            "must_total": scores["must_total"],
        },
        "wording_risk": wording_risk(rows),
        "competencies": _competencies(rows),
        "categories": category_scores(rows, CREDIT, row_weight),
        "seniority_signals": signals,
        "seniority_signal_score": senior_score,
        "recommendations": recommendations,
        "domain": {**domain, "cap": scores["domain_cap"], "explanation": DOMAIN_EXPLANATION[domain["fit"]]},
        "evidence_cap": scores["evidence_cap"],
        "years_cap": scores["years_cap"],
        "evidence_rejected": sum(row.get("rejected", False) for row in rows),
        "resume_word_count": len(resume_text.split()),
        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
        # Parity Bridge suggestions; only the local semantic engine knows how an equivalence was found.
        "bridges": [],
        "gaps": gains(rows, domain["fit"], evidence_cap),
        "lift": lift_plan(rows, domain, resume_text, evidence_cap),
        "interview": interview_prep(rows, resume_text),
        **(extra or {}),
    }
