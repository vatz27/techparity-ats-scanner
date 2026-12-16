"""Local semantic engine with the real embedding model and O*NET data (downloaded once, then cached)."""

import time
from datetime import date

import pytest

from app.engine import onet
from app.engine.assess import asks
from app.engine.semantic.engine import _negated, semantic_scan
from app.engine.semantic.glossary import expand
from app.engine.semantic.parse import _heading, is_synonym, parse_jd, parse_resume, resume_sections
from evals.cases import CLINICAL_JD, HR_RESUME, NURSE_RESUME


def status(metrics: dict, label: str) -> str:
    return next(b["ai_status"] for b in metrics["bullets"] if b["terms"][0]["name"] == label)


JD = """Clinical Platform Lead
Requirements
- Electronic Health Records (EHR) documentation
- Run production workloads on Kubernetes
- Cerner experience
- Enforce HIPAA confidentiality
Nice to have
- Terraform"""


class TestMeaningBasedMatching:
    def test_emr_counts_for_ehr(self):
        assert status(semantic_scan(JD, "Nurse\n- Maintained patient charts in the EMR system"), "EHR") == "equivalent"

    def test_spelled_out_record_counts_for_ehr(self):
        assert (
            status(semantic_scan(JD, "Nurse\n- Charted care in the electronic medical record"), "EHR") == "equivalent"
        )

    def test_unrelated_system_does_not_count(self):
        assert status(semantic_scan(JD, "HR\n- Administered employee profiles in Workday HRIS"), "EHR") == "missing"

    def test_openshift_counts_for_kubernetes(self):
        metrics = semantic_scan(JD, "Engineer\n- Ran production on OpenShift for 40 services")
        assert status(metrics, "Kubernetes") == "equivalent"

    def test_same_category_tool_counts(self):
        assert status(semantic_scan(JD, "Nurse\n- Daily documentation in Epic"), "Cerner") == "equivalent"

    def test_same_family_framework_is_only_partial(self):
        jd = "Frontend Engineer\nRequirements\n- Angular\n- Kubernetes"
        metrics = semantic_scan(jd, "Engineer\n- Built React front ends\n- Ran production on OpenShift")
        angular = next(b for b in metrics["bullets"] if b["terms"][0]["name"] == "Angular")
        assert (angular["ai_status"], angular["equivalence_source"]) == ("partial", None)
        assert status(metrics, "Kubernetes") == "equivalent"
        assert all(b["requirement_id"] != angular["id"] for b in metrics["bridges"])

    def test_a_true_equivalent_wins_over_a_same_family_one(self):
        jd = "Frontend Engineer\nRequirements\n- React"
        metrics = semantic_scan(jd, "Engineer\n- Built Angular dashboards\n- Shipped SPFx web parts")
        assert status(metrics, "React") == "equivalent"

    def test_appending_to_the_skills_line_never_lowers_another_requirement(self):
        """Check-in appends the job's term to the skills line; the line's other skills must still count as before."""
        jd = ".NET Developer\nRequirements\n- C# and ASP.NET Core\n- Data access with Entity Framework Core (EF)"
        resume = (
            "Priya Sharma\nSoftware Engineer\nEXPERIENCE\nSoftware Engineer, Acme Corp (Jan 2018 - Present)\n"
            "- Built ASP.NET Core REST APIs in C# serving 2M requests a day\nSKILLS\n"
            "C#, .NET Core, Entity Framework, SQL Server, React, Git"
        )
        credit = {"missing": 0, "partial": 1, "equivalent": 2, "met": 3}
        before = {b["id"]: credit[b["ai_status"]] for b in semantic_scan(jd, resume)["bullets"]}
        after = semantic_scan(jd, resume + ", xUnit, Jira, Docker")["bullets"]
        assert all(credit[b["ai_status"]] >= before[b["id"]] for b in after)

    def test_exact_name_is_met_with_evidence(self):
        metrics = semantic_scan(JD, "Engineer\n- Ran Kubernetes clusters for 12 teams")
        bullet = next(b for b in metrics["bullets"] if b["terms"][0]["name"] == "Kubernetes")
        assert bullet["ai_status"] == "met"
        assert bullet["evidence"] == ["Ran Kubernetes clusters for 12 teams"]


class TestEvidenceMap:
    RESUME = (
        "Asha Rao\nPlatform Engineer\n\nEXPERIENCE\n"
        "- Ran Kubernetes clusters for 12 teams. Cut deploy time by 40% across 30 services with a new release pipeline "
        "built on GitHub Actions and Argo CD; owned the upgrade runbooks and the on-call rota for the platform team.\n"
        "• Kubernetes\n"
        "- Charted care notes in the EMR system for audit\n"
        "- Ensured mandatory compliance trainings"
    )

    def test_every_match_points_at_its_resume_line(self):
        for jd, resume in ((JD, self.RESUME), (CLINICAL_JD, NURSE_RESUME), (CLINICAL_JD, HR_RESUME)):
            metrics = semantic_scan(jd, resume)
            lines = resume.splitlines()
            for bullet in metrics["bullets"]:
                assert bullet["id"].startswith("R")
                if bullet["ai_status"] == "missing":
                    assert bullet["evidence_line"] is None
                    continue
                assert bullet["evidence_line"] is not None, bullet
                assert bullet["evidence"][0].rstrip("…") in lines[bullet["evidence_line"]]

    def test_repeated_term_points_at_the_line_used_as_evidence(self):
        bullet = next(b for b in semantic_scan(JD, self.RESUME)["bullets"] if b["terms"][0]["name"] == "Kubernetes")
        assert bullet["evidence_line"] == 4

    def test_openshift_is_a_wording_risk(self):
        metrics = semantic_scan(JD, "Engineer\n- Ran production on OpenShift for 40 services")
        kubernetes = next(b for b in metrics["bullets"] if b["terms"][0]["name"] == "Kubernetes")
        assert kubernetes["ai_status"] == "equivalent"
        assert kubernetes["id"] in metrics["wording_risk"]
        assert metrics["views"]["ats"] < metrics["views"]["recruiter"]

    def test_literal_match_is_not_a_wording_risk(self):
        metrics = semantic_scan(JD, "Engineer\n- Ran Kubernetes clusters for 12 teams")
        kubernetes = next(b for b in metrics["bullets"] if b["terms"][0]["name"] == "Kubernetes")
        assert kubernetes["id"] not in metrics["wording_risk"]

    def test_views_and_domain_explanation(self):
        metrics = semantic_scan(CLINICAL_JD, HR_RESUME)
        views = metrics["views"]
        assert views["ats"] == metrics["ats"]["score"]
        assert views["recruiter"] == min(metrics["domain"]["cap"], metrics["stack_parity"])
        assert views["must_total"] == asks([b for b in metrics["bullets"] if b["importance"] == "must"])
        assert 0 <= views["must_met"] <= views["must_total"]
        assert metrics["domain"]["explanation"].startswith("Scores are capped at 35")

    def test_bullets_carry_requirement_fields(self):
        bullet = semantic_scan(JD, self.RESUME)["bullets"][0]
        assert {"id", "kind", "keywords", "mergeable", "resume_equivalent", "evidence_line"} <= bullet.keys()


class TestTraps:
    def test_negation_is_missing(self):
        metrics = semantic_scan(JD, "Engineer\n- No hands-on Kubernetes experience yet")
        assert status(metrics, "Kubernetes") == "missing"

    def test_zero_downtime_is_not_negation(self):
        metrics = semantic_scan(JD, "Engineer\n- Delivered zero downtime on Kubernetes upgrades")
        assert status(metrics, "Kubernetes") == "met"

    @pytest.mark.parametrize(
        ("unit", "term"),
        [
            ("No hands-on Kubernetes experience yet", "Kubernetes"),
            ("Have not yet used Kafka", "Kafka"),
            ("Provisioned servers without Terraform", "Terraform"),
            ("Lack of Kafka exposure", "Kafka"),
            ("I haven't used Kafka", "Kafka"),
        ],
    )
    def test_negator_governing_the_term(self, unit, term):
        assert _negated(unit, term)

    @pytest.mark.parametrize(
        ("unit", "term"),
        [
            ("Delivered zero downtime on Kubernetes upgrades", "Kubernetes"),
            ("Shipped without downtime using Kubernetes", "Kubernetes"),
            ("No outages after we migrated to Kubernetes", "Kubernetes"),
            ("Kubernetes, not Docker Swarm", "Kubernetes"),
            ("Not much downtime but ran Kafka", "Kafka"),
            ("None of the incidents involved Kafka", "Kafka"),
            ("Not only Kubernetes but also Docker", "Kubernetes"),
            ("Not just Kubernetes, also Helm", "Kubernetes"),
            ("Migrated services without Kubernetes downtime", "Kubernetes"),
            ("Upgraded clusters with no Kubernetes outages", "Kubernetes"),
        ],
    )
    def test_negator_elsewhere_in_the_line(self, unit, term):
        assert not _negated(unit, term)

    def test_general_compliance_is_not_hipaa(self):
        metrics = semantic_scan(JD, "HR\n- Ensured completion of mandatory compliance trainings")
        assert status(metrics, "HIPAA") == "partial"

    def test_cross_domain_is_capped(self):
        metrics = semantic_scan(CLINICAL_JD, HR_RESUME)
        assert metrics["domain"]["fit"] == "different"
        assert metrics["overall"] <= 35

    def test_same_domain_scores_higher(self):
        assert semantic_scan(CLINICAL_JD, NURSE_RESUME)["overall"] > semantic_scan(CLINICAL_JD, HR_RESUME)["overall"]


class TestParsing:
    def test_sections_set_importance(self):
        importance = {r.label: r.importance for r in parse_jd(JD).requirements}
        assert importance["Kubernetes"] == "must"
        assert importance["Terraform"] == "nice"

    @pytest.mark.parametrize(
        "jd",
        [
            "We need a backend engineer with 5+ years of Python, Django and PostgreSQL experience building APIs.",
            "Requirements: 5+ years of Python, Django and PostgreSQL",
            "Looking for a backend developer skilled in Python, Django and PostgreSQL to build our payment APIs",
        ],
    )
    def test_a_one_paragraph_jd_keeps_its_requirements(self, jd):
        musts = {r.label for r in parse_jd(jd).requirements if r.importance == "must"}
        assert {"Python", "Django", "PostgreSQL"} <= musts

    def test_a_short_first_line_is_only_the_title(self):
        parsed = parse_jd("Senior Backend Engineer\nRequirements\n- Python")
        assert parsed.title == "Senior Backend Engineer"
        assert [r.label for r in parsed.requirements] == ["Python"]

    def test_a_section_word_before_a_colon_is_the_section_not_a_requirement(self):
        jd = "Backend Engineer\nRequirements: 5+ years of Python\nNice to have: Go and Kubernetes, 2 years of Rust"
        found = {r.label: (r.importance, r.years) for r in parse_jd(jd).requirements}
        assert "Requirements" not in found and "Nice to have" not in found
        assert found["5+ years of Python"] == ("must", 5)
        assert found["Go"][0] == found["Kubernetes"][0] == "nice"

    def test_units_remember_their_source_line(self):
        resume = parse_resume("Asha\n\n- Led a team\n- Led a team\nShort. Too short.")
        assert resume.units == ["Asha", "Led a team", "Short. Too short."]
        assert resume.unit_lines == [0, 2, 4]

    def test_years_from_date_ranges(self):
        resume = parse_resume("Engineer (Jan 2020 - Dec 2021)\nLead (Jan 2022 - Present)", today=date(2026, 1, 1))
        assert resume.years == pytest.approx(6.0, abs=0.1)

    @pytest.mark.parametrize(
        ("line", "years"),
        [
            ("Engineer 03/2019 - 05/2024", 5.25),
            ("Engineer 2019-24", 6.0),
            ("Engineer 2019 – present", 7.0),
            ("Nurse since 2019", 7.0),
            ("Analyst, Jan 2020 to Mar 2022", 2.25),
            ("Analyst, from Jan 2020 to Mar 2022", 2.25),
            ("Developer 2018/04 - 2020/09", 2.5),
        ],
    )
    def test_years_from_common_date_formats(self, line, years):
        assert parse_resume(line, today=date(2026, 1, 1)).years == pytest.approx(years, abs=0.01)

    @pytest.mark.parametrize(
        ("text", "years"),
        [
            ("Engineer with 8+ years of experience", 8.0),
            ("5 years as a staff nurse", 5.0),
            ("3 years building payment APIs", 3.0),
            ("Volunteer coach for kids aged 12 years", 0.0),
            ("Mentored students 12 years old", 0.0),
            ("Children under 12 years of age", 0.0),
        ],
    )
    def test_stated_years_only_in_experience_phrases(self, text, years):
        assert parse_resume(text, today=date(2026, 1, 1)).years == years

    def test_dated_roles_win_over_stated_years(self):
        resume = parse_resume(
            "Engineer with 15 years of experience\nEXPERIENCE\nLead (Jan 2022 - Present)", date(2026, 1, 1)
        )
        assert resume.years == pytest.approx(4.0, abs=0.1)

    def test_education_dates_are_not_experience(self):
        text = "EXPERIENCE\nStaff Nurse (2020 - 2022)\nEDUCATION\nB.Sc. Nursing, City College (2014 - 2018)"
        assert parse_resume(text, today=date(2026, 1, 1)).years == pytest.approx(3.0, abs=0.01)

    def test_education_dates_are_not_experience_without_an_experience_heading(self):
        text = "Staff Nurse (2020 - 2022)\nEducation\nCity College (2014 - 2018)"
        assert parse_resume(text, today=date(2026, 1, 1)).years == pytest.approx(3.0, abs=0.01)

    @pytest.mark.parametrize(
        "text",
        [
            "Dev, Acme 2019 - 2021\nBSc 2010 - 2014",
            "EXPERIENCE\nDev, Acme 2019 - 2021\n- Cut 2021-22 costs by 30%",
            "Dev, Acme 2019 - 2021\n- Led the 2022 - 2023 migration across four regions",
        ],
    )
    def test_degree_dates_and_dates_inside_a_bullet_are_not_roles(self, text):
        resume = parse_resume(text, today=date(2026, 1, 1))
        assert resume.years == pytest.approx(3.0, abs=0.01)
        assert len(resume.roles) == 1

    def test_research_experience_heading_counts_the_role(self):
        text = (
            "EDUCATION\nBSc Physics, MIT 2012 - 2016\nResearch Experience\nSRE, Acme 2019 - 2024\n"
            "- Ran Kafka and Kubernetes in production"
        )
        resume = parse_resume(text, today=date(2026, 1, 1))
        assert len(resume.roles) == 1
        assert resume.years == pytest.approx(6.0, abs=0.01)

    def test_scrum_master_is_a_job_title_not_a_degree(self):
        resume = parse_resume("Scrum Master, Acme 2019 - 2021", today=date(2026, 1, 1))
        assert resume.years == pytest.approx(3.0, abs=0.01)

    def test_a_bullet_holding_only_dates_still_counts(self):
        resume = parse_resume("EXPERIENCE\nDev, Acme\n- 2019 - 2021", today=date(2026, 1, 1))
        assert resume.years == pytest.approx(3.0, abs=0.01)

    @pytest.mark.parametrize(
        "line",
        [
            "- Improved developer experience",
            "- Coached interview skills",
            "- Delivered client projects",
            "• Experience",
            "Customer experience",
            "Kubernetes experience",
            "Hands-on experience",
            "Strong communication skills",
        ],
    )
    def test_bullets_and_phrases_are_not_headings(self, line):
        assert _heading(line) is None

    @pytest.mark.parametrize(
        ("line", "section"),
        [
            ("EXPERIENCE", "experience"),
            ("Professional Experience:", "experience"),
            ("Relevant Work Experience", "experience"),
            ("TECHNICAL SKILLS", "skills"),
            ("Key Projects", "projects"),
            ("Education & Certifications", "education"),
            ("ATS-ALIGNED SKILLS", "skills"),
            ("Research Experience", "experience"),
            ("Internship Experience", "experience"),
            ("Volunteer Experience", "experience"),
            ("Industry Experience", "experience"),
            ("IT Skills", "skills"),
            ("Programming Skills", "skills"),
            ("Open Source Projects", "projects"),
        ],
    )
    def test_headings(self, line, section):
        assert _heading(line) == section

    def test_a_bullet_that_reads_like_a_heading_stays_in_its_role(self):
        text = (
            "Jane Roe\nEXPERIENCE\nPlatform Engineer, Acme (2019 - Present)\n- Improved developer experience\n"
            "- Ran Kubernetes clusters for 40 services\n- Built Terraform modules\nSKILLS\nKubernetes, Terraform"
        )
        resume = parse_resume(text, today=date(2026, 1, 1))
        assert [(r.line, r.end_line) for r in resume.roles] == [(2, 5)]
        assert resume.unit_sections[resume.units.index("Built Terraform modules")] == "experience"

    def test_resume_sections(self):
        lines = ["Asha R", "SUMMARY", "Nurse", "Work Experience", "Skills: triage, IV", "Education & Certifications"]
        assert resume_sections(lines) == ["other", "summary", "summary", "experience", "experience", "education"]

    def test_units_are_tagged_with_their_section_and_roles(self):
        # Two-column PDFs often put the skills column first.
        text = (
            "Asha R\nTECHNICAL SKILLS\nKubernetes, Terraform\nPROFESSIONAL EXPERIENCE\n"
            "Platform Engineer, Acme (Jan 2022 - Present)\n- Ran Kubernetes\n- Wrote Terraform\n\n"
            "SRE, Nimbus\n2019 - 2021\n- On-call for 30 services\nWork History\nIntern, Byte (2018 - 2019)\n"
            "Education\nB.E. Computer Science (2014 - 2018)"
        )
        resume = parse_resume(text, today=date(2026, 1, 1))
        sections = dict(zip(resume.units, resume.unit_sections, strict=True))
        assert sections["Kubernetes, Terraform"] == "skills"
        assert sections["Ran Kubernetes"] == "experience"
        assert sections["Intern, Byte (2018 - 2019)"] == "experience"
        assert sections["B.E. Computer Science (2014 - 2018)"] == "education"
        assert [(r.line, r.title, r.end_line) for r in resume.roles] == [
            (4, "Platform Engineer, Acme", 6),
            (9, "SRE, Nimbus", 10),
            (12, "Intern, Byte", 12),
        ]
        assert resume.skills_lines == [2]

    def test_synonyms(self):
        assert is_synonym("K8s", "Kubernetes")
        assert is_synonym("ReactJS", "React")
        assert not is_synonym("HIPAA", "Compliance")

    def test_glossary_expansion(self):
        assert expand("EMR system") == "EMR (electronic medical record) system"

    def test_tools_in_requirement_lines_and_inline_headings(self):
        jd = "Developer\nRequirements\n- Agile delivery with Jira\nNice to have: Docker"
        found = {r.label: r.importance for r in parse_jd(jd).requirements}
        assert found["Jira"] == "must" and found["Docker"] == "nice"

    def test_vendor_listed_tools_go_by_their_common_name(self):
        found = [spelling for _, spelling, _ in onet.find_tools("Tracked work in Jira, kept the books in QuickBooks")]
        assert found == ["Jira", "QuickBooks"]

    def test_generic_onet_descriptions_are_not_tools(self):
        found = [spelling for _, spelling, _ in onet.find_tools("Scheduling software, Workday and Cerner")]
        assert found == ["Workday", "Cerner"]


DOTNET_JD = """Senior .NET Developer
Requirements
- 5+ years building web applications
- REST API design and integration
- SQL Server and Entity Framework Core for data access
- Strong communication skills"""
DOTNET_RESUME = """Priya Sharma
Software Engineer
EXPERIENCE
Software Engineer, Acme Corp (Jan 2018 - Present)
- Built 12 REST APIs in C# with ASP.NET Core serving 2M requests a day
- Moved the billing jobs to Azure Functions
SKILLS
Web applications: ASP.NET Core, Angular, SQL Server, Entity Framework, xUnit"""


def bullet(metrics: dict, label: str) -> dict:
    return next(b for b in metrics["bullets"] if b["terms"][0]["name"] == label)


class TestQaRegressions:
    def test_plural_in_the_resume_meets_the_requirement_and_a_sub_term_is_not_a_second_requirement(self):
        """QA B1: "API" was missing next to "Built 12 REST APIs", and was a duplicate of REST APIs from one line."""
        metrics = semantic_scan(DOTNET_JD, DOTNET_RESUME)
        labels = [b["terms"][0]["name"] for b in metrics["bullets"]]
        assert "API" not in labels and "SQL" not in labels
        assert bullet(metrics, "REST APIs")["ai_status"] == "met"

    def test_a_term_named_alone_on_the_line_stays(self):
        labels = [r.label for r in parse_jd("Dev\nRequirements\n- SQL and SQL Server tuning").requirements]
        assert "SQL" in labels and "SQL Server" in labels

    def test_sql_server_and_ef_core_are_two_data_tools_and_no_cut_line(self):
        """QA B2: the line became "SQL Server and Entity Framework Core…" under Languages."""
        requirements = parse_jd(DOTNET_JD).requirements
        data_line = [r for r in requirements if r.text.startswith("SQL Server")]
        assert [(r.label, r.kind) for r in data_line] == [("SQL Server", "tool"), ("Entity Framework Core", "tool")]
        assert not any(r.label.endswith("…") for r in requirements)
        metrics = semantic_scan(DOTNET_JD, DOTNET_RESUME)
        assert {bullet(metrics, name)["category"] for name in ("SQL Server", "Entity Framework Core")} == {"Data"}
        assert bullet(metrics, "Entity Framework Core")["ai_status"] == "met"  # "Entity Framework" is its alias

    def test_years_evidence_is_a_dated_role_line_never_the_skills_list_or_a_heading(self):
        """QA B3: "5+ years building web applications" cited the SKILLS line."""
        metrics = semantic_scan(DOTNET_JD, DOTNET_RESUME)
        cv = parse_resume(DOTNET_RESUME)
        years = next(b for b in metrics["bullets"] if b["kind"] == "experience")
        role_lines = {i for role in cv.roles for i in range(role.line, role.end_line + 1)}
        assert years["evidence_line"] in role_lines
        assert years["evidence_line"] not in {*cv.skills_lines, *cv.heading_lines}

    def test_a_heading_is_never_evidence(self):
        """ "Strong communication skills" was partial on the bare "SKILLS" heading."""
        metrics = semantic_scan(DOTNET_JD, DOTNET_RESUME)
        headings = set(parse_resume(DOTNET_RESUME).heading_lines)
        assert all(b["evidence_line"] not in headings for b in metrics["bullets"])
        assert all(
            ev.strip().upper() not in {"SKILLS", "EXPERIENCE"} for b in metrics["bullets"] for ev in b["evidence"]
        )

    def test_years_without_dated_roles_never_come_from_the_skills_list(self):
        resume = (
            "Priya Sharma\nSUMMARY\n6 years of experience shipping software\nSKILLS\nWeb applications, ASP.NET Core"
        )
        metrics = semantic_scan(DOTNET_JD, resume)
        years = next(b for b in metrics["bullets"] if b["kind"] == "experience")
        assert years["evidence_line"] not in parse_resume(resume).skills_lines


def test_scan_is_fast_once_warm():
    semantic_scan(JD, "warm up")
    started = time.perf_counter()
    semantic_scan(CLINICAL_JD, NURSE_RESUME)
    assert time.perf_counter() - started < 1.0
