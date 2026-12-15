"""Resumes and job ads as people write them around the world: one recogniser for dates and headings
(engine/semantic/dates.py and languages.py) behind the years engine, the health checks and the builder's import."""

import zlib
from datetime import date
from pathlib import Path

import pytest

from app import parsing
from app.engine.experience import experience_match
from app.engine.health import resume_health
from app.engine.semantic.dates import find_ranges, month_first
from app.engine.semantic.engine import semantic_scan
from app.engine.semantic.languages import is_english, unread_language
from app.engine.semantic.parse import _heading, parse_jd, parse_resume, required_years, stated_years
from app.parsing import UnreadableFile, extract_text
from app.studio.catalog import years_experience
from app.studio.rules import improve_bullet, improve_summary, parse_resume_text

TODAY = date(2026, 12, 15)
FIXTURES = Path(__file__).parent / "fixtures" / "resumes"


def ranges(line: str) -> list[tuple[str, str]]:
    def ym(month: int) -> str:
        return f"{(month - 1) // 12}-{(month - 1) % 12 + 1:02d}"

    return [(ym(r.start), "now" if r.current else ym(r.end)) for r in find_ranges(line, TODAY)]


def years(jd: str, cv: str) -> dict:
    return experience_match(parse_jd(jd), parse_resume(cv, TODAY), TODAY)


class TestDates:
    @pytest.mark.parametrize(
        "line",
        [
            "Mar 2020 - Jun 2024",
            "15/03/2020 - 30/06/2024",
            "15.03.2020 - 30.06.2024",
            "15-03-2020 to 30-06-2024",
            "03/15/2020 - 06/30/2024",
            "15/03/20 - 30/06/24",
            "2020-03-15 – 2024-06-30",
            "15 Mar 2020 - 30 Jun 2024",
            "1st March 2020 – 30th June 2024",
            "March 15, 2020 - June 30, 2024",
            "Mar-2020 - Jun-2024",
            "Mar 2020 ~ Jun 2024",
            "März 2020 – Juni 2024",
            "mars 2020 – juin 2024",
            "marzo de 2020 a junio de 2024",
            "15 de março de 2020 até 30 de junho de 2024",
            "maart 2020 tot juni 2024",
            "marzo 2020 – giugno 2024",
            "2020年3月～2024年6月",
            "2020年3月15日 - 2024年6月30日",
            "مارس 2020 – يونيو 2024",
            "٠٣/٢٠٢٠ - ٠٦/٢٠٢٤",
        ],
    )
    def test_one_range_however_it_is_written(self, line):
        assert ranges(line) == [("2020-03", "2024-06")]

    @pytest.mark.parametrize(
        "line",
        [
            "Jan 2020 - Present",
            "Jan 2020 - Till Now",
            "Jan 2020 - Ongoing",
            "Jan 2020 to date",
            "from Jan 2020 onwards",
            "Januar 2020 – heute",
            "01/2020 – bis heute",
            "seit 01/2020",
            "janv. 2020 – aujourd'hui",
            "depuis janvier 2020",
            "2020 – à ce jour",
            "ene. 2020 – actualidad",
            "enero 2020 - a la fecha",
            "jan/2020 – atual",
            "2020 - até o momento",
            "2020 – heden",
            "gennaio 2020 – oggi",
            "2020年1月 ～ 現在",
            "2020年1月至今",
            "يناير 2020 – حتى الآن",
        ],
    )
    def test_a_current_job_in_every_language(self, line):
        assert ranges(line) == [("2020-01", "now")]

    @pytest.mark.parametrize(
        ("line", "expected"),
        [
            ("2019-24", [("2019-01", "2024-12")]),
            ("2010-12", [("2010-01", "2012-12")]),
            ("Marketing 2020 - 2022", [("2020-01", "2022-12")]),  # not March
            ("Jan 15 - Mar 20, 2020", []),  # days, not 2015
            ("May 15, 2030 - June 30, 2031", []),
            ("+49 151 23456789", []),
        ],
    )
    def test_short_years_and_look_alikes(self, line, expected):
        assert ranges(line) == expected

    def test_the_document_decides_an_ambiguous_day_and_month(self):
        assert month_first("01/02/2020 - 03/31/2021") and not month_first("01/02/2020 - 31/03/2021")
        cv = "EXPERIENCE\nNurse, A | 07/01/2021 - 08/01/2022\nNurse, B | 01/15/2019 - 06/30/2021\n"
        assert [(r.start % 12, r.end % 12) for r in parse_resume(cv, TODAY).roles] == [(7, 8), (1, 6)]

    def test_back_to_back_years_are_whole_years(self):
        cv = "EXPERIENCE\n" + "\n".join(f"Accountant, Firm {y} | Jan {y} - Dec {y}" for y in (2022, 2021, 2020, 2019))
        block = years("Accountant\nRequirements\n- 4+ years of experience as an accountant", cv)
        assert (block["total_years"], block["verdict"], block["gaps"]) == (4.0, "meets", [])


class TestHeadings:
    @pytest.mark.parametrize(
        ("line", "section"),
        [
            ("Work experience", "experience"),
            ("Professional experience", "experience"),
            ("Employment history", "experience"),
            ("Personal Statement", "summary"),
            ("BERUFSERFAHRUNG", "experience"),
            ("Ausbildung und Qualifikationen", "education"),
            ("Kenntnisse", "skills"),
            ("Expérience professionnelle", "experience"),
            ("Formation", "education"),
            ("COMPÉTENCES", "skills"),
            ("Experiencia laboral", "experience"),
            ("FORMACIÓN", "education"),
            ("EXPERIÊNCIA PROFISSIONAL", "experience"),
            ("Formação Acadêmica", "education"),
            ("Werkervaring", "experience"),
            ("Opleidingen", "education"),
            ("Esperienze lavorative", "experience"),
            ("Istruzione e formazione", "education"),
            ("職務経歴", "experience"),
            ("■学歴", "education"),
            ("工作经历", "experience"),
            ("الخبرة العملية", "experience"),
            ("المهارات", "skills"),
            ("Sprachen", "other"),
        ],
    )
    def test_headings_in_every_language(self, line, section):
        assert _heading(line) == section

    @pytest.mark.parametrize(
        "line", ["relevant work experience", "- Formation", "• Experience", "Erfahrung mit Docker und AWS"]
    )
    def test_sentences_and_bullets_are_not_headings(self, line):
        assert _heading(line) is None

    def test_sentence_case_headings_keep_every_job(self):
        cv = (
            "Education\nBSc Statistics, MIT 2012 - 2016\n{}\nData Analyst, Zalando | Jan 2019 - Present\n- SQL\n"
            "Junior Data Analyst, Siemens | Jan 2017 - Dec 2018\n- Excel\n"
        )
        blocks = [years("Data Analyst\n- 3+ years", cv.format(h)) for h in ("Work Experience", "Work experience")]
        assert blocks[0]["total_years"] == 9.9 and blocks[0] == blocks[1]


CVS = {
    "de": (
        "Max Müller\nBERUFSERFAHRUNG\nBuchhalter, Siemens AG\nApril 2018 – heute\n- Abschlüsse mit DATEV\n"
        "AUSBILDUNG\nKaufmann für Büromanagement | 2015 - 2018\n",
        "Buchhalter (m/w/d)\nAnforderungen:\n- Mindestens 3 Jahre Berufserfahrung als Buchhalter\n- DATEV",
    ),
    "es": (
        "Lucía Martín\nEXPERIENCIA\nEnfermera UCI, Hospital La Paz\nabril de 2018 - Actualidad\n- Cuidados intensivos\n"
        "FORMACIÓN\nGrado en Enfermería, Universidad Complutense | 2013 - 2017\n",
        "Enfermera UCI\nRequisitos:\n- Mínimo 3 años de experiencia en UCI",
    ),
    "pt": (
        "João Silva\nEXPERIÊNCIA PROFISSIONAL\nAnalista Financeiro, Itaú\nabr/2018 – atual\n- Relatórios\n"
        "FORMAÇÃO ACADÊMICA\nBacharelado em Economia, USP | 2013 - 2017\n",
        "Analista Financeiro\nRequisitos:\n- Pelo menos três anos de experiência como analista financeiro",
    ),
}


class TestScans:
    @pytest.mark.parametrize("language", list(CVS))
    def test_the_job_counts_the_degree_does_not_and_the_years_are_checked(self, language):
        cv, jd = CVS[language]
        block = years(jd, cv)
        assert len(block["roles"]) == 1 and block["roles"][0]["end"] == "present"
        assert (block["total_years"], block["relevant_years"]) == (8.7, 8.7)
        assert (block["required_years"], block["verdict"]) == (3, "exceeds")

    def test_the_same_resume_scores_the_same_in_german(self):
        jd = "Backend Engineer\nRequirements\n- 5+ years of experience in backend development\n- Python and Django"
        english = (
            "Jan Koch\nEXPERIENCE\nBackend Engineer, Zalando\nMar 2018 - Present\n- Python and Django services\n"
            "EDUCATION\nBSc, TU München, 2017\nSKILLS\nPython, Django"
        )
        german = (
            english.replace("EXPERIENCE", "BERUFSERFAHRUNG")
            .replace("EDUCATION", "AUSBILDUNG")
            .replace("SKILLS", "KENNTNISSE")
            .replace("Mar 2018 - Present", "März 2018 – heute")
        )
        assert semantic_scan(jd, german, TODAY)["overall"] == semantic_scan(jd, english, TODAY)["overall"]

    @pytest.mark.parametrize(
        "cv",
        [
            "Anna Nowak\nDOŚWIADCZENIE\nKsięgowa, PKN Orlen | 2019 - 2023\n- Raporty dla zarządu oraz analizy\n"
            "- Praca przy budżecie\nWYKSZTAŁCENIE\nSGH | 2014 - 2019\n",
            "Иван Петров\nОПЫТ РАБОТЫ\nБухгалтер, Газпром | 2019 - 2023\nОБРАЗОВАНИЕ\nМГУ | 2014 - 2019\n",
        ],
    )
    def test_an_unsupported_language_is_not_assessed_rather_than_wrong(self, cv):
        """Without the headings a degree reads as a job, so no number is better than a wrong one."""
        metrics = semantic_scan("Accountant\nRequirements\n- 5+ years of experience as an accountant", cv, TODAY)
        block = metrics["experience"]
        assert (block["source"], block["total_years"], block["roles"], block["verdict"]) == ("none", 0, [], None)
        (row,) = metrics["bullets"]
        assert row["ai_status"] == "partial" and "not assessed" in row["reason"]
        assert "no_role_evidence" not in {f["kind"] for f in metrics["credibility"]["flags"]}
        assert next(c for c in resume_health(cv, "")["checks"] if c["id"] == "dates")["status"] == "warn"

    def test_the_dates_check_never_passes_with_no_dated_role(self):
        (check,) = [c for c in resume_health("Jane Roe\nNurse\nSKILLS\nTriage", "")["checks"] if c["id"] == "dates"]
        assert check["status"] == "warn" and "No dated roles" in check["detail"]


class TestYearsAsked:
    @pytest.mark.parametrize(
        ("line", "expected"),
        [
            ("Five years of logistics experience", 5),
            ("At least five (5) years of logistics experience", 5),
            ("A minimum of five years' logistics experience", 5),
            ("Ten or more years of logistics experience", 10),
            ("5-years logistics experience", 5),
            ("Two to four years in sales", 2),
            ("1.5 years of experience", 1),
            ("Mindestens 3 Jahre Berufserfahrung", 3),
            ("3-jährige Berufserfahrung", 3),
            ("Au moins cinq ans d'expérience", 5),
            ("De 3 a 5 años de experiencia", 3),
            ("Mínimo de 4 anos de experiência", 4),
            ("Minimaal 3 jaar werkervaring", 3),
            ("Almeno tre anni di esperienza", 3),
            ("4-year degree in accounting", None),
            ("Two year contract with benefits", None),
            ("Must be 18 years of age", None),
            ("Worked with Java in the last three years", None),
        ],
    )
    def test_required_years(self, line, expected):
        assert required_years(line) == expected

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("Nurse with five years of experience", [5]),
            ("Buchhalter mit 8 Jahren Berufserfahrung", [8]),
            ("Enfermera con 9 años de experiencia", [9]),
            ("Comptable, 6 ans d’expérience", [6]),
            ("Kids aged twelve years", []),
        ],
    )
    def test_stated_years(self, text, expected):
        assert stated_years(text) == expected


class TestRoleLayouts:
    JD = "Marketing Manager\nRequirements:\n- 8+ years of experience in marketing"

    @pytest.mark.parametrize(
        "cv",
        [
            "• Marketing Manager, Careem | Mar 2020 - Present\n- Ran paid search\n"
            "• Marketing Executive, Noon | Mar 2017 - Feb 2020\n- SEO\n",
            "Marketing Manager\nCareem\nMar 2020 - Present\n- Ran paid search\n"
            "Marketing Executive\nNoon\nMar 2017 - Feb 2020\n- SEO\n",
            "Marketing Manager\nCareem\nMar 2020 - Present · 6 yrs 10 mos\n- Ran paid search\n"
            "Marketing Executive\nNoon\nMar 2017 - Feb 2020 (3 years)\n- SEO\n",
        ],
        ids=["bulleted", "stacked", "linkedin"],
    )
    def test_every_layout_keeps_both_jobs_and_their_titles(self, cv):
        block = years(self.JD, "Sara Ali\nEXPERIENCE\n" + cv)
        assert [r["title"] for r in block["roles"]] == ["Marketing Manager, Careem", "Marketing Executive, Noon"]
        assert (block["total_years"], block["relevant_years"], block["verdict"]) == (9.8, 9.8, "meets")

    def test_a_dated_bullet_under_a_role_is_not_another_role(self):
        cv = (
            "EXPERIENCE\nMarketing Manager, Careem | 2018 - Present\n- Brand Relaunch Programme | Jan 2020 - Mar 2021\n"
        )
        assert len(parse_resume(cv, TODAY).roles) == 1

    def test_the_line_above_a_company_first_layout_stays_the_title(self):
        cv = "EXPERIENCE\nCareem\nMarketing Manager\nMar 2020 - Present\n- Ran paid search\n"
        assert [r.title for r in parse_resume(cv, TODAY).roles] == ["Marketing Manager"]


class TestGenericTitles:
    @pytest.mark.parametrize(
        ("jd_title", "role"),
        [
            ("Executive Assistant to the CEO", "Executive Assistant to the Managing Director, Halcyon Bank"),
            ("Senior Consultant", "Consultant, KPMG"),
            ("Sales Executive", "Account Executive, Oracle"),
        ],
    )
    def test_a_title_of_generic_words_matches_itself(self, jd_title, role):
        block = years(
            f"{jd_title}\nRequirements\n- 4+ years of experience\n- SQL reporting",
            f"EXPERIENCE\n{role} | Jan 2020 - Dec 2025\n- Planned travel\n"
            "Barista, Bean Cafe | Jan 2018 - Dec 2019\n- Coffee\n",
        )
        assert [r["relevant"] for r in block["roles"]] == [True, False]
        assert (block["relevant_years"], block["verdict"]) == (6.0, "exceeds")


class TestImport:
    @staticmethod
    def jobs(text: str) -> list[tuple]:
        return [
            (e["role"], e["company"], e["start"], e["end"], e["current"], len(e["bullets"]))
            for e in parse_resume_text(text)["experience"]
        ]

    def test_german(self):
        data = parse_resume_text(
            "Max Müller\nPROFIL\nEntwickler\nBERUFSERFAHRUNG\nBackend Developer, Zalando\nJan. 2021 – heute\n- A\n"
            "Developer, Siemens AG\nMärz 2017 – Dez. 2020\n- B\nAUSBILDUNG\nM.Sc. Informatik, TU München, 2017\n"
        )
        assert [(e["start"], e["end"], e["current"]) for e in data["experience"]] == [
            ("2021-01", "", True),
            ("2017-03", "2020-12", False),
        ]
        assert data["summary"] == "Entwickler" and data["education"][0]["school"] == "TU München"

    @pytest.mark.parametrize(
        "dates",
        [
            ("1 Sep 2023 - 31 Aug 2024", "15 Jan 2022 - 31 Aug 2023"),
            ("2023-09-01 - 2024-08-31", "2022-01-15 - 2023-08-31"),
            ("09/01/2023 - 08/31/2024", "01/15/2022 - 08/31/2023"),
            ("2023年9月 ～ 2024年8月", "2022年1月 ～ 2023年8月"),
        ],
    )
    def test_day_dates_keep_both_jobs(self, dates):
        text = (
            f"Oliver Bennett\nEMPLOYMENT HISTORY\nBackend Developer, Monzo Bank\n{dates[0]}\n- Built APIs\n"
            f"Graduate Developer, Acme Ltd\n{dates[1]}\n- Wrote tests\n"
        )
        assert self.jobs(text) == [
            ("Backend Developer", "Monzo Bank", "2023-09", "2024-08", False, 1),
            ("Graduate Developer", "Acme Ltd", "2022-01", "2023-08", False, 1),
        ]

    def test_till_now_is_a_current_job(self):
        text = "Ravi\nWORK EXPERIENCE\nSenior Engineer, Freshworks\nJun 2021 - Till Now\n- Built APIs\n"
        assert self.jobs(text) == [("Senior Engineer", "Freshworks", "2021-06", "", True, 1)]

    def test_a_place_keeps_its_accents(self):
        text = "João Silva\nEngenheiro\nSão Paulo, SP, Brasil | joao@example.com\nRESUMO\nEngenheiro de software\n"
        assert parse_resume_text(text)["personal"]["location"] == "São Paulo, SP"

    def test_a_year_in_a_sentence_is_not_a_job(self):
        text = "Ravi\nEXPERIENCE\nEngineer, Zoho | 2019 - 2021\n- Built APIs\nBased in Pune since 2004\n"
        assert len(self.jobs(text)) == 1


class TestRulesWriting:
    @pytest.mark.parametrize(
        "bullet",
        [
            "Entwicklung von REST-APIs mit Django für 12 Teams",
            "Desenvolvi microsserviços em Python e FastAPI",
            "Gestion des comptes clients et du reporting",
            "بناء خدمات مصغرة باستخدام Python",
            "Pythonによるマイクロサービス開発",
        ],
    )
    def test_a_bullet_in_another_language_stays_as_written(self, bullet):
        assert not is_english(bullet)
        assert improve_bullet(bullet) == bullet

    @pytest.mark.parametrize(
        "bullet", ["Completed MIT course on ML", "Opened Los Angeles office", "Rebuilt example.com"]
    )
    def test_english_with_foreign_looking_names_is_english(self, bullet):
        assert is_english(bullet) and not unread_language(bullet)

    def test_no_english_summary_for_another_language(self):
        data = {
            "summary": "Erfahrener Entwickler mit Schwerpunkt auf Python.",
            "experience": [{"role": "Entwickler", "start": "2017-03", "bullets": ["Betrieb von Datenbanken auf AWS"]}],
        }
        assert improve_summary(data) == data["summary"]

    @pytest.mark.parametrize(
        ("roles", "expected"),
        [
            ([{"start": "2017-03", "end": "2020-12"}], 3),
            ([{"start": "2010", "end": "2011"}, {"start": "2020-01", "end": "2020-12"}], 3),
            ([{"start": "2015-01", "end": "2018-12"}, {"start": "2016-01", "end": "2018-12"}], 4),
            ([{"start": "", "end": "2018-12"}], 0),
        ],
    )
    def test_years_are_the_time_worked(self, roles, expected):
        assert years_experience({"experience": roles}) == expected


def pdf(content: bytes, width: int = 612, form: bytes | None = None) -> bytes:
    """A one-page PDF from its drawing instructions, optionally with a form named F0 that can draw itself."""
    packed = [zlib.compress(content), *([zlib.compress(form)] if form else [])]
    resources = b"<< /Font << /F1 4 0 R >> " + (b"/XObject << /F0 6 0 R >> " if form else b"") + b">>"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d 792] /Resources %s /Contents 5 0 R >>" % (width, resources),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d /Filter /FlateDecode >>\nstream\n%s\nendstream" % (len(packed[0]), packed[0]),
    ]
    if form:
        head = b"<< /Type /XObject /Subtype /Form /BBox [0 0 612 792] /Resources %s /Length %d /Filter /FlateDecode >>"
        objects.append(head % (resources, len(packed[1])) + b"\nstream\n" + packed[1] + b"\nendstream")
    body = b"%PDF-1.4\n" + b"".join(b"%d 0 obj\n%s\nendobj\n" % (i, o) for i, o in enumerate(objects, start=1))
    return body + b"trailer\n<< /Size %d /Root 1 0 R >>\n%%%%EOF\n" % (len(objects) + 1)


class TestPdf:
    def test_arabic_reads_in_order(self):
        text = extract_text("cv.pdf", (FIXTURES / "arabic_rtl.pdf").read_bytes())
        lines = text.splitlines()
        assert lines[0] == "محمد عبدالله القحطاني"
        assert "+966 50 123 4567" in lines[1] and "الخبرة العملية" in lines
        assert "يناير 2021 – حتى الآن" in lines  # the lam-alef ligature keeps its letters in order
        assert "Python, Django, FastAPI, PostgreSQL, Redis, Docker, Kubernetes, AWS, Kafka," in lines
        assert [r.kind for r in parse_resume(text, TODAY).roles] == ["job", "job"]
        assert parse_resume(text, TODAY).years == pytest.approx(9.75)

    def test_japanese_radicals_become_letters(self):
        text = extract_text("cv.pdf", (FIXTURES / "japanese_radicals.pdf").read_bytes())
        assert text.startswith("山田 太郎") and "2021年1月 〜 現在" in text
        assert not any("⺀" <= c <= "⿟" for c in text)

    def test_a_huge_page_costs_no_more_to_search_than_a_normal_one(self, monkeypatch):
        tried = []
        real = parsing._free_bands
        monkeypatch.setattr(parsing, "_free_bands", lambda *a: tried.append(1) or real(*a))
        words = [{"x0": 10, "x1": 20, "top": y, "bottom": y + 5} for y in range(0, 700, 10)]
        parsing.column_gutter(words, 14_400)
        assert len(tried) <= parsing.COLUMN_MAX_STEPS
        tried.clear()
        parsing.column_gutter(words * 100, 612)
        assert not tried

    @pytest.mark.parametrize(
        "data",
        [
            pdf(b"BT /F1 1 Tf 50 700 Td " + b"(a)Tj " * 500_000 + b"ET"),
            pdf(b"BT /F1 9 Tf (Jane) Tj ET /F0 Do", form=b"BT /F1 9 Tf (Jane) Tj ET /F0 Do /F0 Do"),
            pdf(b"/F0 Do " * 20_000, form=b"BT /F1 9 Tf (Jane Roe, engineer) Tj ET"),
        ],
        ids=["text", "a form that draws itself", "a form drawn many times"],
    )
    def test_a_small_file_that_unpacks_to_minutes_of_work_is_refused(self, data):
        assert len(data) < 10_000
        with pytest.raises(UnreadableFile, match="far more text or drawing"):
            extract_text("cv.pdf", data)

    def test_the_helper_makes_a_readable_pdf(self):
        assert extract_text("cv.pdf", pdf(b"BT /F1 9 Tf 50 700 Td (Jane Roe) Tj ET")) == "Jane Roe"
