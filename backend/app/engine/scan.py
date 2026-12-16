"""Deterministic, rule-based resume vs job-description scan (FR-SCAN). No LLM calls.

Scoring, all 0-100:
  keyword_exactness  share of JD technologies named in the resume (by name or alias)
  stack_parity       same, but an equivalent technology (parity link) earns PARITY_WEIGHT credit
  seniority          leadership verbs, quantified results, team size and ownership signals in the resume
  overall            weighted blend of the three (OVERALL_WEIGHTS)
"""

import re
import time
from collections import defaultdict
from dataclasses import dataclass
from statistics import mean

from app.engine.techkb import CATEGORIES, TERMS, TERMS_BY_ID, Term

PARITY_WEIGHT = 0.6
# Below this many recognised JD terms the job is probably outside the tech dictionary and the score means little.
MIN_CONFIDENT_TERMS = 5
OVERALL_WEIGHTS = {"stack_parity": 0.6, "keyword_exactness": 0.2, "seniority": 0.2}
# Spellings this short are matched case-sensitively so "Go", "TS" or "ML" don't fire on ordinary words.
CASE_SENSITIVE_MAX_LEN = 3
LONG_LINE_CHARS = 220

EXACT = "exact"
IMPLICIT = "implicit"
MISSING = "missing"
WEIGHTS = {EXACT: 1.0, IMPLICIT: PARITY_WEIGHT, MISSING: 0.0}


@dataclass(frozen=True)
class Hit:
    term: Term
    spelling: str
    position: int

    @property
    def via_alias(self) -> bool:
        return self.spelling.lower() != self.term.name.lower()


# Separators inside a spelling: spaces and hyphens anywhere, a dot or slash between letters or digits. A leading dot
# is part of the name (".NET" is not "net").
_SEPARATOR = re.compile(r"(?<=[A-Za-z0-9])\s*[./]\s*(?=[A-Za-z0-9])|[\s-]+")
# Everyday compounds that start like a short name: "Go-to-market", "go-live", "C-suite", "C-level", "R&D".
NOT_A_SHORT_NAME = r"(?!(?i:[-\u2010](?:to|live|suite|level|section|class)\b)|&)"


def case_sensitive(spelling: str) -> bool:
    """Short all-letter names ("Go", "R", "ML") are ordinary words or initials in other casings, so they match only as
    written; "c#", "c++" and "k8s" are never anything else, so they match in any case."""
    return len(spelling) <= CASE_SENSITIVE_MAX_LEN and spelling.isalpha()


def _compile(spelling: str) -> re.Pattern[str]:
    # Separators are interchangeable or optional: "event-driven" == "event driven", "Node.js" == "node js" == "NodeJS",
    # "CI/CD" == "CI-CD".
    body = r"[\s./-]*".join(re.escape(part) for part in _SEPARATOR.split(spelling))
    if case_sensitive(spelling):
        return re.compile(rf"(?<![A-Za-z0-9+#.]){body}(?![A-Za-z0-9+#]){NOT_A_SHORT_NAME}")
    return re.compile(rf"(?<![A-Za-z0-9+#.]){body}(?![A-Za-z0-9+#])", re.IGNORECASE)


_WORD_RUN = re.compile(r"[a-z0-9]+")


def _parts(spelling: str) -> list[str]:
    """The runs of letters and digits in a spelling, longest first: if one isn't in the text, the regex can't match."""
    return sorted(_WORD_RUN.findall(spelling.lower()), key=len, reverse=True)


_PATTERNS: list[tuple[Term, list[str], re.Pattern[str]]] = [
    (term, _parts(spelling), _compile(spelling)) for term in TERMS for spelling in term.spellings
]


def _symmetric_parity() -> dict[str, set[str]]:
    links: dict[str, set[str]] = defaultdict(set)
    for term in TERMS:
        for other in term.parity:
            links[term.id].add(other)
            links[other].add(term.id)
    return links


PARITY = _symmetric_parity()


def find_terms(text: str) -> dict[str, Hit]:
    """Every KB term in text, keyed by term id, keeping the earliest occurrence."""
    hits: dict[str, Hit] = {}
    vocabulary = " ".join(set(_WORD_RUN.findall(text.lower())))  # each word once: quick to rule most spellings out
    for term, parts, pattern in _PATTERNS:
        if any(part not in vocabulary for part in parts):
            continue
        match = pattern.search(text)
        if match and (term.id not in hits or match.start() < hits[term.id].position):
            hits[term.id] = Hit(term, match.group(0), match.start())
    return dict(sorted(hits.items(), key=lambda item: item[1].position))


_BULLET_MARKER = re.compile(r"^\s*(?:[-*•▪◦·‣>]|\d+[.)])\s*")
_SENTENCE_END = re.compile(r"(?<=[.;])\s+")


def split_bullets(jd_text: str) -> list[str]:
    bullets = []
    for raw in jd_text.splitlines():
        line = _BULLET_MARKER.sub("", raw).strip()
        if not line:
            continue
        parts = _SENTENCE_END.split(line) if len(line) > LONG_LINE_CHARS else [line]
        bullets.extend(part.strip() for part in parts if part.strip())
    return bullets


def _classify(term_id: str, resume_hits: dict[str, Hit]) -> dict:
    term = TERMS_BY_ID[term_id]
    base = {"id": term.id, "name": term.name, "category": term.category}
    if term_id in resume_hits:
        hit = resume_hits[term_id]
        return {**base, "status": EXACT, "found_as": hit.spelling, "via_alias": hit.via_alias}
    equivalents = [resume_hits[other] for other in PARITY.get(term_id, ()) if other in resume_hits]
    if equivalents:
        nearest = min(equivalents, key=lambda hit: hit.position)
        return {**base, "status": IMPLICIT, "found_as": nearest.spelling, "via_term": nearest.term.name}
    return {**base, "status": MISSING}


def _score_bullets(bullets: list[str], resume_hits: dict[str, Hit]) -> tuple[list[dict], dict[str, dict]]:
    """Per-bullet scores, plus every JD term's classification in first-seen order."""
    results, jd_terms = [], {}
    for text in bullets:
        ids = list(find_terms(text))
        if not ids:
            continue
        for term_id in ids:
            jd_terms.setdefault(term_id, _classify(term_id, resume_hits))
        terms = [{"name": jd_terms[i]["name"], "status": jd_terms[i]["status"]} for i in ids]
        score = round(100 * mean(WEIGHTS[t["status"]] for t in terms))
        # The rule engine keeps no resume quotes, so there is no evidence line to point at.
        # A line naming several technologies takes the category of the first one.
        category = TERMS_BY_ID[ids[0]].category
        results.append(
            {
                "id": f"R{len(results) + 1}",
                "text": text,
                "score": score,
                "terms": terms,
                "category": category,
                "evidence_line": None,
            }
        )
    return results, jd_terms


def _competencies(jd_terms: list[dict]) -> list[dict]:
    by_category: dict[str, list[float]] = defaultdict(list)
    for term in jd_terms:
        by_category[term["category"]].append(WEIGHTS[term["status"]])
    return [
        {"category": category, "score": round(100 * mean(by_category[category])), "terms": len(by_category[category])}
        for category in CATEGORIES
        if category in by_category
    ]


_SENIORITY_SIGNALS = [
    # (label, pattern, cap, points): each signal earns points * min(count, cap) / cap
    (
        "Leadership verbs",
        re.compile(
            r"\b(architected|led|owned|spearheaded|directed|drove|championed|established|mentored|managed|headed|founded|"
            r"designed|scaled|launched|defined)\b",
            re.I,
        ),
        8,
        40,
    ),
    (
        "Quantified results",
        re.compile(
            r"(?:[$€£₹]\s?\d[\d,.]*\s?[kmb]?\b|\b\d[\d,.]*\s?(?:%|x\b|k\b|m\b|million|billion|users|customers|requests|"
            r"transactions|services|countries|regions|sites|tenants|ms\b))",
            re.I,
        ),
        10,
        35,
    ),
    (
        "Team size",
        re.compile(r"\b(?:teams? of \d+|\d+\s+(?:engineers|developers|people|reports|direct reports))\b", re.I),
        3,
        15,
    ),
    ("Ownership of SLAs, budget or uptime", re.compile(r"\b(?:sla|slo|budget|p&l|uptime|99\.\d+%?)", re.I), 3, 10),
]


def seniority(resume_text: str) -> tuple[int, list[dict]]:
    total, signals = 0.0, []
    for label, pattern, cap, points in _SENIORITY_SIGNALS:
        count = len(pattern.findall(resume_text))
        total += points * min(count, cap) / cap
        signals.append({"label": label, "count": count, "target": cap})
    return round(total), signals


def _technologies(count: int, kind: str = "") -> str:
    return f"{count} {kind}{'technology' if count == 1 else 'technologies'}"


def _recommendations(jd_terms: list[dict], resume_hits: dict[str, Hit], signals: list[dict]) -> list[dict]:
    recs = []
    implicit = [term for term in jd_terms if term["status"] == IMPLICIT]
    if implicit:
        pairs = "; ".join(f"{term['name']} (you wrote {term['found_as']})" for term in implicit)
        recs.append(
            {
                "kind": "terminology",
                "title": f"Name {_technologies(len(implicit))} explicitly",
                "detail": "The job asks for these and your resume shows an equivalent, so keyword filters miss them. "
                f"Add each by name where it is true: {pairs}.",
            }
        )
    jd_ids = {term["id"] for term in jd_terms}
    for hit in resume_hits.values():
        if hit.term.modern and hit.term.id not in jd_ids:
            recs.append(
                {
                    "kind": "modernize",
                    "title": f"Reframe {hit.term.name} for a modern stack",
                    "detail": f"Position it as {hit.term.modern}. {hit.term.description}".strip(),
                }
            )
    missing = [term["name"] for term in jd_terms if term["status"] == MISSING]
    if missing:
        recs.append(
            {
                "kind": "missing",
                "title": f"{_technologies(len(missing), 'required ')} not found",
                "detail": "Not in your resume: " + ", ".join(missing) + ". Add the ones you have really used.",
            }
        )
    for signal in signals:
        if signal["count"] == 0:
            recs.append(
                {
                    "kind": "seniority",
                    "title": f"No {signal['label'].lower()} found",
                    "detail": "Senior roles are screened for scope. "
                    "Add numbers: team size, scale, budget, latency or uptime.",
                }
            )
    return recs


def _confidence_note(total: int) -> list[dict]:
    if total >= MIN_CONFIDENT_TERMS:
        return []
    found = "1 known technology was" if total == 1 else f"{total} known technologies were"
    return [
        {
            "kind": "domain",
            "title": "Low confidence: this job is mostly outside the tech dictionary",
            "detail": f"Only {found} found in the job description, so this score is not reliable. "
            "Non-technical roles (healthcare, HR, finance...) need the Claude scan.",
        }
    ]


def _overall(exact: int, implicit: int, total: int, seniority_score: int) -> tuple[int, dict]:
    keyword_exactness = round(100 * exact / total) if total else 0
    stack_parity = round(100 * (exact + PARITY_WEIGHT * implicit) / total) if total else 0
    parts = {"stack_parity": stack_parity, "keyword_exactness": keyword_exactness, "seniority": seniority_score}
    overall = round(sum(parts[key] * weight for key, weight in OVERALL_WEIGHTS.items()))
    if total < MIN_CONFIDENT_TERMS:
        # Two matched terms out of two recognised is not a 100% match; shrink by how much of the JD was readable.
        overall = round(overall * total / MIN_CONFIDENT_TERMS)
    return overall, parts


# The scorecard's statuses for the rule engine's three; every dictionary term counts as required.
_SCORECARD_STATUS = {EXACT: "met", IMPLICIT: "equivalent", MISSING: "missing"}


def _categories(jd_terms: list[dict]) -> list[dict]:
    """metrics.categories, as the requirement-based engines give it, scored with this engine's weights."""
    from app.engine.categories import category_scores  # categories.py imports this module

    rows = [
        {"label": t["name"], "category": t["category"], "importance": "must", "status": _SCORECARD_STATUS[t["status"]]}
        for t in jd_terms
    ]
    credit = {_SCORECARD_STATUS[status]: weight for status, weight in WEIGHTS.items()}
    return category_scores(rows, credit, lambda _row: 1.0)


def _category_score(jd_terms: list[dict], category: str) -> int:
    return round(100 * mean(WEIGHTS[t["status"]] for t in jd_terms if t["category"] == category))


def _gaps(jd_terms: list[dict], seniority_score: int) -> list[dict]:
    """metrics.gaps: every term not named exactly, with the overall gain if the resume named it, largest first."""
    total = len(jd_terms)
    exact = sum(t["status"] == EXACT for t in jd_terms)
    implicit = sum(t["status"] == IMPLICIT for t in jd_terms)
    before, _ = _overall(exact, implicit, total, seniority_score)
    out = []
    for index, term in enumerate(jd_terms):
        if term["status"] == EXACT:
            continue
        after, _ = _overall(exact + 1, implicit - (term["status"] == IMPLICIT), total, seniority_score)
        named = [*jd_terms[:index], {**term, "status": EXACT}, *jd_terms[index + 1 :]]
        out.append(
            {
                "id": term["id"],
                "label": term["name"],
                "category": term["category"],
                "importance": "must",
                "gain_overall": after - before,
                "category_before": _category_score(jd_terms, term["category"]),
                "category_after": _category_score(named, term["category"]),
            }
        )
    return sorted(out, key=lambda gap: -gap["gain_overall"])


def credit_listed(metrics: dict, keywords: str) -> dict:
    """assess.credit_listed for this engine: the keywords of an Auto-Merge block raise the keyword share only."""
    hits, total = find_terms(keywords), metrics["jd_term_count"]
    missing = [{**t, "listed": True, "mergeable": False} if t["id"] in hits else t for t in metrics["missing"]]
    found = len(metrics["matched"]) + sum("listed" in t for t in missing)
    exactness = round(100 * found / total) if total else 0
    trust = min(1, total / MIN_CONFIDENT_TERMS)  # the same shrink _overall applies to a barely readable JD
    gained = OVERALL_WEIGHTS["keyword_exactness"] * (exactness - metrics["keyword_exactness"]) * trust
    return {
        **metrics,
        "overall": round(metrics["overall"] + gained),
        "keyword_exactness": exactness,
        "missing": missing,
        "views": {**metrics["views"], "ats": exactness},
    }


def scan(jd_text: str, resume_text: str) -> dict:
    started = time.perf_counter()
    resume_hits = find_terms(resume_text)
    bullets, by_id = _score_bullets(split_bullets(jd_text), resume_hits)
    jd_terms = list(by_id.values())
    exact = [t for t in jd_terms if t["status"] == EXACT]
    implicit = [t for t in jd_terms if t["status"] == IMPLICIT]
    missing = [t for t in jd_terms if t["status"] == MISSING]
    total = len(jd_terms)

    seniority_score, signals = seniority(resume_text)
    overall, parts = _overall(len(exact), len(implicit), total, seniority_score)
    keyword_exactness, stack_parity = parts["keyword_exactness"], parts["stack_parity"]

    return {
        "engine": "rules",
        "engine_version": "2.0",
        "low_confidence": total < MIN_CONFIDENT_TERMS,
        "overall": overall,
        **parts,
        "jd_term_count": total,
        "matched": exact,
        "implicit": implicit,
        "missing": missing,
        "bullets": bullets,
        # Every dictionary term counts as required here; an equivalent is "you have it, the ATS can't see it".
        "views": {
            "ats": keyword_exactness,
            "recruiter": stack_parity,
            "must_met": len(exact) + len(implicit),
            "must_total": total,
        },
        "wording_risk": [b["id"] for b in bullets if any(t["status"] == IMPLICIT for t in b["terms"])],
        "competencies": _competencies(jd_terms),
        "categories": _categories(jd_terms),
        "gaps": _gaps(jd_terms, seniority_score),
        "seniority_signals": signals,
        "recommendations": _confidence_note(total) + _recommendations(jd_terms, resume_hits, signals),
        "resume_word_count": len(resume_text.split()),
        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
    }
