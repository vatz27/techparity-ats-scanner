"""JD and resume parsing rules of the local engine (engine/semantic/parse.py): degrees, list names, product names,
versions, semicolon clauses, stated years, date formats, decorated headings and career breaks."""

from datetime import date
from pathlib import Path

import pytest

from app.engine.semantic.parse import (
    _date_spans,
    _heading,
    parse_jd,
    parse_resume,
    required_years,
    stated_years,
)
from app.parsing import extract_text

TODAY = date(2026, 11, 28)
FIXTURES = Path(__file__).parent / "fixtures" / "resumes"


def jd_rows(*lines: str) -> list:
    return parse_jd("Role\nRequirements\n" + "\n".join(f"- {line}" for line in lines)).requirements


def labels(*lines: str) -> list[str]:
    return [req.label for req in jd_rows(*lines)]


class TestDegreeLines:
    @pytest.mark.parametrize(
        "line", ["Must be based in Mumbai", "Must be based in Bengaluru (work from office)", "Should be able to travel"]
    )
    def test_the_word_be_is_not_a_degree(self, line):
        (req,) = jd_rows(line)
        assert req.kind != "education"

    @pytest.mark.parametrize(
        "line",
        ["B.E./B.Tech in Civil Engineering", "BE or equivalent degree in Mechanical Engineering", "Any graduate"],
    )
    def test_degree_lines_are_education(self, line):
        assert jd_rows(line)[-1].kind == "education"

    def test_a_degree_the_job_works_with_is_not_asked_for(self):
        (req,) = jd_rows("Guide B.Tech projects and M.Tech theses in the department")
        assert req.kind != "education"

    def test_resume_degree_abbreviations_are_degrees(self):
        cv = parse_resume(
            "Asha\nEDUCATION\nB.A. Economics, 2022\nB.Com, 2020\nGraduate Engineer Trainee, X (2020 - 2021)"
        )
        assert cv.degree_units == ["B.A. Economics, 2022", "B.Com, 2020"]


class TestNamedRequirements:
    @pytest.mark.parametrize(
        ("line", "name"),
        [
            ("Storybook, CSS and Figma", "Storybook"),
            ("TestNG, Postman and JMeter", "Postman"),
            ("TestNG, Postman and JMeter", "JMeter"),
            ("Rust with Tokio", "Tokio"),
            ("Python, SQL, pandas and scikit-learn", "pandas"),
            ("Airflow, dbt and Snowflake", "dbt"),
        ],
    )
    def test_unknown_names_in_a_list_of_known_ones_get_their_own_row(self, line, name):
        assert name in labels(line)

    @pytest.mark.parametrize(
        ("line", "not_a_name"),
        [
            ("Monitor and triage alerts in Splunk", "Monitor"),
            ("Qualified Chartered Accountant, member of ICAI", "Qualified Chartered Accountant"),
            ("CIPS Level 4 or above", "above"),
            ("Python: scripting, automation and testing", "scripting"),
            ("Model optimisation (ONNX, TensorRT, quantisation)", "quantisation"),
            ("B.Pharm or Pharm.D from a PCI-approved college", "B.Pharm"),
            ("Computer Vision R&D with PyTorch", "D"),
        ],
    )
    def test_ordinary_words_are_not_names(self, line, not_a_name):
        assert not_a_name not in labels(line)

    def test_a_name_sharing_a_vendor_is_looked_up_under_it(self):
        photoshop = next(r for r in jd_rows("Adobe Illustrator and Photoshop") if r.label == "Photoshop")
        assert photoshop.source == "tool" and photoshop.keywords == ["Photoshop", "Adobe Photoshop"]

    def test_ms_product_is_a_microsoft_tool(self):
        rows = jd_rows("MS Excel and email etiquette")
        excel = next(r for r in rows if r.label == "MS Excel")
        assert excel.source == "tool" and excel.keywords == ["MS Excel", "Microsoft Excel"]

    def test_longer_product_wins_over_the_term_it_starts_with(self):
        assert labels("React Native and Firebase")[:1] == ["React Native"]
        assert "React" not in labels("React Native and Firebase")
        assert "Spring Boot" in labels("Spring Boot and Spring Security")

    def test_version_stays_on_the_term(self):
        (python,) = [r for r in jd_rows("Python 3 and Django") if r.term_id == "python"]
        assert (python.label, python.version) == ("Python 3", "3")
        assert all(r.version is None for r in jd_rows("Java 5+ years in production"))

    def test_certification_in_a_product_keeps_its_own_row(self):
        rows = jd_rows("SAP SuccessFactors certification")
        assert any(r.source == "line" and r.kind == "certification" for r in rows)


class TestClauses:
    def test_semicolon_clauses_are_separate_rows(self):
        rows = jd_rows("Must be based in Mumbai; travel to client sites up to 40%")
        assert [r.text for r in rows] == ["Must be based in Mumbai", "travel to client sites up to 40%"]

    def test_a_bonus_clause_is_nice_to_have(self):
        rows = jd_rows("Proficiency in Excel; experience with Xero is a plus")
        assert {r.text: r.importance for r in rows} == {
            "Proficiency in Excel": "must",
            "experience with Xero is a plus": "nice",
        }

    def test_a_relaxing_clause_is_dropped(self):
        rows = jd_rows("0-2 years of experience; freshers with good communication may apply")
        assert [(r.text, r.kind, r.years) for r in rows] == [("0-2 years of experience", "experience", 0)]


class TestYears:
    @pytest.mark.parametrize(
        ("text", "years"),
        [
            ("Social media executive, 3 years. Instagram, Canva.", [3]),
            ("Spread 3 years of financials for 12 companies", []),
            ("Analysed 5 years of sales data", []),
            ("Worked 4 years in retail", [4]),
            ("Engineer with 7 years of hiring", [7]),
            ("Kids aged 12 years", []),
            ("Warranty of 2 years", []),
        ],
    )
    def test_stated_years(self, text, years):
        assert stated_years(text) == years

    @pytest.mark.parametrize(
        ("line", "years"),
        [
            ("Spread 3 years of financials and prepare credit notes", None),
            ("Required 5+ years of experience", 5),
            ("Preferred 3 years in sales", 3),
            ("0-2 years of experience", 0),
        ],
    )
    def test_required_years(self, line, years):
        assert required_years(line) == years

    @pytest.mark.parametrize(
        ("line", "months"),
        [
            ("Sept 2021 - Mar 2023", 18),
            ("09/2021 - 03/2023", 18),
            ("2021-09 to 2023-03", 18),
            ("2020.01 - 2022.07", 30),
            ("September, 2021 - March, 2023", 18),
            ("Sep 21 - Mar 23", 18),
        ],
    )
    def test_month_year_formats(self, line, months):
        ((start, end),) = _date_spans(line, TODAY)
        assert end - start == months

    @pytest.mark.parametrize("line", ["May 15, 2020 - June 30, 2022", "for 21 - 23 people"])
    def test_days_and_counts_are_not_two_digit_years(self, line):
        assert all(end <= TODAY.year * 12 + TODAY.month for _, end in _date_spans(line, TODAY))
        assert "2030" not in str(_date_spans(line, TODAY))

    def test_career_break_is_not_a_job(self):
        cv = parse_resume(
            "EXPERIENCE\nHR Manager, Acme (Jan 2018 - Dec 2020)\nCareer Break (Jan 2021 - Dec 2022)\n- Family care\n",
            TODAY,
        )
        assert [role.kind for role in cv.roles] == ["job", "break"]
        assert cv.years == pytest.approx(2.9, abs=0.05)


class TestResumeLayout:
    @pytest.mark.parametrize(("raw", "section"), [("// Experience", "experience"), ("— EDUCATION —", "education")])
    def test_decorated_headings(self, raw, section):
        assert _heading(raw) == section

    def test_role_title_has_no_trailing_tab(self):
        cv = parse_resume("EXPERIENCE\nDevOps Engineer, Blue Yonder\tMar 2019 - Present\n- Ran CI", TODAY)
        assert cv.roles[0].title == "DevOps Engineer, Blue Yonder"

    def test_avatar_initials_are_not_resume_text(self):
        cv = parse_resume("EM\nElena Marchetti\nLead Frontend Engineer\nSKILLS\nReact", TODAY)
        assert cv.units[:2] == ["Elena Marchetti", "Lead Frontend Engineer"]

    @pytest.mark.parametrize(("name", "years"), [("atlas_left_sidebar_mono.pdf", 11.7), ("monolith_serif.pdf", 9.2)])
    def test_decorated_template_years_leave_out_education(self, name, years):
        cv = parse_resume(extract_text(name, (FIXTURES / name).read_bytes()), TODAY)
        assert cv.years == pytest.approx(years, abs=0.1)
        assert all("B." not in role.title for role in cv.roles)
