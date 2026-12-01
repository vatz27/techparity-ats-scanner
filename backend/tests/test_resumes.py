"""Resume builder (/api/resumes): saved resumes, imports, readiness, writing help and scans."""

import copy

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Audit
from app.seed import SAMPLE_JD
from app.studio import importers
from app.studio.text import render_text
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
    },  # fmt: skip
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
    ],  # fmt: skip
    "education": [
        {"degree": "BE Computer Science", "school": "Anna University", "start": "2014", "end": "2018", "score": ""}
    ],  # fmt: skip
    "skills": ["Python", "Kafka", "PostgreSQL"],
    "projects": [],
    "certifications": [],
    "languages": ["English"],
    "achievements": [],
    "skillRatings": {"Python": 4},
}


def employer_only(client, admin_headers, email="emp@example.com") -> dict:
    body = {"name": "Erin Employer", "email": email, "is_job_seeker": False,
            "is_recruiter": True}  # fmt: skip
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
        bad = client.patch(f"/api/resumes/{resume['id']}", json={"open_to_employers": "yes please"},
                           headers=user_headers)  # fmt: skip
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

    def test_upload_wrong_type_and_missing_file(self, client, user_headers):
        files = {"file": ("resume.exe", b"MZ" * 40, "application/octet-stream")}
        assert client.post("/api/resumes/import/upload", files=files, headers=user_headers).status_code == 415
        assert client.post("/api/resumes/import/upload", headers=user_headers).status_code == 422

    def test_linkedin_public_basics(self, client, user_headers, monkeypatch):
        page = ('<html><title>Pat Lee - Backend Engineer - Acme | LinkedIn</title>'
                '<meta property="og:description" content="I build payment systems."></html>')  # fmt: skip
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
        assert out["mode"] == "rules" and out["after"]
        if kind == "skills":
            assert not {s.lower() for s in out["after"]} & {"python", "kafka", "postgresql"}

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

        other_jd = "Data Engineer\nRequirements\n- 4+ years of Python and Spark\n- Airflow pipelines on AWS"
        second = self.scan(client, user_headers, resume["id"], title="Data Engineer", jd=other_jd).json()
        assert second["new_audit"] is False and second["audit_id"] == out["audit_id"]
        assert second["version_label"] == "v1.1"
        versions = client.get(f"/api/audits/{out['audit_id']}", headers=user_headers).json()["versions"]
        assert versions[1]["jd_text"] == other_jd and versions[0]["jd_text"] == SAMPLE_JD.strip()

        summary = client.get(f"/api/resumes/{resume['id']}", headers=user_headers).json()["last_audit"]
        assert summary["id"] == out["audit_id"] and summary["versions"] == 2 and summary["version_label"] == "v1.1"
        listed = [a for a in client.get("/api/audits", headers=user_headers).json() if a["id"] == out["audit_id"]]
        assert listed[0]["resume_id"] == resume["id"]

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

    def test_only_the_owner_scans(self, client, user_headers, admin_headers):
        resume = create(client, user_headers)
        assert self.scan(client, admin_headers, resume["id"]).status_code == 404
