"""Importing a resume file into the builder: what its layout says (drawn bullets, wrapped lines, label columns, one
company over several roles) must survive into the fields."""

import io
from pathlib import Path

import pytest
from docx import Document

from app.parsing import extract_links, extract_text
from app.studio import skill_list
from app.studio.ai import extract_resume
from app.studio.rules import parse_resume_text

PDF = Path(__file__).parent / "fixtures" / "builder" / "two_roles_drawn_bullets.pdf"


def heads(data: dict) -> list[tuple]:
    return [(e["role"], e["company"], e["start"], e["end"]) for e in data["experience"]]


@pytest.fixture(scope="module")
def data() -> dict:
    raw = PDF.read_bytes()
    return extract_resume(extract_text(PDF.name, raw, paragraphs=True), extract_links(PDF.name, raw))[0]


class TestPdf:
    def test_contact_details(self, data):
        assert data["personal"] == {
            "name": "Asha Verma",
            "headline": "AI Full-Stack Engineer · LLM Apps, AI Agents, Go & React",
            "email": "asha.v@example.com",
            "phone": "+91 90000 12345",
            "location": "Puducherry, India",
            "website": "",
            "linkedin": "linkedin.com/in/asha-verma-example",
            "github": "github.com/asha-example",
        }

    def test_two_roles_share_the_company_above_them(self, data):
        assert heads(data) == [
            ("SDE-1 (Software Development Engineer)", "Northwind", "2026-07", ""),
            ("Software Engineer Intern", "Northwind", "2026-01", "2026-06"),
        ]

    def test_a_wrapped_bullet_stays_one_bullet(self, data):
        assert [e["bullets"] for e in data["experience"]] == [
            [
                "Built Go backend APIs (gRPC/REST, PostgreSQL) for a supplier portal where suppliers log in, review "
                "purchase orders, and approve or reject them. Live in production.",
                "Added webhooks and email notifications for order updates.",
            ],
            ["Built an approval step for purchase orders."],
        ]

    def test_projects_under_a_qualified_heading(self, data):
        assert [(p["name"], p["skills"]) for p in data["projects"]] == [
            ("QuizPal", ["Python", "Flutter", "OpenAI", "Gemini APIs"]),
            ("Review helper", []),
        ]
        assert data["projects"][0]["desc"].endswith("validated structured output and has a chatbot.")

    def test_skill_labels_and_levels_are_not_skills(self, data):
        listed = ["LLM APIs", "OpenAI", "Gemini", "AI agents", "prompt engineering", "Go", "Python", "TypeScript"]
        listed += ["JavaScript", "SQL", "React", "Next.js", "Flutter", "Git", "AWS"]
        assert set(listed) <= {*data["skills"], *data["moreSkills"]}
        assert len(data["skills"]) == skill_list.MAX_SKILLS
        assert {"Go", "Python", "React", "Flutter", "AWS"} <= set(data["skills"])

    def test_education_and_a_shared_heading(self, data):
        assert data["education"] == [
            {
                "degree": "B.Tech, Computer Science and Business Systems",
                "school": "Lakeside Engineering College, Puducherry, India",
                "start": "2022",
                "end": "2026",
                "score": "CGPA 8.5",
            }
        ]
        assert data["achievements"] == ["Finalist: Smart India Hackathon"]
        assert data["languages"] == ["English (professional)", "Tamil (native)", "French (basic)"]

    def test_the_text_a_scan_reads_is_unchanged(self):
        plain = extract_text(PDF.name, PDF.read_bytes())
        assert "•" not in plain
        assert "review purchase\norders" in plain


def test_a_scanned_files_plain_text_reads_almost_as_well(data):
    """A resume first uploaded for a scan is saved from the scan's plain text, with no bullets or columns."""
    plain = extract_resume(extract_text(PDF.name, PDF.read_bytes()))[0]
    assert heads(plain) == heads(data)
    assert [e["bullets"] for e in plain["experience"]] == [e["bullets"] for e in data["experience"]]
    assert [p["name"] for p in plain["projects"]] == [p["name"] for p in data["projects"]]
    assert plain["skills"] == data["skills"]


def test_word_bullets_are_read():
    doc = Document()
    for line in ("Anita Desai", "EXPERIENCE", "Data Analyst at Acme Ltd (2019 - Present)"):
        doc.add_paragraph(line)
    for line in ("Built reports for 40 stores", "python scripts that clean daily files"):
        doc.add_paragraph(line, style="List Bullet")
    out = io.BytesIO()
    doc.save(out)
    data = parse_resume_text(extract_text("cv.docx", out.getvalue(), paragraphs=True))
    assert data["experience"][0]["bullets"] == ["Built reports for 40 stores", "python scripts that clean daily files"]


def test_a_promotion_under_one_undated_company_line():
    data = parse_resume_text(
        "Karthik Raman\nEXPERIENCE\nInfosys Limited, Bengaluru\nQA Lead | 04/2021 - Present\n• Lead eight testers\n"
        "Senior Test Engineer | 06/2018 - 03/2021\n• Wrote test frameworks\n"
        "Cognizant\nTest Engineer | 07/2015 - 05/2018\n• Tested mobile banking"
    )
    assert heads(data) == [
        ("QA Lead", "Infosys Limited", "2021-04", ""),
        ("Senior Test Engineer", "Infosys Limited", "2018-06", "2021-03"),
        ("Test Engineer", "Cognizant", "2015-07", "2018-05"),
    ]


def test_a_gap_between_jobs_does_not_share_the_company():
    data = parse_resume_text(
        "Karthik Raman\nEXPERIENCE\nInfosys Limited\nQA Lead | 04/2021 - Present\n• Lead eight testers\n"
        "Test Engineer | 06/2015 - 03/2018\n• Wrote test frameworks"
    )
    assert heads(data)[1] == ("Test Engineer", "", "2015-06", "2018-03")


def test_school_names_and_dated_project_titles():
    data = parse_resume_text(
        "Meera Krishnan\nEDUCATION\nUniversity of Texas at Austin | Austin, TX\n"
        "Bachelor of Science in Computer Science | Aug. 2016 – May 2020\nPROJECTS\n"
        "Gitlytics | Python, Flask, React, PostgreSQL, Docker | June 2020 – Present\n• Developed a web application\n"
        "Simple Paintball | Spigot API, Java, Maven | May 2018 – May 2020\n• Developed a Minecraft plugin"
    )
    assert data["education"][0]["school"] == "University of Texas at Austin, Austin, TX"
    assert data["education"][0]["degree"] == "Bachelor of Science in Computer Science"
    assert [(p["name"], p["start"]) for p in data["projects"]] == [
        ("Gitlytics", "2020-06"),
        ("Simple Paintball", "2018-05"),
    ]
