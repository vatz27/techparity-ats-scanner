"""Requirement categories and the per-category scorecard (metrics.categories)."""

from app.engine.assess import CREDIT, build_metrics, row_weight
from app.engine.categories import ROLE_SCOPE, category_scores, row_category
from app.engine.scan import scan
from app.engine.semantic.engine import semantic_scan
from app.engine.techkb import FRONTEND, QUALITY

JD = """Senior .NET Engineer
Requirements
- Angular
- React
- xUnit
- Playwright
- 5+ years of software engineering experience
Nice to have
- Terraform"""

RESUME = """Jane Doe
Experience
Software Engineer, Acme (2015 - 2024)
- Built Angular dashboards for 40 internal teams
- Wrote xUnit tests for the billing API"""


def category_of(metrics: dict, label: str) -> str:
    return next(b["category"] for b in metrics["bullets"] if b["terms"][0]["name"] == label)


def row(label: str, category: str, importance: str = "must", status: str = "missing") -> dict:
    return {"label": label, "category": category, "importance": importance, "status": status}


class TestRowCategory:
    def test_semantic_engine_puts_frameworks_and_test_tools_in_their_kb_category(self):
        metrics = semantic_scan(JD, RESUME)
        assert category_of(metrics, "Angular") == FRONTEND
        assert category_of(metrics, "React") == FRONTEND
        assert category_of(metrics, "xUnit") == QUALITY
        assert category_of(metrics, "Playwright") == QUALITY

    def test_every_requirement_has_a_category(self):
        metrics = semantic_scan(JD, RESUME)
        assert all(b["category"] for b in metrics["bullets"])
        assert sorted(c["name"] for c in metrics["categories"]) == sorted({b["category"] for b in metrics["bullets"]})

    def test_jira_and_confluence_are_project_management(self):
        """QA B9: Jira was filed as "Content workflow" and Confluence as "Cloud-based data access and sharing"."""
        metrics = semantic_scan("Dev\nRequirements\n- Jira and Confluence for delivery", "Asha\n- Ran Kafka")
        assert category_of(metrics, "Jira") == category_of(metrics, "Confluence") == "Project management"

    def test_a_line_takes_the_longer_term_at_the_same_position(self):
        line = {"kind": "domain_knowledge", "keywords": [], "label": "x", "text": "SQL Server tuning for reports"}
        assert row_category(line, "Domain knowledge") == "Data"

    def test_years_line_stays_experience_even_when_it_names_a_technology(self):
        years = {"kind": "experience", "keywords": [], "label": "5+ years of React", "text": "5+ years of React"}
        assert row_category(years, "Experience") == ROLE_SCOPE

    def test_claude_rows_fall_back_to_kb_keyword_then_kind(self):
        tool = {"kind": "tool", "keywords": ["Playwright"], "label": "E2E tests", "text": "E2E tests with Playwright"}
        cert = {"kind": "certification", "keywords": [], "label": "CISSP", "text": "CISSP or equivalent"}
        assert row_category(tool, "Tools & platforms") == QUALITY
        assert row_category(cert, "Certifications") == "Certifications"

    def test_years_leadership_and_soft_skills_share_one_role_scope_category(self):
        soft = {"kind": "soft_skill", "keywords": [], "label": "Communication", "text": "Clear written communication"}
        lead = {
            "kind": "soft_skill",
            "keywords": ["Stakeholder management"],
            "label": "Stakeholders",
            "text": "Stakeholder management",
        }
        assert row_category(soft, "Soft skills") == ROLE_SCOPE
        assert row_category(lead, "Soft skills") == ROLE_SCOPE
        jd = (
            "Lead Engineer\nRequirements\n- 8+ years of software engineering experience\n"
            "- Stakeholder management\n- Mentoring"
        )
        metrics = semantic_scan(jd, "Jane Doe\nLead Engineer, Acme (2015 - 2024)\n- Mentored 4 engineers")
        assert ROLE_SCOPE in {c["name"] for c in metrics["categories"]}
        assert {b["category"] for b in metrics["bullets"]} == {ROLE_SCOPE}

    def test_build_metrics_fills_a_missing_category(self):
        rows = [
            {
                "id": "R1",
                "text": "Angular single-page apps",
                "label": "Angular",
                "kind": "tool",
                "importance": "must",
                "keywords": ["Angular"],
                "status": "missing",
                "evidence": [],
                "resume_equivalent": "",
                "reason": "",
                "literal": None,
            }
        ]
        metrics = build_metrics(
            rows,
            engine="ai",
            engine_version="test",
            model="test",
            domain={"fit": "same"},
            recommendations=[],
            resume_text="Jane",
            started=0.0,
        )
        assert metrics["bullets"][0]["category"] == FRONTEND
        assert metrics["categories"][0]["name"] == FRONTEND

    def test_rule_engine_bullets_carry_category(self):
        bullets = scan("- Angular\n- Playwright", "Angular")["bullets"]
        assert [b["category"] for b in bullets] == [FRONTEND, QUALITY]

    def test_non_tech_jd_falls_back_to_kind_labels(self):
        jd = """Registered Nurse
Requirements
- Bachelor of Science in Nursing
- 3+ years of acute care experience
- Strong communication and teamwork skills
- Patient education and discharge planning"""
        metrics = semantic_scan(jd, "Nurse\n- Cared for 20 patients a shift on a surgical ward")
        names = {c["name"] for c in metrics["categories"]}
        assert names <= {"Education", ROLE_SCOPE, "Domain knowledge", "Certifications"}
        assert {"Education", ROLE_SCOPE} <= names


class TestCategoryScores:
    def test_weights_sum_to_100_with_largest_remainder(self):
        rows = [row("A", "X"), row("B", "Y"), row("C", "Z")]
        cats = category_scores(rows, CREDIT, row_weight)
        assert sum(c["weight_pct"] for c in cats) == 100
        assert sorted(c["weight_pct"] for c in cats) == [33, 33, 34]

    def test_must_weighs_twice_nice_and_sorted_by_weight(self):
        cats = category_scores([row("A", "Frontend"), row("B", "Cloud", "nice")], CREDIT, row_weight)
        assert [(c["name"], c["weight_pct"]) for c in cats] == [("Frontend", 67), ("Cloud", 33)]

    def test_score_lists_and_must_missing(self):
        rows = [
            row("Angular", "Frontend", status="met"),
            row("React", "Frontend", status="equivalent"),
            row("Vue", "Frontend", "nice", "partial"),
            row("Svelte", "Frontend", status="missing"),
            row("Lit", "Frontend", "nice", "missing"),
        ]
        (cat,) = category_scores(rows, CREDIT, row_weight)
        # (2*1 + 2*0.8 + 1*0.5 + 0 + 0) / 8
        assert cat["score"] == 51
        assert cat["present"] == ["Angular", "React"]
        assert cat["partial"] == ["Vue"]
        assert cat["missing"] == ["Svelte", "Lit"]
        assert cat["must_missing"] == ["Svelte"]

    def test_biggest_gap_is_the_category_losing_most_weight(self):
        rows = [
            row("Angular", "Frontend", status="met"),
            row("React", "Frontend", status="met"),
            row("xUnit", "Testing", status="missing"),
            row("Playwright", "Testing", status="missing"),
            row("Terraform", "Cloud", "nice"),
        ]
        cats = {c["name"]: c for c in category_scores(rows, CREDIT, row_weight)}
        assert [n for n, c in cats.items() if c["biggest_gap"]] == ["Testing"]

    def test_no_biggest_gap_when_every_category_scores_60_or_more(self):
        rows = [row("Angular", "Frontend", status="met"), row("xUnit", "Testing", status="equivalent")]
        assert not any(c["biggest_gap"] for c in category_scores(rows, CREDIT, row_weight))

    def test_no_rows_gives_no_categories(self):
        assert category_scores([], CREDIT, row_weight) == []
