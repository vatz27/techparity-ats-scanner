"""Local semantic scan: negation, credential status, versions, look-alikes, named things, scale and domain fit."""

from datetime import date

import pytest

from app.engine.semantic.engine import _lower_level, _match_texts, _names, _negated, semantic_scan, words
from app.engine.semantic.parse import parse_resume
from app.engine.verdict import requirement_label

TODAY = date(2026, 11, 28)


def row(jd: str, resume: str, needle: str) -> dict:
    """The first requirement row whose label, then text, contains `needle` (case-insensitive)."""
    rows = semantic_scan(jd, resume, today=TODAY)["bullets"]
    needle = needle.lower()
    by_label = [b for b in rows if needle in b["terms"][0]["name"].lower()]
    return (by_label or [b for b in rows if needle in b["text"].lower()])[0]


def one_line(requirement: str, lines: str, title: str = "Engineer", needle: str | None = None) -> str:
    jd = f"{title}\nRequirements\n- {requirement}\n"
    resume = f"Jane Roe\n{title}\n\nEXPERIENCE\n{title}, Acme (Jan 2019 - Present)\n{lines}\n"
    return row(jd, resume, needle or requirement)["ai_status"]


class TestStatedLack:
    def test_a_stated_lack_caps_another_mention_at_partial(self):
        lines = "- No production experience with Go yet\n- logslice: a small Go CLI (side project)"
        assert one_line("Go", lines) == "partial"

    def test_doing_without_a_tool_does_not_cap_another_mention(self):
        lines = "- Migrated VMs without Kubernetes at first\n- Ran Kubernetes clusters for 40 services"
        assert one_line("Kubernetes", lines) == "met"

    def test_familiarity_is_partial(self):
        lines = "- Familiar with Terraform: reviewed plans, never wrote modules\n- Python scripts"
        assert one_line("Terraform", lines) == "partial"

    @pytest.mark.parametrize(
        ("unit", "term"),
        [("No production experience with Go yet", "Go"), ("Consumed REST APIs from the Java team's services", "Java")],
    )
    def test_not_the_candidates_own_use(self, unit, term):
        assert _negated(unit, term)

    def test_another_teams_name_is_not_the_skill_or_its_years(self):
        jd = "Java Developer\nRequirements\n- Java\n- 3+ years of Java development\n"
        resume = (
            "Noor\nFrontend Developer\n\nEXPERIENCE\nFrontend Developer, Glasswing (Jun 2021 - Present)\n"
            "- JavaScript single-page apps\n- Consumed REST APIs from the Java team's services\n"
        )
        assert row(jd, resume, "Java")["ai_status"] == "missing"
        assert row(jd, resume, "3+ years")["ai_status"] == "missing"


class TestCredentialStatus:
    @pytest.mark.parametrize(
        "line", ["ACLS (expired Mar 2023)", "ACLS - renewal pending", "ACLS in progress", "Preparing for the ACLS exam"]
    )
    def test_a_credential_not_held_is_partial(self, line):
        jd = "ICU Nurse\nRequirements\n- Current ACLS certification\n"
        resume = (
            "Jincy\nICU Nurse\n\nEXPERIENCE\nICU Nurse, Lakeshore (Feb 2021 - Present)\n- Ventilated patients\n\n"
            f"CERTIFICATIONS\n{line}\n"
        )
        assert row(jd, resume, "ACLS")["ai_status"] == "partial"

    def test_a_valid_credential_is_met(self):
        jd = "ICU Nurse\nRequirements\n- Current ACLS certification\n"
        resume = "Jincy\nICU Nurse\n\nCERTIFICATIONS\nBLS (valid to 2027); ACLS (valid to 2028)\n"
        assert row(jd, resume, "ACLS")["ai_status"] == "met"

    @pytest.mark.parametrize(
        ("wanted", "held", "lower"),
        [
            ("AWS Certified Solutions Architect - Professional", "AWS Certified Solutions Architect - Associate", True),
            ("CFA Level II", "CFA Level I (2024)", True),
            ("CFA Level II", "CFA Level III candidate", False),
            ("Six Sigma Green Belt", "Six Sigma Black Belt", False),
            ("Six Sigma Black Belt", "Six Sigma Green Belt", True),
        ],
    )
    def test_credential_levels(self, wanted, held, lower):
        assert _lower_level(wanted, held) is lower

    def test_a_lower_certificate_level_is_partial(self):
        jd = "Solutions Architect\nRequirements\n- AWS Certified Solutions Architect - Professional\n"
        resume = "Rafael\nSolutions Architect\n\nCERTIFICATIONS\nAWS Certified Solutions Architect - Associate (2020)\n"
        assert row(jd, resume, "Professional")["ai_status"] == "partial"

    def test_a_licence_only_applied_for_is_not_met(self):
        jd = "Electrical Engineer\nRequirements\n- Valid electrical supervisor licence (Tamil Nadu)\n"
        resume = (
            "Prabhu\nElectrical Engineer\n\nLICENCES\n"
            "Electrical Supervisor Competency Certificate - applied, awaiting exam\n"
        )
        assert row(jd, resume, "licence")["ai_status"] in ("partial", "missing")

    def test_a_skill_used_at_work_is_not_the_certificate(self):
        jd = "HRIS Analyst\nRequirements\n- PMP certification\n"
        resume = (
            "Asha\nProject Lead\n\nEXPERIENCE\nProject Lead, Acme (Jan 2020 - Present)\n- Ran PMP-style stage gates\n"
        )
        assert row(jd, resume, "PMP")["ai_status"] == "partial"


class TestVersions:
    def test_a_lower_major_version_is_partial(self):
        assert one_line("Java 17 in production", "- Maintain a Java 8 Spring MVC monolith", needle="Java") == "partial"

    def test_the_same_or_a_higher_version_is_met(self):
        assert one_line("Java 11 in production", "- Services in Java 17 and Spring Boot", needle="Java") == "met"

    def test_years_after_a_term_are_not_a_version(self):
        assert one_line("Java 17 in production", "- Java 5 years, Spring Boot", needle="Java") == "met"


class TestRequirementLines:
    def test_a_name_only_line_is_found_by_name(self):
        assert one_line("Celery", "- Celery tasks for appointment reminders; deploys on Ubuntu") == "met"

    def test_a_line_whose_named_tools_are_all_absent_is_not_met(self):
        status = one_line("API automation with REST Assured or Requests", "- Tested APIs by hand in Postman")
        assert status in ("partial", "missing")

    def test_a_missing_language_is_not_met(self):
        jd = "Customer Support Associate\nRequirements\n- Fluent in English and Mandarin\n"
        resume = (
            "Lim\nSupport Associate\n\nEXPERIENCE\nSupport Associate, Acme (Jan 2022 - Present)\n- Calls\n\n"
            "LANGUAGES\nEnglish, Malay\n"
        )
        assert row(jd, resume, "Mandarin")["ai_status"] in ("partial", "missing")

    def test_an_acronym_spelled_out_in_the_resume_counts_as_named(self):
        lines = "- Prepare bar bending schedules from structural drawings and check reinforcement before concreting"
        assert one_line("Prepare BBS and check reinforcement before concreting", lines, needle="BBS") != "missing"

    def test_a_smaller_team_than_asked_is_partial(self):
        lines = "- Tech lead for a team of 5 engineers"
        assert one_line("Lead a team of 8+ engineers", lines, needle="Lead a team") == "partial"

    def test_a_clause_of_a_long_bullet_is_compared_on_its_own(self):
        bullet = "Closed Rs 4.2 crore of new ARR from mid-market teams; 112% of annual quota in FY25"
        texts, _ = _match_texts(parse_resume(f"Neha\n\nEXPERIENCE\nAE, Acme (Jan 2022 - Present)\n- {bullet}\n"))
        assert "112% of annual quota in FY25" in texts
        lines = f"- {bullet}"
        assert (
            one_line("Consistent record of meeting or beating quota", lines, "Account Executive", "quota") != "missing"
        )

    def test_a_stated_lack_caps_the_years_row(self):
        jd = "Engineering Manager\nRequirements\n- 3+ years managing software engineers (direct reports)\n"
        resume = (
            "Vikram\nTech Lead\n\nEXPERIENCE\nTech Lead, Halcyon (Feb 2020 - Present)\n"
            "- Tech lead for a squad of 5 (no direct reports)\n"
        )
        assert row(jd, resume, "3+ years")["ai_status"] in ("partial", "missing")

    def test_no_minimum_experience_is_met(self):
        jd = "Support Associate\nRequirements\n- 0-2 years of experience; freshers may apply\n"
        assert row(jd, "Manju\nEDUCATION\nB.Sc., 2024\n", "0-2 years")["ai_status"] == "met"

    def test_names_skip_a_lone_first_word_and_title_case(self):
        assert _names("Troubleshoot Siemens PLC and VFD drives") == (["Troubleshoot Siemens PLC", "VFD"], [])
        assert _names("Service mesh (Istio or Linkerd)") == ([], ["Istio", "Linkerd"])
        assert _names("Strong Written And Verbal Communication Skills Required") == ([], [])

    def test_word_overlap_keeps_codes_and_drops_filler(self):
        assert words("Comfortable with 24x7 rotational shifts") == {"24x7", "rotat", "shift"}
        assert words("A/B testing") == words("A/B tests")


class TestDegrees:
    def test_a_degree_in_a_named_field_is_met(self):
        jd = "Junior Data Scientist\nRequirements\n- Degree in Statistics, Computer Science or related field\n"
        assert row(jd, "Meera\n\nEDUCATION\nM.Sc. Statistics, 2026\n", "Degree")["ai_status"] == "met"

    def test_any_graduate_accepts_any_degree(self):
        jd = "Sales Executive\nRequirements\n- Any graduate\n"
        assert row(jd, "Selva\n\nEDUCATION\nB.A. Economics, 2022\n", "graduate")["ai_status"] == "met"

    def test_an_applied_subject_is_not_a_pending_degree(self):
        jd = "Analyst\nRequirements\n- Bachelor's degree in Mathematics\n"
        resume = "Ravi\n\nEDUCATION\nB.Sc. Applied Mathematics, 2021\n"
        assert row(jd, resume, "degree")["ai_status"] == "met"


class TestChoices:
    def test_the_other_choice_meets_the_line_under_its_own_name(self):
        jd = "DevOps Engineer\nRequirements\n- Terraform or Bicep\n"
        bicep = row(
            jd, "Jane Roe\n\nEXPERIENCE\nDevOps Engineer, Acme (Jan 2019 - Present)\n- Wrote Terraform\n", "Bicep"
        )
        assert bicep["ai_status"] == "met" and bicep["equivalence_source"] == "choice"
        assert requirement_label(bicep) == "Terraform"

    def test_neither_choice_is_not_met(self):
        assert one_line("Ahrefs or SEMrush", "- Wrote blog posts", "SEO Analyst", "SEMrush") == "missing"

    def test_a_strong_ask_needs_more_than_a_listed_skill(self):
        assert one_line("Strong Kafka", "- Ran Kafka for 40 services", needle="Kafka") == "met"
        assert one_line("Strong Kafka", "- Ran billing services\n\nSKILLS\nKafka, Redis", needle="Kafka") == "partial"


class TestSections:
    JD = """Backend Engineer
Your tasks
- Build services in Go
Your profile
- Experience with PostgreSQL
Benefits
- Free lunch and a Python course
"""

    def test_any_short_line_over_bullets_is_a_heading(self):
        texts = [b["text"] for b in semantic_scan(self.JD, "Jane Roe", today=TODAY)["bullets"]]
        assert any("Go" in t for t in texts) and any("PostgreSQL" in t for t in texts)
        assert not any(t in ("Your tasks", "Your profile") or "lunch" in t for t in texts)

    def test_short_degrees_are_degrees_and_microsoft_products_are_not(self):
        resume = "Jane Roe\n\nEDUCATION\nBS Computer Science, 2016\n"
        jd = "Engineer\nRequirements\n- Bachelor's degree in Computer Science\n"
        assert row(jd, resume, "Bachelor")["ai_status"] == "met"
        assert parse_resume("Jane Roe\nSKILLS\nMS Excel, MS SQL Server\n").degree_units == []


class TestDomainFit:
    def test_the_same_role_under_another_title_is_the_same_field(self):
        jd = (
            "IT Support Specialist\nRequirements\n- Active Directory user and group management\n"
            "- Microsoft 365 administration\n- Ticketing in ServiceNow\n- Windows laptop imaging\n"
        )
        resume = (
            "Arjun\nIT Support Analyst\n\nEXPERIENCE\nIT Support Analyst, Fallowmere Hotels (Mar 2021 - Present)\n"
            "- Managed users and groups in AD for 14 hotels\n- O365 admin: Exchange Online mailboxes\n"
        )
        assert semantic_scan(jd, resume, today=TODAY)["domain"]["fit"] == "same"
