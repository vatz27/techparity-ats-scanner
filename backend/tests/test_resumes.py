"""Resume builder (/api/resumes): saved resumes, imports, readiness, writing help and scans."""

import copy
import io
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml.shared import OxmlElement, qn
from sqlalchemy import select

from app import services
from app.config import settings
from app.db import SessionLocal
from app.models import Audit, User
from app.seed import SAMPLE_JD
from app.studio import importers
from app.studio.rules import find_phone, improve_bullet, parse_resume_text
from app.studio.text import apply_line_edits, render_text
from evals.cases import PLATFORM_RESUME
from tests.conftest import headers_for

DATA = {
    "domain": "Technology",
    "level": "",
    "personal": {
        "name": "Pat Lee",
        "headline": "Backend Engineer",
        "email": "pat@example.com",
        "phone": "+91 98765 43210",
        "location": "Chennai, India",
        "linkedin": "",
        "github": "",
        "website": "",
    },
    "summary": "Backend engineer building payment services.",
    "experience": [
        {
            "role": "Backend Engineer",
            "company": "Acme",
            "location": "",
            "start": "2019-01",
            "end": "",
            "current": True,
            "bullets": ["worked on payment system", "Built Kafka consumers handling 2M events a day"],
        },
    ],
    "education": [
        {"degree": "BE Computer Science", "school": "Anna University", "start": "2014", "end": "2018", "score": ""}
    ],
    "skills": ["Python", "Kafka", "PostgreSQL"],
    "projects": [],
    "certifications": [],
    "languages": ["English"],
    "achievements": [],
    "skillRatings": {"Python": 4},
}


def employer_only(client, admin_headers, email="emp@example.com") -> dict:
    body = {"name": "Erin Employer", "email": email, "is_job_seeker": False, "is_recruiter": True}
    assert client.post("/api/admin/users", json=body, headers=admin_headers).status_code == 201
    return headers_for(email)


def create(client, headers, title="My resume", data=DATA, source="form") -> dict:
    response = client.post("/api/resumes", json={"title": title, "source": source, "data": data}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


class TestAccess:
    def test_needs_sign_in(self, client):
        assert client.get("/api/resumes").status_code == 401

    def test_employer_only_account_is_403(self, client, admin_headers):
        headers = employer_only(client, admin_headers)
        assert client.get("/api/resumes", headers=headers).status_code == 403
        assert client.post("/api/resumes/analyze", json={"data": DATA}, headers=headers).status_code == 403
        assert client.post("/api/resumes/import/text", json={"text": "x" * 40}, headers=headers).status_code == 403

    def test_other_users_resume_is_404_but_admin_may_read(self, client, user_headers, admin_headers):
        resume = create(client, user_headers)
        assert client.get(f"/api/resumes/{resume['id']}", headers=admin_headers).status_code == 200
        patch = client.patch(f"/api/resumes/{resume['id']}", json={"title": "x"}, headers=admin_headers)
        assert patch.status_code == 404
        assert client.delete(f"/api/resumes/{resume['id']}", headers=admin_headers).status_code == 404
        mine = create(client, admin_headers)
        assert client.get(f"/api/resumes/{mine['id']}", headers=user_headers).status_code == 404


class TestCrud:
    def test_seeded_demo_resumes(self, client, user_headers):
        resumes = client.get("/api/resumes", headers=user_headers).json()
        assert len(resumes) == 2
        assert {r["open_to_employers"] for r in resumes} == {True, False}
        assert all(r["last_audit"] is None for r in resumes)

    def test_create_scores_and_keeps_extra_fields(self, client, user_headers):
        resume = create(client, user_headers)
        assert resume["source"] == "form" and resume["open_to_employers"] is False
        assert 0 < resume["ats_score"] < 100 and 0 < resume["completeness"] <= 100
        assert resume["data"]["skillRatings"] == {"Python": 4}
        assert resume["last_audit"] is None
        listed = client.get("/api/resumes", headers=user_headers).json()
        assert listed[0]["id"] == resume["id"] and "data" not in listed[0]

    def test_patch_rescores(self, client, user_headers):
        resume = create(client, user_headers)
        data = copy.deepcopy(DATA)
        data["skills"] = ["Python", "Kafka", "PostgreSQL", "Docker", "AWS", "Redis", "FastAPI", "SQL"]
        body = {"data": data, "template_id": "nimbus", "accent": "#123456", "font": "Inter", "open_to_employers": True}
        response = client.patch(f"/api/resumes/{resume['id']}", json=body, headers=user_headers)
        assert response.status_code == 200, response.text
        out = response.json()
        assert out["ats_score"] == resume["ats_score"] + 8  # the 8+ skills check now passes
        assert out["template_id"] == "nimbus" and out["accent"] == "#123456" and out["open_to_employers"] is True
        renamed = client.patch(f"/api/resumes/{resume['id']}", json={"title": "Renamed"}, headers=user_headers)
        assert renamed.json()["title"] == "Renamed" and renamed.json()["data"]["skills"] == data["skills"]

    def test_duplicate(self, client, user_headers):
        resume = create(client, user_headers, title="Main")
        response = client.post(f"/api/resumes/{resume['id']}/duplicate", headers=user_headers)
        assert response.status_code == 201
        assert response.json()["title"] == "Main (copy)" and response.json()["source"] == "copy"
        assert response.json()["data"] == resume["data"]

    def test_delete(self, client, user_headers):
        resume = create(client, user_headers)
        assert client.delete(f"/api/resumes/{resume['id']}", headers=user_headers).status_code == 204
        assert client.get(f"/api/resumes/{resume['id']}", headers=user_headers).status_code == 404

    @pytest.mark.parametrize(
        "body",
        [
            {"title": "x", "source": "fax", "data": DATA},
            {"title": "", "source": "form", "data": DATA},
            {"title": "x", "source": "form", "data": {**DATA, "skills": "Python"}},
            {"title": "x", "source": "form", "data": {**DATA, "experience": ["not an object"]}},
            {"title": "x", "source": "form"},
            {"title": "x", "source": "form", "data": {**DATA, "summary": "x" * 210_000}},
        ],
    )
    def test_validation(self, client, user_headers, body):
        assert client.post("/api/resumes", json=body, headers=user_headers).status_code == 422

    def test_patch_validation(self, client, user_headers):
        resume = create(client, user_headers)
        bad = client.patch(
            f"/api/resumes/{resume['id']}", json={"open_to_employers": "yes please"}, headers=user_headers
        )
        assert bad.status_code == 422


class TestImports:
    TEXT = """PAT LEE
Backend Engineer | pat@example.com | +91 98765 43210 | Chennai, India

SUMMARY
Backend engineer building payment services.

EXPERIENCE
Backend Engineer, Acme (Jan 2019 - Present)
- Built Kafka consumers handling 2M events a day

EDUCATION
BE Computer Science, Anna University, 2014 - 2018

SKILLS
Python, Kafka, PostgreSQL
"""

    def test_text(self, client, user_headers):
        response = client.post("/api/resumes/import/text", json={"text": self.TEXT}, headers=user_headers)
        assert response.status_code == 200, response.text
        out = response.json()
        assert out["mode"] == "rules"
        data = out["data"]
        assert data["personal"]["name"] == "Pat Lee" and data["personal"]["email"] == "pat@example.com"
        assert data["personal"]["headline"] == "Backend Engineer"
        assert data["experience"][0]["start"] == "2019-01" and data["experience"][0]["current"] is True
        assert "Kafka" in data["skills"]

    def test_text_too_short(self, client, user_headers):
        assert client.post("/api/resumes/import/text", json={"text": "short"}, headers=user_headers).status_code == 422

    def test_upload(self, client, user_headers):
        files = {"file": ("resume.txt", self.TEXT.encode(), "text/plain")}
        response = client.post("/api/resumes/import/upload", files=files, headers=user_headers)
        assert response.status_code == 200, response.text
        assert response.json()["data"]["personal"]["email"] == "pat@example.com"

    def test_upload_reads_a_linkedin_link_behind_its_label(self, client, user_headers):
        """Bug: a "LinkedIn" label linked to the profile left the LinkedIn field empty: the URL isn't in the text."""
        doc = Document()
        for line in self.TEXT.strip().splitlines():
            doc.add_paragraph(line)
        para = doc.paragraphs[2]
        link = OxmlElement("w:hyperlink")
        link.set(
            qn("r:id"), para.part.relate_to("https://www.linkedin.com/in/pat-lee/", RELATIONSHIP_TYPE.HYPERLINK, True)
        )
        run, label = OxmlElement("w:r"), OxmlElement("w:t")
        label.text = " | LinkedIn"
        run.append(label)
        link.append(run)
        para._p.append(link)
        out = io.BytesIO()
        doc.save(out)
        files = {"file": ("resume.docx", out.getvalue(), "application/octet-stream")}
        response = client.post("/api/resumes/import/upload", files=files, headers=user_headers)
        assert response.status_code == 200, response.text
        assert response.json()["data"]["personal"]["linkedin"] == "linkedin.com/in/pat-lee"

    def test_upload_wrong_type_and_missing_file(self, client, user_headers):
        files = {"file": ("resume.exe", b"MZ" * 40, "application/octet-stream")}
        assert client.post("/api/resumes/import/upload", files=files, headers=user_headers).status_code == 415
        assert client.post("/api/resumes/import/upload", headers=user_headers).status_code == 422

    def test_linkedin_public_basics(self, client, user_headers, monkeypatch):
        page = (
            "<html><title>Pat Lee - Backend Engineer - Acme | LinkedIn</title>"
            '<meta property="og:description" content="I build payment systems."></html>'
        )
        seen = []
        monkeypatch.setattr(importers, "fetch_page", lambda url: seen.append(url) or page)
        body = {"url": "https://www.linkedin.com/in/pat-lee-123/"}
        response = client.post("/api/resumes/import/linkedin", json=body, headers=user_headers)
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["personal"]["name"] == "Pat Lee" and data["personal"]["headline"] == "Backend Engineer"
        assert data["experience"][0]["company"] == "Acme" and data["summary"] == "I build payment systems."
        assert "Save to PDF" in response.json()["note"]
        assert seen == ["https://www.linkedin.com/in/pat-lee-123/"]

    def test_linkedin_nothing_public_falls_back_to_the_url(self, client, user_headers, monkeypatch):
        monkeypatch.setattr(importers, "fetch_page", lambda url: None)
        body = {"url": "linkedin.com/in/pat-lee"}
        response = client.post("/api/resumes/import/linkedin", json=body, headers=user_headers)
        assert response.json()["data"]["personal"]["name"] == "Pat Lee"

    def test_linkedin_bad_url(self, client, user_headers):
        body = {"url": "https://example.com/in/pat"}
        assert client.post("/api/resumes/import/linkedin", json=body, headers=user_headers).status_code == 422


class TestAnalysisAndAi:
    def test_analyze(self, client, user_headers):
        response = client.post("/api/resumes/analyze", json={"data": DATA}, headers=user_headers)
        assert response.status_code == 200, response.text
        out = response.json()
        assert set(out) == {"ats", "roles", "level", "years", "completeness", "domain"}
        assert len(out["ats"]["checks"]) == 10
        assert {"id", "ok", "weight", "label"} <= set(out["ats"]["checks"][0])
        assert out["ats"]["stats"]["bullets"] == 2 and out["ats"]["stats"]["quantified"] == 1
        assert out["roles"][0]["pct"] >= out["roles"][-1]["pct"]
        assert out["domain"] == "Technology" and out["years"] >= 5

    def test_analyze_needs_data(self, client, user_headers):
        assert client.post("/api/resumes/analyze", json={}, headers=user_headers).status_code == 422

    def test_improve_bullets_uses_placeholders(self, client, user_headers):
        body = {"kind": "bullets", "data": DATA, "index": 0}
        out = client.post("/api/resumes/ai/improve", json=body, headers=user_headers).json()
        assert out["mode"] == "rules" and len(out["after"]) == 2
        assert out["after"][0].startswith("Engineered payment system") and "[" in out["after"][0]
        assert "2M" in out["after"][1]

    @pytest.mark.parametrize("kind", ["summary", "skills", "fix_all"])
    def test_improve_kinds(self, client, user_headers, kind):
        response = client.post("/api/resumes/ai/improve", json={"kind": kind, "data": DATA}, headers=user_headers)
        assert response.status_code == 200, response.text
        out = response.json()
        assert out["mode"] == "rules"
        if kind == "skills":  # a resume whose work names no other skill gets no invented ones
            assert out["after"] == list(out["reasons"])
            assert not {s.lower() for s in out["after"]} & {"python", "kafka", "postgresql"}
        else:
            assert out["after"]

    def test_improve_validation(self, client, user_headers):
        bad_index = {"kind": "bullets", "data": DATA, "index": 5}
        assert client.post("/api/resumes/ai/improve", json=bad_index, headers=user_headers).status_code == 422
        bad_kind = {"kind": "poem", "data": DATA}
        assert client.post("/api/resumes/ai/improve", json=bad_kind, headers=user_headers).status_code == 422

    def test_jd_match(self, client, user_headers):
        body = {"data": DATA, "jd": "We need Python, Kafka, Docker and Kubernetes experience for this role."}
        out = client.post("/api/resumes/ai/jd-match", json=body, headers=user_headers).json()
        assert set(out["found"]) == {"Python", "Kafka"} and set(out["missing"]) == {"Docker", "Kubernetes"}
        assert out["pct"] == 50 and out["total"] == 4
        short = client.post("/api/resumes/ai/jd-match", json={"data": DATA, "jd": "Python"}, headers=user_headers)
        assert short.status_code == 422

    def test_cover_letter(self, client, user_headers):
        body = {"data": DATA, "company": "Globex", "role": "Platform Engineer"}
        out = client.post("/api/resumes/ai/cover-letter", json=body, headers=user_headers).json()
        assert out["mode"] == "rules"
        assert "Platform Engineer position at Globex" in out["text"] and "Pat Lee" in out["text"]
        too_long = {"data": DATA, "company": "x" * 200}
        assert client.post("/api/resumes/ai/cover-letter", json=too_long, headers=user_headers).status_code == 422


class TestScan:
    def scan(self, client, headers, resume_id, title="Principal Architect", jd=SAMPLE_JD):
        return client.post(f"/api/resumes/{resume_id}/scan", json={"title": title, "jd_text": jd}, headers=headers)

    def test_first_scan_makes_an_audit_then_versions(self, client, user_headers):
        resume = create(client, user_headers)
        first = self.scan(client, user_headers, resume["id"])
        assert first.status_code == 200, first.text
        out = first.json()
        assert out["new_audit"] is True and out["version_label"] == "v1.0"
        assert 0 <= out["overall"] <= 100 and 0 <= out["ats"] <= 100 and 0 <= out["recruiter"] <= 100
        audit = client.get(f"/api/audits/{out['audit_id']}", headers=user_headers).json()
        assert audit["resume_id"] == resume["id"]
        assert audit["versions"][0]["resume_text"] == render_text(DATA)

        assert out["audit_title"] == "Principal Architect" and out["unchanged"] is False

        # The same job again: the resume changed, so a new version of the same audit.
        data = copy.deepcopy(DATA)
        data["skills"].append("Docker")
        client.patch(f"/api/resumes/{resume['id']}", json={"data": data}, headers=user_headers)
        second = self.scan(client, user_headers, resume["id"]).json()
        assert second["new_audit"] is False and second["audit_id"] == out["audit_id"]
        assert second["version_label"] == "v1.1"

        summary = client.get(f"/api/resumes/{resume['id']}", headers=user_headers).json()["last_audit"]
        assert summary["id"] == out["audit_id"] and summary["versions"] == 2 and summary["version_label"] == "v1.1"
        listed = [a for a in client.get("/api/audits", headers=user_headers).json() if a["id"] == out["audit_id"]]
        assert listed[0]["resume_id"] == resume["id"]

    def test_another_job_gets_its_own_audit(self, client, user_headers):
        """Bug: a scan against a different job added a version to the old job's audit, mixing JDs and answers."""
        resume = create(client, user_headers)
        first = self.scan(client, user_headers, resume["id"]).json()
        other_jd = "Data Engineer\nRequirements\n- 4+ years of Python and Spark\n- Airflow pipelines on AWS"
        second = self.scan(client, user_headers, resume["id"], title="Data Engineer", jd=other_jd).json()
        assert second["new_audit"] is True and second["audit_id"] != first["audit_id"]
        assert (second["audit_title"], second["version_label"]) == ("Data Engineer", "v1.0")
        old = client.get(f"/api/audits/{first['audit_id']}", headers=user_headers).json()
        assert [v["jd_text"] for v in old["versions"]] == [SAMPLE_JD.strip()]
        new = client.get(f"/api/audits/{second['audit_id']}", headers=user_headers).json()
        assert new["resume_id"] == resume["id"] and new["versions"][0]["jd_text"] == other_jd
        # Back to the first job: its own audit again, not a third one.
        again = self.scan(client, user_headers, resume["id"]).json()
        assert again["audit_id"] == first["audit_id"]

    def test_nothing_changed_returns_the_latest_without_a_scan(self, client, user_headers, monkeypatch):
        """Bug: scanning the same text, JD and engine again added an identical version and used scan quota."""
        resume = create(client, user_headers)
        first = self.scan(client, user_headers, resume["id"]).json()
        monkeypatch.setattr("app.limits.settings", replace(settings, daily_scan_quota=1))
        again = self.scan(client, user_headers, resume["id"])
        assert again.status_code == 200, again.text
        out = again.json()
        assert out["unchanged"] is True and out["new_audit"] is False
        assert (out["audit_id"], out["version_label"], out["overall"]) == (
            first["audit_id"],
            "v1.0",
            first["overall"],
        )
        assert len(client.get(f"/api/audits/{first['audit_id']}", headers=user_headers).json()["versions"]) == 1

    def test_delete_resume_deletes_its_audits(self, client, user_headers):
        resume = create(client, user_headers)
        audit_id = self.scan(client, user_headers, resume["id"]).json()["audit_id"]
        assert client.delete(f"/api/resumes/{resume['id']}", headers=user_headers).status_code == 204
        assert client.get(f"/api/audits/{audit_id}", headers=user_headers).status_code == 404
        with SessionLocal() as db:
            assert db.scalar(select(Audit).where(Audit.id == audit_id)) is None

    def test_validation(self, client, user_headers):
        resume = create(client, user_headers)
        assert self.scan(client, user_headers, resume["id"], jd="too short").status_code == 422
        assert self.scan(client, user_headers, resume["id"], title="").status_code == 422
        empty = create(client, user_headers, data={"personal": {"name": "Pat"}})
        response = self.scan(client, user_headers, empty["id"])
        assert response.status_code == 422 and "Add more" in response.json()["detail"]

    def test_a_version_number_taken_meanwhile_asks_to_retry(self, client, user_headers, monkeypatch):
        """Two changes to one audit at the same moment: the later one gets a clear answer, not a server error."""
        resume = create(client, user_headers)
        self.scan(client, user_headers, resume["id"])
        append = services._append_version

        def taken(db, audit, *args, **kwargs):
            version = append(db, audit, *args, **kwargs)
            version.index = 0
            return version

        monkeypatch.setattr(services, "_append_version", taken)
        data = copy.deepcopy(DATA)
        data["skills"].append("Docker")
        client.patch(f"/api/resumes/{resume['id']}", json={"data": data}, headers=user_headers)
        response = self.scan(client, user_headers, resume["id"])
        assert response.status_code == 409
        assert "try again" in response.json()["detail"]

    def test_only_the_owner_scans(self, client, user_headers, admin_headers):
        resume = create(client, user_headers)
        assert self.scan(client, admin_headers, resume["id"]).status_code == 404


PLATFORM_JD = "Platform Engineer\nRequirements\n- Run production workloads on Kubernetes\n- Terraform"
ASHA = {
    **DATA,
    "personal": {**DATA["personal"], "name": "Asha Rao", "headline": "Platform Engineer"},
    "summary": "",
    "experience": [
        {
            "role": "Platform Engineer",
            "company": "Acme Corp",
            "location": "",
            "start": "2019",
            "end": "2024",
            "current": False,
            "bullets": ["Wrote Terraform modules for 12 teams"],
        },
        {
            "role": "Sysadmin",
            "company": "Beta Ltd",
            "location": "",
            "start": "2016",
            "end": "2019",
            "current": False,
            "bullets": ["Ran Linux servers"],
        },
    ],
    "skills": ["Terraform", "Linux"],
}


def hub_scan(client, headers, resume_id: int, title: str = "Platform", jd: str = PLATFORM_JD) -> dict:
    response = client.post(f"/api/resumes/{resume_id}/scan", json={"title": title, "jd_text": jd}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


class TestReportEditsReachTheResume:
    """Bug: report edits changed only the audit's text, so the Hub's next scan of the saved resume lost them."""

    def test_check_in_round_trip_keeps_the_score(self, client, user_headers, monkeypatch):
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        resume = create(client, user_headers, data=ASHA)
        scanned = hub_scan(client, user_headers, resume["id"])
        audit = client.get(f"/api/audits/{scanned['audit_id']}", headers=user_headers).json()
        version = audit["versions"][-1]
        answer = [{"requirement_id": "R1", "label": "Kubernetes", "answer": "yes"}]
        client.put(f"/api/audits/{audit['id']}/answers", json=answer, headers=user_headers)
        end = version["metrics"]["resume_map"]["roles"][0]["end_line"]
        bullet = "• Deployed 40 services on Kubernetes, cutting release time 30%"
        edit = {
            "type": "insert_after_line",
            "line": end,
            "old": version["resume_text"].splitlines()[end],
            "text": bullet,
            "requirement_id": "R1",
        }
        response = client.post(
            f"/api/audits/{audit['id']}/edits", json={"edits": [edit], "source": "checkin"}, headers=user_headers
        )
        assert response.status_code == 200, response.text
        assert response.json()["resume_updated"] is True
        edited = response.json()["versions"][-1]["metrics"]["overall"]
        saved = client.get(f"/api/resumes/{resume['id']}", headers=user_headers).json()["data"]
        assert saved["experience"][0]["bullets"] == [ASHA["experience"][0]["bullets"][0], bullet[2:]]
        again = hub_scan(client, user_headers, resume["id"])
        assert again["audit_id"] == audit["id"] and again["overall"] >= edited > scanned["overall"]

    def test_bridge_and_truth_guard_lines_are_found_in_the_data(self):
        data = copy.deepcopy(ASHA)
        data["skills"] = ["Kubernetes", "Terraform", "Python"]
        missed = apply_line_edits(
            data,
            [
                ("- Wrote Terraform modules for 12 teams", "- Wrote Terraform modules on Kubernetes for 12 teams"),
                ("Kubernetes, Terraform, Python", "Terraform, Python"),
            ],
            [],
        )
        assert missed == []
        assert data["experience"][0]["bullets"] == ["Wrote Terraform modules on Kubernetes for 12 teams"]
        assert data["skills"] == ["Terraform", "Python"]
        assert apply_line_edits(data, [("- Ran Linux servers", "")], []) == []
        assert data["experience"][1]["bullets"] == []

    def test_a_line_not_in_the_saved_resume_is_flagged_not_guessed(self, client, user_headers, monkeypatch):
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        resume = create(client, user_headers)  # Pat Lee's resume, linked to text that isn't it
        text = (
            "Asha Rao\nPlatform Engineer\nExperience\nAcme Corp, 2019 - 2024\n"
            "Wrote Terraform modules for 12 teams\nBeta Ltd, 2016 - 2019\nRan Linux servers"
        )
        body = {"title": "Platform", "jd_text": PLATFORM_JD, "resume_text": text, "resume_id": resume["id"]}
        audit = client.post("/api/audits", json=body, headers=user_headers).json()
        assert audit["resume_id"] == resume["id"]
        client.put(
            f"/api/audits/{audit['id']}/answers",
            json=[{"requirement_id": "R1", "label": "Kubernetes", "answer": "yes"}],
            headers=user_headers,
        )
        version = audit["versions"][0]
        end = version["metrics"]["resume_map"]["roles"][0]["end_line"]
        edit = {
            "type": "insert_after_line",
            "line": end,
            "old": text.splitlines()[end],
            "text": "• Ran Kubernetes clusters",
            "requirement_id": "R1",
        }
        response = client.post(
            f"/api/audits/{audit['id']}/edits", json={"edits": [edit], "source": "checkin"}, headers=user_headers
        )
        assert response.status_code == 200 and response.json()["resume_updated"] is False
        assert "Ran Kubernetes clusters" in response.json()["versions"][-1]["resume_text"]
        assert client.get(f"/api/resumes/{resume['id']}", headers=user_headers).json()["data"] == resume["data"]


class TestStandaloneAudits:
    """Bug: GET /api/resumes made a resume for every standalone audit, named after the job and always "upload"."""

    TEXT = TestImports.TEXT

    def post(self, client, headers, **extra) -> dict:
        body = {"title": "Staff Engineer at Globex", "jd_text": SAMPLE_JD, "resume_text": self.TEXT, **extra}
        response = client.post("/api/audits", json=body, headers=headers)
        assert response.status_code == 201, response.text
        return response.json()

    def test_adopted_once_at_creation_named_after_the_candidate(self, client, user_headers):
        before = len(client.get("/api/resumes", headers=user_headers).json())
        audit = self.post(client, user_headers)
        resume = client.get(f"/api/resumes/{audit['resume_id']}", headers=user_headers).json()
        assert (resume["title"], resume["source"]) == ("Pat Lee - Backend Engineer", "paste")
        assert resume["data"]["personal"]["phone"] == "+91 98765 43210"
        # The same text again links to the same resume; listing never creates one.
        assert self.post(client, user_headers, title="Other job")["resume_id"] == audit["resume_id"]
        for _ in range(2):
            assert len(client.get("/api/resumes", headers=user_headers).json()) == before + 1

    def test_an_upload_is_source_upload(self, client, user_headers):
        file_check = {"kind": "txt", "pages": None, "checks": []}
        audit = self.post(client, user_headers, resume_text=self.TEXT + "\nLANGUAGES\nTamil", file_check=file_check)
        assert client.get(f"/api/resumes/{audit['resume_id']}", headers=user_headers).json()["source"] == "upload"

    def test_resume_id_links_to_that_resume_and_must_be_yours(self, client, user_headers, admin_headers):
        resume = create(client, user_headers)
        before = len(client.get("/api/resumes", headers=user_headers).json())
        assert self.post(client, user_headers, resume_id=resume["id"])["resume_id"] == resume["id"]
        assert len(client.get("/api/resumes", headers=user_headers).json()) == before
        body = {"title": "x job", "jd_text": SAMPLE_JD, "resume_text": self.TEXT, "resume_id": resume["id"]}
        assert client.post("/api/audits", json=body, headers=admin_headers).status_code == 404


class TestParsing:
    def test_a_date_range_is_not_a_phone_number(self):
        """Bug: "2016 - 2020" was read as the phone number."""
        data = parse_resume_text("Pat Lee\nBackend Engineer\nEXPERIENCE\nDeveloper, Acme (2016 - 2020)\n- Built APIs")
        assert data["personal"]["phone"] == ""
        assert find_phone("2016 - 2020 | +1 (555) 123-4567") == "+1 (555) 123-4567"
        assert find_phone("2012 2014 2016 2018 2020") == ""

    def test_title_company_then_a_date_line_is_a_new_role(self):
        """Bug: "Software Engineer, Beta Logistics" became a bullet of the first job and job 2 had no title."""
        text = (
            "Pat Lee\nBackend Engineer\nEXPERIENCE\n"
            "Senior Software Engineer, Acme Payments\n2020 - Present\n- Built payment APIs in Go\n- Led a team of 4\n"
            "Software Engineer, Beta Logistics\n2016 - 2020\n- Developed Python Django services\n"
            "EDUCATION\nB.Tech, Anna University, 2016"
        )
        first_bullets = ["Built payment APIs in Go", "Led a team of 4"]
        roles = [
            (e["role"], e["company"], e["start"], e["end"], e["current"], e["bullets"])
            for e in parse_resume_text(text)["experience"]
        ]
        assert roles == [
            ("Senior Software Engineer", "Acme Payments", "2020", "", True, first_bullets),
            ("Software Engineer", "Beta Logistics", "2016", "2020", False, ["Developed Python Django services"]),
        ]

    def test_other_role_layouts_still_parse(self):
        text = (
            "Pat Lee\nEXPERIENCE\nDeveloper at Acme (2019 - Present)\n- Built APIs\nthat scale\n"
            "Tester, Beta, 2016 - 2019\n- Wrote tests\nQA Lead\nGamma Corp\n- Ran releases"
        )
        roles = [(e["role"], e["company"], e["bullets"]) for e in parse_resume_text(text)["experience"]]
        assert roles == [
            ("Developer", "Acme", ["Built APIs that scale"]),
            ("Tester", "Beta", ["Wrote tests", "QA Lead", "Gamma Corp", "Ran releases"]),
        ]
        assert [e["role"] for e in parse_resume_text(PLATFORM_RESUME)["experience"]] == [
            "Senior Platform Engineer",
            "Platform Engineer",
        ]

    @staticmethod
    def jobs(text: str) -> list[tuple]:
        return [(e["role"], e["company"], e["location"], e["start"]) for e in parse_resume_text(text)["experience"]]

    def test_company_is_filled_in_every_common_layout(self):
        """Bug: an imported role came through with no company, or with the company in the title."""
        text = (
            "Ravi Kumar\nWORK EXPERIENCE\n"
            "Tata Consultancy Services | Senior Software Engineer | Jan 2020 – Present\n• Built APIs\n"
            "Data Engineer\nAccenture Solutions Pvt Ltd\nJune 2018 - Dec 2019\n- Built pipelines\n"
            "CAPGEMINI INDIA\nConsultant\nApr 2016 - May 2018\n• Migrated services\n"
            "Zoho Corporation, Chennai\nSoftware Developer | Jun 2014 - Mar 2016\n• Built CRM features\n"
            "Backend Engineer Jan 2012 – May 2014\nContoso Health · Seattle, WA\nBuilt a GraphQL API in Python\n"
            "Developer at Wipro Technologies\n(Jan 2010 - Dec 2011)\n• Wrote reports"
        )
        assert self.jobs(text) == [
            ("Senior Software Engineer", "Tata Consultancy Services", "", "2020-01"),
            ("Data Engineer", "Accenture Solutions Pvt Ltd", "", "2018-06"),
            ("Consultant", "CAPGEMINI INDIA", "", "2016-04"),
            ("Software Developer", "Zoho Corporation", "Chennai", "2014-06"),
            ("Backend Engineer", "Contoso Health", "Seattle, WA", "2012-01"),
            ("Developer", "Wipro Technologies", "", "2010-01"),
        ]

    def test_company_labels_and_bullets_stay_with_their_role(self):
        text = (
            "Ravi Kumar\nEXPERIENCE\nCompany: Infosys Limited\nDesignation: Test Engineer\n"
            "Duration: Jan 2019 - Present\nResponsibilities:\n• Wrote test plans\n"
            "Test Lead, Mphasis\n2016 - 2018\n• Led a team of 4"
        )
        roles = [(e["role"], e["company"], e["start"], e["bullets"]) for e in parse_resume_text(text)["experience"]]
        assert roles == [
            ("Test Engineer", "Infosys Limited", "2019-01", ["Wrote test plans"]),
            ("Test Lead", "Mphasis", "2016", ["Led a team of 4"]),
        ]

    def test_projects_section_is_read(self):
        """Bug: projects were never read from an imported resume."""
        text = (
            "Ravi Kumar\nKEY PROJECTS\n"
            "Project: Customer Onboarding Portal\nClient: HDFC Bank\nRole: Backend Developer\n"
            "Duration: Mar 2021 – Present\nTechnologies: Java, Spring Boot, Kafka\n"
            "• Designed KYC verification APIs\n• Reduced onboarding time by 40%\n"
            "Project: Claims System | Client: Aetna\nEnvironment: Java, MySQL\n• Wrote validation rules\n"
            "Retail Analytics — Walmart Labs\n- Built a data lake on S3\n"
            "Budget Tracker | React Native, Firebase | github.com/ravi/budget\n• Tracks spending for 500 users\n"
            "EDUCATION\nB.E., Anna University, 2016"
        )
        projects = parse_resume_text(text)["projects"]
        assert [(x["name"], x["org"]) for x in projects] == [
            ("Customer Onboarding Portal", "HDFC Bank"),
            ("Claims System", "Aetna"),
            ("Retail Analytics", "Walmart Labs"),
            ("Budget Tracker", ""),
        ]
        first = projects[0]
        assert (first["role"], first["start"], first["current"]) == ("Backend Developer", "2021-03", True)
        assert first["skills"] == ["Java", "Spring Boot", "Kafka"]
        assert first["responsibilities"] == ["Designed KYC verification APIs", "Reduced onboarding time by 40%"]
        assert projects[3]["link"] == "github.com/ravi/budget"
        assert projects[3]["skills"] == ["React Native", "Firebase"]

    def test_projects_listed_under_a_job_become_projects(self):
        text = (
            "Ravi Kumar\nPROFESSIONAL EXPERIENCE\nTech Mahindra – QA Engineer\nJan 2020 – Till Date\n"
            "Project #1: Telecom Billing Automation\nClient: Vodafone UK\nDuration: Jan 2020 – Dec 2021\n"
            "Environment: Selenium, Java\n• Automated 300 regression tests\n"
            "L&T Infotech, Mumbai\nTest Engineer\n08/2017 - 12/2019\n• Ran manual tests\n"
            "Project Details\nProject #1: Inventory App\nOrganization: Reliance Retail\n"
            "Responsibilities:\nBuilt stock APIs\nIntegrated the payment gateway"
        )
        data = parse_resume_text(text)
        assert [(e["role"], e["company"], e["location"]) for e in data["experience"]] == [
            ("QA Engineer", "Tech Mahindra", ""),
            ("Test Engineer", "L&T Infotech", "Mumbai"),
        ]
        assert data["experience"][1]["bullets"] == ["Ran manual tests"]
        projects = {x["name"]: x for x in data["projects"]}
        assert projects["Telecom Billing Automation"]["org"] == "Vodafone UK"
        assert projects["Telecom Billing Automation"]["end"] == "2021-12"
        assert projects["Telecom Billing Automation"]["responsibilities"] == ["Automated 300 regression tests"]
        assert projects["Inventory App"]["org"] == "Reliance Retail"
        assert projects["Inventory App"]["responsibilities"] == ["Built stock APIs", "Integrated the payment gateway"]

    @pytest.mark.parametrize(
        ("header", "location", "linkedin"),
        [
            (
                "Chennai, Tamil Nadu | +91 98765 43210 | ravi@gmail.com | linkedin.com/in/ravik",
                "Chennai, Tamil Nadu",
                "linkedin.com/in/ravik",
            ),
            (
                "ravi@gmail.com\nLinkedIn: https://www.linkedin.com/in/ravi-kumar-12/\nLocation: Bengaluru, India",
                "Bengaluru, India",
                "linkedin.com/in/ravi-kumar-12",
            ),
            (
                "Bengaluru, Karnataka, India • ravi@gmail.com • +91 99000 11223 • in.linkedin.com/in/ravik",
                "Bengaluru, Karnataka, India",
                "linkedin.com/in/ravik",
            ),
            ("Mobile: 9845012345\nAddress: 12, 3rd Cross, Jayanagar, Bangalore - 560041", "Jayanagar, Bangalore", ""),
            ("ravi@gmail.com | Hyderabad\nLinkedIn: ravi-kumar-dev", "Hyderabad", "linkedin.com/in/ravi-kumar-dev"),
            # A side-rail contact block lands after the experience, its URL wrapped onto the next line.
            ("", "Portland, OR", "linkedin.com/in/ravi-kumar-example"),
        ],
    )
    def test_location_and_linkedin_are_filled_in(self, header, location, linkedin):
        """Bug: the location and LinkedIn URL stayed empty though the resume had them."""
        rail = (
            ""
            if header
            else "ravi@example.com\n+1 (415) 555-0142\nPortland, OR\nlinkedin.com/in/ravi-kumar-examp\nle\n"
        )
        text = (
            f"Ravi Kumar\nBackend Engineer\n{header}\nEXPERIENCE\nEngineer, Acme (2019 - Present)\n- Built APIs\n{rail}"
        )
        personal = parse_resume_text(text)["personal"]
        assert (personal["location"], personal["linkedin"]) == (location, linkedin)
        assert personal["headline"] == "Backend Engineer"

    def test_a_projects_org_is_in_the_scan_text(self):
        data = {**DATA, "projects": [{"name": "Billing Portal", "org": "Acme Bank", "role": "Lead"}]}
        assert "Billing Portal · Acme Bank, Lead" in render_text(data)

    def test_claude_extraction_keeps_project_org_dates_and_link(self, monkeypatch):
        from app.studio import ai

        project = {
            "name": "Billing Portal",
            "org": "Acme Bank",
            "link": "github.com/x/billing",
            "role": "Lead",
            "start": "2021-01",
            "end": "",
            "current": True,
            "desc": "",
            "responsibilities": ["Built invoice APIs"],
            "skills": ["Go"],
        }
        personal = dict.fromkeys(
            ("name", "headline", "email", "phone", "location", "website", "linkedin", "github"), ""
        )
        out = ai._Resume.model_validate(
            {
                "domain": "Technology",
                "level": "Experienced",
                "personal": personal,
                "summary": "",
                "experience": [],
                "education": [],
                "skills": [],
                "projects": [project],
                "certifications": [],
                "languages": [],
                "achievements": [],
            }
        )
        monkeypatch.setattr(ai, "_call", lambda *args: out)
        data, mode = ai.extract_resume("resume text")
        assert mode == "claude"
        assert data["projects"] == [project]


class TestOneCoverLetter:
    """Bug: the Resume builder's letter ignored the JD; it now delegates to the audit report's evidence letter."""

    def test_a_resume_with_a_scan_gets_the_audit_letter(self, client, user_headers):
        resume = create(client, user_headers)
        scanned = hub_scan(client, user_headers, resume["id"], "Principal Architect", SAMPLE_JD)
        body = {"data": DATA, "resume_id": resume["id"], "jd": SAMPLE_JD}
        out = client.post("/api/resumes/ai/cover-letter", json=body, headers=user_headers).json()
        report = client.get(f"/api/audits/{scanned['audit_id']}/versions/v1.0/cover-letter", headers=user_headers)
        assert out["mode"] == "evidence" and out["text"] == report.json()["text"]
        assert (out["audit_id"], out["version_label"]) == (scanned["audit_id"], "v1.0")

    def test_a_jd_alone_is_scanned_for_the_letter(self, client, user_headers):
        body = {"data": DATA, "role": "Principal Architect", "jd": SAMPLE_JD}
        out = client.post("/api/resumes/ai/cover-letter", json=body, headers=user_headers).json()
        assert out["mode"] == "evidence" and out["audit_id"] is None
        assert "apply for the Principal Solutions Architect role" in out["text"] and "Pat Lee" in out["text"]

    def test_someone_elses_resume_is_404(self, client, user_headers, admin_headers):
        resume = create(client, user_headers)
        body = {"data": DATA, "resume_id": resume["id"]}
        assert client.post("/api/resumes/ai/cover-letter", json=body, headers=admin_headers).status_code == 404


class TestExpiredTrial:
    """One rule: scans, JD matching, possible Claude calls and imports need access; your own saved work doesn't."""

    def test_saved_work_stays_usable_new_work_is_402(self, client, user_headers):
        resume = create(client, user_headers)
        scanned = hub_scan(client, user_headers, resume["id"], "Principal Architect", SAMPLE_JD)
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == "sarah@cyber.io"))
            user.expiry_date = datetime.now(UTC) - timedelta(days=1)
            db.commit()
        rid = resume["id"]
        assert (
            client.patch(f"/api/resumes/{rid}", json={"template_id": "nimbus"}, headers=user_headers).status_code == 200
        )
        assert client.post(f"/api/resumes/{rid}/duplicate", headers=user_headers).status_code == 201
        assert (
            client.get(
                f"/api/audits/{scanned['audit_id']}/versions/v1.0/cover-letter", headers=user_headers
            ).status_code
            == 200
        )
        letter = {"data": DATA, "resume_id": rid}
        assert client.post("/api/resumes/ai/cover-letter", json=letter, headers=user_headers).status_code == 200
        blocked = [
            ("/api/resumes/ai/cover-letter", {"data": DATA}),
            ("/api/resumes/ai/improve", {"kind": "summary", "data": DATA}),
            ("/api/resumes/ai/jd-match", {"data": DATA, "jd": SAMPLE_JD}),
            ("/api/resumes/import/linkedin", {"url": "linkedin.com/in/pat-lee"}),
            (f"/api/resumes/{rid}/scan", {"title": "Data Engineer", "jd_text": SAMPLE_JD}),
        ]
        for url, body in blocked:
            response = client.post(url, json=body, headers=user_headers)
            assert response.status_code == 402, url
            detail = response.json()["detail"]
            assert "keep using Skora" in detail and "saved work is still here" in detail


class TestImproveBulletVerbs:
    def test_keeps_an_irregular_past_tense_opener(self):
        out = improve_bullet("Ran containers on OpenShift with ARM templates")
        assert out.startswith("Ran containers on OpenShift")
        assert not out.startswith("Delivered")

    def test_keeps_a_regular_past_tense_opener(self):
        assert improve_bullet("Used Terraform for 12 environments").startswith("Used Terraform")

    def test_still_adds_a_verb_to_a_noun_phrase(self):
        assert improve_bullet("release automation for the payments team across regions").startswith(
            "Led release automation"
        )

    def test_keeps_the_capital_of_a_technology_name(self):
        assert improve_bullet("Jenkins pipelines for 40 services across 3 environments") == (
            "Automated Jenkins pipelines for 40 services across 3 environments"
        )
        assert improve_bullet("Kubernetes clusters for 40 services").endswith("Kubernetes clusters for 40 services")
