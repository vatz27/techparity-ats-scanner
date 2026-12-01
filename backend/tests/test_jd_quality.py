"""JD quality rules (app/engine/jd_quality.py): one case per rule id, plus the fixes they produce."""

import pytest

from app.engine.jd_quality import BIASED, review

GOOD_JD = """Senior Data Engineer

We build the analytics platform for a regional retailer.

Responsibilities
- Build Spark pipelines that load sales data every hour
- Own the Airflow schedules and their alerts
- Model warehouse tables in Snowflake with dbt

Requirements
- 5+ years of data engineering experience
- Python and SQL
- Kafka streaming

Location: Remote (UK)"""


def ids(jd: str, title: str | None = None) -> set[str]:
    return {s["id"] for s in review(jd, title)["suggestions"]}


def suggestion(jd: str, sid: str, title: str | None = None) -> dict:
    return next(s for s in review(jd, title)["suggestions"] if s["id"] == sid)


class TestShape:
    def test_a_clean_jd_has_no_suggestions(self):
        result = review(GOOD_JD)
        assert result["suggestions"] == []
        assert result["quality"] == 100
        assert result["title"] == "Senior Data Engineer" and result["level"] == "Senior"
        assert result["years_required"] == 5
        assert {"Python", "Kafka", "Snowflake"} <= set(result["skills"])
        assert "Clear Responsibilities and Requirements sections" in result["strengths"]
        assert result["tailored_jd"].startswith("Senior Data Engineer")

    def test_same_input_same_review(self):
        assert review(GOOD_JD) == review(GOOD_JD)

    def test_severity_and_fix_shape(self):
        for s in review("Responsible for managing things\nTeam player wanted")["suggestions"]:
            assert s["severity"] in ("high", "medium", "low")
            assert all(f["op"] in ("line", "word", "prepend", "append") and "to" in f for f in s["fixes"])


class TestRules:
    def test_title(self):
        fix = suggestion(GOOD_JD, "title", "Analytics Engineer")["fixes"]
        assert fix == [{"op": "prepend", "to": "Analytics Engineer"}]

    def test_location(self):
        assert "location" in ids(GOOD_JD.replace("Location: Remote (UK)", ""))

    def test_dupes(self):
        jd = GOOD_JD.replace("- Kafka streaming", "- Kafka streaming\n- Own the Airflow schedules and their alerts")
        assert suggestion(jd, "dupes")["fixes"] == [
            {"op": "line", "find": "Own the Airflow schedules and their alerts", "to": ""}
        ]

    def test_verbs(self):
        jd = GOOD_JD.replace("- Own the Airflow", "- Responsible for managing the Airflow")
        fix = suggestion(jd, "verbs")["fixes"][0]
        assert fix["to"].startswith("Manage the Airflow schedules")

    def test_inclusive(self):
        jd = GOOD_JD.replace("- Python and SQL", "- Python and SQL rockstar")
        assert suggestion(jd, "inclusive")["fixes"] == [{"op": "word", "find": "rockstar", "to": "skilled"}]

    def test_cliche(self):
        jd = GOOD_JD + "\n- Team player"
        assert {"op": "word", "find": "team player", "to": "collaborative teammate"} in suggestion(jd, "cliche")[
            "fixes"
        ]

    def test_requirements(self):
        jd = "Data Engineer\nResponsibilities\n- Build Spark, Airflow, Snowflake and Kafka pipelines in Python\nRemote"
        fix = suggestion(jd, "requirements")["fixes"][0]
        assert fix["op"] == "append" and fix["to"].startswith("Requirements:")

    def test_responsibilities(self):
        jd = GOOD_JD.replace("Responsibilities\n", "")
        assert "responsibilities" in ids(jd)

    def test_years(self):
        # two different overall figures disagree ...
        jd = GOOD_JD.replace("- Kafka streaming", "- Kafka streaming\n- 8+ years of professional experience")
        assert suggestion(jd, "years")["severity"] == "medium"
        # ... but a per-skill figure ("3+ years of Kafka") is not a contradiction of the overall one
        assert "years" not in ids(GOOD_JD.replace("- Kafka streaming", "- 3+ years of Kafka streaming"))

    def test_level(self):
        assert "level" in ids(GOOD_JD.replace("Senior Data Engineer", "Junior Data Engineer"))
        assert "level" in ids(GOOD_JD.replace("5+ years", "1+ years"))

    def test_priorities(self):
        many = (
            "Python, Java, Go, Rust, Kafka, Spark, Airflow, Snowflake, dbt, Terraform, Docker, Kubernetes, AWS, "
            "Azure, React, Redis"
        )
        assert "priorities" in ids(GOOD_JD.replace("- Kafka streaming", f"- {many}"))

    def test_skills(self):
        jd = "Office Coordinator\nResponsibilities\n- Greet visitors\nRequirements\n- Friendly manner\nLocation: London"
        assert "skills" in ids(jd)

    def test_long(self):
        jd = GOOD_JD + "\n- " + " ".join(["word"] * 45)
        assert "long" in ids(jd)


class TestBiasedPhrases:
    @pytest.mark.parametrize(
        "phrase",
        [
            "culture fit",
            "mature",
            "male candidates only",
            "female candidates only",
            "local candidates only",
            "unmarried",
            "able-bodied",
            "clean-shaven",
            "upto 30 years age",
            "age below",
        ],  # fmt: skip
    )
    def test_new_phrases_are_flagged(self, phrase):
        assert phrase in BIASED
        jd = GOOD_JD + f"\n- Requirement: {phrase} 30"
        assert "inclusive" in ids(jd)

    def test_age_limit_line_is_removed_not_reworded(self):
        jd = GOOD_JD + "\n- Candidates upto 30 years age preferred"
        result = review(jd)
        fixes = next(s for s in result["suggestions"] if s["id"] == "inclusive")["fixes"]
        assert fixes == [{"op": "line", "find": "Candidates upto 30 years age preferred", "to": ""}]
        assert "upto 30" not in result["tailored_jd"]
        assert result["years_required"] == 5  # "30 years age" is not an experience need

    def test_tailored_jd_swaps_biased_words(self):
        jd = GOOD_JD.replace("- Python and SQL", "- Python and SQL ninja, culture fit")
        tailored = review(jd)["tailored_jd"]
        assert "ninja" not in tailored and "culture fit" not in tailored.lower()
