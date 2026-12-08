"""Rebuilds the DOCX, text and edge-case resume fixtures. The PDFs printed from the app's templates come from
make_fixtures.mjs (same folder), which needs a running app.

    cd backend && .venv/bin/python tests/fixtures/resumes/make_fixtures.py

Every person, company, email and phone number here is made up. Each fixture gets a <name>.expected.json with the facts
the parsing tests look for (or the error a user should see).
"""

import hashlib
import io
import json
import zlib
from pathlib import Path

from docx import Document
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.oxml import parse_xml
from docx.shared import Cm, Pt
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent

SOFIA = {
    "name": "Sofia Haddad",
    "headline": "DevOps Engineer",
    "email": "sofia.haddad@example.com",
    "phone": "+1 (617) 555-0134",
    "location": "Boston, MA",
    "summary": "DevOps engineer with 6 years automating cloud infrastructure and release pipelines for SaaS teams.",
    "roles": [
        {
            "title": "DevOps Engineer",
            "company": "Blue Yonder Analytics",
            "start": "Feb 2021",
            "end": "Present",
            "bullets": [
                "Ran 45 services on Kubernetes in AWS, managed with Terraform and Ansible",
                "Built Jenkins pipelines that cut deployment time from 2 hours to 15 minutes",
                "Set up Prometheus and Grafana alerting for every production service",
            ],
        },
        {
            "title": "Systems Administrator",
            "company": "Coho Winery",
            "start": "Jul 2018",
            "end": "Jan 2021",
            "bullets": ["Automated Linux server patching for 200 hosts with Bash and Go tools"],
        },
    ],
    "education": "B.S. Information Technology, Northeastern University (2018)",
    "skills": ["AWS", "Kubernetes", "Terraform", "Ansible", "Jenkins", "Prometheus", "Grafana", "Linux", "Bash", "Go"],
    "jd": "DevOps Engineer\nRequirements\n- 4+ years in DevOps\n- Must have: AWS, Kubernetes, Terraform and Ansible\n"
    "- Jenkins CI/CD\n- Prometheus and Grafana monitoring\n- Linux, Bash and Go scripting",
}

TOMAS = {
    "name": "Tomás Rivera",
    "headline": "Senior QA Engineer",
    "email": "tomas.rivera@example.com",
    "phone": "+1 (305) 555-0176",
    "location": "Miami, FL",
    "summary": "QA engineer with 8 years building automated test suites for web and payments products.",
    "roles": [
        {
            "title": "Senior QA Engineer",
            "company": "Globex Payments",
            "start": "Jan 2020",
            "end": "Present",
            "bullets": [
                "Built a Selenium and TestNG regression suite in Java covering 1,200 checkout scenarios",
                "Added Cypress end-to-end tests to every pull request, catching 70% of UI regressions before merge",
                "Load tested the payments API with JMeter at 3,000 requests per second",
            ],
        },
        {
            "title": "QA Analyst",
            "company": "Margie's Travel",
            "start": "Mar 2016",
            "end": "Dec 2019",
            "bullets": [
                "Wrote Postman API test collections and SQL data checks for the booking platform",
                "Tracked 400 defects a quarter in Jira and ran triage with 3 product teams",
            ],
        },
    ],
    "education": "B.S. Software Engineering, Florida International University (2015)",
    "skills": ["Selenium", "Cypress", "Java", "TestNG", "Postman", "JMeter", "Jira", "SQL", "Python"],
    "jd": "Senior QA Engineer\nRequirements\n- 5+ years in test automation\n- Must have: Selenium, Cypress and Java\n"
    "- TestNG, Postman and JMeter\n- Jira, SQL and Python",
}

HANNAH = {
    "name": "Hannah Kim",
    "headline": "Mobile Developer",
    "email": "hannah.kim@example.com",
    "phone": "+1 (206) 555-0163",
    "location": "Seattle, WA",
    "summary": "Mobile developer with 5 years shipping iOS and Android apps used by millions of shoppers.",
    "roles": [
        {
            "title": "Mobile Developer",
            "company": "Lucerne Publishing",
            "start": "Aug 2021",
            "end": "Present",
            "bullets": [
                "Rebuilt the reading app in Swift and SwiftUI, raising the App Store rating from 3.9 to 4.7",
                "Shipped the Android app in Kotlin with Jetpack Compose to 2 million monthly users",
            ],
        },
        {
            "title": "Junior Mobile Developer",
            "company": "Alpine Ski House",
            "start": "Jun 2019",
            "end": "Jul 2021",
            "bullets": ["Built booking screens in React Native backed by Firebase for 40 ski resorts"],
        },
    ],
    "education": "B.S. Computer Science, University of Washington (2019)",
    "skills": ["Swift", "SwiftUI", "Kotlin", "Jetpack Compose", "React Native", "Firebase", "Android", "iOS"],
    "jd": "Mobile Developer\nRequirements\n- 3+ years building mobile apps\n- Must have: Swift, SwiftUI and Kotlin\n"
    "- Jetpack Compose and Android\n- React Native and Firebase\n- iOS",
}

LIAM = {
    "name": "Liam O'Connor",
    "headline": "Data Engineer",
    "email": "liam.oconnor@example.com",
    "phone": "+44 161 496 0723",
    "location": "Manchester, UK",
    "summary": "Data engineer with 7 years building batch and streaming pipelines on the modern data stack.",
    "roles": [
        {
            "title": "Senior Data Engineer",
            "company": "Trey Research",
            "start": "Apr 2021",
            "end": "Present",
            "bullets": [
                "Built dbt models on Snowflake for 60 analysts, replacing 300 hand-written SQL reports",
                "Ran Airflow DAGs that load 2 TB a day from Kafka into the warehouse",
            ],
        },
        {
            "title": "Data Engineer",
            "company": "Northwind Traders",
            "start": "Sep 2017",
            "end": "Mar 2021",
            "bullets": ["Wrote Spark jobs in Scala and Python that cut the nightly batch from 6 hours to 50 minutes"],
        },
    ],
    "education": "B.Sc. Mathematics, University of Leeds (2017)",
    "skills": ["Python", "SQL", "Spark", "Scala", "Airflow", "dbt", "Snowflake", "Kafka"],
    "jd": "Senior Data Engineer\nRequirements\n- 5+ years in data engineering\n- Must have: Python, SQL and Spark\n"
    "- Airflow, dbt and Snowflake\n- Kafka streaming\n- Scala",
}

AISHA = {
    "name": "Aisha Bello",
    "headline": "Cloud Security Engineer",
    "email": "aisha.bello@example.com",
    "phone": "+1 (512) 555-0191",
    "location": "Austin, TX",
    "summary": "Security engineer with 6 years hardening AWS and Azure environments for fintech companies.",
    "roles": [
        {
            "title": "Cloud Security Engineer",
            "company": "Fabrikam Bank",
            "start": "May 2022",
            "end": "Present",
            "bullets": [
                "Rolled out AWS GuardDuty and Security Hub across 80 accounts with Terraform",
                "Cut critical findings by 65% with automated remediation in Python",
            ],
        },
        {
            "title": "Security Analyst",
            "company": "Contoso Pharmaceuticals",
            "start": "Jan 2019",
            "end": "Apr 2022",
            "bullets": ["Ran Splunk detections and incident response for 5,000 Azure endpoints"],
        },
    ],
    "education": "B.S. Cybersecurity, University of Texas at Austin (2018)",
    "skills": ["AWS", "Azure", "Terraform", "Python", "Splunk", "GuardDuty", "Kubernetes"],
    "jd": "Cloud Security Engineer\nRequirements\n- 4+ years in cloud security\n- Must have: AWS, Azure and Terraform\n"
    "- Python automation\n- Splunk and GuardDuty\n- Kubernetes",
}


def expected(person: dict, layout: str, source: str) -> dict:
    return {
        "source": source,
        "layout": layout,
        "name": person["name"],
        "email": person["email"],
        "phone": person["phone"],
        "roles": [
            {"title": r["title"], "company": r["company"], "start": r["start"], "end": r["end"]}
            for r in person["roles"]
        ],
        "bullets": [b for r in person["roles"] for b in r["bullets"]],
        "skills": person["skills"],
        "jd": person["jd"],
    }


def write(name: str, data: bytes, facts: dict) -> None:
    (HERE / name).write_bytes(data)
    stem = name.rsplit(".", 1)[0]
    (HERE / f"{stem}.expected.json").write_text(json.dumps(facts, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {name} ({len(data) // 1024} KB)")


def saved(doc) -> bytes:
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


# ---- DOCX ----


def plain_docx(p: dict) -> bytes:
    """A one-column Word resume: tab-aligned dates, bullet styles, a hyperlinked email and a soft line break."""
    doc = Document()
    doc.styles["Normal"].font.size = Pt(10.5)
    doc.add_heading(p["name"], level=0)
    contact = doc.add_paragraph(f"{p['headline']}")
    contact.add_run().add_break()  # Shift+Enter: one paragraph, two lines
    contact.add_run(f"{p['phone']} | {p['location']} | ")
    _hyperlink(contact, p["email"], f"mailto:{p['email']}")
    doc.add_heading("Summary", level=1)
    doc.add_paragraph(p["summary"])
    doc.add_heading("Experience", level=1)
    for role in p["roles"]:
        line = doc.add_paragraph()
        line.paragraph_format.tab_stops.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT)
        line.add_run(f"{role['title']}, {role['company']}").bold = True
        line.add_run(f"\t{role['start']} – {role['end']}")
        for bullet in role["bullets"]:
            doc.add_paragraph(bullet, style="List Bullet")
    doc.add_heading("Education", level=1)
    doc.add_paragraph(p["education"])
    doc.add_heading("Skills", level=1)
    doc.add_paragraph(", ".join(p["skills"]))
    return saved(doc)


_HYPERLINK = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"


def _hyperlink(paragraph, text: str, url: str) -> None:
    rel = paragraph.part.relate_to(url, _HYPERLINK, is_external=True)
    paragraph._p.append(
        parse_xml(
            '<w:hyperlink xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            f'r:id="{rel}"><w:r><w:t>{text}</w:t></w:r></w:hyperlink>'
        )
    )


def table_docx(p: dict) -> bytes:
    """Word's "table resume": each role is a table row (title, company and bullets left, dates in a right column),
    and the skills sit in a three-column grid."""
    doc = Document()
    doc.styles["Normal"].font.size = Pt(10.5)
    doc.add_heading(p["name"], level=0)
    doc.add_paragraph(f"{p['headline']} | {p['email']} | {p['phone']} | {p['location']}")
    doc.add_heading("Summary", level=1)
    doc.add_paragraph(p["summary"])
    doc.add_heading("Experience", level=1)
    roles = doc.add_table(rows=0, cols=2)
    for role in p["roles"]:
        left, right = roles.add_row().cells
        left.paragraphs[0].add_run(role["title"]).bold = True
        left.add_paragraph(role["company"])
        for bullet in role["bullets"]:
            left.add_paragraph(f"• {bullet}")
        right.paragraphs[0].add_run(f"{role['start']} – {role['end']}")
    doc.add_heading("Skills", level=1)
    skills = doc.add_table(rows=0, cols=3)
    for start in range(0, len(p["skills"]), 3):
        cells = skills.add_row().cells
        for cell, skill in zip(cells, p["skills"][start : start + 3], strict=False):
            cell.text = skill
    doc.add_heading("Education", level=1)
    doc.add_paragraph(p["education"])
    return saved(doc)


_TEXT_BOX = """<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
  xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"
  xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
  xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
  xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
  xmlns:v="urn:schemas-microsoft-com:vml">
<mc:AlternateContent><mc:Choice Requires="wps"><w:drawing>
<wp:anchor distT="0" distB="0" distL="114300" distR="114300" simplePos="0" relativeHeight="2" behindDoc="0" locked="0"
 layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>
<wp:positionH relativeFrom="margin"><wp:posOffset>4200000</wp:posOffset></wp:positionH>
<wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>
<wp:extent cx="1800000" cy="1600000"/><wp:wrapSquare wrapText="bothSides"/><wp:docPr id="1" name="Skills box"/>
<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp>
<wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="1800000" cy="1600000"/></a:xfrm><a:prstGeom prst="rect"/></wps:spPr>
<wps:txbx><w:txbxContent>{choice}</w:txbxContent></wps:txbx><wps:bodyPr/></wps:wsp></a:graphicData></a:graphic>
</wp:anchor></w:drawing></mc:Choice>
<mc:Fallback><w:pict><v:shape style="position:absolute;margin-left:330pt;width:142pt;height:126pt">
<v:textbox><w:txbxContent>{fallback}</w:txbxContent></v:textbox></v:shape></w:pict></mc:Fallback>
</mc:AlternateContent></w:r>"""


def _box_paragraphs(lines: list[str]) -> str:
    return "".join(f'<w:p><w:r><w:t xml:space="preserve">{line}</w:t></w:r></w:p>' for line in lines)


def text_box_docx(p: dict) -> bytes:
    """Contact details in the page header, a footer line, and the skills in a floating text box, as Word saves it:
    the box twice (a modern shape and a VML fallback), which a reader must not read twice."""
    doc = Document()
    doc.styles["Normal"].font.size = Pt(10.5)
    section = doc.sections[0]
    header = section.header.paragraphs[0]
    header.text = p["name"]
    section.header.add_paragraph(f"{p['email']} | {p['phone']} | {p['location']}")
    section.footer.paragraphs[0].text = f"{p['name']} - References available on request"
    doc.add_heading(p["headline"], level=1)
    doc.add_paragraph(p["summary"])
    skills_anchor = doc.add_paragraph()
    lines = ["Skills", " · ".join(p["skills"])]
    box = _TEXT_BOX.format(choice=_box_paragraphs(lines), fallback=_box_paragraphs(lines))
    skills_anchor._p.append(parse_xml(box))
    doc.add_heading("Experience", level=1)
    for role in p["roles"]:
        doc.add_paragraph(f"{role['title']}, {role['company']} ({role['start']} – {role['end']})")
        for bullet in role["bullets"]:
            doc.add_paragraph(bullet, style="List Bullet")
    doc.add_heading("Education", level=1)
    doc.add_paragraph(p["education"])
    return saved(doc)


# ---- Text ----


def text_resume(p: dict, markdown: bool) -> str:
    def heading(text: str) -> str:
        return f"## {text}" if markdown else text.upper()

    out = [f"# {p['name']}" if markdown else p["name"], p["headline"]]
    out.append(f"{p['email']} | {p['phone']} | {p['location']}")
    out += ["", heading("Summary"), p["summary"], "", heading("Experience")]
    for role in p["roles"]:
        title = f"{role['title']}, {role['company']} ({role['start']} – {role['end']})"
        out.append(f"### {title}" if markdown else title)
        out += [f"{'-' if markdown else '•'} {bullet}" for bullet in role["bullets"]]
        out.append("")
    out += [heading("Education"), p["education"], ""]
    if markdown:
        out += ["## Skills", ", ".join(f"**{skill}**" for skill in p["skills"])]
    else:
        out += ["SKILLS", ", ".join(p["skills"])]
    return "\n".join(out) + "\n"


# ---- PDF edge cases ----


def image_only_pdf(p: dict) -> bytes:
    """A scanned resume: a greyscale JPEG of the page and no text layer."""
    page = Image.new("L", (827, 1169), 244)
    draw = ImageDraw.Draw(page)
    title, body = ImageFont.load_default(size=30), ImageFont.load_default(size=16)
    draw.text((70, 70), p["name"], fill=30, font=title)
    lines = [f"{p['email']} | {p['phone']}", "", "EXPERIENCE"]
    for role in p["roles"]:
        lines += [f"{role['title']}, {role['company']} ({role['start']} - {role['end']})"]
        lines += [f"  - {bullet[:80]}" for bullet in role["bullets"]] + [""]
    lines += ["SKILLS", ", ".join(p["skills"])]
    for row, line in enumerate(lines):
        draw.text((70, 130 + 26 * row), line, fill=50, font=body)
    buffer = io.BytesIO()
    page.save(buffer, "PDF", resolution=100.0, quality=60)
    return buffer.getvalue()


_PAD = bytes.fromhex("28bf4e5e4e758a4164004e56fffa01082e2e00b6d0683e802f0ca9fe6453697a")


def _rc4(key: bytes, data: bytes) -> bytes:
    box = list(range(256))
    j = 0
    for i in range(256):
        j = (j + box[i] + key[i % len(key)]) % 256
        box[i], box[j] = box[j], box[i]
    out, i, j = bytearray(), 0, 0
    for byte in data:
        i = (i + 1) % 256
        j = (j + box[i]) % 256
        box[i], box[j] = box[j], box[i]
        out.append(byte ^ box[(box[i] + box[j]) % 256])
    return bytes(out)


def encrypted_pdf(lines: list[str], user_password: str, owner_password: str) -> bytes:
    """A one-page text PDF with the standard RC4 40-bit security handler (PDF 1.3, revision 2): with a user password
    nobody can open it without the password; with an empty one it opens but has editing restrictions."""
    file_id = hashlib.md5(b"".join(line.encode() for line in lines)).digest()
    permissions = -44  # print allowed; modify, copy and annotate not
    owner_key = hashlib.md5((owner_password.encode() + _PAD)[:32]).digest()[:5]
    owner_entry = _rc4(owner_key, (user_password.encode() + _PAD)[:32])
    key = hashlib.md5(
        (user_password.encode() + _PAD)[:32] + owner_entry + permissions.to_bytes(4, "little", signed=True) + file_id
    ).digest()[:5]
    user_entry = _rc4(key, _PAD)

    def encrypt(number: int, data: bytes) -> bytes:
        object_key = hashlib.md5(key + number.to_bytes(3, "little") + b"\x00\x00").digest()[:10]
        return _rc4(object_key, data)

    def escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content = "BT /F1 11 Tf 14 TL 60 780 Td " + " ".join(f"({escape(line)}) Tj T*" for line in lines) + " ET"
    stream = encrypt(4, zlib.compress(content.encode("latin-1")))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> "
        b"/Contents 4 0 R >>",
        b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Filter /Standard /V 1 /R 2 /O <%s> /U <%s> /P %d >>"
        % (owner_entry.hex().encode(), user_entry.hex().encode(), permissions),
    ]
    out = bytearray(b"%PDF-1.3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R /Encrypt 6 0 R /ID [<%s> <%s>] >>\n" % (
        len(objects) + 1,
        file_id.hex().encode(),
        file_id.hex().encode(),
    )
    out += b"startxref\n%d\n%%%%EOF\n" % xref
    return bytes(out)


def pdf_lines(p: dict) -> list[str]:
    lines = [p["name"], p["headline"], f"{p['email']} | {p['phone']} | {p['location']}", "", "EXPERIENCE"]
    for role in p["roles"]:
        lines.append(f"{role['title']}, {role['company']} ({role['start']} - {role['end']})")
        lines += [f"- {bullet}" for bullet in role["bullets"]]
    lines += ["", "EDUCATION", p["education"], "", "SKILLS", ", ".join(p["skills"])]
    return lines


def main() -> None:
    write("docx_plain.docx", plain_docx(SOFIA), expected(SOFIA, "Word, one column, tab-aligned dates", "python-docx"))
    write(
        "docx_table_layout.docx",
        table_docx(TOMAS),
        expected(TOMAS, "Word, roles in a table with dates in a right column, skills grid", "python-docx"),
    )
    boxed = expected(HANNAH, "Word, contact details in the page header, skills in a floating text box", "python-docx")
    boxed["lines"] = [" · ".join(HANNAH["skills"]), f"{HANNAH['email']} | {HANNAH['phone']} | {HANNAH['location']}"]
    write("docx_header_textbox.docx", text_box_docx(HANNAH), boxed)
    renamed = expected(SOFIA, "a .docx file renamed to .pdf (content sniffing)", "python-docx")
    write("docx_renamed_as.pdf", plain_docx(SOFIA), renamed)
    write("plain_text.txt", text_resume(LIAM, markdown=False).encode(), expected(LIAM, "plain text", "hand-written"))
    write("markdown.md", text_resume(AISHA, markdown=True).encode(), expected(AISHA, "Markdown", "hand-written"))
    owner_only = expected(AISHA, "PDF with an owner password only: opens without a password", "hand-built RC4 PDF")
    write("pdf_owner_password_only.pdf", encrypted_pdf(pdf_lines(AISHA), "", "owner-secret"), owner_only)
    locked = {"source": "hand-built RC4 PDF", "layout": "PDF that needs a password to open", "error": "password"}
    write("pdf_password_protected.pdf", encrypted_pdf(pdf_lines(LIAM), "open-sesame", "owner-secret"), locked)
    scanned = {"source": "Pillow", "layout": "scanned page: an image with no text layer", "error": "No text found"}
    write("scanned_image_only.pdf", image_only_pdf(SOFIA), scanned)


if __name__ == "__main__":
    main()
