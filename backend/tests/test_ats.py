"""The Keyword ATS view: its parts, their weights, and how health feeds the title and format parts."""

from app.engine import ats


def row(label, kind="tool", importance="must", literal=True, in_role=True, status="met"):
    return {
        "label": label,
        "kind": kind,
        "importance": importance,
        "keywords": [label],
        "literal": label if literal else None,
        "literal_in_role": in_role and literal,
        "status": status,
        "text": label,
    }


def parts(result):
    return {p["id"]: p for p in result["parts"]}


class TestBreakdown:
    def test_must_haves_count_double_in_the_keyword_part(self):
        rows = [row("Kafka"), row("Go", importance="nice", literal=False, status="missing")]
        assert parts(ats.breakdown(rows))["keywords"]["score"] == round(100 * 2 / 3)

    def test_parts_that_do_not_apply_are_left_out_and_the_rest_rescaled(self):
        result = ats.breakdown([row("Kafka")])
        assert set(parts(result)) == {"keywords", "must_keywords", "placement"}
        assert result["score"] == 100

    def test_keywords_only_in_the_skills_list_lose_the_placement_part(self):
        rows = [row("Kafka"), row("Docker", in_role=False)]
        assert parts(ats.breakdown(rows))["placement"]["score"] == 50

    def test_qualifications_use_requirement_credit(self):
        rows = [row("Kafka"), row("10+ years", kind="experience", literal=False, status="partial")]
        assert parts(ats.breakdown(rows))["qualifications"]["score"] == 50

    def test_health_adds_title_and_format(self):
        health = {
            "checks": [
                {"id": "title_match", "group": "title", "label": "Job title match", "status": "fail", "detail": "No"},
                {"id": "contact", "group": "parse", "label": "Contact details", "status": "pass", "detail": ""},
                {"id": "tables", "group": "parse", "label": "Tables", "status": "warn", "detail": ""},
            ]
        }
        result = parts(ats.breakdown([row("Kafka")], health))
        assert result["title"]["score"] == 0
        assert result["format"]["score"] == 75
        assert "Tables" in result["format"]["detail"]

    def test_report_bullets_work_like_scan_rows(self):
        bullet = {**row("Kafka", literal=False, status=None), "ai_status": "missing", "terms": [{"name": "Kafka"}]}
        del bullet["label"]
        assert "Kafka" in parts(ats.breakdown([bullet]))["must_keywords"]["detail"]


class TestOverall:
    def test_blend_and_caps(self):
        assert ats.overall(80, 50, 100, None) == 71
        assert ats.overall(80, 50, 35, None) == 35
        assert ats.overall(80, 50, 100, 50) == 50


def test_literal_in_role_looks_only_inside_role_lines():
    lines = ["Jane", "Engineer, Acme (2020 - 2024)", "- Ran Kafka", "Skills", "Docker"]
    assert ats.literal_in_role(row("Kafka"), lines, [(1, 2)])
    assert not ats.literal_in_role(row("Docker"), lines, [(1, 2)])


def test_counts_are_pluralised():
    """QA B8: "0 of 1 soft-skill terms named"."""
    soft = {**row("Communication", kind="soft_skill", literal=False, status="missing")}
    found = parts(ats.breakdown([row("Kafka"), soft]))
    assert found["soft_skills"]["detail"] == "0 of 1 soft-skill term named."
    assert found["keywords"]["detail"].startswith("Word for word: 1 of 1 job term ")
    assert found["must_keywords"]["detail"].startswith("1 of 1 must-have term found.")
    assert found["placement"]["detail"].startswith("In a role: 1 of 1 matched keyword;")
    two = parts(ats.breakdown([row("Kafka"), row("Docker")]))
    assert two["keywords"]["detail"].startswith("Word for word: 2 of 2 job terms ")
