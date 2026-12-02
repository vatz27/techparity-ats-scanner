"""Skill Check-in's estimate: how much the overall score would rise if one gap became a met requirement.

Each gap is re-scored with assess.score_rows as if the resume now named the job's word for it (met, with a literal
hit), so the estimate uses the same maths as a real scan: requirement credit, the exact-wording share and the caps.
"""

from app.engine.assess import CREDIT, KIND_LABEL, WEIGHT, score_rows


def category_of(row: dict) -> str:
    return row.get("category") or KIND_LABEL[row["kind"]]


def _category_score(rows: list[dict], category: str) -> int:
    members = [r for r in rows if category_of(r) == category]
    weight = sum(WEIGHT[r["importance"]] for r in members) or 1
    return round(100 * sum(WEIGHT[r["importance"]] * CREDIT[r["status"]] for r in members) / weight)


def _as_met(row: dict) -> dict:
    keyword = row["literal"] or (row["keywords"][0] if row["keywords"] else row["label"])
    # Check-in adds the bullet under a role, so the keyword lands in the work history.
    return {**row, "status": "met", "literal": keyword, "literal_in_role": True}


def gains(rows: list[dict], domain_fit: str, evidence_cap: int | None = None, health: dict | None = None) -> list[dict]:
    """metrics.gaps: every requirement not yet met, with its overall gain if met, largest gain first."""
    before = score_rows(rows, domain_fit, evidence_cap, health)["overall"]
    out = []
    for index, row in enumerate(rows):
        if row["status"] == "met":
            continue
        after = [*rows[:index], _as_met(row), *rows[index + 1 :]]
        category = category_of(row)
        out.append(
            {
                "id": row["id"],
                "label": row["label"],
                "category": category,
                "importance": row["importance"],
                "gain_overall": score_rows(after, domain_fit, evidence_cap, health)["overall"] - before,
                "category_before": _category_score(rows, category),
                "category_after": _category_score(after, category),
            }
        )
    # Stable sort: equal gains keep the JD's order.
    return sorted(out, key=lambda gap: -gap["gain_overall"])
