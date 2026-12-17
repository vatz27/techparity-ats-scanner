"""Text extraction on real resume files (FR-INPUT-02): PDFs printed from the app's own templates, Word files and the
edge cases people upload. Every score is built on this text, so a role whose dates drift away, a skill glued to its
neighbour or a sidebar spliced into a bullet is a scoring error before any scoring runs.

The fixtures live in tests/fixtures/resumes/ with a <name>.expected.json beside each: the facts the file shows, or the
error a user should get. make_fixtures.mjs (PDFs from the templates, needs a running app) and make_fixtures.py
(everything else) rebuild them.
"""

import io
import json
import logging
import re
from functools import cache
from itertools import pairwise
from pathlib import Path

import pytest
from docx import Document

from app.engine.health import inspect_file
from app.engine.semantic.parse import resume_sections
from app.parsing import OLE_MAGIC, UnreadableFile, _join_hyphen_wraps, extract_text

FIXTURES = Path(__file__).parent / "fixtures" / "resumes"
# A role's dates and company must sit within this many lines of its title: the same line or the next ones.
ROLE_WINDOW = 2
# A line this long that appears twice is a duplicated block, not a repeated short label.
DUPLICATE_MIN_CHARS = 25


def _fixture(expected: Path) -> Path:
    stem = expected.name.removesuffix(".expected.json")
    (found,) = [p for p in FIXTURES.glob(f"{stem}.*") if not p.name.endswith(".json")]
    return found


CASES = {p.name.removesuffix(".expected.json"): p for p in sorted(FIXTURES.glob("*.expected.json"))}
READABLE = [name for name, path in CASES.items() if "error" not in json.loads(path.read_text())]
UNREADABLE = [name for name in CASES if name not in READABLE]


@cache
def facts(name: str) -> dict:
    return json.loads(CASES[name].read_text())


@cache
def text_of(name: str) -> str:
    path = _fixture(CASES[name])
    return extract_text(path.name, path.read_bytes())


def flat(text: str) -> str:
    """Whitespace (line breaks included) collapsed to single spaces."""
    return " ".join(text.split())


def word(term: str) -> re.Pattern:
    return re.compile(rf"(?<![\w+#]){re.escape(term)}(?![\w+#])")


def role_problems(text: str, role: dict) -> list[str]:
    """Why a role's title, company and dates are not read together: [] when some line with the title has the company
    and both dates within ROLE_WINDOW lines (the window is never stretched across another block)."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if word(role["title"]).search(line)]
    if not starts:
        return [f"title {role['title']!r} not found"]
    for i in starts:
        window = flat(" ".join(lines[max(i - 1, 0) : i + ROLE_WINDOW + 1]))
        missing = [part for part in (role["company"], role["start"], role["end"]) if part not in window]
        if not missing:
            return []
    return [f"{role['title']!r}: {', '.join(missing)} not within {ROLE_WINDOW} lines of the title"]


def role_positions(text: str, roles: list[dict]) -> list[int]:
    """Where each role's company is read (companies are unique in a fixture; titles repeat in headlines)."""
    body = flat(text)
    return [body.find(role["company"]) for role in roles]


def glued_words(text: str, vocabulary: set[str]) -> list[str]:
    """Tokens that are two known words run together ("PythonDjango"): a lost space between two text runs."""
    found = []
    for token in set(re.findall(r"[A-Za-z][A-Za-z.+#-]{4,}", text)):
        lower = token.lower().strip(".")
        if lower in vocabulary:
            continue
        if any(lower[:cut] in vocabulary and lower[cut:] in vocabulary for cut in range(2, len(lower) - 1)):
            found.append(token)
    return sorted(found)


def vocabulary(f: dict) -> set[str]:
    parts = [f["name"], *f["skills"], *f["bullets"], *(r["title"] + " " + r["company"] for r in f["roles"])]
    return {w.lower() for part in parts for w in re.findall(r"[A-Za-z][A-Za-z.+#]*", part) if len(w) >= 2}


def fact_check(text: str, f: dict) -> dict[str, bool]:
    """Every fact a fixture's text must keep, with whether it does: the scorecard the tests below assert."""
    body = flat(text)
    results = {f"contact:{key}": f[key] in text for key in ("name", "email", "phone")}
    for role in f["roles"]:
        results[f"role:{role['title']} @ {role['company']}"] = not role_problems(text, role)
    for bullet in f["bullets"]:
        results[f"bullet:{bullet[:40]}"] = body.count(bullet) == 1
    for skill in f["skills"]:
        results[f"skill:{skill}"] = bool(word(skill).search(text))
    lines = [flat(line) for line in text.splitlines()]
    for line in f.get("lines", []):
        results[f"line:{line[:40]}"] = lines.count(line) == 1
    return results


# ---- Readable files ----


@pytest.mark.parametrize("name", READABLE)
class TestReadableFiles:
    def test_contact_details_come_through_exactly(self, name):
        text, f = text_of(name), facts(name)
        for key in ("name", "email", "phone"):
            assert f[key] in text, f"{key} {f[key]!r} not in the text"

    def test_each_role_keeps_its_company_and_dates_together(self, name):
        text = text_of(name)
        problems = [p for role in facts(name)["roles"] for p in role_problems(text, role)]
        assert not problems, "\n".join(problems)

    def test_lines_from_text_boxes_and_headers_are_read_once(self, name):
        lines = [flat(line) for line in text_of(name).splitlines()]
        assert [line for line in facts(name).get("lines", []) if lines.count(line) != 1] == []

    def test_roles_keep_their_order(self, name):
        positions = role_positions(text_of(name), facts(name)["roles"])
        assert all(p >= 0 for p in positions)
        assert positions == sorted(positions)

    def test_bullets_read_whole_once_and_nothing_spliced_in(self, name):
        body = flat(text_of(name))
        broken = [b for b in facts(name)["bullets"] if body.count(b) != 1]
        assert not broken, f"bullets missing, split by other text or repeated: {broken}"

    def test_bullets_keep_their_order(self, name):
        body = flat(text_of(name))
        positions = [body.find(b) for b in facts(name)["bullets"]]
        assert positions == sorted(positions)

    def test_every_skill_is_a_whole_word(self, name):
        text = text_of(name)
        missing = [skill for skill in facts(name)["skills"] if not word(skill).search(text)]
        assert not missing, f"skills missing or glued to a neighbour: {missing}"

    def test_no_words_glued_together(self, name):
        text, f = text_of(name), facts(name)
        assert not [a + b for a, b in pairwise(f["skills"]) if a + b in text]
        assert not glued_words(text, vocabulary(f))

    def test_no_duplicated_blocks(self, name):
        lines = [flat(line) for line in text_of(name).splitlines() if len(flat(line)) >= DUPLICATE_MIN_CHARS]
        repeated = sorted({line for line in lines if lines.count(line) > 1})
        assert not repeated, f"lines read twice: {repeated}"

    def test_the_scan_finds_every_skill(self, name):
        """Extraction errors must not become scoring errors: a skill the file shows is never 'missing'."""
        from app.engine.semantic.engine import semantic_scan

        f = facts(name)
        terms = scan_terms(semantic_scan(f["jd"], text_of(name)))
        # Only skills the JD parser turned into requirements can be scored; it skips a few (see the report), so the
        # check needs most of them, not all.
        asked = [skill for skill in f["skills"] if skill.lower() in terms]
        assert len(asked) >= len(f["skills"]) / 2, f"the JD gave too few skill requirements: {asked}"
        missing = [skill for skill in asked if terms[skill.lower()] == "missing"]
        assert not missing, f"in the file but the scan calls them missing: {missing}"


def scan_terms(metrics: dict) -> dict[str, str]:
    """Each requirement term of a scan, lower-cased, with its status ("exact", "missing", ...)."""
    return {term["name"].lower(): term["status"] for row in metrics["bullets"] for term in row["terms"]}


# ---- Files that can't be read ----


@pytest.mark.parametrize("name", UNREADABLE)
def test_unreadable_files_get_a_clear_error(name):
    path = _fixture(CASES[name])
    with pytest.raises(UnreadableFile, match=re.compile(facts(name)["error"], re.I)):
        extract_text(path.name, path.read_bytes())


def test_the_fixture_set_covers_the_layouts():
    assert len(CASES) >= 12
    layouts = " ".join(facts(name)["layout"] for name in CASES)
    for kind in ("single column", "sidebar", "right rail", "band", "pills", "serif", "table", "text box", "header"):
        assert kind in layouts, kind


def test_fixtures_stay_small():
    for path in FIXTURES.iterdir():
        if path.suffix in (".pdf", ".docx", ".txt", ".md"):
            assert path.stat().st_size < 200 * 1024, path.name


def test_layout_checks_read_the_fixtures():
    """The upload-time layout checks run on every fixture without tripping (None means they gave up)."""
    for name in READABLE:
        path = _fixture(CASES[name])
        assert inspect_file(path.name, path.read_bytes()) is not None, name


# ---- The fixes, one by one ----

TWO_COLUMN = ["aurora_left_sidebar", "atlas_left_sidebar_mono", "meridian_right_rail", "quantum_band_header"]


class TestPdfColumns:
    def test_sidebar_text_stays_out_of_the_main_column(self):
        """Read straight across, Aurora put the sidebar's email between "React, TypeScript" and "and Next.js"."""
        text = text_of("aurora_left_sidebar")
        body = flat(text)
        assert "Led a team of 6 engineers rebuilding the booking flow in React, TypeScript and Next.js" in body
        assert body.index("LANGUAGES") < body.index("SUMMARY")  # the whole sidebar, then the whole main column

    def test_a_right_rail_is_read_after_the_main_column(self):
        body = flat(text_of("meridian_right_rail"))
        assert body.index("Rebuilt the capital expenditure tracker") < body.index("daniel.osei@example.com")

    def test_a_header_band_above_the_columns_comes_first(self):
        lines = text_of("quantum_band_header").splitlines()
        assert lines[0] == "Arjun Venkataraman"
        assert "arjun.venkat@example.com" in lines[2]

    def test_word_spaces_that_line_up_are_not_a_gutter(self):
        """Monolith's centred lines leave a one-space gap at the same x for half the page: not two columns."""
        body = flat(text_of("monolith_serif"))
        assert "Financial Analyst Aug 2017 – Apr 2021" in body

    def test_a_single_column_page_reads_as_before(self):
        lines = text_of("clarity_single_column").splitlines()
        assert lines.index("EXPERIENCE") + 1 == lines.index("Senior Backend Engineer Mar 2021 – Present")

    @pytest.mark.parametrize("name", TWO_COLUMN)
    def test_the_layout_check_sees_two_columns_and_no_table(self, name):
        path = _fixture(CASES[name])
        checks = {c["id"]: c["status"] for c in inspect_file(path.name, path.read_bytes())["checks"]}
        assert checks["columns"] == "warn"
        assert checks["tables"] == "pass"  # the coloured sidebar's edge-to-edge background is not a table

    def test_one_column_templates_stay_one_column(self):
        for name in ("clarity_single_column", "nimbus_single_pills", "monolith_serif"):
            path = _fixture(CASES[name])
            checks = {c["id"]: c["status"] for c in inspect_file(path.name, path.read_bytes())["checks"]}
            assert checks["columns"] == "pass", name

    def test_type3_web_fonts_read_without_log_noise(self, caplog):
        path = _fixture(CASES["quantum_band_header"])
        with caplog.at_level(logging.WARNING):
            extract_text(path.name, path.read_bytes())
        assert not [r for r in caplog.records if r.name.startswith("pdfminer")]


class TestHyphenWraps:
    def test_a_compound_split_after_its_hyphen_is_rejoined(self):
        assert "200 ms end-to-end latency" in flat(text_of("clarity_single_column"))
        assert _join_hyphen_wraps("under 200 ms end-to-\nend latency") == "under 200 ms end-to-end\nlatency"

    def test_a_soft_hyphen_break_joins_the_word(self):
        assert _join_hyphen_wraps("cloud infra\u00ad\nstructure on AWS") == "cloud infrastructure\non AWS"
        assert _join_hyphen_wraps("Kuber\u00adnetes") == "Kubernetes"

    def test_dashes_that_are_not_wraps_stay(self):
        text = "Acme 2019 -\npresent\nSkills: Go -\nlinux\nPython-\nDjango"
        assert _join_hyphen_wraps(text) == text


class TestDocx:
    def test_table_rows_keep_the_dates_on_the_title_line(self):
        lines = text_of("docx_table_layout").splitlines()
        assert "Senior QA Engineer | Jan 2020 – Present" in lines
        assert "QA Analyst | Mar 2016 – Dec 2019" in lines

    def test_tables_are_read_in_document_order(self):
        """They used to be appended after every paragraph, so Experience landed below Education."""
        body = flat(text_of("docx_table_layout"))
        assert body.index("Experience") < body.index("Globex Payments") < body.index("Skills") < body.index("Education")

    def test_every_row_of_a_table_is_read(self):
        """Cells were skipped by id() of python-docx proxies, which Python reuses once a proxy is freed."""
        lines = text_of("docx_table_layout").splitlines()
        rows = [line for line in lines if line.count(" | ") == 2]
        assert rows == ["Selenium | Cypress | Java", "TestNG | Postman | JMeter", "Jira | SQL | Python"]

    def test_merged_cells_are_read_once(self):
        doc = Document()
        table = doc.add_table(rows=2, cols=3)
        merged = table.cell(0, 0).merge(table.cell(0, 2))
        merged.text = "Core skills across the whole team"
        tall = table.cell(1, 0).merge(table.cell(1, 1))
        tall.text = "Python"
        table.cell(1, 2).text = "Go"
        buffer = io.BytesIO()
        doc.save(buffer)
        text = extract_text("cv.docx", buffer.getvalue())
        assert text.count("Core skills across the whole team") == 1
        assert "Python | Go" in text.splitlines()

    def test_a_layout_table_reads_one_column_at_a_time(self):
        doc = Document()
        left, right = doc.add_table(rows=1, cols=2).rows[0].cells
        left.text = "SKILLS"
        for skill in ("Python", "Django", "Redis"):
            left.add_paragraph(skill)
        right.text = "EXPERIENCE"
        right.add_paragraph("Backend Engineer, Acme (2019 - Present)")
        right.add_paragraph("Built the billing API in Django")
        buffer = io.BytesIO()
        doc.save(buffer)
        lines = extract_text("cv.docx", buffer.getvalue()).splitlines()
        assert lines == [
            "SKILLS",
            "Python",
            "Django",
            "Redis",
            "EXPERIENCE",
            "Backend Engineer, Acme (2019 - Present)",
            "Built the billing API in Django",
        ]

    def test_header_and_text_box_are_read_once(self):
        text = text_of("docx_header_textbox")
        assert text.splitlines()[0] == "Hannah Kim"
        assert text.count("Jetpack Compose · React Native") == 1  # the box's VML fallback is not read again
        path = _fixture(CASES["docx_header_textbox"])
        checks = {c["id"]: c["detail"] for c in inspect_file(path.name, path.read_bytes())["checks"]}
        assert checks["text_boxes"].startswith("1 text box found")


class TestFileTypes:
    def test_a_docx_renamed_to_pdf_is_read_as_word(self):
        path = _fixture(CASES["docx_renamed_as"])
        assert inspect_file(path.name, path.read_bytes())["kind"] == "docx"

    def test_a_pdf_renamed_to_docx_is_read_as_pdf(self):
        data = _fixture(CASES["pdf_owner_password_only"]).read_bytes()
        assert "aisha.bello@example.com" in extract_text("cv.docx", data)
        assert inspect_file("cv.docx", data)["kind"] == "pdf"

    def test_an_old_word_doc_gets_a_clear_error(self):
        with pytest.raises(UnreadableFile, match=r"old Word \.doc file"):
            extract_text("cv.pdf", OLE_MAGIC + bytes(512))

    def test_a_pdf_with_only_an_owner_password_opens(self):
        assert "Cloud Security Engineer" in text_of("pdf_owner_password_only")

    def test_markdown_is_read_without_its_syntax(self):
        text = text_of("markdown")
        assert "#" not in text and "**" not in text
        assert {"experience", "education", "skills"} <= set(resume_sections(text.splitlines()))
        assert "Cloud Security Engineer, Fabrikam Bank (May 2022 – Present)" in text.splitlines()
