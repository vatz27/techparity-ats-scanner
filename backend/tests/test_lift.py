"""Path to 85% (metrics.lift): a greedy, cumulative plan to a target the scoring can actually give."""

from app.engine.assess import as_met, score_rows
from app.engine.gain import gains
from app.engine.lift import MAX_STEPS, MAX_STRENGTHS, TARGET, lift_plan
from app.engine.semantic.engine import semantic_scan

RESUME = (
    "Asha Rao\nPlatform Engineer\nSKILLS\nPython, Linux\nExperience\nAcme Corp, 2019 - 2024\n"
    "Wrote Terraform modules for 12 teams\nManaged OpenShift clusters for the payments platform\n"
    "Beta Ltd, 2016 - 2019\nRan Linux servers"
)
SAME = {"fit": "same", "resume_domain": "Platform Engineer"}


def row(rid: str, status: str, importance: str = "must", kind: str = "tool", **extra) -> dict:
    return {
        "id": rid,
        "label": rid,
        "text": rid,
        "kind": kind,
        "importance": importance,
        "keywords": [rid],
        "status": status,
        "literal": rid if status == "met" else None,
        "evidence": [],
        "resume_equivalent": "",
        **extra,
    }


ROWS = [
    row("Terraform", "met", evidence=["Wrote Terraform modules for 12 teams"]),
    row("Kubernetes", "equivalent", resume_equivalent="OpenShift", evidence=["Managed OpenShift clusters"]),
    row("Helm", "missing"),
    row("Go", "missing", "nice"),
    row("Ansible", "partial", "nice"),
    row("Linux", "met", "nice", evidence=["Ran Linux servers"]),
]


def _done(rows: list[dict], done: set[str]) -> list[dict]:
    for index, r in enumerate(rows):
        if r["id"] in done:
            rows = as_met(rows, index)
    return rows


def replay(rows: list[dict], steps: list[dict], fit: str = "same") -> list[int]:
    """Each step's overall, re-scored from scratch with every step so far met."""
    done, out = set(), []
    for step in steps:
        done.add(step["id"])
        out.append(score_rows(_done(rows, done), fit)["overall"])
    return out


class TestPlan:
    def test_steps_are_greedy_and_cumulative(self):
        plan = lift_plan(ROWS, SAME, RESUME)
        steps = plan["steps"]
        assert plan["start"] == score_rows(ROWS, "same")["overall"]
        assert [s["overall_after"] for s in steps] == replay(ROWS, steps)
        # Each gain is measured on top of the steps before it, so the gains add up to the projection exactly.
        assert plan["start"] + sum(s["gain"] for s in steps) == plan["projected"]
        # Greedy: the first step is the largest single gain there is.
        assert steps[0]["gain"] == gains(ROWS, "same")[0]["gain_overall"]
        assert all(s["gain"] > 0 for s in steps)

    def test_stops_once_the_target_is_reached(self):
        plan = lift_plan(ROWS, SAME, RESUME)
        assert plan["target"] == TARGET and plan["reached"]
        assert plan["projected"] >= TARGET
        assert all(s["overall_after"] < TARGET for s in plan["steps"][:-1])

    def test_no_steps_when_already_at_the_target(self):
        rows = [row("Terraform", "met"), row("Linux", "met", "nice"), row("Go", "partial", "nice")]
        plan = lift_plan(rows, SAME, RESUME)
        assert plan["start"] >= TARGET
        assert plan["steps"] == [] and plan["reached"] and plan["projected"] == plan["start"]

    def test_says_when_gains_run_out_before_the_target(self):
        # A resume with no roles is capped at 50: nothing can take it to 85, and the plan says why.
        plan = lift_plan(ROWS, SAME, RESUME, evidence_cap=50)
        assert (plan["target"], plan["ceiling"], plan["limit"]) == (50, 50, "evidence")
        assert plan["projected"] <= 50
        assert "dated role" in plan["note"]
        # Many small gaps: the plan stops at MAX_STEPS and says it falls short instead of padding the list.
        many = [row("Terraform", "met")] + [row(f"T{i}", "missing", "nice") for i in range(20)]
        short = lift_plan(many, SAME, RESUME)
        assert len(short["steps"]) == MAX_STEPS and not short["reached"]
        assert short["projected"] < TARGET and short["limit"] is None

    def test_the_domain_cap_is_the_target_and_is_explained_kindly(self):
        different = lift_plan(ROWS, {"fit": "different", "resume_domain": "Nurse"}, RESUME)
        assert (different["target"], different["ceiling"], different["limit"]) == (35, 35, "domain")
        assert different["projected"] <= 35
        assert "different field" in different["note"] and "Nurse" in different["note"]
        assert "85" not in different["note"]
        adjacent = lift_plan(ROWS, {"fit": "adjacent", "resume_domain": ""}, RESUME)
        assert (adjacent["target"], adjacent["limit"]) == (75, "domain")
        assert "related field" in adjacent["note"]
        # Gains never add up past the cap, unlike a sum of independent estimates.
        assert adjacent["projected"] <= 75 < adjacent["start"] + sum(g["gain_overall"] for g in gains(ROWS, "same"))

    def test_no_note_without_a_cap(self):
        plan = lift_plan(ROWS, SAME, RESUME)
        assert plan["limit"] is None and plan["note"] is None


class TestWording:
    def test_each_step_has_an_action_and_only_suggests_what_is_true(self):
        steps = {s["id"]: s for s in lift_plan(ROWS, SAME, RESUME)["steps"]}
        kube = steps["Kubernetes"]
        assert (kube["action"], kube["status"], kube["category"]) == ("exact_word", "equivalent", "Tools & platforms")
        assert "OpenShift" in kube["detail"] and "If you have used Kubernetes" in kube["detail"]
        helm = steps["Helm"]
        assert helm["action"] == "checkin" and helm["action_label"] == "Answer Yes/Some in Skill Check-in"
        assert helm["detail"].startswith("If you have used Helm")
        assert all(s["importance"] in ("must", "nice") for s in steps.values())

    def test_years_and_degrees_are_qualifications(self):
        rows = [row("Terraform", "met"), row("BSc Computer Science", "missing", kind="education", keywords=[])]
        step = lift_plan(rows, SAME, RESUME)["steps"][0]
        assert step["action"] == "qualification"
        assert step["detail"].startswith("If you have this (BSc Computer Science)")

    def test_a_partial_through_another_technology_names_it(self):
        """QA B3: the plan said "The resume only touches on Angular" when the resume has React."""
        rows = [row("Terraform", "met"), row("Angular", "partial", resume_equivalent="React")]
        step = lift_plan(rows, SAME, RESUME)["steps"][0]
        assert step["detail"].startswith("Your resume shows React, which is related but not the same as Angular.")
        assert "touches on" not in step["detail"]

    def test_a_cut_label_is_quoted_in_full(self):
        """QA B2: a label cut with "…" was used inside the step's sentence."""
        text = "Partner with product managers to shape the quarterly roadmap"
        cut = row(
            "R9", "missing", kind="domain_knowledge", keywords=[], label="Partner with product managers to shape…"
        )
        rows = [row("Terraform", "met"), {**cut, "text": text, "mergeable": False}]
        step = lift_plan(rows, SAME, RESUME)["steps"][0]
        assert "…" not in step["detail"] and f'"{text}"' in step["detail"]


class TestStrengths:
    def test_met_must_haves_first_with_their_resume_line(self):
        strengths = lift_plan(ROWS, SAME, RESUME)["strengths"]
        assert [s["id"] for s in strengths] == ["Terraform", "Linux"]
        assert strengths[0]["proof"] == "Wrote Terraform modules for 12 teams"
        assert strengths[0]["importance"] == "must"

    def test_a_quote_not_in_the_resume_is_never_shown(self):
        rows = [row("Kafka", "met", evidence=["Ran Kafka at scale for 3 years"])]
        assert lift_plan(rows, SAME, RESUME)["strengths"][0]["proof"] is None

    def test_capped(self):
        rows = [row(f"T{i}", "met") for i in range(MAX_STRENGTHS + 3)]
        assert len(lift_plan(rows, SAME, RESUME)["strengths"]) == MAX_STRENGTHS


def test_a_scan_carries_the_plan():
    jd = "Platform Engineer\nRequirements\n- Run production workloads on Kubernetes\n- Terraform\n- Helm"
    metrics = semantic_scan(jd, RESUME)
    lift = metrics["lift"]
    rows = [{**b, "status": b["ai_status"]} for b in metrics["bullets"]]
    assert lift["start"] == score_rows(rows, metrics["domain"]["fit"], metrics["evidence_cap"])["overall"]
    ids = {b["id"] for b in metrics["bullets"] if b["ai_status"] != "met"}
    assert {s["id"] for s in lift["steps"]} <= ids


def test_after_resume_health_the_plan_starts_at_the_reported_overall():
    """services re-scores the plan with the job-title and format checks, so it starts at the overall shown on top."""
    from types import SimpleNamespace

    from app.engine.assess import rows_from_bullets
    from app.services import _with_health

    jd = "Site Reliability Engineer\nRequirements\n- Run production workloads on Kubernetes\n- Terraform\n- Helm"
    metrics = _with_health(semantic_scan(jd, RESUME), SimpleNamespace(versions=[], title="SRE"), jd, RESUME, None)
    lift, rows = metrics["lift"], rows_from_bullets(metrics["bullets"])
    assert lift["start"] == metrics["overall"]
    fit, cap = metrics["domain"]["fit"], metrics["evidence_cap"]
    done = set()
    for step in lift["steps"]:
        done.add(step["id"])
        after = _done(rows, done)
        assert step["overall_after"] == score_rows(after, fit, cap, metrics["health"])["overall"]
    assert metrics["gaps"] == gains(rows, fit, cap, metrics["health"])
