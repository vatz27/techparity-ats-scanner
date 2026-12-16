"""Apply-or-Skip Triage: one verdict per job from a scan's metrics, with a one-line reason naming the rule that fired.

Rules, first match wins:
    Skip         different field, or a missing must-have that is a hard wall (years, a degree, a certification)
    Apply now    recruiter view >= 70 and no must-have missing
    Tailor first same field, and every must-have gap is a named term Auto-Merge can add or one the ATS can't see
    Stretch      everything else: an adjacent field, or a partial or descriptive must-have
"""

from app.engine.assess import EXPERIENCE_KINDS

APPLY_NOW_MIN_RECRUITER = 70
# A years shortfall this small is a Stretch at worst, never a Skip.
NEAR_YEARS = 1.0
VERDICTS = ("Apply now", "Tailor first", "Stretch", "Skip")


def requirement_label(bullet: dict) -> str:
    """What the requirement is called. One met by the job's other choice goes by what the resume has: for "Terraform
    or Bicep" nobody with only Terraform is told their Bicep fits."""
    if bullet.get("equivalence_source") == "choice" and bullet.get("ai_status") == "met" and bullet.get("literal"):
        return bullet["literal"]
    return bullet["terms"][0]["name"] if bullet.get("terms") else bullet["text"]


def _names(bullets: list[dict]) -> str:
    return ", ".join(requirement_label(b) for b in bullets)


def missing_musts(metrics: dict) -> list[dict]:
    return [b for b in metrics["bullets"] if b.get("importance") == "must" and b.get("ai_status") == "missing"]


def _near_years(metrics: dict, bullet: dict) -> bool:
    """A years need the experience block doesn't call short, or within a year of it: 0.5y short is not a wall."""
    lines = (metrics.get("experience") or {}).get("lines", [])
    found = next((y for y in lines if y["requirement_id"] == bullet.get("id")), None)
    return bool(found) and (found["verdict"] != "short" or found["short_by"] <= NEAR_YEARS)


def _stretch_why(fit: str, gaps: list[dict]) -> str:
    if fit == "adjacent":
        return "Stretch: adjacent field, so recruiters may weigh in-field experience over your match"
    missing = [b for b in gaps if b["ai_status"] == "missing"]
    if missing:
        return f"Stretch: must-have missing and not fixable by wording: {_names(missing)}"
    return f"Stretch: only partial evidence for must-have {_names(gaps)}"


def _tailor_why(gaps: list[dict], risk: set[str]) -> str:
    unseen = [b for b in gaps if b.get("id") in risk]
    addable = [b for b in gaps if b not in unseen]
    parts = [f"the ATS can't see {_names(unseen)}"] if unseen else []
    parts += [f"add {_names(addable)} if you have used it"] if addable else []
    return f"Tailor first: {'; '.join(parts)}"


def verdict(metrics: dict) -> dict:
    """{verdict, why} for one job. Needs a requirement-based scan (importance and ai_status on every bullet)."""
    fit = metrics["domain"]["fit"]
    recruiter = metrics["views"]["recruiter"]
    musts = [b for b in metrics["bullets"] if b.get("importance") == "must"]
    missing = missing_musts(metrics)
    if fit == "different":
        return {
            "verdict": "Skip",
            "why": f"Skip: different field, so the score is capped at {metrics['domain']['cap']}",
        }
    walls = [b for b in missing if b["kind"] in EXPERIENCE_KINDS and not _near_years(metrics, b)]
    if walls:
        return {"verdict": "Skip", "why": f"Skip: missing a hard must-have: {_names(walls)}"}
    # With no must-haves parsed, "no must-have missing" or "every must-have is covered" would mislead.
    no_musts = "the job description lists no clear requirements"
    if recruiter >= APPLY_NOW_MIN_RECRUITER and not missing:
        musts_note = no_musts if not musts else "no must-have missing"
        return {"verdict": "Apply now", "why": f"Apply now: recruiter view {recruiter} (70+) and {musts_note}"}
    risk = set(metrics.get("wording_risk", []))
    gaps = [b for b in musts if b["ai_status"] in ("missing", "partial")]
    fixable = all((b["ai_status"] == "missing" and b.get("mergeable")) or b.get("id") in risk for b in gaps)
    if fit == "same" and fixable:
        if not gaps:
            covered = no_musts if not musts else "every must-have is covered"
            why = f"Tailor first: {covered} but recruiter view is {recruiter}, under 70"
            return {"verdict": "Tailor first", "why": why}
        return {"verdict": "Tailor first", "why": _tailor_why(gaps, risk)}
    return {"verdict": "Stretch", "why": _stretch_why(fit, gaps)}
