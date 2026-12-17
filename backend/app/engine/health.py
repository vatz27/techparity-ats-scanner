"""Resume health: rule-based layout, title and bullet advice. Its job-title and parse checks are the title and
format parts of the ATS view (engine/ats.py); the bullet advice never changes a score.

Three groups of checks, each {id, group, label, status, detail, fix}:
- parse: what an ATS may lose. Layout checks need the uploaded file (`inspect_file`, run at upload); contact
  details, headings, dates and length are read from the text on every scan.
- title: the job's title against the resume's headline and role titles.
- bullets: numbers, weak openers, buzzwords, repeated verbs and length, for bullets in work and project sections.
"""

import io
import re
import zipfile
from collections import Counter

from app.engine.semantic.languages import unread_language
from app.engine.semantic.parse import LINK_WORD, WORK_SECTIONS, _heading, parse_resume, resume_sections
from app.parsing import TEXT_BOXES, WORD_BULLETS, column_gutter, file_kind

# Similarity by local embeddings above which two titles are "close" (warn) rather than different (fail).
TITLE_SIMILAR = 0.82
# Part marks for a title in other words, by similarity: none at TITLE_UNLIKE (a nurse for an engineer's job), the most
# at TITLE_ALIKE. Only the job's own words score 100, since a keyword ATS looks for them.
TITLE_UNLIKE, TITLE_ALIKE, TITLE_MOST = 0.55, 0.85, 80
# Below this a title is called different, not related.
TITLE_RELATED = 20
MIN_BULLET_WORDS, MAX_BULLET_WORDS = 5, 35
NUMBERS_PASS = 0.4
REPEATED_VERB = 3
MIN_WORDS, MAX_WORDS = 150, 1200
MAX_PAGES = 2
SMALL_FONT_PT = 9.0
SMALL_FONT_SHARE = 0.1
IMAGE_ONLY_WORDS = 50
MAX_EXAMPLES = 8
# Column detection: a vertical gutter at the same x on this share of a page's lines.
GUTTER_MIN_GAP = 0.06
GUTTER_LINE_SHARE = 0.35
GUTTER_MIN_LINES = 8
EDGE_LINES = 2
# A "table" this share of the page wide and tall is a coloured background (a sidebar or band printed edge to edge).
BACKGROUND_TABLE_SHARE = 0.9
# Looking for tables compares every line on a page with every other: a page with more than this is artwork.
MAX_TABLE_EDGES = 2000

_EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,253}\.[\w.-]+")
_PHONE = re.compile(r"(?<![\d-])\+?\(?\d[\d ().-]{7,}\d(?![\d-])")
MIN_PHONE_DIGITS, MAX_PHONE_DIGITS = 10, 15
_PROFILE = re.compile(r"linkedin\.com|github\.com|gitlab\.com", re.I)
# A contact-line segment such as "Pune, India" or "Austin, TX", or "Remote".
_LOCATION = re.compile(r"^(?:[A-Z][a-z]+(?: [A-Z][a-z]+){0,2}, [A-Z][A-Za-z]+(?: [A-Z][a-z]+)?|Remote)$")
_CONTACT_SEPARATORS = re.compile(r"\s*[|•·;]\s*|\s{3,}")
# "Page 1", "Page 1 of 2", "- 1 -" once digits are "#": page numbers are harmless in a footer.
_PAGE_NUMBER = re.compile(r"[\W_]*(?:page\s*)?#(?:\s*(?:of|/)\s*#)?[\W_]*")
_YEAR = re.compile(r"\b(?:19[5-9]\d|20\d\d)\b")
# Bullet markers, including the check marks and arrows Word offers as bullets; as markers they are fine for an ATS.
_BULLET_GLYPHS = "✓✔➢➤►❖◆◇" + WORD_BULLETS
_BULLET = re.compile(rf"^\s*(?:[-*•▪◦·‣●○■□{_BULLET_GLYPHS}]|\d{{1,2}}[.)])\s+")
_GLYPH_MARKER = re.compile(rf"^\s*[{_BULLET_GLYPHS}]\s", re.M)
_WEAK = re.compile(r"^(responsible for|worked on|helped|assisted|involved in|tasked with|duties included)\b", re.I)
_BUZZWORDS = re.compile(
    r"\b(team player|hard[- ]working|results[- ]driven|synergy|synergies|go[- ]getter|detail[- ]oriented|"
    r"self[- ]starter|think outside the box|dynamic|passionate|motivated|best of breed|value add)\b",
    re.I,
)
_NUMBER = re.compile(r"\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|dozens?|hundreds?|thousands?)\b", re.I)
# Private-use glyphs (icon fonts), dingbats, emoji and the replacement character: ATS often drop or garble them.
_ICONS = re.compile("[-✀-➿\U0001f300-\U0001faff�]")
_TITLE_ABBREVIATIONS = {"sr": "senior", "jr": "junior", "eng": "engineer", "dev": "developer", "mgr": "manager"}
_SENIORITY = {"senior", "junior", "lead", "principal", "staff", "associate", "i", "ii", "iii", "iv"}
_REQUIRED_SECTIONS = {"experience": "Experience", "education": "Education", "skills": "Skills"}


def check(check_id: str, group: str, label: str, status: str, detail: str, fix: str = "") -> dict:
    return {"id": check_id, "group": group, "label": label, "status": status, "detail": detail, "fix": fix}


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'s' if count != 1 else ''}"


# ---- File layout (at upload) ----


def gutter_columns(words: list[dict], page_width: float) -> bool:
    """True when many lines of a page share a wide gap at the same x: a two-column layout an ATS reads across."""
    lines: dict[int, list[dict]] = {}
    for word in words:
        lines.setdefault(round(word["top"] / 3), []).append(word)
    gutters = Counter()
    for line in lines.values():
        line.sort(key=lambda w: w["x0"])
        for left, right in zip(line, line[1:], strict=False):
            if right["x0"] - left["x1"] > GUTTER_MIN_GAP * page_width:
                gutters[round(10 * left["x1"] / page_width)] += 1
                break
    if len(lines) < GUTTER_MIN_LINES or not gutters:
        return False
    bucket, count = gutters.most_common(1)[0]
    return 2 <= bucket <= 7 and count >= GUTTER_LINE_SHARE * len(lines)


def repeated_edge_lines(pages: list[list[str]]) -> list[str]:
    """Lines at the top or bottom of every page (page numbers ignored): header or footer text."""
    if len(pages) < 2:
        return []

    def edges(lines: list[str]) -> set[str]:
        kept = [re.sub(r"\d+", "#", line).strip().lower() for line in lines if line.strip()]
        edge = [*kept[:EDGE_LINES], *kept[-EDGE_LINES:]]
        return {line for line in edge if re.search(r"[a-z]{3}", line) and not _PAGE_NUMBER.fullmatch(line)}

    common = set.intersection(*(edges(lines) for lines in pages))
    return sorted(common)


def small_font_share(sizes: list[tuple[float, int]]) -> float:
    """Share of characters set below SMALL_FONT_PT, from (size in points, character count) pairs."""
    total = sum(chars for _, chars in sizes)
    return sum(chars for size, chars in sizes if size < SMALL_FONT_PT) / total if total else 0.0


def _icon_check(text: str) -> dict:
    icons = _ICONS.findall(_GLYPH_MARKER.sub(" ", text.replace("\uf020", " ")))
    if icons:
        return check(
            "icons",
            "parse",
            "Symbols and icons",
            "warn",
            f"{_plural(len(icons), 'icon character')} found ({' '.join(sorted(set(icons))[:5])}).",
            "Replace icons with plain words, e.g. 'Email:' and 'Phone:' instead of envelope and phone symbols.",
        )
    return check("icons", "parse", "Symbols and icons", "pass", "No icon characters.")


def _tables_check(count: int) -> dict:
    if count:
        return check(
            "tables",
            "parse",
            "Tables",
            "warn",
            f"{_plural(count, 'table')} found. Some ATS read table cells out of order or skip them.",
            "Move key content (skills, roles, dates) out of tables into plain lines.",
        )
    return check("tables", "parse", "Tables", "pass", "No tables.")


def _columns_check(multi: bool) -> dict:
    if multi:
        return check(
            "columns",
            "parse",
            "Columns",
            "warn",
            "The layout looks like two columns. Many ATS read straight across, mixing the columns together.",
            "Use one column: put sidebar content (skills, contact) above or below the main section.",
        )
    return check("columns", "parse", "Columns", "pass", "One column.")


def _images_check(images: int, words: int, pages: int) -> dict:
    if images and words < IMAGE_ONLY_WORDS * max(pages, 1):
        return check(
            "images",
            "parse",
            "Images",
            "fail",
            f"{_plural(images, 'image')} and very little text: the text may be part of an image, which ATS can't read.",
            "Export the resume as a text PDF or DOCX so the words can be selected.",
        )
    if images:
        return check(
            "images",
            "parse",
            "Images",
            "warn",
            f"{_plural(images, 'image')} found. ATS ignore images, so any text inside one is lost.",
            "Keep text out of images, logos and charts.",
        )
    return check("images", "parse", "Images", "pass", "No images.")


def _header_footer_check(texts: list[str]) -> dict:
    if texts:
        shown = "; ".join(f"'{t[:60]}'" for t in texts[:3])
        return check(
            "header_footer",
            "parse",
            "Header and footer",
            "warn",
            f"Text in the page header or footer: {shown}. Many ATS skip headers and footers.",
            "Move contact details and anything important into the main body.",
        )
    return check("header_footer", "parse", "Header and footer", "pass", "No header or footer text.")


def _small_font_check(share: float) -> dict:
    if share > SMALL_FONT_SHARE:
        return check(
            "small_font",
            "parse",
            "Font size",
            "warn",
            f"{round(100 * share)}% of the text is smaller than {SMALL_FONT_PT:g} pt.",
            f"Use at least {SMALL_FONT_PT:g}-10 pt for body text so parsers and people can read it.",
        )
    return check("small_font", "parse", "Font size", "pass", "Text is a readable size.")


def _pages_check(pages: int | None) -> list[dict]:
    if pages is None:
        return []
    if pages > MAX_PAGES:
        return [
            check(
                "pages",
                "parse",
                "Page count",
                "warn",
                f"{pages} pages. Most recruiters expect one or two.",
                "Cut older or less relevant roles to a line each.",
            )
        ]
    return [check("pages", "parse", "Page count", "pass", f"{_plural(pages, 'page')}.")]


def _tables_on(page) -> int:
    """Tables of at least 2x2 cells, not counting page-sized backgrounds."""
    if len(page.edges) > MAX_TABLE_EDGES:
        return 0
    return sum(
        len(t.rows) >= 2
        and len(t.rows[0].cells) >= 2
        and not (
            t.bbox[2] - t.bbox[0] >= BACKGROUND_TABLE_SHARE * page.width
            and t.bbox[3] - t.bbox[1] >= BACKGROUND_TABLE_SHARE * page.height
        )
        for t in page.find_tables()
    )


def _inspect_pdf(data: bytes) -> dict:
    import pdfplumber

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        tables = images = words_total = 0
        multi = False
        sizes: list[tuple[float, int]] = []
        page_lines: list[list[str]] = []
        text = []
        for page in pdf.pages:
            words = page.extract_words(extra_attrs=["size"])
            words_total += len(words)
            sizes.extend((w["size"], len(w["text"])) for w in words)
            # Lines split by one wide gap, or a sidebar whose lines don't line up with the main column's.
            multi = multi or gutter_columns(words, page.width) or column_gutter(words, page.width) is not None
            tables += _tables_on(page)
            images += len(page.images)
            page_text = page.extract_text() or ""
            page_lines.append(page_text.splitlines())
            text.append(page_text)
        pages = len(pdf.pages)
    checks = [
        _tables_check(tables),
        _columns_check(multi),
        _images_check(images, words_total, pages),
        _header_footer_check(repeated_edge_lines(page_lines)),
        _icon_check("\n".join(text)),
        _small_font_check(small_font_share(sizes)),
        *_pages_check(pages),
    ]
    return {"kind": "pdf", "pages": pages, "checks": checks}


def _docx_pages(archive: zipfile.ZipFile) -> int | None:
    try:
        found = re.search(rb"<Pages>(\d+)</Pages>", archive.read("docProps/app.xml"))
    except KeyError:
        return None
    return int(found[1]) if found else None


def _docx_header_footer(doc) -> list[str]:
    texts = []
    for section in doc.sections:
        for part in (section.header, section.footer):
            if not part.is_linked_to_previous or section is doc.sections[0]:
                texts.extend(p.text.strip() for p in part.paragraphs if p.text.strip())
    return list(dict.fromkeys(texts))


def _docx_sizes(doc) -> list[tuple[float, int]]:
    default = doc.styles["Normal"].font.size
    sizes = []
    for paragraph in doc.paragraphs:
        for run in paragraph.runs:
            size = run.font.size or paragraph.style.font.size or default
            if size is not None and run.text.strip():
                sizes.append((size.pt, len(run.text.strip())))
    return sizes


def _text_box_check(count: int) -> dict:
    if count:
        return check(
            "text_boxes",
            "parse",
            "Text boxes",
            "fail",
            f"{count} text box{'es' if count != 1 else ''} found. Many ATS skip text boxes, so their text is lost.",
            "Move the text out of text boxes into normal paragraphs.",
        )
    return check("text_boxes", "parse", "Text boxes", "pass", "No text boxes.")


def _inspect_docx(data: bytes) -> dict:
    from docx import Document

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        body = archive.read("word/document.xml")
        pages = _docx_pages(archive)
        images = sum(name.startswith("word/media/") for name in archive.namelist())
    doc = Document(io.BytesIO(data))
    text = "\n".join(p.text for p in doc.paragraphs)
    text_boxes = len(TEXT_BOXES(doc.element))  # Word saves each box twice (shape and VML fallback): count it once
    multi = bool(re.search(rb'<w:cols [^>]*w:num="([2-9])"', body))
    checks = [
        _tables_check(len(doc.tables)),
        _columns_check(multi),
        _text_box_check(text_boxes),
        _images_check(images, len(text.split()), pages or 1),
        _header_footer_check(_docx_header_footer(doc)),
        _icon_check(text),
        _small_font_check(small_font_share(_docx_sizes(doc))),
        *_pages_check(pages),
    ]
    return {"kind": "docx", "pages": pages, "checks": checks}


def inspect_file(filename: str, data: bytes) -> dict | None:
    """Layout checks for an uploaded resume; None when the file can't be inspected. Text files have no layout."""
    try:
        suffix = file_kind(filename, data)  # a renamed file is inspected as what it really is
        if suffix in (".txt", ".md"):
            return {"kind": "txt", "pages": None, "checks": [_icon_check(data.decode("utf-8-sig", "replace"))]}
        if suffix == ".pdf":
            return _inspect_pdf(data)
        if suffix == ".docx":
            return _inspect_docx(data)
    # The text was already extracted, so a layout check that trips on an odd file is skipped, not an error.
    except Exception:
        return None
    return None


# ---- Text checks (every scan) ----


def _has_phone(text: str) -> bool:
    for found in _PHONE.finditer(_EMAIL.sub(" ", text)):
        digits = sum(ch.isdigit() for ch in found[0])
        if MIN_PHONE_DIGITS <= digits <= MAX_PHONE_DIGITS or (
            found[0].startswith("+") and digits > MIN_PHONE_DIGITS - 3
        ):
            return True
    return False


def _contact_lines(lines: list[str], sections: list[str]) -> list[str]:
    """Lines above the first heading, where contact details belong (the first 8 lines if there is no heading)."""
    top = [line for line, section in zip(lines, sections, strict=True) if section == "other"][:8]
    return top or lines[:8]


def _contact_check(lines: list[str], sections: list[str]) -> dict:
    text = "\n".join(lines)
    segments = [part.strip() for line in _contact_lines(lines, sections) for part in _CONTACT_SEPARATORS.split(line)]
    found = {
        "email": bool(_EMAIL.search(text)),
        "phone": _has_phone(text),
        "LinkedIn/GitHub": bool(_PROFILE.search(text)),
        "location": any(_LOCATION.match(part) for part in segments),
    }
    have = [name for name, ok in found.items() if ok]
    lacking = [name for name, ok in found.items() if not ok]
    detail = f"Found: {', '.join(have) or 'none'}." + (f" Not found: {', '.join(lacking)}." if lacking else "")
    core = sum(found[name] for name in ("email", "phone"))
    status = "pass" if core == 2 else "warn" if core == 1 else "fail"
    fix = "Put your email, phone, city and LinkedIn on plain lines at the top." if lacking else ""
    return check("contact", "parse", "Contact details", status, detail, fix)


def _table_sections(lines: list[str]) -> set[str]:
    """Sections whose heading sits in a table cell: a DOCX table is read row by row as "EDUCATION | B.E. ..."."""
    return {resume_sections([cell.strip()])[0] for line in lines if "|" in line for cell in line.split("|")}


def _hidden_layout(file_check: dict | None) -> bool:
    """Whether the uploaded file has tables or text boxes, where an ATS (and this parser) may lose a section."""
    return any(
        c["id"] in ("tables", "text_boxes") and c["status"] != "pass" for c in (file_check or {}).get("checks", [])
    )


def _headings_check(sections: list[str], lines: list[str], file_check: dict | None = None) -> dict:
    present = set(sections) | _table_sections(lines)
    missing = [label for key, label in _REQUIRED_SECTIONS.items() if key not in present]
    if missing and _hidden_layout(file_check):
        # The section may well be there, in a part of the file the text extraction could not read in order.
        return check(
            "headings",
            "parse",
            "Section headings",
            "warn",
            f"Could not read a heading for: {', '.join(missing)}. Your file has tables or text boxes, and an ATS may "
            "skip what is inside them.",
            f"If your {missing[0]} section is in a table or text box, move it to plain lines under its own heading.",
        )
    if len(missing) == len(_REQUIRED_SECTIONS):
        return check(
            "headings",
            "parse",
            "Section headings",
            "fail",
            "No standard section headings found (Experience, Education, Skills).",
            "Use plain headings on their own line: Experience, Education, Skills.",
        )
    if missing:
        return check(
            "headings",
            "parse",
            "Section headings",
            "warn",
            f"Not found: {', '.join(missing)}.",
            f"Add a plain '{missing[0]}' heading on its own line if you have that content.",
        )
    return check("headings", "parse", "Section headings", "pass", "Experience, Education and Skills headings found.")


def _dates_check(lines: list[str], sections: list[str], role_lines: set[int]) -> dict:
    unread = [
        index
        for index, (line, section) in enumerate(zip(lines, sections, strict=True))
        if section in WORK_SECTIONS
        and index not in role_lines
        and index + 1 not in role_lines  # a company's own dates, right above the roles held there
        and _YEAR.search(line)
        and not _BULLET.match(line)
        and len(line.split()) <= 12
    ]
    has_work = any(section in WORK_SECTIONS for section in sections)
    if unread_language("\n".join(lines)):
        return check(
            "dates",
            "parse",
            "Dates",
            "warn",
            "This resume's language isn't supported yet, so its dates and years of experience can't be checked.",
            "Upload an English version to have your years counted.",
        )
    if has_work and not role_lines:
        return check(
            "dates",
            "parse",
            "Dates",
            "fail",
            "No dated roles could be read, so years of experience can't be counted.",
            "Give each role a date range on its title line, e.g. 'Jan 2020 - Present'.",
        )
    if unread:
        return check(
            "dates",
            "parse",
            "Dates",
            "warn",
            f"{_plural(len(unread), 'date')} not read as a role's dates, e.g. line {unread[0] + 1}: "
            f"'{lines[unread[0]].strip()[:60]}'.",
            "Write dates as 'Mon YYYY - Mon YYYY' or 'YYYY - Present' on the role's line.",
        )
    if not role_lines:
        return check(
            "dates",
            "parse",
            "Dates",
            "warn",
            "No dated roles were read, so years of experience can't be counted.",
            "Put your roles under an 'Experience' heading, each with a date range, e.g. 'Jan 2020 - Present'.",
        )
    return check("dates", "parse", "Dates", "pass", f"{_plural(len(role_lines), 'dated role')} read.")


def _length_check(words: int) -> dict:
    if words < MIN_WORDS:
        return check(
            "length",
            "parse",
            "Length",
            "warn",
            f"{_plural(words, 'word')}: short for a resume.",
            "Add what you did and achieved in each role.",
        )
    if words > MAX_WORDS:
        return check(
            "length",
            "parse",
            "Length",
            "warn",
            f"{words} words: longer than most recruiters read.",
            "Trim older roles and repeated points.",
        )
    return check("length", "parse", "Length", "pass", f"{words} words.")


# ---- Title ----


def _title_tokens(title: str) -> list[str]:
    words = re.findall(r"[a-z0-9+#.]+", title.lower().replace("/", " "))
    return [_TITLE_ABBREVIATIONS.get(w.strip("."), w.strip(".")) for w in words if w.strip(".")]


def _near(jd_title: str, candidate: str) -> bool:
    jd, cv = _title_tokens(jd_title), _title_tokens(candidate)
    core_jd, core_cv = set(jd) - _SENIORITY, set(cv) - _SENIORITY
    if not core_jd or not core_cv:
        return False
    joined_jd, joined_cv = " ".join(jd), " ".join(cv)
    return core_jd == core_cv or f" {joined_jd} " in f" {joined_cv} " or core_jd <= core_cv


def _similarity(jd_title: str, candidates: list[str]) -> list[float]:
    try:
        from app.engine.semantic.embedder import embed

        vectors = embed([jd_title, *candidates])
    # No local model (first run offline, ONNX error): without it a title is simply not called similar.
    except Exception:
        return [0.0] * len(candidates)
    return [float(vectors[0] @ vector) for vector in vectors[1:]]


def _headline(units: list[str]) -> str:
    """The resume's role line: the first short line after the name, without contact details after a separator."""
    for unit in units[1:4]:
        first = _CONTACT_SEPARATORS.split(unit)[0].strip()
        if LINK_WORD.fullmatch(first) or _heading(unit):
            continue
        if first and len(first.split()) <= 8 and not any(ch.isdigit() for ch in first) and not _EMAIL.search(first):
            return first
    return ""


# "Developer (Intern) - Acme Labs": an undated role's line still has its company.
_COMPANY_AFTER = re.compile(r"\s+[-–—|]\s+")


def title_match(jd_title: str, headline: str, role_titles: list[str]) -> dict:
    candidates = list(dict.fromkeys(t for t in [headline, *role_titles] if t))
    near = next((c for c in candidates if _near(jd_title, c)), None)
    if near:
        return {"jd_title": jd_title, "resume_title": near, "status": "pass", "score": 100}
    if not candidates:
        return {"jd_title": jd_title, "resume_title": "", "status": "fail", "score": 0}
    likeness, best = max(zip(_similarity(jd_title, candidates), candidates, strict=True), key=lambda pair: pair[0])
    score = round(TITLE_MOST * min(1.0, max(0.0, (likeness - TITLE_UNLIKE) / (TITLE_ALIKE - TITLE_UNLIKE))))
    if likeness >= TITLE_SIMILAR:
        return {"jd_title": jd_title, "resume_title": best, "status": "warn", "score": score}
    closest = best if likeness else headline or role_titles[0]
    return {"jd_title": jd_title, "resume_title": closest, "status": "fail", "score": score}


def _title_check(match: dict) -> dict:
    jd, cv = match["jd_title"], match["resume_title"]
    if match["status"] == "pass":
        detail = f"'{cv}' matches the job's title '{jd}'."
        return {**check("title_match", "title", "Job title match", "pass", detail), "score": match["score"]}
    fix = (
        f"If it describes your role, use the job's exact title '{jd}' in your headline. "
        "Never claim a title you haven't held: keep role titles as they were."
    )
    if match["status"] == "warn":
        detail = f"'{cv}' is close to the job's title '{jd}' but not the same words, which a keyword ATS may miss."
    elif match["score"] >= TITLE_RELATED:
        detail = f"'{cv}' is related to the job's title '{jd}', so it gets part marks."
    else:
        detail = f"The job's title '{jd}' isn't in your headline or role titles" + (
            f" (closest: '{cv}')." if cv else "."
        )
    found = check("title_match", "title", "Job title match", match["status"], detail, fix)
    return {**found, "score": match["score"]}


# ---- Bullets ----


def _bullet_lines(lines: list[str], sections: list[str], skip: set[int]) -> list[tuple[int, str]]:
    work = [
        (i, line) for i, line in enumerate(lines) if sections[i] in WORK_SECTIONS and i not in skip and line.strip()
    ]
    marked = [(i, _BULLET.sub("", line).strip()) for i, line in work if _BULLET.match(line)]
    if marked:
        return marked
    # No bullet markers: sentences in work sections stand in for bullets.
    return [(i, line.strip()) for i, line in work if len(line.split()) >= MIN_BULLET_WORDS + 1]


def _example(index: int, text: str, issue: str) -> dict:
    return {"line": index, "text": text[:160], "issue": issue}


def _bullet_issues(bullets: list[tuple[int, str]]) -> tuple[list[dict], dict]:
    weak, buzz, long_short = [], [], []
    for index, text in bullets:
        if _WEAK.match(text):
            weak.append(_example(index, text, f"Starts with '{_WEAK.match(text)[1]}': lead with what you did"))
        if found := _BUZZWORDS.search(text):
            buzz.append(_example(index, text, f"Buzzword '{found[1]}': show it with an example instead"))
        words = len(text.split())
        if words > MAX_BULLET_WORDS or words < MIN_BULLET_WORDS:
            advice = "split it" if words > MAX_BULLET_WORDS else "say what you did and the result"
            issue = f"{_plural(words, 'word')}: {advice}"
            long_short.append(_example(index, text, issue))
    return [*weak, *buzz, *long_short], {"weak": weak, "buzz": buzz, "length": long_short}


def _repeated_verbs(bullets: list[tuple[int, str]]) -> list[tuple[str, int]]:
    first = Counter(m[0].lower() for _, text in bullets if (m := re.match(r"[A-Za-z]+", text)))
    return [(verb, count) for verb, count in first.most_common() if count >= REPEATED_VERB]


def _bullet_checks(bullets: list[tuple[int, str]]) -> tuple[list[dict], dict]:
    with_numbers = sum(bool(_NUMBER.search(text)) for _, text in bullets)
    examples, issues = _bullet_issues(bullets)
    summary = {"total": len(bullets), "with_numbers": with_numbers, "examples": examples[:MAX_EXAMPLES]}
    if not bullets:
        note = check(
            "numbers",
            "bullets",
            "Numbers",
            "warn",
            "No bullets found under Experience or Projects.",
            "List what you did in each role as short bullets.",
        )
        return [note], summary
    share = with_numbers / len(bullets)
    numbers_status = "pass" if share >= NUMBERS_PASS else "warn"
    checks = [
        check(
            "numbers",
            "bullets",
            "Numbers",
            numbers_status,
            f"{with_numbers} of {_plural(len(bullets), 'bullet')} ({round(100 * share)}%) include a number.",
            ""
            if numbers_status == "pass"
            else "Add a real number where you have one: users, %, time saved, team size.",
        ),
        _issue_check(
            "weak_openers",
            "Weak openers",
            issues["weak"],
            ("starts with a weak phrase", "start with a weak phrase"),
            "Start with a verb that says what you did: Built, Led, Cut, Shipped.",
        ),
        _issue_check(
            "buzzwords",
            "Buzzwords",
            issues["buzz"],
            ("uses a buzzword", "use a buzzword"),
            "Replace the buzzword with what you did that shows it.",
        ),
        _issue_check(
            "bullet_length",
            "Bullet length",
            issues["length"],
            (
                f"is over {MAX_BULLET_WORDS} or under {MIN_BULLET_WORDS} words",
                f"are over {MAX_BULLET_WORDS} or under {MIN_BULLET_WORDS} words",
            ),
            "Keep bullets to one or two lines: action, what, result.",
        ),
    ]
    repeated = _repeated_verbs(bullets)
    if repeated:
        shown = ", ".join(f"'{verb}' x{count}" for verb, count in repeated[:3])
        checks.append(
            check(
                "repeated_verbs",
                "bullets",
                "Repeated verbs",
                "warn",
                f"Same opening verb: {shown}.",
                "Vary the verbs so each bullet reads as a different achievement.",
            )
        )
    else:
        checks.append(check("repeated_verbs", "bullets", "Repeated verbs", "pass", "Opening verbs vary."))
    return checks, summary


def _issue_check(check_id: str, label: str, found: list[dict], what: tuple[str, str], fix: str) -> dict:
    """`what` is the issue for one bullet and for several: ("starts with ...", "start with ...")."""
    if found:
        return check(
            check_id,
            "bullets",
            label,
            "warn",
            f"{_plural(len(found), 'bullet')} {what[len(found) != 1]}, e.g. line {found[0]['line'] + 1}.",
            fix,
        )
    return check(check_id, "bullets", label, "pass", "None found.")


# ---- Report ----


# "Senior .NET Developer at Acme", "Data Analyst @ Acme", "QA Lead - Acme": the title is the part before the employer.
_AT_EMPLOYER = re.compile(r"\s+(?:at|@)\s+.*$|\s+[-–|]\s+.*$", re.I)


def jd_title(title: str, jd_text: str) -> str:
    title = _AT_EMPLOYER.sub("", title.strip())
    return title or next((line.strip() for line in jd_text.splitlines() if line.strip()), "")


def resume_health(resume_text: str, jd_text: str, title: str = "", file_check: dict | None = None) -> dict:
    """metrics.health for one scan. The title and parse checks feed the ATS view (ats._health_parts)."""
    lines = resume_text.splitlines()
    sections = resume_sections(lines)
    cv = parse_resume(resume_text)
    role_lines = {role.line for role in cv.roles}
    titles = [role.title for role in cv.roles] + [_COMPANY_AFTER.split(role.title)[0] for role in cv.undated]
    match = title_match(jd_title(title, jd_text), _headline(cv.units), titles)
    bullet_checks, bullets = _bullet_checks(_bullet_lines(lines, sections, role_lines | set(cv.heading_lines)))
    checks = [
        *(file_check or {}).get("checks", []),
        _contact_check(lines, sections),
        _headings_check(sections, lines, file_check),
        _dates_check(lines, sections, role_lines),
        _length_check(len(resume_text.split())),
        _title_check(match),
        *bullet_checks,
    ]
    file_checked = bool(file_check) and file_check.get("kind") in ("pdf", "docx")
    return {"checks": checks, "title_match": match, "bullets": bullets, "file_checked": file_checked}
