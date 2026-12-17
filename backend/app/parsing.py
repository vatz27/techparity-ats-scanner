"""Text extraction from uploaded resumes and job descriptions (.txt, .md, .pdf, .docx).

Every score is built on this text, so it must come out in reading order: a two-column PDF is read one column at a
time, a Word file in document order with its tables, text boxes, header and footer.
"""

import io
import logging
import math
import re
import unicodedata
import zipfile
from collections import Counter
from itertools import zip_longest
from pathlib import Path

import pdfplumber
from bidi.algorithm import get_display
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml import etree
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfminer.pdftypes import PDFStream, dict_value, resolve1, stream_value
from pdfplumber.utils.exceptions import PdfminerException

TEXT_TYPES = {".txt", ".md"}
SUPPORTED = TEXT_TYPES | {".pdf", ".docx"}
# A resume is a page or two. These caps stop a small upload from costing minutes of CPU or gigabytes of memory.
MAX_PDF_PAGES = 10
MAX_DOCX_UNPACKED_BYTES = 20 * 1024 * 1024
# A dense resume page is about 5,000 characters in 800 words.
MAX_PDF_CHARS = 80_000
# Bytes of drawing instructions a whole PDF may hold once unpacked. A resume's pages take tens of KB, a heavily designed
# one a few hundred. A byte of text costs as much to parse as TEXT_BYTE_WEIGHT bytes of drawing.
MAX_PDF_CONTENT_BYTES = 1024 * 1024
TEXT_BYTE_WEIGHT = 6
MAX_FORM_DEPTH = 5

# The real type of a .pdf or .docx from its first bytes: people rename files, so the name can't be trusted.
PDF_MAGIC = b"%PDF-"
ZIP_MAGIC = b"PK\x03\x04"
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # old binary Word (.doc)
SNIFF_BYTES = 1024  # a PDF may have a little junk before its %PDF- header

# Column layouts. A gutter is an x no word crosses over a tall stretch of the page, with text on both sides. It may
# sit anywhere in the middle of the page, must run for this share of the text's height and have this many lines on
# each side; candidates are tried every COLUMN_STEP points.
COLUMN_SPAN = (0.15, 0.85)
COLUMN_MIN_HEIGHT = 0.3
COLUMN_MIN_LINES = 6
COLUMN_STEP = 2
# Limits on the search for a gutter, whatever the page's size: no resume page has this many words.
COLUMN_MAX_STEPS = 400
COLUMN_MAX_WORDS = 2500
# When this share of one side's lines sit on the same baselines as the other side's, the "columns" are table rows
# (labels and values, or titles and right-aligned dates), which read correctly across.
ROW_ALIGNED_SHARE = 0.7
BASELINE_TOLERANCE = 1.5
# Points between the two sides: columns have padding between them, while a gap that only exists because the spaces
# between words happen to line up (centred or short lines) is a space wide.
COLUMN_MIN_GAP = 12

# A table cell with more lines than this holds a column of content rather than a single value.
CELL_VALUE_LINES = 2
_NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
}
# Word saves a text box twice (a modern shape and a VML fallback for old readers); read only the first.
TEXT_BOXES = etree.XPath(".//w:txbxContent[not(ancestor::mc:Fallback)]", namespaces=_NS)
_BOX_PARAGRAPHS = etree.XPath(".//w:p", namespaces=_NS)

# pdfminer logs a warning per font for the Type 3 fonts Chrome writes for web fonts; the text is read fine.
logging.getLogger("pdfminer").setLevel(logging.ERROR)


_TOO_COMPLEX = "This PDF holds far more text or drawing than a resume. Export a simpler PDF, or upload a DOCX"


class UnsupportedFile(ValueError):
    pass


class UnreadableFile(ValueError):
    pass


def file_kind(filename: str, data: bytes) -> str:
    """The suffix to read a file as: its own, unless its first bytes show a PDF or Word file under the other name."""
    suffix = Path(filename).suffix.lower()
    if suffix not in (".pdf", ".docx"):
        return suffix
    if PDF_MAGIC in data[:SNIFF_BYTES]:
        return ".pdf"
    if data.startswith(ZIP_MAGIC):
        return ".docx"
    if data.startswith(OLE_MAGIC):
        raise UnreadableFile("This is an old Word .doc file. Save it as .docx or PDF and upload it again")
    return suffix


# ---- Markdown ----

# Markdown syntax an ATS shows as stray characters: "## Experience" is not read as a heading, "**Python**" is noise.
_MD_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)(?:\s+#+)?\s*$", re.M)
_MD_RULE = re.compile(r"^\s{0,3}(?:[-*_]\s*){3,}$", re.M)
_MD_QUOTE = re.compile(r"^\s{0,3}>\s?", re.M)
_MD_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_MD_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)[^)]*\)")
_MD_STRONG = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
_MD_EMPHASIS = re.compile(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])")
_MD_CODE = re.compile(r"`([^`\n]+)`")
_MD_ESCAPE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|>])")


def _markdown_text(text: str) -> str:
    """Markdown as the plain text it shows: headings, emphasis, links and code without their syntax. List markers
    ("- ", "* ", "1. ") stay, as bullets."""
    text = _MD_HEADING.sub(r"\1", text)
    text = _MD_RULE.sub("", text)
    text = _MD_QUOTE.sub("", text)
    text = _MD_IMAGE.sub(r"\1", text)
    text = _MD_LINK.sub(lambda m: m[1] if m[1] == m[2] or m[2].startswith("mailto:") else f"{m[1]} ({m[2]})", text)
    text = _MD_STRONG.sub(r"\2", text)
    text = _MD_EMPHASIS.sub(r"\1", text)
    text = _MD_CODE.sub(r"\1", text)
    return _MD_ESCAPE.sub(r"\1", text)


# ---- PDF ----


# "/Fm0 Do": the page draws a form, a stream of its own that can be drawn many times and draw others.
_DRAW_FORM = re.compile(rb"/([^\s/<>\[\](){}%]{1,127})\s{1,9}Do\b")
_NAME_ESCAPE = re.compile(rb"#([0-9a-fA-F]{2})")
_TEXT_STRING = re.compile(rb"\((?:[^()\\]|\\.)*\)|<[0-9a-fA-F\s]+>", re.S)


def _drawn_bytes(data: bytes, resources: dict, known: dict[int, int], depth: int = 0) -> int:
    """The size of a content stream, its text weighted, with every form it draws counted as often as it is drawn. This
    is what a page costs to parse, known before parsing it."""
    if depth > MAX_FORM_DEPTH:
        return MAX_PDF_CONTENT_BYTES + 1
    size = len(data) + TEXT_BYTE_WEIGHT * sum(
        len(shown) // (4 if shown[:1] == b"<" else 1) for shown in _TEXT_STRING.findall(data)
    )
    xobjects = dict_value(resources.get("XObject") or {})
    for name, times in Counter(_DRAW_FORM.findall(data)).items():
        key = _NAME_ESCAPE.sub(lambda m: bytes([int(m[1], 16)]), name).decode("utf-8", "replace")
        form = resolve1(xobjects.get(key))
        if not isinstance(form, PDFStream) or getattr(form.get("Subtype"), "name", "") != "Form":
            continue
        if id(form) not in known:
            own = dict_value(form.get("Resources") or resources)
            known[id(form)] = _drawn_bytes(form.get_data(), own, known, depth + 1)
        size += times * known[id(form)]
    return size


def _check_content(pdf) -> None:
    """Refuses a PDF whose pages hold far more drawing instructions than any resume: a few KB can unpack to minutes
    of CPU."""
    total = 0
    known: dict[int, int] = {}
    for page in pdf.pages:
        data = b"\n".join(stream_value(stream).get_data() for stream in page.page_obj.contents)
        total += _drawn_bytes(data, dict_value(page.page_obj.resources or {}), known)
        if total > MAX_PDF_CONTENT_BYTES:
            raise UnreadableFile(_TOO_COMPLEX)


def _free_bands(words: list[dict], x: float, top: float, bottom: float) -> list[tuple[float, float]]:
    """The vertical stretches between `top` and `bottom` where no word crosses the line at `x`."""
    crossing = sorted((w["top"], w["bottom"]) for w in words if w["x0"] < x < w["x1"])
    bands, cursor = [], top
    for start, end in crossing:
        if start > cursor:
            bands.append((cursor, start))
        cursor = max(cursor, end)
    if bottom > cursor:
        bands.append((cursor, bottom))
    return bands


def _baselines(words: list[dict]) -> list[float]:
    return sorted({round(w["bottom"], 1) for w in words})


def _distinct_lines(words: list[dict]) -> int:
    lines, last = 0, None
    for baseline in _baselines(words):
        if last is None or baseline - last > BASELINE_TOLERANCE:
            lines += 1
        last = baseline
    return lines


def _row_aligned(left: list[dict], right: list[dict]) -> bool:
    """True when the narrower side's lines share baselines with the other side: table rows, not columns."""
    few, many = sorted((_baselines(left), _baselines(right)), key=len)
    aligned = sum(any(abs(b - other) <= BASELINE_TOLERANCE for other in many) for b in few)
    return aligned >= ROW_ALIGNED_SHARE * len(few)


def column_gutter(words: list[dict], width: float) -> tuple[float, float, float] | None:
    """(x, top, bottom) of a column gutter on the page, or None for a one-column page."""
    if not words or len(words) > COLUMN_MAX_WORDS:
        return None
    top, bottom = min(w["top"] for w in words), max(w["bottom"] for w in words)
    best: tuple[float, float, float] | None = None
    runs: dict[tuple[float, float], list[float]] = {}
    first, last = (int(width * share) for share in COLUMN_SPAN)
    for x in range(first, last, max(COLUMN_STEP, math.ceil((last - first) / COLUMN_MAX_STEPS))):
        for start, end in _free_bands(words, x, top, bottom):
            if end - start < COLUMN_MIN_HEIGHT * (bottom - top):
                continue
            inside = [w for w in words if w["top"] >= start and w["bottom"] <= end]
            left = [w for w in inside if w["x1"] <= x]
            right = [w for w in inside if w["x0"] >= x]
            if min(_distinct_lines(left), _distinct_lines(right)) < COLUMN_MIN_LINES:
                continue
            if min(w["x0"] for w in right) - max(w["x1"] for w in left) < COLUMN_MIN_GAP or _row_aligned(left, right):
                continue
            runs.setdefault((start, end), []).append(x)
            if best is None or end - start > best[2] - best[1]:
                best = (x, start, end)
    if best is None:
        return None
    xs = runs[(best[1], best[2])]
    # The middle of the gutter, so characters that overhang their word box a little stay on their own side.
    return (min(xs) + max(xs)) / 2, best[1], best[2]


# Look-alike characters some PDFs store instead of the letters they show: Kangxi radicals for Japanese and Chinese
# characters, Arabic letter shapes, Latin ligatures.
_LOOKALIKE = re.compile("[\u2e80-\u2fdf\uf900-\ufaff\ufb00-\ufb06\ufb1d-\ufdff\ufe70-\ufefc]")
# Radicals with no Unicode decomposition of their own.
_RADICALS = str.maketrans(
    "⺠⻁⻄⻅⻆⻑⻘⻙⻚⻛⻜⻝⻢⻣⻤⻥⻦⻨⻩⻫⻭⻯⻲", "民虎西見角長青韋頁風飛食馬骨鬼魚鳥麦黄斉歯竜亀"
)
_RTL = re.compile("[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")
# A document with this share of right-to-left letters is written right to left, its English names included.
RTL_SHARE = 0.2


def _normalise_chars(page) -> None:
    """Gives look-alike characters their real letters. A right-to-left ligature holds its letters in reading order
    while the page is in drawn order, so it is flipped to match; _logical_order turns the line round once."""
    for char in page.chars:
        text = char["text"]
        if text.isascii():
            continue
        if _LOOKALIKE.search(text):
            text = unicodedata.normalize("NFKC", text).translate(_RADICALS)
        char["text"] = text[::-1] if len(text) > 1 and _RTL.search(text) else text


def _logical_order(text: str) -> str:
    """Lines with Arabic or Hebrew from drawn order (left to right) back to reading order."""
    if not _RTL.search(text):
        return text
    base = "R" if len(_RTL.findall(text)) > RTL_SHARE * sum(c.isalpha() for c in text) else "L"
    return "\n".join(get_display(line, base_dir=base) if _RTL.search(line) else line for line in text.split("\n"))


def _page_regions(page) -> list:
    """A page in reading order: above a column gutter, the left column, the right column, then below it."""
    gutter = column_gutter(page.extract_words(), page.width)
    if gutter is None:
        return [page]
    x, top, bottom = gutter

    def middle(obj: dict) -> tuple[float, float]:
        return (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2

    regions = [
        lambda o: middle(o)[1] < top,
        lambda o: top <= middle(o)[1] <= bottom and middle(o)[0] < x,
        lambda o: top <= middle(o)[1] <= bottom and middle(o)[0] >= x,
        lambda o: middle(o)[1] > bottom,
    ]
    return [page.filter(region) for region in regions]


def _page_text(page) -> str:
    return "\n".join(text for region in _page_regions(page) if (text := region.extract_text()))


# ---- PDF, as a resume's paragraphs ----

# A bullet as a character: the usual ones, a symbol font's private character, or a glyph with no known letter.
_BULLET_GLYPH = re.compile(r"[•●◦▪■□·‣➢➤►▸✓✔❖◆*\-–\ue000-\uf8ff]|\(cid:\d+\)")
_DOT_SIZE = (1.5, 8)  # points across a bullet drawn as a shape
_DOT_REACH = 30  # points between a bullet and its text
_BOLD = re.compile(r"bold|black|heavy|semibold|demi", re.I)
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
# Gaps between words, in font sizes: a space is about a quarter.
_LABEL_GAP = 0.5
_CELL_GAP = 1.5
_LINE_PITCH = 1.8  # font sizes from one line of a paragraph to the next, at most
_EDGE_SLACK = 2  # points
_NARROW = 0.45  # share of the page: a side column, whose short lines are list entries rather than full lines
_LONG_LINE = 0.75  # a line this full may wrap even if the next word seems to fit


def _is_bold(word: dict) -> bool:
    return bool(_BOLD.search(word["fontname"]))


def _word_lines(region) -> list[list[dict]]:
    """The region's words by line, top to bottom."""
    lines: list[list[dict]] = []
    words = region.extract_words(extra_attrs=["fontname", "size"])
    for word in sorted(words, key=lambda w: (w["top"] + w["bottom"]) / 2):
        middle = (word["top"] + word["bottom"]) / 2
        if lines and abs(middle - (lines[-1][0]["top"] + lines[-1][0]["bottom"]) / 2) <= 0.4 * word["size"]:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _dots(region) -> list[dict]:
    """Small square or round shapes: how Chrome, Canva and others draw list bullets."""
    low, high = _DOT_SIZE
    shapes = [*region.curves, *region.rects, *region.images]
    return [
        s
        for s in shapes
        if low <= s["x1"] - s["x0"] <= high and 0.7 <= (s["bottom"] - s["top"]) / (s["x1"] - s["x0"]) <= 1.4
    ]


def _cells(words: list[dict]) -> list[list[dict]]:
    """A line's words split where the space between them is a column's rather than a word's (dates on the right, a
    label and its value). Justified text stretches every space alike, so a gap must also stand out on its line."""
    gaps = [b["x0"] - a["x1"] for a, b in zip(words, words[1:], strict=False)]
    usual = sorted(gaps)[len(gaps) // 2] if len(gaps) > 2 else 0
    cells = [[words[0]]]
    for word, gap in zip(words[1:], gaps, strict=True):
        before = cells[-1][-1]
        size = word["size"]
        label = len(cells) == 1 and gap >= _LABEL_GAP * size and _is_bold(before) and not _is_bold(word)
        if label or (gap >= _CELL_GAP * size and gap > 3 * usual):
            cells.append([word])
        else:
            cells[-1].append(word)
    return cells


def _joined(words: list[dict]) -> str:
    """Words as text; two fonts inside one word ("**Go**,") leave no space between them."""
    text = words[0]["text"]
    for a, b in zip(words, words[1:], strict=False):
        text += ("" if b["x0"] - a["x1"] < 0.1 * b["size"] else " ") + b["text"]
    return text


def _cut_link(prev: dict, line: dict) -> bool:
    """A web address or email too long for its column, cut mid-word onto a line of its own."""
    link = prev["words"][-1]["text"]
    return bool(re.search(r"\w[./@]\w", link)) and (len(line["words"]) == 1 or link.endswith(("-", "/")))


def _wraps(prev: dict, line: dict, right: float, narrow: bool) -> bool:
    """Whether a line carries on the paragraph of the line above: same indent and size, close below it, and its first
    word would not have fitted on that line."""
    first, last = line["words"][0], prev["words"][-1]
    size = first["size"]
    if re.match(r"https?:|www\.", first["text"]) and len(prev["words"]) == 1:
        return False  # a list of contact details
    if line["bullet"] or len(line["cells"]) > 1 or not prev["wrappable"] or abs(size - last["size"]) > 0.5:
        return False
    if not 0 < first["top"] - last["top"] <= _LINE_PITCH * size or _is_bold(first) != _is_bold(last):
        return False
    if not prev["left"] - _EDGE_SLACK <= first["x0"] <= prev["text_left"] + _EDGE_SLACK:
        return False
    # A line can also break after a hyphen, so only the part before it had to fit.
    piece = re.match(r"[^-]*-?", first["text"])[0]
    width = (first["x1"] - first["x0"]) * len(piece) / len(first["text"])
    if last["x1"] + 0.2 * size + width > right - _EDGE_SLACK:
        carries_on = prev["bullet"] or not first["text"][0].isupper() or last["text"].endswith(",")
        return carries_on or not narrow
    return first["text"][0].islower() and last["x1"] - prev["left"] >= _LONG_LINE * (right - prev["left"])


def _region_lines(region) -> list[str]:
    """The region's paragraphs, one per line: list items start with "•", wrapped lines are rejoined, a label beside its
    value reads "Label: value" and other cells of a row are separated by " | "."""
    dots = _dots(region)
    lines: list[dict] = []
    for words in _word_lines(region):
        left = words[0]["x0"]
        bullet = len(words) > 1 and bool(_BULLET_GLYPH.fullmatch(words[0]["text"]))
        if bullet:
            words = words[1:]
        else:
            top, bottom = words[0]["top"], words[0]["bottom"]
            bullet = any(
                0 <= left - d["x1"] <= _DOT_REACH and top < (d["top"] + d["bottom"]) / 2 < bottom for d in dots
            )
        lines.append({"words": words, "cells": _cells(words), "bullet": bullet, "left": left})
    if not lines:
        return []
    right = max(line["words"][-1]["x1"] for line in lines)
    narrow = right - min(line["left"] for line in lines) < _NARROW * region.width
    # A value column starts at the same place on two rows or more; right-aligned dates and cities do not.
    starts = Counter(round(line["cells"][1][0]["x0"]) for line in lines if len(line["cells"]) == 2)
    out: list[str] = []
    prev: dict | None = None
    for line in lines:
        cells = [_joined(cell) for cell in line["cells"]]
        line["text_left"] = line["cells"][-1][0]["x0"]
        labelled = (
            len(cells) == 2
            and starts[round(line["text_left"])] > 1
            and len(cells[0].split()) <= 5
            and not _YEAR.search(cells[1])
        )
        line["wrappable"] = labelled or len(cells) == 1
        if prev is not None and _wraps(prev, line, right, narrow):
            hyphen = re.search(r"[A-Za-z]-$", out[-1]) and cells[0][0].islower()
            joint = "" if hyphen or _cut_link(prev, line) else " "
            out[-1] = out[-1].removesuffix("\u00ad") + ("" if out[-1].endswith("\u00ad") else joint) + cells[0]
            line.update(
                {"bullet": prev["bullet"], "left": prev["left"], "text_left": prev["text_left"], "wrappable": True}
            )
        else:
            text = f"{cells[0].rstrip(' :')}: {cells[1]}" if labelled else " | ".join(cells)
            out.append(("• " if line["bullet"] else "") + text)
        prev = line
    return out


def _page_paragraphs(page) -> str:
    if any(_RTL.search(char["text"]) for char in page.chars):
        return _page_text(page)  # still in drawn order here, so its lines can't be joined yet
    return "\n".join(line for region in _page_regions(page) for line in _region_lines(region)).replace("\u00ad", "")


def _join_hyphen_wraps(text: str) -> str:
    """Rejoins words a line wrap split at a hyphen: Chrome breaks "end-to-end" after "end-to-", and a soft hyphen
    (U+00AD, Word's automatic hyphenation) marks a break inside a word. The rest of the line stays where it was."""
    out: list[str] = []
    for line in text.split("\n"):
        if out and re.match(r"[a-z]", line) and re.search(r"[A-Za-z](-|­)$", out[-1]):
            first, _, rest = line.partition(" ")
            out[-1] = out[-1].removesuffix("­") + first
            if not rest:
                continue
            line = rest
        out.append(line)
    return "\n".join(out).replace("­", "")


def _pdf(data: bytes, read_page=_page_text) -> str:
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            if len(pdf.pages) > MAX_PDF_PAGES:
                raise UnreadableFile(f"PDFs can have at most {MAX_PDF_PAGES} pages")
            _check_content(pdf)
            parts, chars = [], 0
            for page in pdf.pages:
                chars += len(page.chars)
                if chars > MAX_PDF_CHARS:
                    raise UnreadableFile(_TOO_COMPLEX)
                _normalise_chars(page)
                parts.append(read_page(page))
            text = _logical_order("\n".join(parts))
    except PdfminerException as exc:
        if exc.args and isinstance(exc.args[0], PDFPasswordIncorrect):
            raise UnreadableFile(
                "This PDF is password protected. Remove the password (or print it to a new PDF) and upload it again"
            ) from exc
        raise
    return _join_hyphen_wraps(text)


# ---- DOCX ----


def _mark_list_items(doc) -> None:
    """Writes the "•" Word draws itself in front of each bulleted paragraph, which is not part of its text."""
    try:
        numbering = doc.part.numbering_part.element
    except (KeyError, NotImplementedError):
        numbering = None
    for p in doc.element.body.iter(f"{{{_NS['w']}}}p"):
        paragraph = Paragraph(p, doc)
        if paragraph.text.strip() and _is_bulleted(paragraph, numbering):
            paragraph.runs[0].text = "• " + paragraph.runs[0].text if paragraph.runs else ""


def _is_bulleted(paragraph: Paragraph, numbering) -> bool:
    style = paragraph.style
    if style is not None and (style.name or "").startswith("List Bullet"):
        return True
    levels = paragraph._p.xpath("./w:pPr/w:numPr")
    if not levels or numbering is None or levels[0].numId is None:
        return False
    level = levels[0].ilvl.val if levels[0].ilvl is not None else 0
    abstract = numbering.xpath(f"./w:num[@w:numId='{levels[0].numId.val}']/w:abstractNumId/@w:val")
    if not abstract:
        return False
    formats = numbering.xpath(
        f"./w:abstractNum[@w:abstractNumId='{abstract[0]}']/w:lvl[@w:ilvl='{level}']/w:numFmt/@w:val"
    )
    return formats == ["bullet"]


def _paragraph_lines(paragraph: Paragraph) -> list[str]:
    """A paragraph's text, then the text of any text box anchored in it."""
    lines = [paragraph.text]
    for box in TEXT_BOXES(paragraph._p):
        lines.extend(Paragraph(p, paragraph._parent).text for p in _BOX_PARAGRAPHS(box))
    return lines


def _row_lines(cells: list[list[str]]) -> list[str]:
    """One table row. Cells of one or two lines are read across, line by line ("Python | Java | SQL", or a role's
    first line with the dates from the right-hand cell); two or more cells of real content are columns of a layout
    table, read one cell at a time so they don't interleave."""
    if sum(len(cell) > CELL_VALUE_LINES for cell in cells) >= 2:
        return [line for cell in cells for line in cell]
    return [" | ".join(part for part in parts if part) for parts in zip_longest(*cells, fillvalue="")]


def _table_lines(table: Table) -> list[str]:
    lines: list[str] = []
    seen: set = set()  # the <w:tc> elements themselves: ids of freed proxies get reused
    for row in table.rows:
        cells = []
        # python-docx repeats a merged cell once per grid column (and row): read each cell once.
        for cell in row.cells:
            if cell._tc in seen:
                continue
            seen.add(cell._tc)
            cells.append([line.strip() for line in _block_lines(cell) if line.strip()])
        lines.extend(_row_lines(cells))
    return lines


def _block_lines(container) -> list[str]:
    """Paragraphs and tables of a document, cell, header or footer, in document order."""
    lines: list[str] = []
    for block in container.iter_inner_content():
        lines.extend(_table_lines(block) if isinstance(block, Table) else _paragraph_lines(block))
    return lines


def _header_footer_lines(doc) -> tuple[list[str], list[str]]:
    """Header and footer text (often the contact details), each part once even when sections share it."""
    headers: list[str] = []
    footers: list[str] = []
    for section in doc.sections:
        parts = [(section.header, headers), (section.footer, footers)]
        if section.different_first_page_header_footer:
            parts += [(section.first_page_header, headers), (section.first_page_footer, footers)]
        for part, out in parts:
            out.extend(line for line in _block_lines(part) if line.strip() and line not in out)
    return headers, footers


def _docx(data: bytes, mark_lists: bool = False) -> str:
    # A DOCX is a zip; check the unpacked size before python-docx inflates it (zip bomb guard).
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(info.file_size for info in archive.infolist()) > MAX_DOCX_UNPACKED_BYTES:
            raise UnreadableFile("The DOCX file is too large once unpacked")
    doc = Document(io.BytesIO(data))
    if mark_lists:
        _mark_list_items(doc)
    headers, footers = _header_footer_lines(doc)
    return "\n".join([*headers, *_block_lines(doc), *footers])


def extract_links(filename: str, data: bytes) -> list[str]:
    """The web links a PDF or DOCX carries behind its text (a "LinkedIn" label linked to the profile), which
    extract_text can't see. Best effort: [] for text files or anything that can't be read."""
    try:
        kind = file_kind(filename, data)
        if kind == ".pdf":
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                uris = [link.get("uri") for page in pdf.pages[:MAX_PDF_PAGES] for link in page.hyperlinks]
        elif kind == ".docx":
            rels = Document(io.BytesIO(data)).part.rels.values()
            uris = [rel.target_ref for rel in rels if rel.is_external and rel.reltype.endswith("/hyperlink")]
        else:
            return []
    except Exception:  # a corrupt file already failed extract_text; links are only a bonus
        return []
    return list(dict.fromkeys(u.strip() for u in uris if isinstance(u, str) and re.match(r"https?://", u.strip())))


# The private characters Word's Symbol and Wingdings fonts use for a bullet, and for a space. Left as they are, a bullet
# list reads as plain lines.
WORD_BULLETS = "\uf0b7\uf0a7\uf0a8\uf0d8\uf0fc\uf076\uf06e"
_WORD_BULLET = re.compile(rf"^(\s*)[{WORD_BULLETS}](?=\s)", re.M)


def _plain_symbols(text: str) -> str:
    return _WORD_BULLET.sub(r"\1•", text.replace("\uf020", " "))


def extract_text(filename: str, data: bytes, paragraphs: bool = False) -> str:
    """The file's text, as an ATS sees it. With `paragraphs`, the text to rebuild a resume from instead: one paragraph
    or list item per line, with its bullet, so a wrapped line is never taken for a new item."""
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED:
        raise UnsupportedFile(f"Unsupported file type {suffix or '(none)'}. Use .pdf, .docx, .txt or .md")
    try:
        kind = file_kind(filename, data)
        if kind in TEXT_TYPES:
            text = data.decode("utf-8-sig")
            if kind == ".md":
                text = _markdown_text(text)
        elif kind == ".pdf":
            text = _pdf(data, _page_paragraphs if paragraphs else _page_text)
        else:
            text = _docx(data, mark_lists=paragraphs)
    except UnicodeDecodeError as exc:
        raise UnreadableFile("The file is not valid UTF-8 text") from exc
    except UnreadableFile:
        raise
    except Exception as exc:  # pdfplumber and python-docx raise many unrelated types for corrupt files
        raise UnreadableFile("The file could not be read. It may be corrupt or password protected") from exc

    text = "\n".join(line.rstrip() for line in _plain_symbols(text).splitlines()).strip()
    if not text:
        raise UnreadableFile("No text found. Scanned or image-only PDFs can't be read: export a text PDF or DOCX")
    return text
