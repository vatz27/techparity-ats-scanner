"""Text extraction from uploaded resumes and job descriptions (.txt, .md, .pdf, .docx)."""

import io
import zipfile
from pathlib import Path

import pdfplumber
from docx import Document

TEXT_TYPES = {".txt", ".md"}
SUPPORTED = TEXT_TYPES | {".pdf", ".docx"}
# A resume is a page or two. These caps stop a small upload from costing minutes of CPU or gigabytes of memory.
MAX_PDF_PAGES = 10
MAX_DOCX_UNPACKED_BYTES = 20 * 1024 * 1024


class UnsupportedFile(ValueError):
    pass


class UnreadableFile(ValueError):
    pass


def _pdf(data: bytes) -> str:
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        if len(pdf.pages) > MAX_PDF_PAGES:
            raise UnreadableFile(f"PDFs can have at most {MAX_PDF_PAGES} pages")
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _docx(data: bytes) -> str:
    # A DOCX is a zip; check the unpacked size before python-docx inflates it (zip bomb guard).
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(info.file_size for info in archive.infolist()) > MAX_DOCX_UNPACKED_BYTES:
            raise UnreadableFile("The DOCX file is too large once unpacked")
    doc = Document(io.BytesIO(data))
    lines = [p.text for p in doc.paragraphs]
    # Skills are often laid out in tables, so read cells too (row by row, like most ATS parsers).
    for table in doc.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join(lines)


def extract_text(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED:
        raise UnsupportedFile(f"Unsupported file type {suffix or '(none)'}. Use .pdf, .docx, .txt or .md")
    try:
        if suffix in TEXT_TYPES:
            text = data.decode("utf-8-sig")
        elif suffix == ".pdf":
            text = _pdf(data)
        else:
            text = _docx(data)
    except UnicodeDecodeError as exc:
        raise UnreadableFile("The file is not valid UTF-8 text") from exc
    except UnreadableFile:
        raise
    except Exception as exc:  # pdfplumber and python-docx raise many unrelated types for corrupt files
        raise UnreadableFile("The file could not be read. It may be corrupt or password protected") from exc

    text = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    if not text:
        raise UnreadableFile("No text found. Scanned or image-only PDFs can't be read: export a text PDF or DOCX")
    return text
