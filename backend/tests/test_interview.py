"""Interview prep (metrics.interview): template questions whose talking points are only the resume's own lines."""

from app.engine.assess import normalize
from app.engine.interview import MAX_QUESTIONS, interview_prep
from app.engine.semantic.engine import semantic_scan

RESUME = (
    "Asha Rao\nPlatform Engineer\nSKILLS\nPython, Linux, React\nExperience\nAcme Corp, 2019 - 2024\n"
    "Wrote Terraform modules for 12 teams\nBuilt React dashboards for the ops team\nBeta Ltd, 2016 - 2019\n"
    "Ran Linux servers for the billing system"
)


def row(rid: str, status: str, importance: str = "must", kind: str = "tool", **extra) -> dict:
    return {
        "id": rid,
        "label": rid,
        "text": rid,
        "kind": kind,
        "category": "Tools",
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
    row("Linux", "met", evidence=["Ran Linux servers for the billing system", "Invented Linux in 1991 at Acme"]),
    row(
        "Angular",
        "equivalent",
        category="Frontend",
        resume_equivalent="React",
        evidence=["Built React dashboards for the ops team"],
    ),
    row("Kubernetes", "missing"),
    row("Helm", "partial", "nice", evidence=["SKILLS"]),
    row("Go", "missing", "nice"),
    row("Python", "met", "nice"),
]


def by_id(rows=ROWS) -> dict:
    return {q["id"]: q for q in interview_prep(rows, RESUME)["questions"]}


class TestQuestions:
    def test_met_must_haves_quote_the_resume_with_a_star_outline(self):
        terraform = by_id()["Terraform"]
        assert terraform["type"] == "experience"
        assert terraform["question"] == "Tell me about your experience with Terraform."
        assert terraform["talking_points"] == ["Wrote Terraform modules for 12 teams"]
        assert [s["step"] for s in terraform["star"]] == ["Situation", "Task", "Action", "Result"]
        assert "number from your resume line" in terraform["star"][-1]["prompt"]

    def test_a_line_without_a_number_is_nudged_for_one(self):
        linux = by_id()["Linux"]
        assert "has no number" in linux["star"][-1]["prompt"]

    def test_an_equivalent_gets_the_probing_question_and_an_honest_bridge(self):
        angular = by_id()["Angular"]
        assert angular["type"] == "probe"
        assert angular["question"] == "The role uses Angular; you've used React. How would you ramp up?"
        assert "React" in angular["answer"] and '"Built React dashboards for the ops team"' in angular["answer"]
        assert "used Angular" not in angular["answer"]

    def test_a_missing_must_have_is_never_claimed(self):
        kube = by_id()["Kubernetes"]
        assert kube["type"] == "gap" and kube["talking_points"] == []
        assert "How would you handle not having it" in kube["question"]
        assert "haven't used Kubernetes" in kube["answer"] and "learning plan" in kube["answer"]
        # Its nearest real evidence in the same category is offered as adjacent experience.
        assert '"Wrote Terraform modules for 12 teams"' in kube["answer"]

    def test_which_requirements_are_asked_and_in_what_order(self):
        prep = interview_prep(ROWS, RESUME)
        ids = [q["id"] for q in prep["questions"]]
        # Must-haves first in the JD's order; then nice-to-haves that are partial or equivalent only.
        assert ids == ["Terraform", "Linux", "Angular", "Kubernetes", "Helm"]
        assert prep["total"] == 5

    def test_capped_at_the_most_important(self):
        rows = [row(f"N{i}", "partial", "nice") for i in range(6)] + [row(f"M{i}", "met") for i in range(6)]
        prep = interview_prep(rows, RESUME)
        assert len(prep["questions"]) == MAX_QUESTIONS and prep["total"] == 12
        assert [q["importance"] for q in prep["questions"][:6]] == ["must"] * 6

    def test_degrees_and_years_have_their_own_wording(self):
        rows = [row("Bachelor's degree in CS", "missing", kind="education"), row("5+ years", "met", kind="experience")]
        questions = by_id(rows)
        degree = questions["Bachelor's degree in CS"]
        assert "don't have bachelor's degree in CS" in degree["answer"] and "haven't used" not in degree["answer"]
        assert questions["5+ years"]["question"].startswith("The role asks for 5+ years.")


class TestNaming:
    def test_a_cut_label_is_never_put_in_a_sentence(self):
        """QA B2: "Your resume touches on SQL Server and Entity Framework Core…. How deep..."."""
        text = "SQL Server and Entity Framework Core for data access and reporting"
        rows = [row("R1", "partial", kind="domain_knowledge", label="SQL Server and Entity Framework Core…", text=text)]
        question = by_id(rows)["R1"]
        assert "…" not in question["question"] + question["answer"]
        assert f'"{text}"' in question["question"]

    def test_a_partial_through_another_technology_names_it(self):
        """QA B3: "The resume only touches on Angular" when the resume has React."""
        rows = [
            row("Angular", "partial", resume_equivalent="React", evidence=["Built React dashboards for the ops team"])
        ]
        question = by_id(rows)["Angular"]
        assert question["question"] == "The role uses Angular; you've used React. How would you ramp up?"
        assert "touches on" not in question["question"]

    def test_an_instance_of_the_requirement_is_not_a_ramp_up(self):
        """xUnit is unit testing: the question asks about that work, not how to "ramp up" on Unit testing."""
        line = "Wrote xUnit suites for the billing service"
        rows = [row("R1", "equivalent", label="Unit testing", resume_equivalent="xUnit", evidence=[line])]
        question = by_id(rows)["R1"]
        assert question["question"] == "Your resume shows xUnit for Unit testing. Walk me through that work."
        assert "ramp up" not in question["question"] + question["answer"]

    def test_a_whole_resume_line_is_not_used_as_the_equivalent_name(self):
        line = "Built React dashboards for the ops team"
        question = by_id([row("Angular", "equivalent", resume_equivalent=line, evidence=[line])])["Angular"]
        assert "you've used Built" not in question["question"]


class TestOnlyResumeEvidence:
    def test_every_quote_is_in_the_resume(self):
        resume = normalize(RESUME)
        for question in interview_prep(ROWS, RESUME)["questions"]:
            for point in question["talking_points"]:
                assert normalize(point) in resume

    def test_quotes_not_in_the_resume_and_bare_headings_are_dropped(self):
        questions = by_id()
        assert questions["Linux"]["talking_points"] == ["Ran Linux servers for the billing system"]
        assert "Invented" not in str(questions)
        assert questions["Helm"]["talking_points"] == []
        assert "SKILLS" not in questions["Helm"]["answer"]


def test_a_scan_carries_interview_prep():
    jd = "Platform Engineer\nRequirements\n- Terraform\n- Kubernetes\nNice to have\n- Angular"
    metrics = semantic_scan(jd, RESUME)
    prep = metrics["interview"]
    assert prep["questions"] and len(prep["questions"]) <= MAX_QUESTIONS
    resume = normalize(RESUME)
    assert all(normalize(p) in resume for q in prep["questions"] for p in q["talking_points"])
    statuses = {b["id"]: b["ai_status"] for b in metrics["bullets"]}
    assert all(q["talking_points"] == [] for q in prep["questions"] if statuses[q["id"]] == "missing")
