import time

import pytest

from app.engine import techkb
from app.engine.assess import keyword_pattern
from app.engine.merge import MERGE_HEADING, NothingToMerge, auto_merge, bullet_marker
from app.engine.scan import find_terms, scan, split_bullets
from app.seed import RESUME_V1, SAMPLE_JD


def statuses(result: dict) -> dict[str, str]:
    return {t["name"]: t["status"] for key in ("matched", "implicit", "missing") for t in result[key]}


class TestMatching:
    def test_alias_counts_as_exact_match(self):
        result = scan("- Run workloads on Kubernetes", "Operated K8s clusters for 40 services")
        [term] = result["matched"]
        assert term["name"] == "Kubernetes"
        assert term["found_as"] == "K8s"
        assert term["via_alias"] is True

    def test_parity_link_counts_as_implicit_match(self):
        result = scan("- Infrastructure as code with Terraform", "Wrote ARM templates for every environment")
        [term] = result["implicit"]
        assert term["name"] == "Terraform"
        assert term["via_term"] == "ARM templates"
        assert result["stack_parity"] == 60
        assert result["keyword_exactness"] == 0

    def test_equivalent_is_a_wording_risk(self):
        result = scan("- Run Kubernetes\n- Infrastructure as code with Terraform", "Kubernetes, ARM templates")
        assert [b["id"] for b in result["bullets"]] == ["R1", "R2"]
        assert all(b["evidence_line"] is None for b in result["bullets"])
        assert result["wording_risk"] == ["R2"]
        assert result["views"] == {"ats": 50, "recruiter": 80, "must_met": 2, "must_total": 2}

    def test_missing_term(self):
        result = scan("- Stream events with Kafka", "Built dashboards in Power BI")
        assert statuses(result) == {"Kafka": "missing"}

    def test_short_names_are_case_sensitive(self):
        assert "go" not in find_terms("we go live next week")
        assert "go" in find_terms("Services written in Go")

    def test_hyphens_and_spaces_are_interchangeable(self):
        for text in ("event-driven systems", "event driven systems", "Event-Driven systems"):
            assert "eventdriven" in find_terms(text)

    def test_symbols_in_names(self):
        hits = find_terms("C#, C++ and ASP.NET Core with CI/CD")
        assert {"csharp", "cpp", "dotnet", "cicd"} <= set(hits)

    def test_word_boundaries(self):
        assert "java" not in find_terms("JavaScript only")
        assert "react" not in find_terms("reactive programming")


class TestScoring:
    def test_bullet_scores(self):
        jd = "Requirements\n- Kubernetes and Kafka\n- Nice office"
        result = scan(jd, "Kubernetes in production")
        assert [(b["text"], b["score"]) for b in result["bullets"]] == [("Kubernetes and Kafka", 50)]

    def test_overall_is_weighted_blend(self):
        result = scan(SAMPLE_JD, RESUME_V1)
        expected = round(0.6 * result["stack_parity"] + 0.2 * result["keyword_exactness"] + 0.2 * result["seniority"])
        assert result["overall"] == expected
        assert 0 < result["overall"] < 100

    def test_competencies_cover_jd_categories(self):
        result = scan(SAMPLE_JD, RESUME_V1)
        categories = [c["category"] for c in result["competencies"]]
        assert categories == [c for c in techkb.CATEGORIES if c in categories]
        assert {"Cloud", "DevOps & IaC", "Leadership"} <= set(categories)

    def test_scorecard_and_gap_estimates_like_the_other_engines(self):
        result = scan(SAMPLE_JD, RESUME_V1)
        assert sum(c["weight_pct"] for c in result["categories"]) == 100
        named = {t["name"] for t in result["matched"]}
        assert {g["label"] for g in result["gaps"]} == {t["name"] for t in result["implicit"] + result["missing"]}
        assert not named & {g["label"] for g in result["gaps"]}
        gains = [g["gain_overall"] for g in result["gaps"]]
        assert gains == sorted(gains, reverse=True) and gains[0] > 0
        assert all(g["category_after"] > g["category_before"] for g in result["gaps"])

    def test_jd_without_known_terms_scores_zero(self):
        result = scan("We value kindness and curiosity.", "Kind and curious person")
        assert result["jd_term_count"] == 0
        assert result["stack_parity"] == result["keyword_exactness"] == 0

    def test_seniority_signals(self):
        result = scan("- Kafka", "Led a team of 8 engineers. Cut latency 40% and kept a 99.9% uptime SLA for 2M users.")
        counts = {s["label"]: s["count"] for s in result["seniority_signals"]}
        assert counts["Team size"] == 1
        assert counts["Quantified results"] >= 3
        assert result["seniority"] > 0

    def test_terminology_recommendation_for_implicit_match(self):
        result = scan("- GitHub Actions pipelines", "Pipelines in Jenkins")
        kinds = [r["kind"] for r in result["recommendations"]]
        assert "terminology" in kinds

    def test_split_bullets_strips_markers(self):
        assert split_bullets("• one\n2) two\n\n- three") == ["one", "two", "three"]

    def test_scan_is_deterministic(self):
        a, b = scan(SAMPLE_JD, RESUME_V1), scan(SAMPLE_JD, RESUME_V1)
        a.pop("duration_ms"), b.pop("duration_ms")
        assert a == b

    def test_scan_and_merge_under_200ms_for_5000_words(self):
        """NFR-PERF-01."""
        resume = (RESUME_V1 + "\n") * (5000 // len(RESUME_V1.split()) + 1)
        assert len(resume.split()) >= 5000
        started = time.perf_counter()
        result = scan(SAMPLE_JD, resume)
        merged, _ = auto_merge(resume, result["missing"])
        scan(SAMPLE_JD, merged)
        assert (time.perf_counter() - started) * 1000 < 200


class TestAutoMerge:
    def test_merge_adds_missing_terms_and_raises_score(self):
        before = scan(SAMPLE_JD, RESUME_V1)
        merged, added = auto_merge(RESUME_V1, before["missing"])
        after = scan(SAMPLE_JD, merged)
        assert MERGE_HEADING in merged
        assert set(added) == {t["name"] for t in before["missing"]}
        assert after["missing"] == []
        assert after["overall"] > before["overall"]

    def test_second_merge_extends_existing_block(self):
        merged, _ = auto_merge("Resume", [{"name": "Kafka", "category": "Backend & APIs"}])
        merged, _ = auto_merge(merged, [{"name": "Redis", "category": "Data"}])
        assert merged.count(MERGE_HEADING) == 1
        assert "Kafka" in merged and "Redis" in merged

    def test_merge_uses_the_resumes_bullet_marker(self):
        """QA B7: the block was always "•" even in a resume written with "-" bullets."""
        resume = "Asha\nEXPERIENCE\n- Ran Kafka\n- Built APIs\n• Odd one out"
        merged, _ = auto_merge(resume, [{"name": "Redis", "category": "Data"}])
        assert merged.rstrip().endswith("- Data: Redis")
        assert auto_merge("Resume", [{"name": "Redis", "category": "Data"}])[0].rstrip().endswith("• Data: Redis")

    def test_bullet_marker(self):
        assert bullet_marker(["▪ a", "▪ b", "- c"]) == "▪"
        assert bullet_marker(["- a", "• b"]) == "-"  # a tie goes to the first used
        assert bullet_marker(["No bullets", "-5% cost"]) == "•"

    def test_nothing_to_merge(self):
        with pytest.raises(NothingToMerge):
            auto_merge("Resume", [])

    def test_declined_gaps_are_not_merged(self):
        """A requirement the user answered No to in Skill Check-in is a genuine gap, never a listed skill."""
        missing = [
            {"id": "R1", "name": "Kafka", "category": "Backend & APIs"},
            {"id": "R2", "name": "Redis", "category": "Data"},
        ]
        merged, added = auto_merge("Resume", missing, frozenset({"R1"}))
        assert added == ["Redis"] and "Kafka" not in merged
        with pytest.raises(NothingToMerge, match="haven't done"):
            auto_merge("Resume", missing[:1], frozenset({"R1"}))


class TestKnowledgeBase:
    def test_search_matches_alias(self):
        assert [t.id for t in techkb.search("spfx")] == ["spfx"]

    def test_search_by_category(self):
        assert all(t.category == techkb.CLOUD for t in techkb.search(category=techkb.CLOUD))

    def test_every_term_is_findable_by_its_name(self):
        for term in techkb.TERMS:
            assert term.id in find_terms(f"Experience with {term.name} in production"), term.id

    def test_entity_framework_core(self):
        assert "efcore" in find_terms("Data access with EF Core and SQL Server")
        assert "efcore" in find_terms("Entity Framework")


class TestKeywordPattern:
    @pytest.mark.parametrize(
        ("keyword", "text"),
        [("API", "Built 12 REST APIs"), ("Pipeline", "Pipelines"), ("SQL", "SQLs"), ("Kafka", "kafka streams")],
    )
    def test_matches_word_and_simple_plural(self, keyword, text):
        """QA B1: "API" was not found in "Built 12 REST APIs"."""
        assert keyword_pattern(keyword).search(text)

    @pytest.mark.parametrize(
        ("keyword", "text"),
        [
            ("Go", "Gos"),
            ("C", "Cs"),
            ("C#", "C#s"),
            ("R", "Rs"),
            ("Excel", "excels at teamwork"),
            ("API", "apis"),
            ("Java", "JavaScript"),
        ],
    )
    def test_short_and_symbol_tokens_take_no_plural(self, keyword, text):
        assert not keyword_pattern(keyword).search(text)

    def test_short_tokens_still_match_alone(self):
        for keyword, text in [
            ("C", "C and C++"),
            ("C#", "C#, .NET"),
            ("R", "R for stats"),
            ("Go", "Go services"),
            (".NET", ".NET 8"),
        ]:
            assert keyword_pattern(keyword).search(text), keyword
