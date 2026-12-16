"""Requirement categories (Frontend, Testing & Observability, Experience...) and the per-category scorecard.

A requirement's category is its Tech KB term's category, a short O*NET category for an O*NET tool, or, for a
descriptive line, the category of the first Tech KB term it names. Anything else keeps its kind's label
(Experience, Education, Certifications, Soft skills, Domain knowledge). Years and degree lines always keep the
kind's label: they are not about one technology. The same input always gives the same category.

Years of experience, leadership and soft skills are one category, Experience & Role Scope: apart they are
three small rows that each look minor, while together they are how a recruiter judges seniority and scope.
"""

from collections.abc import Callable

from app.engine import onet
from app.engine.scan import find_terms
from app.engine.semantic.parse import JdRequirement
from app.engine.techkb import LEADERSHIP, TERMS_BY_ID

# Kinds that stay in their own category even when the line names a technology ("5+ years of .NET").
KIND_ONLY = {"experience", "education"}
ROLE_SCOPE = "Experience & Role Scope"
_ROLE_SCOPE_PARTS = {"Experience", "Soft skills", LEADERSHIP}


def _merged(category: str) -> str:
    return ROLE_SCOPE if category in _ROLE_SCOPE_PARTS else category


# A category whose score is this or higher is not called the biggest gap.
BIGGEST_GAP_BELOW = 60
_ONET_SUFFIX = " software"
_PRESENT = {"met", "equivalent"}
_PROJECT_MANAGEMENT = "Project management software"
_COLLABORATION = {
    "Content workflow software",
    "Cloud-based data access and sharing software",
    "Network conferencing software",
    "Calendar and scheduling software",
}


def onet_category(tool: onet.Tool) -> str:
    """The tool's first specific O*NET category without the trailing "software": "Medical software" -> "Medical".
    A project-management tool whose other categories are only about collaboration (Jira: content workflow,
    Confluence: data sharing) is filed as project management, which is what a job ad lists it for."""
    if _PROJECT_MANAGEMENT in tool.categories and tool.specific_categories <= _COLLABORATION:
        return _PROJECT_MANAGEMENT.removesuffix(_ONET_SUFFIX)
    name = sorted(tool.specific_categories or tool.categories)[0]
    return name.removesuffix(_ONET_SUFFIX) or name


def kb_category(*texts: str) -> str | None:
    """Category of the first Tech KB term found, trying each text in turn. At the same position the longer name
    wins: "SQL Server and ..." is Data, not the Languages of the "SQL" inside it."""
    for text in texts:
        hits = find_terms(text).values()
        if hits:
            return min(hits, key=lambda hit: (hit.position, -len(hit.spelling))).term.category
    return None


def row_category(row: dict, kind_label: str) -> str:
    """Fallback for engines that only know the row (Claude): a Tech KB term in its keywords or text, else the kind."""
    if row["kind"] in KIND_ONLY:
        return _merged(kind_label)
    return _merged(kb_category(" ".join(row["keywords"]), row["label"], row["text"]) or kind_label)


def requirement_category(req: JdRequirement, kind_label: str) -> str:
    """The local semantic engine's category, using the dictionary term or O*NET tool the parser already found."""
    if req.source == "kb" and req.term_id in TERMS_BY_ID:
        return _merged(TERMS_BY_ID[req.term_id].category)
    if req.source == "tool" and req.tool:
        return onet_category(req.tool)
    return row_category({"kind": req.kind, "keywords": req.keywords, "label": req.label, "text": req.text}, kind_label)


def _largest_remainder(weights: list[float]) -> list[int]:
    """Whole percentages of the total that sum to exactly 100; leftover points go to the largest remainders."""
    total = sum(weights)
    quotas = [100 * w / total for w in weights]
    shares = [int(q) for q in quotas]
    by_remainder = sorted(range(len(weights)), key=lambda i: quotas[i] - shares[i], reverse=True)
    for index in by_remainder[: 100 - sum(shares)]:
        shares[index] += 1
    return shares


def category_scores(rows: list[dict], credit: dict[str, float], weight: Callable[[dict], float]) -> list[dict]:
    """metrics.categories: each category's share of the job's weight, its weighted credit and its requirements."""
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(row["category"], []).append(row)
    if not groups:
        return []
    raw = [sum(weight(r) for r in members) for members in groups.values()]
    out = []
    for (name, members), total, pct in zip(groups.items(), raw, _largest_remainder(raw), strict=True):
        earned = sum(weight(r) * credit[r["status"]] for r in members)
        out.append(
            {
                "name": name,
                "weight_pct": pct,
                "score": round(100 * earned / total),
                "present": [r["label"] for r in members if r["status"] in _PRESENT],
                "partial": [r["label"] for r in members if r["status"] == "partial"],
                "missing": [r["label"] for r in members if r["status"] == "missing"],
                "must_missing": [r["label"] for r in members if r["status"] == "missing" and r["importance"] == "must"],
                "biggest_gap": False,
                "_lost": total - earned,
            }
        )
    worst = max(out, key=lambda c: c["_lost"])
    if worst["score"] < BIGGEST_GAP_BELOW and worst["_lost"] > 0:
        worst["biggest_gap"] = True
    for category in out:
        del category["_lost"]
    return sorted(out, key=lambda c: c["weight_pct"], reverse=True)
