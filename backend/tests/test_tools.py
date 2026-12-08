import inspect
import io
import zipfile
from dataclasses import replace

from docx import Document

from app.config import settings
from app.parsing import MAX_DOCX_UNPACKED_BYTES, MAX_PDF_PAGES
from app.routers.tools import file_text


def tiny_pdf(text: str, pages: int = 1) -> bytes:
    """A minimal valid PDF with the same line of text on every page."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    # Objects: 1 catalog, 2 page tree, 3 font, then a page and its content stream for each page.
    kids = b" ".join(b"%d 0 R" % (4 + 2 * i) for i in range(pages))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, pages),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i in range(pages):
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents %d 0 R "
            b"/Resources << /Font << /F1 3 0 R >> >> >>" % (5 + 2 * i)
        )
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % number + body + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for offset in offsets:
        out.write(b"%010d 00000 n \n" % offset)
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, xref))
    return out.getvalue()


def docx_bytes() -> bytes:
    doc = Document()
    doc.add_paragraph("Kubernetes platform engineer")
    table = doc.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Terraform"
    table.rows[0].cells[1].text = "Kafka"
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def upload(client, headers, name: str, data: bytes):
    return client.post("/api/files/text", files={"file": (name, data)}, headers=headers)


class TestFileText:
    def test_txt_and_md(self, client, user_headers):
        # Text comes through as written; Markdown as the text it shows, so "# Resume" is read as a heading.
        cases = [("resume.txt", "# Resume\nGo and **Kafka**"), ("resume.md", "Resume\nGo and Kafka")]
        for name, text in cases:
            response = upload(client, user_headers, name, b"# Resume\nGo and **Kafka**")
            assert response.status_code == 200
            assert response.json()["text"] == text

    def test_pdf(self, client, user_headers):
        response = upload(client, user_headers, "resume.pdf", tiny_pdf("Senior Kafka engineer"))
        assert response.status_code == 200, response.text
        assert "Senior Kafka engineer" in response.json()["text"]

    def test_docx_includes_tables(self, client, user_headers):
        response = upload(client, user_headers, "resume.docx", docx_bytes())
        text = response.json()["text"]
        assert "Kubernetes platform engineer" in text and "Terraform | Kafka" in text

    def test_unsupported_type(self, client, user_headers):
        assert upload(client, user_headers, "resume.exe", b"MZ").status_code == 415

    def test_corrupt_pdf(self, client, user_headers):
        assert upload(client, user_headers, "resume.pdf", b"not a pdf").status_code == 422

    def test_empty_text(self, client, user_headers):
        assert upload(client, user_headers, "resume.txt", b"   ").status_code == 422

    def test_too_large(self, client, user_headers):
        from app.config import settings

        assert upload(client, user_headers, "big.txt", b"a" * (settings.max_upload_bytes + 1)).status_code == 413

    def test_requires_login(self, client):
        assert upload(client, {}, "resume.txt", b"text").status_code == 401

    def test_parsing_runs_off_the_event_loop(self):
        # FastAPI runs a plain def in its threadpool; an async def would parse on the event loop.
        assert not inspect.iscoroutinefunction(file_text)

    def test_pdf_page_cap(self, client, user_headers):
        assert upload(client, user_headers, "ok.pdf", tiny_pdf("Kafka", pages=MAX_PDF_PAGES)).status_code == 200
        response = upload(client, user_headers, "long.pdf", tiny_pdf("Kafka", pages=MAX_PDF_PAGES + 1))
        assert response.status_code == 422
        assert response.json()["detail"] == f"PDFs can have at most {MAX_PDF_PAGES} pages"

    def test_docx_zip_bomb_is_rejected(self, client, user_headers):
        buffer = io.BytesIO(docx_bytes())
        with zipfile.ZipFile(buffer, "a", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("word/media/padding.bin", b"\0" * (MAX_DOCX_UNPACKED_BYTES + 1))
        data = buffer.getvalue()
        assert len(data) < settings.max_upload_bytes  # small on the wire, huge once unpacked
        response = upload(client, user_headers, "bomb.docx", data)
        assert response.status_code == 422
        assert "too large once unpacked" in response.json()["detail"]

    def test_daily_upload_quota(self, client, user_headers, admin_headers, monkeypatch):
        monkeypatch.setattr("app.limits.settings", replace(settings, daily_upload_quota=2))
        for _ in range(2):
            assert upload(client, user_headers, "resume.txt", b"Go and Kafka").status_code == 200
        response = upload(client, user_headers, "resume.txt", b"Go and Kafka")
        assert response.status_code == 429
        assert "today's 2 file uploads" in response.json()["detail"]
        assert upload(client, admin_headers, "resume.txt", b"Go and Kafka").status_code == 200


class TestHealth:
    def test_built_in_term_list_is_no_longer_served(self, client, user_headers):
        # Tech Search shows live web data only; the scan engine keeps its rules internally.
        assert client.get("/api/kb?q=spfx", headers=user_headers).status_code == 404

    def test_health(self, client):
        body = client.get("/api/health").json()
        assert body["status"] == "ok"
        assert body["scan_engine"] == "rules"
        assert body["demo_mode"] is False
