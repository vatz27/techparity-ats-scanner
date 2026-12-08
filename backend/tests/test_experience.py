"""Years that count: total vs relevant vs required years, per-skill years and last used (engine/experience.py)."""

from datetime import date

import pytest

from app.engine.experience import experience_match, experience_summary, status_for, verdict_for
from app.engine.semantic.engine import semantic_scan
from app.engine.semantic.parse import parse_jd, parse_resume
from app.engine.verdict import verdict
from app.scanner import run_scan

TODAY = date(2026, 11, 28)

JAVA_JD = """Senior Java Developer
Requirements
- 5+ years Java
- Spring Boot
"""


def match(jd: str, resume: str) -> dict:
    return experience_match(parse_jd(jd), parse_resume(resume, TODAY), TODAY)


def line_for(block: dict, label: str) -> dict:
    return next(line for line in block["lines"] if line["label"] == label)


class TestTotals:
    def test_overlapping_roles_are_not_double_counted(self):
        block = match(
            JAVA_JD,
            "EXPERIENCE\nJava Developer, Acme (Jan 2018 - Dec 2021)\n- Java\nJava Lead, Beta (Jan 2020 - Dec 2022)\n",
        )
        assert block["total_years"] == pytest.approx(4.9)  # Jan 2018 - Dec 2022, not 3.9 + 2.9

    @pytest.mark.parametrize(
        ("line", "start", "end"),
        [
            ("Developer, Acme 03/2019 - 2021/06", "2019-03", "2021-06"),
            ("Developer, Acme (Mar 2019 – Present)", "2019-03", "present"),
            ("Developer at Acme since 2020", "2020-01", "present"),
            ("Developer, Acme (Jan 2025 - Dec 2030)", "2025-01", "present"),  # a future end stops today
        ],
    )
    def test_date_formats(self, line, start, end):
        (role,) = match(JAVA_JD, f"EXPERIENCE\n{line}\n- Built things")["roles"]
        assert (role["start"], role["end"], role["kind"]) == (start, end, "job")

    def test_present_counts_to_today(self):
        assert match(JAVA_JD, "EXPERIENCE\nDeveloper, Acme (Mar 2019 – Present)")["total_years"] == pytest.approx(7.7)

    def test_gap_is_listed_not_subtracted(self):
        block = match(JAVA_JD, "EXPERIENCE\nDev, A (Jan 2016 - Dec 2017)\nDev, B (Jan 2019 - Dec 2020)\n")
        assert block["gaps"] == [{"from": "2017-12", "to": "2019-01", "months": 13}]
        assert block["total_years"] == pytest.approx(3.8)

    def test_internship_is_counted_separately(self):
        block = match(
            JAVA_JD,
            "EXPERIENCE\nSoftware Intern, Gamma (Jun 2018 - Dec 2018)\nDeveloper, Acme (Jan 2019 - Jan 2021)\n",
        )
        assert block["total_years"] == pytest.approx(2.0)
        assert block["internship_years"] == pytest.approx(0.5)
        assert [r["kind"] for r in block["roles"]] == ["intern", "job"]

    def test_internship_heading_marks_its_roles(self):
        block = match(JAVA_JD, "INTERNSHIP EXPERIENCE\nGamma Labs (Jun 2018 - Dec 2018)\n- Wrote Java")
        assert (block["total_years"], block["roles"][0]["kind"]) == (0, "intern")

    def test_projects_are_not_jobs(self):
        block = match(JAVA_JD, "PROJECTS\nChess engine (2019 - 2021)\n- Java")
        assert (block["total_years"], block["roles"][0]["kind"]) == (0, "project")

    def test_education_only_resume_has_no_years(self):
        block = match(JAVA_JD, "Jane Roe\nEDUCATION\nBSc Computer Science (2016 - 2020)")
        assert (block["source"], block["total_years"], block["roles"]) == ("none", 0, [])

    def test_stated_total_far_above_dated_is_shown_but_dated_kept(self):
        block = match(
            JAVA_JD, "Engineer with 12+ years of experience\nEXPERIENCE\nDeveloper, Acme (Jan 2022 - Jan 2026)"
        )
        assert (block["source"], block["total_years"], block["stated_years"]) == ("dated", 4.0, 12)

    def test_stated_years_close_to_dated_are_not_flagged(self):
        block = match(JAVA_JD, "Engineer with 5 years of experience\nEXPERIENCE\nDeveloper, Acme (Jan 2022 - Jan 2026)")
        assert block["stated_years"] is None

    def test_summary_only_uses_stated_years(self):
        block = match(JAVA_JD, "Jane Roe\nSUMMARY\nBackend engineer with 8 years of experience in Java")
        assert (block["source"], block["total_years"], block["stated_years"]) == ("stated", 8.0, 8)
        assert line_for(block, "5+ years Java")["have"] == 8


class TestRequirements:
    def test_skill_years_come_from_the_roles_naming_it(self):
        block = match(
            JAVA_JD,
            "EXPERIENCE\nData Engineer, Acme (Jan 2022 - Present)\n- Python pipelines\n"
            "Backend Developer, Beta (2019 - 2021)\n- Built Java services\n",
        )
        java = line_for(block, "5+ years Java")
        assert java["basis"] == "skill" and java["term"] == "Java"
        assert (java["have"], java["last_used"], java["verdict"], java["short_by"]) == (2.9, "2021-12", "short", 2.5)
        assert java["listed_only"] is False

    def test_range_takes_the_lower_bound(self):
        jd = parse_jd("Platform Engineer\nRequirements\n- 3-5 years of experience in platform work")
        (req,) = [r for r in jd.requirements if r.kind == "experience"]
        assert req.years == 3
        block = experience_match(jd, parse_resume("EXPERIENCE\nPlatform Engineer, A (2020 - 2023)", TODAY), TODAY)
        assert block["required_years"] == 3 and block["verdict"] == "meets"

    def test_largest_overall_need_wins(self):
        jd = "Platform Engineer\nRequirements\n- 3+ years of experience\n- Minimum 7 years in platform teams"
        assert match(jd, "EXPERIENCE\nPlatform Engineer, A (2020 - 2023)")["required_years"] == 7

    def test_unrelated_role_is_not_relevant(self):
        block = match(
            "Senior Java Developer\nRequirements\n- 5+ years of experience\n- Java and Spring Boot",
            "EXPERIENCE\nJava Developer, Acme (Jan 2021 - Jan 2025)\n- Spring Boot services\n"
            "Barista, Bean Cafe (Jan 2015 - Jan 2020)\n- Served coffee to 300 customers a day\n",
        )
        assert block["total_years"] == pytest.approx(9.0)
        assert block["relevant_years"] == pytest.approx(4.0)
        assert [r["relevant"] for r in block["roles"]] == [True, False]
        assert (block["verdict"], block["short_by"]) == ("short", 1.0)

    def test_skills_list_only_is_listed_only(self):
        block = match(JAVA_JD, "SKILLS\nJava, Spring Boot\nEXPERIENCE\nAnalyst, Acme (2019 - 2023)\n- Reports in Excel")
        java = line_for(block, "5+ years Java")
        assert (java["have"], java["listed_only"], java["last_used"]) == (0, True, None)
        assert status_for(java) == "partial"

    def test_negated_mention_is_not_counted(self):
        block = match(
            "Platform Engineer\nRequirements\n- 3+ years Kubernetes",
            "EXPERIENCE\nPlatform Engineer, Acme (2019 - 2024)\n- No Kubernetes experience yet\n- Terraform modules",
        )
        k8s = line_for(block, "3+ years Kubernetes")
        assert (k8s["have"], k8s["listed_only"], k8s["verdict"]) == (0, False, "short")
        assert status_for(k8s) == "missing"

    def test_parity_role_counts_as_equivalent_years(self):
        block = match(
            "Platform Engineer\nRequirements\n- 3+ years Kubernetes",
            "EXPERIENCE\nPlatform Engineer, Acme (2019 - 2024)\n- Ran OpenShift clusters",
        )
        k8s = line_for(block, "3+ years Kubernetes")
        assert k8s["have"] == 0 and k8s["equivalent_years"] == pytest.approx(5.9)
        assert status_for(k8s) == "partial"

    @pytest.mark.parametrize(
        ("need", "have", "expected"),
        [
            (5, 4.8, ("meets", 0)),
            (5, 4.75, ("meets", 0)),
            (5, 4.7, ("short", 0.5)),
            (7, 6.5, ("short", 0.5)),
            (5, 3.2, ("short", 2.0)),
            (5, 7.0, ("exceeds", 0)),
            (5, 6.9, ("meets", 0)),
        ],
    )
    def test_tolerance_and_exceeds(self, need, have, expected):
        assert verdict_for(need, have) == expected

    def test_row_status_from_the_block(self):
        line = {"basis": "relevant", "required": 7, "verdict": "short", "short_by": 0.5}
        assert status_for({**line, "have": 6.5}) == "partial"
        assert status_for({**line, "have": 3.0}) == "missing"
        assert status_for({**line, "have": 7.0, "verdict": "meets"}) == "met"


class TestScans:
    JD = "Platform Engineer\nRequirements\n- Kubernetes in production\n- 7+ years of experience in platform engineering"
    RESUME = (
        "Asha Rao\nPlatform Engineer\n\nEXPERIENCE\nAcme Cloud, Platform Engineer, Jan 2018 - Jul 2024\n"
        "- Ran Kubernetes clusters for 12 teams and cut deploy time by 40%"
    )

    def test_semantic_scan_carries_the_block_and_judges_the_years_row(self):
        metrics = semantic_scan(self.JD, self.RESUME, today=TODAY)
        block = metrics["experience"]
        assert (block["total_years"], block["required_years"], block["short_by"]) == (6.5, 7, 0.5)
        row = next(b for b in metrics["bullets"] if b["kind"] == "experience")
        assert row["ai_status"] == "partial"
        assert "0.5y short" in row["reason"] and "6.5y relevant" in row["reason"]
        assert row["evidence_line"] == 4
        assert experience_summary(metrics) == {
            "total": 6.5,
            "relevant": 6.5,
            "required": 7,
            "verdict": "short",
            "short_by": 0.5,
        }

    def test_half_year_short_is_not_skip(self):
        metrics = semantic_scan(self.JD, self.RESUME, today=TODAY)
        assert verdict(metrics)["verdict"] != "Skip"
        # Even an engine that called the row missing doesn't Skip a 0.5y shortfall.
        for bullet in metrics["bullets"]:
            if bullet["kind"] == "experience":
                bullet["ai_status"] = "missing"
        assert verdict(metrics)["verdict"] != "Skip"

    def test_rules_engine_gets_the_block_too(self):
        metrics = run_scan(None, JAVA_JD, "EXPERIENCE\nJava Developer, Acme (2019 - 2021)\n- Java", engine="rules")
        assert line_for(metrics["experience"], "5+ years Java")["have"] == 2.9

    def test_summary_is_none_without_a_block(self):
        assert experience_summary({}) is None

    def test_triage_response_carries_years(self, client, user_headers):
        response = client.post(
            "/api/triage/scan", json={"jd_text": self.JD, "resume_text": self.RESUME}, headers=user_headers
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["years"] == {
            "total": 6.5,
            "relevant": 6.5,
            "required": 7,
            "verdict": "short",
            "short_by": 0.5,
            "label": None,
            "have": None,
            "term": None,
        }
        assert result["verdict"] != "Skip"


def test_summary_falls_back_to_the_per_skill_line_when_no_overall_years():
    from app.engine.experience import experience_summary

    block = {
        "total_years": 6.0,
        "relevant_years": 4.0,
        "required_years": None,
        "verdict": None,
        "short_by": 0,
        "lines": [
            {"label": "3+ years SQL", "term": "SQL", "have": 3.5, "required": 3, "verdict": "meets", "short_by": 0},
            {"label": "5+ years Java", "term": "Java", "have": 3.5, "required": 5, "verdict": "short", "short_by": 1.5},
        ],
    }
    s = experience_summary({"experience": block})
    assert (s["required"], s["verdict"], s["short_by"], s["label"]) == (5, "short", 1.5, "5+ years Java")
    # The summarised skill's own years and name, so the Triage chip never pairs them with the overall 4.0.
    assert (s["have"], s["term"], s["relevant"]) == (3.5, "Java", 4.0)


class TestRelevanceAndNeeds:
    def test_a_years_line_naming_the_field_counts_roles_titled_for_it(self):
        block = match(
            "Paralegal - Corporate\nRequirements\n- 2+ years as a paralegal or legal associate in a law firm",
            "EXPERIENCE\nLegal Associate, Kapoor & Lal (Jul 2023 - Present)\n- Drafted NDAs\n"
            "Barista, Bean Cafe (Jan 2020 - Jun 2023)\n- Coffee\n",
        )
        assert block["relevant_years"] == pytest.approx(3.3)
        assert [r["relevant"] for r in block["roles"]] == [True, False]
        assert block["verdict"] == "meets"

    def test_a_software_years_line_counts_roles_that_name_code(self):
        block = match(
            "Solutions Architect\nRequirements\n- 8+ years in software engineering or architecture\n- TOGAF",
            "EXPERIENCE\nSolutions Architect, A (Apr 2019 - Present)\n- Pre-sales\n"
            "Senior Developer, B (Jun 2014 - Mar 2019)\n- Java services and REST APIs\n",
        )
        assert block["relevant_years"] == pytest.approx(12.3)

    def test_short_field_names_and_title_initials_count(self):
        block = match(
            "HR Business Partner\nRequirements\n- 10+ years of HR experience",
            "EXPERIENCE\nHRBP, Acme (Jan 2018 - Present)\n- Partnered with leaders\n"
            "Career Break (Jan 2016 - Dec 2017)\n- Family care\nHR Manager, Beta (Jan 2010 - Dec 2015)\n- Policies\n",
        )
        assert [r["kind"] for r in block["roles"]] == ["job", "break", "job"]
        assert block["total_years"] == block["relevant_years"] == pytest.approx(14.8)
        assert block["gaps"] == [{"from": "2015-12", "to": "2018-01", "months": 25}]

    def test_zero_lower_bound_is_a_need_any_resume_meets(self):
        block = match(
            "Support Associate\nRequirements\n- 0-2 years of experience",
            "EXPERIENCE\nSupport Associate, A (Feb 2025 - Present)\n- Calls",
        )
        (line,) = block["lines"]
        assert (block["required_years"], line["required"], line["verdict"]) == (0, 0, "meets")
        assert status_for(line) == "met"

    def test_bare_stated_years_without_dated_roles(self):
        block = match(
            "Social Media Manager\nRequirements\n- 3+ years managing brand accounts on Instagram",
            "Riya Patel\nSocial media executive, 3 years. Instagram, Canva, content calendars.",
        )
        assert (block["source"], block["relevant_years"], block["verdict"]) == ("stated", 3.0, "meets")

    def test_skill_years_ignore_a_term_that_starts_a_longer_product(self):
        block = match(
            "Mobile Developer\nRequirements\n- 3+ years of React Native",
            "EXPERIENCE\nWeb Developer, A (2018 - 2023)\n- React single-page apps\n",
        )
        assert all(line["term"] != "React" for line in block["lines"])


class TestImpliedSkillYears:
    def test_a_framework_role_counts_toward_its_language_years(self):
        block = match(
            "Backend Developer\nRequirements\n- 3+ years of C# development",
            "EXPERIENCE\nSoftware Engineer, A (Jan 2021 - Dec 2024)\n- Built ASP.NET Core APIs for billing\n",
        )
        (line,) = block["lines"]
        assert line["verdict"] == "meets"
        assert (line["basis"], line["have"]) == ("skill", pytest.approx(3.9, abs=0.1))
