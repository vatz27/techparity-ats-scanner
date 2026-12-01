"""Hiring Hub (/api/hiring): job openings, JD review, enhance and fixes, Suggested profiles and outreach email."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.models import TalentResume, User, utcnow
from app.studio import mailer
from tests.conftest import headers_for
from tests.test_resumes import create as create_resume
from tests.test_resumes import employer_only
from tests.test_talent import make_recruiter

JD_HTML = (
    "<p><b>About us</b></p><p>We're a fast-growing fintech.</p><p><b>Responsibilities</b></p>"
    "<p>Responsible for building APIs in .NET.</p><p>Responsible for code reviews.</p><p><b>Requirements</b></p>"
    "<p>Rockstar developer who can work under pressure.</p>"
    "<p>Must have 6 years of C#, .NET 8, ASP.NET Core, SQL Server, Azure.</p>"
    "<p>Nice to have: Docker, Kubernetes, React.</p>"
)
JOB = {"role": "Senior .NET Developer", "client": "Globex", "country": "India", "city": "Chennai", "status": "Open",
       "expiry_date": "2026-12-31", "years": 6, "skills": "C#, Azure", "jd_html": JD_HTML}  # fmt: skip


def new_job(client, headers, **overrides) -> dict:
    response = client.post("/api/hiring/jobs", json={**JOB, **overrides}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def admin_job(client, admin_headers, role_prefix: str) -> dict:
    jobs = client.get("/api/hiring/jobs", headers=admin_headers).json()
    return next(j for j in jobs if j["role"].startswith(role_prefix))


class TestAccess:
    def test_needs_sign_in(self, client):
        assert client.get("/api/hiring/jobs").status_code == 401

    def test_job_seeker_only_is_403(self, client, user_headers):
        assert client.get("/api/hiring/jobs", headers=user_headers).status_code == 403
        assert client.post("/api/hiring/jobs", json=JOB, headers=user_headers).status_code == 403
        body = {"role": "Dev", "jd_html": JD_HTML}
        assert client.post("/api/hiring/enhance", json=body, headers=user_headers).status_code == 403

    def test_jobs_are_private_admins_included(self, client, admin_headers):
        recruiter = make_recruiter(client, admin_headers)
        theirs = new_job(client, recruiter)
        assert client.get(f"/api/hiring/jobs/{theirs['id']}", headers=admin_headers).status_code == 404
        mine = admin_job(client, admin_headers, "Backend")
        for method, path in [("get", ""), ("patch", ""), ("delete", ""), ("post", "/review"),
                             ("get", "/profiles")]:  # fmt: skip
            kwargs = {"json": {}} if method == "patch" else {}
            response = getattr(client, method)(f"/api/hiring/jobs/{mine['id']}{path}", headers=recruiter, **kwargs)
            assert response.status_code == 404, (method, path)
        assert [j["id"] for j in client.get("/api/hiring/jobs", headers=recruiter).json()] == [theirs["id"]]


class TestJobs:
    def test_seeded_demo_jobs(self, client, admin_headers):
        jobs = client.get("/api/hiring/jobs", headers=admin_headers).json()
        assert len(jobs) == 3
        assert {j["status"] for j in jobs} == {"Open", "In Progress", "Draft"}
        backend = next(j for j in jobs if j["role"].startswith("Backend"))
        assert backend["location"] == "Bengaluru, India" and backend["candidates"] == 0
        assert set(backend) == {"id", "role", "client", "country", "city", "location", "status", "expiry_date", "years",
                                "skills", "jd_html", "jd_text", "enhanced", "quality", "candidates", "ranked", "strong",
                                "best_fit", "updated_at"}  # fmt: skip

    def test_create_derives_text_and_sanitises_html(self, client, admin_headers):
        html = JD_HTML + '<script>alert(1)</script><p onclick="x()">Location: Chennai</p><a href="javascript:x">y</a>'
        job = new_job(client, admin_headers, jd_html=html)
        assert "<script" not in job["jd_html"] and "onclick" not in job["jd_html"] and "href" not in job["jd_html"]
        assert "alert" not in job["jd_text"]
        assert job["jd_text"].startswith("About us\nWe're a fast-growing fintech.\nResponsibilities\n")
        assert job["location"] == "Chennai, India" and job["expiry_date"] == "2026-12-31" and job["quality"] is None
        assert client.get(f"/api/hiring/jobs/{job['id']}", headers=admin_headers).json() == job

    def test_country_only_location(self, client, admin_headers):
        assert new_job(client, admin_headers, city=None)["location"] == "India"

    def test_patch(self, client, admin_headers):
        job = new_job(client, admin_headers)
        body = {"status": "Completed", "city": "", "jd_html": "<p>New description for the role with C# and Azure.</p>"}
        response = client.patch(f"/api/hiring/jobs/{job['id']}", json=body, headers=admin_headers)
        assert response.status_code == 200, response.text
        out = response.json()
        assert out["status"] == "Completed" and out["city"] is None and out["location"] == "India"
        assert out["jd_text"] == "New description for the role with C# and Azure." and out["role"] == JOB["role"]

    @pytest.mark.parametrize(
        "change",
        [{"status": "Closed"}, {"country": ""}, {"role": "x"}, {"years": -1}, {"expiry_date": "soon"},
         {"jd_html": None}],
    )  # fmt: skip
    def test_validation(self, client, admin_headers, change):
        body = {**JOB, **change}
        if change.get("jd_html", "") is None:
            body.pop("jd_html")
        assert client.post("/api/hiring/jobs", json=body, headers=admin_headers).status_code == 422

    def test_patch_validation(self, client, admin_headers):
        job = new_job(client, admin_headers)
        response = client.patch(f"/api/hiring/jobs/{job['id']}", json={"status": "Paused"}, headers=admin_headers)
        assert response.status_code == 422


class TestJdWork:
    def test_enhance_rules(self, client, admin_headers):
        body = {"role": "Senior .NET Developer", "location": "Chennai, India", "jd_html": JD_HTML,
                "skills": "C#, Azure, Terraform", "years": 6}  # fmt: skip
        response = client.post("/api/hiring/enhance", json=body, headers=admin_headers)
        assert response.status_code == 200, response.text
        out = response.json()
        assert out["mode"] == "rules"
        html = out["jd_html"]
        for heading in ("What you'll do", "What you'll bring (must have)", "Nice to have", "What we offer"):
            assert f"<p><b>{heading}</b></p>" in html
        assert "Rockstar" not in html and "rockstar" not in html
        assert "<li>Build APIs in .NET.</li>" in html and "6+ years of C#" in html and "Terraform" in html
        assert "Docker, Kubernetes, React." in html

    def test_enhance_validation(self, client, admin_headers):
        assert client.post("/api/hiring/enhance", json={"jd_html": JD_HTML}, headers=admin_headers).status_code == 422

    def test_review_stores_quality(self, client, admin_headers):
        job = admin_job(client, admin_headers, "DevOps")
        response = client.post(f"/api/hiring/jobs/{job['id']}/review", headers=admin_headers)
        assert response.status_code == 200, response.text
        review = response.json()
        assert set(review) == {"quality", "level", "years", "words", "skills", "categories", "suggestions", "strengths",
                               "roles", "tailored_jd", "mode"}  # fmt: skip
        assert review["mode"] == "rules" and review["years"] == 4 and "Azure" in review["skills"]
        ids = {s["id"]: s for s in review["suggestions"]}
        assert ids["inclusive"]["severity"] == "high" and ids["title"]["severity"] == "med"
        location_fix = {"op": "append", "find": None, "to": "Location: Dubai, United Arab Emirates"}
        assert ids["location"]["fixes"] == [location_fix]
        assert all(isinstance(s["evidence"], list) for s in review["suggestions"])
        assert review["roles"] and review["roles"][0]["title"]
        assert client.get(f"/api/hiring/jobs/{job['id']}", headers=admin_headers).json()["quality"] == review["quality"]

    def test_apply_some_then_all_fixes(self, client, admin_headers):
        job = admin_job(client, admin_headers, "DevOps")
        before = client.post(f"/api/hiring/jobs/{job['id']}/review", headers=admin_headers).json()
        path = f"/api/hiring/jobs/{job['id']}/apply-fixes"
        one = client.post(path, json={"ids": ["inclusive"]}, headers=admin_headers)
        assert one.status_code == 200, one.text
        assert "Rockstar" not in one.json()["job"]["jd_text"] and "Skilled who" in one.json()["job"]["jd_text"]
        assert "inclusive" not in {s["id"] for s in one.json()["review"]["suggestions"]}
        everything = client.post(f"/api/hiring/jobs/{job['id']}/apply-fixes", json={}, headers=admin_headers).json()
        assert everything["review"]["quality"] > before["quality"]
        assert everything["job"]["quality"] == everything["review"]["quality"]
        assert everything["job"]["jd_text"].startswith("DevOps Engineer (Azure)")
        assert "<p><b>Requirements</b></p><ul><li>" in everything["job"]["jd_html"]

    def test_use_tailored(self, client, admin_headers):
        job = admin_job(client, admin_headers, "Backend")
        tailored = client.post(f"/api/hiring/jobs/{job['id']}/review", headers=admin_headers).json()["tailored_jd"]
        response = client.post(f"/api/hiring/jobs/{job['id']}/use-tailored", json={"text": tailored},
                               headers=admin_headers)  # fmt: skip
        assert response.status_code == 200, response.text
        out = response.json()
        assert "<ul><li>" in out["job"]["jd_html"] and out["job"]["quality"] == out["review"]["quality"]
        short = client.post(f"/api/hiring/jobs/{job['id']}/use-tailored", json={"text": "tiny"}, headers=admin_headers)
        assert short.status_code == 422

    def test_review_needs_a_description(self, client, admin_headers):
        job = new_job(client, admin_headers, jd_html="<p>Soon</p>", status="Draft")
        response = client.post(f"/api/hiring/jobs/{job['id']}/review", headers=admin_headers)
        assert response.status_code == 422 and "job description" in response.json()["detail"]
        assert client.get(f"/api/hiring/jobs/{job['id']}/profiles", headers=admin_headers).status_code == 422


class TestProfilesAndEmail:
    def profiles(self, client, headers, job_id) -> list[dict]:
        response = client.get(f"/api/hiring/jobs/{job_id}/profiles", headers=headers)
        assert response.status_code == 200, response.text
        return response.json()["profiles"]

    def email(self, client, headers, job_id, key, **overrides):
        body = {"key": key, "subject": "{role} at {company}", "from_name": "Alex",
                "body": "Hi {first_name}, your {matched_skills} fit our {role} role in {location}. {from_name}",
                **overrides}  # fmt: skip
        return client.post(f"/api/hiring/jobs/{job_id}/email", json=body, headers=headers)

    def test_platform_resumes_open_to_employers_plus_own_pool(self, client, admin_headers, user_headers):
        job = admin_job(client, admin_headers, "DevOps")
        profiles = self.profiles(client, admin_headers, job["id"])
        sources = [p["source"] for p in profiles]
        assert sources.count("platform") == 1 and sources.count("pool") == 6
        platform = next(p for p in profiles if p["source"] == "platform")
        assert platform["name"] == "Sarah Chen" and platform["email"] == "sarah@cyber.io"
        assert [p["fit"] for p in profiles] == sorted((p["fit"] for p in profiles), reverse=True)
        assert set(profiles[0]) == {"key", "source", "name", "headline", "location", "email", "fit", "label",
                                    "matched", "partial", "missing", "total_years", "relevant_years",
                                    "contacted"}  # fmt: skip
        stored = client.get(f"/api/hiring/jobs/{job['id']}", headers=admin_headers).json()
        assert stored["ranked"] == 7 and stored["best_fit"] == profiles[0]["fit"]
        assert stored["strong"] == sum(p["fit"] >= 80 for p in profiles)

        # Closing the resume to employers takes it out; a draft that is not open never appears.
        for resume in client.get("/api/resumes", headers=user_headers).json():
            client.patch(f"/api/resumes/{resume['id']}", json={"open_to_employers": False}, headers=user_headers)
        assert all(p["source"] == "pool" for p in self.profiles(client, admin_headers, job["id"]))

    def test_another_employers_pool_is_never_shown(self, client, admin_headers):
        employer = employer_only(client, admin_headers)
        job = new_job(client, employer)
        profiles = self.profiles(client, employer, job["id"])
        assert [(p["source"], p["name"]) for p in profiles] == [("platform", "Sarah Chen")]

    def test_own_resumes_are_not_suggested(self, client, admin_headers):
        recruiter = make_recruiter(client, admin_headers)  # Sarah, now on both sides
        job = new_job(client, recruiter)
        assert self.profiles(client, recruiter, job["id"]) == []

    def test_email_pool_candidate(self, client, admin_headers, caplog):
        job = admin_job(client, admin_headers, "DevOps")
        priya = next(p for p in self.profiles(client, admin_headers, job["id"]) if p["name"] == "Priya Nair")
        caplog.set_level("INFO", logger=mailer.__name__)
        response = self.email(client, admin_headers, job["id"], priya["key"])
        assert response.status_code == 200, response.text
        out = response.json()
        assert out == {"sent": True, "mode": "log", "pool_id": int(priya["key"].split(":")[1])}
        assert "DevOps Engineer (Azure) at Fabrikam Logistics" in caplog.text
        assert "Hi Priya, your Azure" in caplog.text and "Dubai, United Arab Emirates. Alex" in caplog.text
        pool = client.get("/api/talent/pool", params={"job_id": job["id"]}, headers=admin_headers).json()
        [row] = pool["resumes"]
        assert row["status"] == "contacted" and row["job_id"] == job["id"] and row["job_role"] == job["role"]
        assert client.get("/api/talent/pool", headers=admin_headers).json()["total"] == 6
        again = next(p for p in self.profiles(client, admin_headers, job["id"]) if p["name"] == "Priya Nair")
        assert again["contacted"] is True
        assert client.get(f"/api/hiring/jobs/{job['id']}", headers=admin_headers).json()["candidates"] == 1

    def test_email_platform_candidate_adds_them_to_the_pool(self, client, admin_headers, monkeypatch):
        sent = []
        monkeypatch.setattr(mailer, "send_mail", lambda to, subject, body, **kw: sent.append((to, subject)) or "smtp")
        job = admin_job(client, admin_headers, "DevOps")
        sarah = next(p for p in self.profiles(client, admin_headers, job["id"]) if p["source"] == "platform")
        out = self.email(client, admin_headers, job["id"], sarah["key"]).json()
        assert out["mode"] == "smtp" and sent == [("sarah@cyber.io", "DevOps Engineer (Azure) at Fabrikam Logistics")]
        with SessionLocal() as db:
            row = db.get(TalentResume, out["pool_id"])
            assert row.origin == "TechParity" and row.status == "contacted" and row.job_id == job["id"]
            assert "Northwind Payments" in row.resume_text
        profiles = self.profiles(client, admin_headers, job["id"])
        assert [p["contacted"] for p in profiles if p["name"] == "Sarah Chen"] == [True]
        assert sum(p["name"] == "Sarah Chen" for p in profiles) == 1  # the platform resume, not a duplicate

    def test_email_needs_an_address(self, client, admin_headers):
        job = admin_job(client, admin_headers, "DevOps")
        with SessionLocal() as db:
            admin = db.scalar(select(User).where(User.email == "alex.engineer@example.com"))
            now = utcnow()
            row = TalentResume(owner_id=admin.id, name="No Mail", email=None, file_name="nomail.txt", origin="Demo",
                               resume_text="No Mail\nAzure engineer\nEXPERIENCE\n- Ran Azure and Terraform",
                               status="new", notes="", consent_at=now, created_at=now,
                               expires_at=now + timedelta(days=30))  # fmt: skip
            db.add(row)
            db.commit()
            key = f"pool:{row.id}"
        response = self.email(client, admin_headers, job["id"], key)
        assert response.status_code == 422 and response.json()["detail"] == "No email for this profile"

    def test_email_validation_and_unknown_profiles(self, client, admin_headers):
        job = admin_job(client, admin_headers, "DevOps")
        assert self.email(client, admin_headers, job["id"], "pool:9999").status_code == 404
        assert self.email(client, admin_headers, job["id"], "nonsense").status_code == 404
        key = self.profiles(client, admin_headers, job["id"])[0]["key"]
        assert self.email(client, admin_headers, job["id"], key, subject="").status_code == 422
        assert self.email(client, admin_headers, job["id"], key, body="short").status_code == 422
        response = self.email(client, admin_headers, job["id"], key, reply_to="not-an-email")
        assert response.status_code == 422

    def test_closed_resume_cannot_be_emailed(self, client, admin_headers, user_headers):
        job = admin_job(client, admin_headers, "DevOps")
        draft = create_resume(client, user_headers)  # not open to employers
        assert self.email(client, admin_headers, job["id"], f"platform:{draft['id']}").status_code == 404

    def test_delete_job_keeps_pool_rows(self, client, admin_headers):
        job = admin_job(client, admin_headers, "DevOps")
        priya = next(p for p in self.profiles(client, admin_headers, job["id"]) if p["name"] == "Priya Nair")
        pool_id = self.email(client, admin_headers, job["id"], priya["key"]).json()["pool_id"]
        assert client.delete(f"/api/hiring/jobs/{job['id']}", headers=admin_headers).status_code == 204
        assert client.get(f"/api/hiring/jobs/{job['id']}", headers=admin_headers).status_code == 404
        row = next(r for r in client.get("/api/talent/pool", headers=admin_headers).json()["resumes"]
                   if r["id"] == pool_id)  # fmt: skip
        assert row["job_id"] is None and row["job_role"] is None and row["status"] == "contacted"


def test_employer_login_helper_still_works(client, admin_headers):
    """The talent tests' make_recruiter keeps the job-seeker side: both sides at once."""
    headers = make_recruiter(client, admin_headers)
    assert client.get("/api/hiring/jobs", headers=headers).status_code == 200
    assert client.get("/api/resumes", headers=headers).status_code == 200
    assert headers_for("sarah@cyber.io")
