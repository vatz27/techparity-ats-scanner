import pytest

from app.engine.verdict import verdict


def row(rid: str, status: str = "met", kind: str = "tool", importance: str = "must", mergeable: bool = True) -> dict:
    return {
        "id": rid,
        "text": f"Experience with {rid}",
        "terms": [{"name": rid}],
        "importance": importance,
        "kind": kind,
        "ai_status": status,
        "mergeable": mergeable,
    }


def metrics(rows: list[dict], recruiter: int = 80, fit: str = "same", wording_risk: tuple = ()) -> dict:
    cap = {"same": 100, "adjacent": 75, "different": 35}[fit]
    return {
        "bullets": rows,
        "views": {"recruiter": recruiter, "ats": 50, "must_met": 0, "must_total": 0},
        "domain": {"fit": fit, "cap": cap},
        "wording_risk": list(wording_risk),
    }


CASES = [
    (
        "different field beats a high match",
        metrics([row("Python")], recruiter=95, fit="different"),
        "Skip",
        "different field",
    ),
    (
        "missing years is a hard wall",
        metrics([row("Python"), row("5+ years", "missing", kind="experience", mergeable=False)], recruiter=75),
        "Skip",
        "5+ years",
    ),
    ("missing licence is a hard wall", metrics([row("ACLS", "missing", kind="certification")]), "Skip", "ACLS"),
    (
        "recruiter 72, every must met",
        metrics([row("Python"), row("SQL", "equivalent")], recruiter=72),
        "Apply now",
        "72",
    ),
    (
        "a missing nice-to-have doesn't block Apply now",
        metrics([row("Python"), row("Go", "missing", importance="nice")], recruiter=70),
        "Apply now",
        "70",
    ),
    (
        "wording-risk-only gaps",
        metrics([row("Kubernetes", "partial"), row("SQL")], recruiter=64, wording_risk=("Kubernetes",)),
        "Tailor first",
        "ATS can't see Kubernetes",
    ),
    (
        "a missing named term Auto-Merge can add",
        metrics([row("Terraform", "missing"), row("SQL")], recruiter=85),
        "Tailor first",
        "add Terraform",
    ),
    ("musts covered, recruiter under 70", metrics([row("SQL")], recruiter=55), "Tailor first", "under 70"),
    ("adjacent field", metrics([row("Terraform", "missing")], recruiter=60, fit="adjacent"), "Stretch", "adjacent"),
    (
        "partial must-have the ATS can see",
        metrics([row("Kubernetes", "partial")], recruiter=60),
        "Stretch",
        "partial evidence for must-have Kubernetes",
    ),
    (
        "missing descriptive duty",
        metrics([row("Lead incident reviews", "missing", kind="skill", mergeable=False)], recruiter=60),
        "Stretch",
        "not fixable by wording",
    ),
]


@pytest.mark.parametrize(("name", "data", "expected", "reason"), CASES, ids=[c[0] for c in CASES])
def test_verdict(name, data, expected, reason):
    result = verdict(data)
    assert result["verdict"] == expected
    # Every reason starts with the verdict and names what decided it.
    assert result["why"].startswith(expected + ":")
    assert reason in result["why"]


@pytest.mark.parametrize(("recruiter", "expected"), [(55, "Tailor first"), (80, "Apply now")])
def test_no_must_haves_says_the_jd_lists_no_clear_requirements(recruiter, expected):
    """A JD with no parsed must-haves never reads as "every must-have is covered" or "no must-have missing"."""
    result = verdict(metrics([row("Go", importance="nice")], recruiter=recruiter))
    assert result["verdict"] == expected
    assert "the job description lists no clear requirements" in result["why"]
    assert "every must-have" not in result["why"] and "no must-have missing" not in result["why"]
