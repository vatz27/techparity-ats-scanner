"""One ask counted once, responsibilities below requirements, and credit for what a resume shows in its own way."""

from datetime import date

import pytest

from app.engine.assess import asks, row_weight
from app.engine.ats import breakdown
from app.engine.health import resume_health
from app.engine.semantic.engine import semantic_scan
from app.engine.semantic.parse import parse_jd, parse_resume
from app.parsing import extract_text

TODAY = date(2026, 12, 16)
JD = """Full Stack Engineer
Responsibilities
- Build gRPC services
- Review code with the team
Requirements
- Go or Python
- React
- Docker
- Git
Nice to have
- AWS
"""


def scan(resume: str, jd: str = JD) -> dict:
    return semantic_scan(jd, resume, today=TODAY)


def rows(metrics: dict) -> dict[str, dict]:
    return {b["terms"][0]["name"]: b for b in metrics["bullets"]}


class TestAsks:
    def test_a_choice_is_one_requirement(self):
        metrics = scan("Asha Rao\n\nSKILLS\nPython, React\n")
        found = rows(metrics)
        assert found["Go"]["choices"] == found["Python"]["choices"] == 2 and found["React"]["choices"] == 1
        assert row_weight(found["Go"]) == row_weight(found["React"]) / 2
        assert (metrics["views"]["must_met"], metrics["views"]["must_total"]) == (2, 4)

    def test_a_list_without_or_is_many_requirements(self):
        metrics = scan("Asha Rao", "Engineer\nRequirements\n- Go, Python and React\n- Docker\n")
        assert metrics["views"]["must_total"] == 4

    def test_gaining_one_choice_gains_the_whole_ask(self):
        metrics = scan("Asha Rao\n\nSKILLS\nReact, Docker\n")
        gains = {g["label"]: g["gain_overall"] for g in metrics["gaps"]}
        assert gains["Go"] == gains["Python"] >= gains["Git"]

    def test_rows_from_older_reports_count_one_each(self):
        assert asks([{"importance": "must"}, {"importance": "must"}]) == 2


class TestResponsibilities:
    def test_they_weigh_less_beside_a_list_of_requirements(self):
        found = rows(scan("Asha Rao"))
        assert found["gRPC"]["importance"] == "duty" and found["Docker"]["importance"] == "must"
        assert found["AWS"]["importance"] == "nice"

    def test_they_are_the_requirements_when_the_job_lists_no_others(self):
        jd = "Full Stack Engineer\nWhat you'll do\n- Build gRPC services\n- Ship React screens\n- Run Docker\n"
        assert {r.importance for r in parse_jd(jd).requirements} == {"must"}

    def test_a_skill_in_both_places_is_a_requirement(self):
        jd = JD.replace("Build gRPC services", "Build Docker images")
        assert next(r for r in parse_jd(jd).requirements if r.label == "Docker").importance == "must"


class TestUndatedWork:
    RESUME = (
        "Asha Rao\nasha@example.com | Portfolio\n\nWORK EXPERIENCE\nFull Stack Developer (Intern) - Acme Labs\n"
        "- Built React screens\n- Ran Docker images\n\nSKILLS\nPython\n"
    )

    def test_skills_used_there_are_in_the_work_history_but_give_no_years(self):
        metrics = scan(self.RESUME)
        found = rows(metrics)
        assert found["React"]["literal_in_role"] and not found["Python"]["literal_in_role"]
        assert metrics["experience"]["total_years"] == 0
        placement = next(p for p in metrics["ats"]["parts"] if p["id"] == "placement")
        assert 0 < placement["score"] < 100

    def test_its_title_is_compared_and_a_link_is_no_headline(self):
        match = resume_health(self.RESUME, JD, "Full Stack Engineer")["title_match"]
        assert match["resume_title"] == "Full Stack Developer (Intern)"
        assert scan(self.RESUME)["domain"]["resume_domain"] == "Full Stack Developer"


class TestTitles:
    def test_a_related_title_gets_part_marks_and_an_unrelated_one_none(self):
        def part(title: str) -> int:
            resume = f"Asha Rao\n{title}\n\nEXPERIENCE\n{title}, Acme (Jan 2020 - Present)\n- Worked\n"
            parts = breakdown([], resume_health(resume, JD, "Full Stack Engineer"))["parts"]
            return next(p["score"] for p in parts if p["id"] == "title")

        assert part("Full Stack Engineer") == 100
        assert part("Registered Nurse") < 20 < part("Web Developer") <= 80


class TestLevels:
    def test_a_skill_rated_basic_is_partial_even_when_used(self):
        resume = "Asha Rao\n\nPROJECTS\n- Shop app (Flutter, AWS)\n\nSKILLS\nCloud: AWS (basic)\nReact, Docker\n"
        assert rows(scan(resume))["AWS"]["ai_status"] == "partial"
        assert rows(scan(resume))["React"]["ai_status"] == "met"

    def test_basic_is_enough_when_the_job_asks_for_basic(self):
        jd = "Engineer\nRequirements\n- Basic knowledge of SQL\n- Docker\n- Go\n"
        assert rows(scan("Asha Rao\n\nSKILLS\nSQL (basic), Docker\n", jd))["SQL"]["ai_status"] == "met"

    def test_git_is_a_skill(self):
        assert rows(scan("Asha Rao\n\nSKILLS\nGit\n"))["Git"]["ai_status"] == "met"
        assert rows(scan("Asha Rao\n\nSKILLS\nGitHub Actions\n"))["Git"]["ai_status"] != "missing"


class TestYears:
    RESUME = (
        "Asha Rao\nAI Engineer\n\nEXPERIENCE\nNorthwind Jan 2026 - Present\n"
        "SDE-1 (Software Development Engineer) Jul 2026 - Present\n- Built Go services and React screens\n"
        "Software Engineer Intern Jan 2026 - Jun 2026\n- Built React screens\n"
    )
    ASK = "Engineer\nRequirements\n- 1+ years of experience in full-stack development\n- Go\n- React\n"

    def test_a_company_line_over_its_roles_is_not_one_more_job(self):
        roles = parse_resume(self.RESUME, TODAY).roles
        assert [r.title for r in roles] == ["SDE-1 (Software Development Engineer)", "Software Engineer Intern"]

    def test_an_sde_has_full_stack_years_and_the_internship_earns_part_marks(self):
        metrics = scan(self.RESUME, self.ASK)
        assert metrics["experience"]["relevant_years"] == pytest.approx(0.4, abs=0.11)
        years = next(b for b in metrics["bullets"] if b["kind"] == "experience")
        assert years["ai_status"] == "partial" and "as an intern" in years["reason"]

    def test_far_too_few_years_hold_the_score_and_the_report_says_so(self):
        resume = "Asha Rao\nEngineer\n\nEXPERIENCE\nEngineer, Acme Jan 2026 - Present\n- Built Go and React screens\n"
        metrics = scan(resume, self.ASK.replace("1+", "6+"))
        assert metrics["years_cap"] == 55 and metrics["overall"] <= 55 and metrics["views"]["recruiter"] <= 55
        assert metrics["lift"]["limit"] == "years" and "55%" in metrics["lift"]["note"]
        assert scan(resume, self.ASK.replace("1+", "0-1"))["years_cap"] is None


def test_the_bullets_word_uses_are_bullets():
    text = extract_text("cv.txt", "WORK EXPERIENCE\nDeveloper\n\uf0b7 Built apps\uf020\n".encode())
    assert text.splitlines()[-1] == "• Built apps"
