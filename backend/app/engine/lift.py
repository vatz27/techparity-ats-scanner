"""Path to 85%: what already works, then the fewest fixes that lift the overall match to a target.

Greedy and cumulative. Each step makes the not-yet-met requirement with the largest gain met, the way gain.py does
(the job's word in a bullet under a role), re-scores every row with assess.score_rows and starts the next step from
those rows, until the target is reached or no requirement adds anything. So a step's projection includes every
earlier step; it is never a sum of independent gains.

The target is TARGET, or the score's ceiling when that is lower: the domain cap (75 adjacent, 35 different field)
or the no-roles cap. The plan says which, rather than promising a number the scoring can't give.

Every step is phrased "if you have …": the plan only shows where a true fact is missing from the resume.
"""

from app.engine.assess import DOMAIN_CAP, MERGEABLE_KINDS, as_met, normalize, score_rows, years_cap
from app.engine.gain import category_of
from app.engine.interview import CUT, equivalent_name, proof_quotes, requirement_name

TARGET = 85
MAX_STEPS = 8
MAX_STRENGTHS = 4

ACTION_LABEL = {
    "checkin": "Answer Yes/Some in Skill Check-in",
    "exact_word": "Use the job's exact word",
    "add_evidence": "Add evidence under a role",
    "qualification": "List it, if you have it",
}
# Years and degrees are shown by dates and an Education line, not by a bullet.
_QUALIFICATION_KINDS = {"experience", "education"}


def _term(row: dict) -> str:
    """The word to add: the job's keyword, else the requirement as a sentence names it."""
    return row.get("literal") or (row["keywords"][0] if row.get("keywords") else requirement_name(row))


def _action(row: dict) -> str:
    if row["kind"] in _QUALIFICATION_KINDS:
        return "qualification"
    if row["status"] == "equivalent":
        return "exact_word"
    if row.get("mergeable", row["kind"] in MERGEABLE_KINDS):
        return "checkin"  # Check-in asks about missing and partial named terms
    return "add_evidence"


def _partial_lead(row: dict) -> str:
    """For a partial match, what the resume has: the related technology when there is one (React for Angular)."""
    if row["status"] != "partial":
        return ""
    shown = equivalent_name(row)
    if shown:
        return f"Your resume shows {shown}, which is related but not the same as {requirement_name(row)}. "
    return f"The resume only touches on {requirement_name(row)}. "


def _detail(row: dict, action: str) -> str:
    term, label = _term(row), requirement_name(row)
    quoted = label if row["label"].endswith(CUT) else f'"{row["label"]}"'
    if action == "exact_word":
        shown = equivalent_name(row)
        has = f"Your resume shows {shown}, which counts as close." if shown else "Your resume says this in other words."
        return f"{has} If you have used {term} itself, name it where you describe that work: ATS filters look for it."
    if action == "checkin":
        return (
            f"{_partial_lead(row)}If you have used {term}, answer Yes or Some in Skill Check-in: it writes one bullet "
            "in your words under the role where you used it."
        )
    if action == "qualification" and row["kind"] == "experience":
        return f"If you have this ({label}), make it visible: dates on each role, or a line that says so."
    if action == "qualification":
        return f"If you have this ({label}), list it in an Education section."
    return f"If you have done this ({quoted}), add a bullet under the role where you did it, with the result."


def _best_step(rows: list[dict], domain_fit: str, evidence_cap: int | None, health: dict | None, before: int):
    """(index, rows after, overall after) of the largest gain; the JD's order breaks ties. None when nothing helps."""
    best = None
    for index, row in enumerate(rows):
        if row["status"] == "met":
            continue
        after = as_met(rows, index)
        overall = score_rows(after, domain_fit, evidence_cap, health)["overall"]
        if overall > before and (best is None or overall > best[2]):
            best = (index, after, overall)
    return best


def _plan(
    rows: list[dict], domain_fit: str, evidence_cap: int | None, health: dict | None, start: int, target: int
) -> list[dict]:
    steps, overall = [], start
    while overall < target and len(steps) < MAX_STEPS:
        best = _best_step(rows, domain_fit, evidence_cap, health, overall)
        if best is None:
            break
        index, met_rows, after = best
        row, rows = rows[index], met_rows
        action = _action(row)
        steps.append(
            {
                "id": row["id"],
                "label": row["label"],
                "category": category_of(row),
                "importance": row["importance"],
                "status": row["status"],
                "action": action,
                "action_label": ACTION_LABEL[action],
                "detail": _detail(row, action),
                "gain": after - overall,
                "overall_after": after,
            }
        )
        overall = after
    return steps


def _strengths(rows: list[dict], normalized_resume: str) -> list[dict]:
    """Met requirements, must-haves first, those with a resume line to show for it before those without."""
    met = []
    for index, row in enumerate(rows):
        if row["status"] != "met":
            continue
        quotes = proof_quotes(row, normalized_resume)
        met.append((row["importance"] != "must", not quotes, index, row, quotes[0] if quotes else None))
    met.sort(key=lambda item: item[:3])
    return [
        {
            "id": row["id"],
            "label": row["label"],
            "category": category_of(row),
            "importance": row["importance"],
            "proof": proof,
            "proof_line": row.get("evidence_line") if proof else None,
        }
        for *_, row, proof in met[:MAX_STRENGTHS]
    ]


def _limit(domain_fit: str, evidence_cap: int | None, short_years: int | None) -> str | None:
    if DOMAIN_CAP[domain_fit] < TARGET and DOMAIN_CAP[domain_fit] <= (evidence_cap or 100):
        return "domain"
    if evidence_cap is not None and evidence_cap < TARGET:
        return "evidence"
    return "years" if short_years else None


def _note(limit: str | None, domain_fit: str, ceiling: int, resume_domain: str) -> str | None:
    fits = f" Roles closer to your own background ({resume_domain}) will score higher." if resume_domain else ""
    if limit == "domain" and domain_fit == "different":
        return (
            f"This job is in a different field from your resume, so the match tops out at {ceiling}% however the "
            f"resume is worded. That is about the fit, not about you.{fits}"
        )
    if limit == "domain":
        return (
            f"This job is in a related field, so the match tops out at {ceiling}%. The plan aims for that; for a "
            f"higher score, look at roles in your own field.{fits}"
        )
    if limit == "evidence":
        return (
            f"No dated role or project was found, so the match is capped at {ceiling}%. Adding your roles with "
            "their dates comes first; every fix below counts for more after that."
        )
    if limit == "years":
        return (
            f"Your resume shows less than half the years this job requires, so the match is held at {ceiling}% at "
            "most. If you have them, put dates on those roles first; if not, jobs asking for fewer years will score "
            "higher."
        )
    return None


def lift_plan(
    rows: list[dict], domain: dict, resume_text: str, evidence_cap: int | None = None, health: dict | None = None
) -> dict:
    """metrics.lift: {start, target, ceiling, projected, reached, limit, note, steps, strengths}. With `health`
    the projections use the same overall as the report (title and format parts included)."""
    fit = domain["fit"]
    ceiling = min(DOMAIN_CAP[fit], evidence_cap or 100)
    target = min(TARGET, ceiling)
    start = score_rows(rows, fit, evidence_cap, health)["overall"] if rows else 0
    steps = _plan(rows, fit, evidence_cap, health, start, target) if rows else []
    projected = steps[-1]["overall_after"] if steps else start
    short_years = years_cap(rows)
    limit = _limit(fit, evidence_cap, short_years)
    held_at = short_years if limit == "years" else ceiling
    return {
        "start": start,
        "target": target,
        "ceiling": ceiling,
        "projected": projected,
        "reached": projected >= target,
        "limit": limit,
        "note": _note(limit, fit, held_at, (domain.get("resume_domain") or "").strip()),
        "steps": steps,
        "strengths": _strengths(rows, normalize(resume_text)),
    }
