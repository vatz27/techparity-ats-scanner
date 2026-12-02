"""Resume health (metrics.health): advice only, never a score."""

import io
from dataclasses import replace

from docx import Document

from app.config import settings
from app.engine.health import gutter_columns, inspect_file, jd_title, repeated_edge_lines, resume_health
from app.parsing import extract_text

RESUME = """Priya Raman
Senior .NET Developer | priya.raman@example.com | +91 98765 43210 | Chennai, India | linkedin.com/in/priyaraman

SUMMARY
Full-stack engineer with 7 years building ASP.NET Core APIs and Angular front ends for fintech clients.

EXPERIENCE
Senior Software Engineer, Zentech Solutions
Jan 2021 - Present
- Built ASP.NET Core Web APIs serving 2M requests per day on Azure App Service
- Migrated an AngularJS portal to Angular 15, cutting page load time 40%
- Wrote xUnit and Playwright tests, raising coverage from 35% to 80%
- Led a team of 4 developers through monthly releases
- Responsible for code reviews and sprint planning

Software Engineer, Infobyte Labs
Jun 2017 - Dec 2020
- Developed C# Windows services and SQL Server stored procedures for payroll
- Built Angular dashboards with RxJS and NgRx for 300 internal users
- Automated deployments with Azure DevOps pipelines

EDUCATION
B.E. Computer Science, Anna University, 2017

SKILLS
C#, .NET 6, ASP.NET Core, Entity Framework, Angular, TypeScript, RxJS, SQL Server, Azure, xUnit, Git
"""
JD = "Senior .NET Developer\n" + "We need ASP.NET Core, Angular and Azure experience for our payments platform. " * 2


def by_id(health: dict) -> dict:
    return {c["id"]: c for c in health["checks"]}


class TestTextChecks:
    def test_a_clean_resume_passes_the_text_checks(self):
        checks = by_id(resume_health(RESUME, JD, "Senior .NET Developer"))
        for check_id in ("contact", "headings", "dates", "title_match", "numbers", "buzzwords", "repeated_verbs"):
            assert checks[check_id]["status"] == "pass", checks[check_id]

    def test_one_weak_opener_reads_in_the_singular(self):
        weak = by_id(resume_health(RESUME, JD, "Senior .NET Developer"))["weak_openers"]
        assert weak["status"] == "warn"
        assert weak["detail"].startswith("1 bullet starts with a weak phrase")

    def test_the_employer_is_not_part_of_the_title(self):
        assert jd_title("Senior .NET Developer at Acme", JD) == "Senior .NET Developer"
        assert jd_title("QA Lead - Acme", JD) == "QA Lead"
        assert jd_title("", JD) == "Senior .NET Developer"
        assert resume_health(RESUME, JD, "Senior .NET Developer at Acme")["title_match"]["status"] == "pass"

    def test_a_title_never_held_is_advice_not_a_claim(self):
        title = by_id(resume_health(RESUME, JD, "Data Scientist"))["title_match"]
        assert title["status"] == "fail"
        assert "Never claim a title you haven't held" in title["fix"]

    def test_no_contact_or_headings(self):
        checks = by_id(resume_health("Did some work on things for a while.\n" * 5, JD))
        assert checks["contact"]["status"] == "fail"
        assert checks["headings"]["status"] == "fail"
        assert checks["length"]["status"] == "warn"


class TestFileChecks:
    def test_two_columns_need_a_shared_gutter(self):
        two = [
            w
            for top in range(0, 300, 12)
            for w in ({"top": top, "x0": 50, "x1": 200}, {"top": top, "x0": 320, "x1": 500})
        ]
        one = [{"top": top, "x0": 50, "x1": 500} for top in range(0, 300, 12)]
        assert gutter_columns(two, 600)
        assert not gutter_columns(one, 600)

    def test_header_lines_repeat_on_every_page(self):
        pages = [
            ["Priya Raman | priya@example.com", "Experience", "Page 1"],
            ["Priya Raman | priya@example.com", "More", "Page 2"],
        ]
        assert repeated_edge_lines(pages) == ["priya raman | priya@example.com"]
        assert repeated_edge_lines(pages[:1]) == []

    def test_docx_tables_and_header_are_flagged(self):
        doc = Document()
        doc.sections[0].header.paragraphs[0].text = "Priya Raman, priya@example.com"
        doc.add_paragraph("Experience")
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "C#"
        buffer = io.BytesIO()
        doc.save(buffer)
        found = inspect_file("cv.docx", buffer.getvalue())
        checks = {c["id"]: c["status"] for c in found["checks"]}
        assert found["kind"] == "docx"
        assert checks["tables"] == "warn"
        assert checks["header_footer"] == "warn"
        assert checks["columns"] == "pass"

    def test_education_in_a_docx_table_is_found(self):
        doc = Document()
        for line in ("Priya Raman", "EXPERIENCE", "Engineer, Acme (Jan 2020 - Present)", "SKILLS", "C#, SQL"):
            doc.add_paragraph(line)
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "EDUCATION"
        table.cell(1, 0).text = "B.E. Computer Science"
        buffer = io.BytesIO()
        doc.save(buffer)
        text = extract_text("cv.docx", buffer.getvalue())
        file_check = inspect_file("cv.docx", buffer.getvalue())
        assert by_id(resume_health(text, JD, "", file_check))["headings"]["status"] == "pass"

    def test_a_heading_lost_in_a_table_is_a_parse_warning_not_a_claim(self):
        tables = {"id": "tables", "group": "parse", "label": "Tables", "status": "warn", "detail": "", "fix": ""}
        text = RESUME.replace("EDUCATION\n", "")
        headings = by_id(resume_health(text, JD, "", {"kind": "docx", "checks": [tables]}))["headings"]
        assert headings["status"] == "warn"
        assert "Could not read a heading for: Education" in headings["detail"]
        assert "tables or text boxes" in headings["detail"]
        assert by_id(resume_health(text, JD))["headings"]["detail"] == "Not found: Education."

    def test_check_marks_and_arrows_as_bullets_are_fine(self):
        assert inspect_file("cv.txt", "✓ Built 40 APIs\n➢ Cut costs 30%".encode())["checks"][0]["status"] == "pass"
        assert inspect_file("cv.txt", "✉ priya@example.com".encode())["checks"][0]["status"] == "warn"

    def test_an_unreadable_file_is_skipped(self):
        assert inspect_file("cv.pdf", b"not a pdf") is None
        assert inspect_file("cv.txt", RESUME.encode())["kind"] == "txt"


class TestApi:
    def create(self, client, headers, monkeypatch, file_check: dict | None):
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        body = {"title": "Senior .NET Developer", "jd_text": JD, "resume_text": RESUME, "file_check": file_check}
        return client.post("/api/audits", json=body, headers=headers)

    def layout(self, check_id: str = "tables") -> dict:
        return {"id": check_id, "group": "parse", "label": "Tables", "status": "warn", "detail": "1 table", "fix": ""}

    def test_file_check_is_kept_on_later_versions_and_counts_only_in_the_ats_format_part(
        self, client, user_headers, monkeypatch
    ):
        response = self.create(
            client, user_headers, monkeypatch, {"kind": "docx", "pages": 1, "checks": [self.layout()]}
        )
        assert response.status_code == 201, response.text
        audit = response.json()
        first = audit["versions"][0]["metrics"]
        assert first["health"]["file_checked"] is True
        assert by_id(first["health"])["tables"]["status"] == "warn"
        rescanned = client.post(f"/api/audits/{audit['id']}/rescan", headers=user_headers).json()["versions"][-1]
        assert by_id(rescanned["metrics"]["health"])["tables"]["status"] == "warn"
        without = self.create(client, user_headers, monkeypatch, None).json()["versions"][0]["metrics"]
        assert without["health"]["file_checked"] is False
        # A table an ATS may misread lowers the ATS view's format part, and nothing a recruiter credits.
        part = {p["id"]: p for p in first["ats"]["parts"]}["format"]
        assert part["score"] < {p["id"]: p for p in without["ats"]["parts"]}["format"]["score"]
        assert "Tables" in part["detail"]
        assert without["views"]["recruiter"] == first["views"]["recruiter"]
        assert without["views"]["ats"] >= first["views"]["ats"]

    def test_only_known_layout_checks_are_accepted(self, client, user_headers, monkeypatch):
        for checks in ([self.layout("contact")], [self.layout(), self.layout()]):
            response = self.create(client, user_headers, monkeypatch, {"kind": "pdf", "pages": 1, "checks": checks})
            assert response.status_code == 422, checks
