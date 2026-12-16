"""Hiring Hub (/api/hiring): job openings, JD review, enhance and fixes, Suggested profiles and outreach email."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app import limits
from app.db import SessionLocal
from app.engine.semantic.parse import parse_jd
from app.models import HiringJob, JobApplication, TalentResume, User, utcnow
from app.routers import openings
from app.seed import DEMO_ADMIN_EMAIL
from app.studio import hiring, mailer
from app.studio.text import html_to_text
from tests.conftest import headers_for
from tests.test_resumes import DATA, employer_only
from tests.test_resumes import create as create_resume
from tests.test_talent import make_recruiter, pool, txt, upload, user_id

JD_HTML = (
    "<p><b>About us</b></p><p>We're a fast-growing fintech.</p><p><b>Responsibilities</b></p>"
    "<p>Responsible for building APIs in .NET.</p><p>Responsible for code reviews.</p><p><b>Requirements</b></p>"
    "<p>Rockstar developer who can work under pressure.</p>"
    "<p>Must have 6 years of C#, .NET 8, ASP.NET Core, SQL Server, Azure.</p>"
    "<p>Nice to have: Docker, Kubernetes, React.</p>"
)
JOB = {
    "role": "Senior .NET Developer",
    "client": "Globex",
    "country": "India",
    "city": "Chennai",
    "status": "Open",
    "expiry_date": "2026-12-31",
    "years": 6,
    "skills": "C#, Azure",
    "jd_html": JD_HTML,
}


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
        for method, path in [("get", ""), ("patch", ""), ("delete", ""), ("post", "/review"), ("get", "/profiles")]:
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
        assert set(backend) == {
            "id",
            "role",
            "client",
            "country",
            "city",
            "location",
            "status",
            "expiry_date",
            "years",
            "skills",
            "jd_html",
            "jd_text",
            "enhanced",
            "quality",
            "candidates",
            "posted",
            "show_company",
            "applicants",
            "ranked",
            "strong",
            "best_fit",
            "updated_at",
        }
        assert backend["posted"] is True and backend["show_company"] is True and backend["applicants"] == 0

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
        [
            {"status": "Closed"},
            {"country": ""},
            {"role": "x"},
            {"years": -1},
            {"expiry_date": "soon"},
            {"jd_html": None},
        ],
    )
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
        body = {
            "role": "Senior .NET Developer",
            "location": "Chennai, India",
            "jd_html": JD_HTML,
            "skills": "C#, Azure, Terraform",
            "years": 6,
        }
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
        assert set(review) == {
            "quality",
            "level",
            "years",
            "words",
            "skills",
            "categories",
            "suggestions",
            "strengths",
            "roles",
            "tailored_jd",
            "mode",
        }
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
        response = client.post(
            f"/api/hiring/jobs/{job['id']}/use-tailored", json={"text": tailored}, headers=admin_headers
        )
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
        body = {
            "key": key,
            "subject": "{role} at {company}",
            "from_name": "Alex",
            "body": "Hi {first_name}, your {matched_skills} fit our {role} role in {location}. {from_name}",
            **overrides,
        }
        return client.post(f"/api/hiring/jobs/{job_id}/email", json=body, headers=headers)

    def test_platform_resumes_open_to_employers_plus_own_pool(self, client, admin_headers, user_headers):
        job = admin_job(client, admin_headers, "DevOps")
        profiles = self.profiles(client, admin_headers, job["id"])
        sources = [p["source"] for p in profiles]
        assert sources.count("platform") == 1 and sources.count("pool") == 6
        platform = next(p for p in profiles if p["source"] == "platform")
        assert platform["name"] == "Sarah Chen" and platform["email"] == "sarah@cyber.io"
        assert [p["fit"] for p in profiles] == sorted((p["fit"] for p in profiles), reverse=True)
        assert set(profiles[0]) == {
            "key",
            "source",
            "name",
            "headline",
            "location",
            "email",
            "fit",
            "label",
            "matched",
            "partial",
            "missing",
            "total_years",
            "relevant_years",
            "contacted",
        }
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
        # The JD's "Must have: Azure, Terraform …" line is read as must-haves, so the email names them.
        assert "Hi Priya, your Azure, Terraform and Kubernetes fit" in caplog.text
        assert "Bicep" not in caplog.text  # "Terraform or Bicep": only the one she has is praised
        assert "Dubai, United Arab Emirates. Alex" in caplog.text
        pool = client.get("/api/talent/pool", headers=admin_headers).json()
        [row] = [r for r in pool["resumes"] if r["job_id"] == job["id"]]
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
            assert row.origin == "Skora" and row.status == "contacted" and row.job_id == job["id"]
            assert "Northwind Payments" in row.resume_text
        profiles = self.profiles(client, admin_headers, job["id"])
        assert [p["contacted"] for p in profiles if p["name"] == "Sarah Chen"] == [True]
        assert sum(p["name"] == "Sarah Chen" for p in profiles) == 1  # the platform resume, not a duplicate

    def test_email_needs_an_address(self, client, admin_headers):
        job = admin_job(client, admin_headers, "DevOps")
        with SessionLocal() as db:
            admin = db.scalar(select(User).where(User.email == "alex.engineer@example.com"))
            now = utcnow()
            row = TalentResume(
                owner_id=admin.id,
                name="No Mail",
                email=None,
                file_name="nomail.txt",
                origin="Demo",
                resume_text="No Mail\nAzure engineer\nEXPERIENCE\n- Ran Azure and Terraform",
                status="new",
                notes="",
                consent_at=now,
                created_at=now,
                expires_at=now + timedelta(days=30),
            )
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
        row = next(
            r for r in client.get("/api/talent/pool", headers=admin_headers).json()["resumes"] if r["id"] == pool_id
        )
        assert row["job_id"] is None and row["job_role"] is None and row["status"] == "contacted"


def test_employer_login_helper_still_works(client, admin_headers):
    """The talent tests' make_recruiter keeps the job-seeker side: both sides at once."""
    headers = make_recruiter(client, admin_headers)
    assert client.get("/api/hiring/jobs", headers=headers).status_code == 200
    assert client.get("/api/resumes", headers=headers).status_code == 200
    assert headers_for("sarah@cyber.io")


class TestEmployerFlowFixes:
    def profiles_out(self, client, headers, job_id) -> dict:
        response = client.get(f"/api/hiring/jobs/{job_id}/profiles", headers=headers)
        assert response.status_code == 200, response.text
        return response.json()

    def email(self, client, headers, job_id, key, **overrides):
        body = {
            "key": key,
            "subject": "{role} at {company}",
            "from_name": "Alex",
            "body": "Hi {first_name}, your {matched_skills} fit our {role} role. {from_name}",
            **overrides,
        }
        return client.post(f"/api/hiring/jobs/{job_id}/email", json=body, headers=headers)

    def test_profiles_say_when_email_only_goes_to_the_log(self, client, admin_headers):
        job = admin_job(client, admin_headers, "DevOps")
        assert self.profiles_out(client, admin_headers, job["id"])["email_mode"] == "log"

    def test_one_fit_number_per_person_and_job(self, client, admin_headers):
        """Suggested profiles and Talent Match score with the same engine and the same JD text."""
        job = admin_job(client, admin_headers, "DevOps")
        profiles = self.profiles_out(client, admin_headers, job["id"])["profiles"]
        body = {"jd_text": job["jd_text"], "title": job["role"], "location": job["location"]}
        ranked = client.post("/api/talent/match", json=body, headers=admin_headers).json()["candidates"]
        by_id = {c["resume_id"]: c["overall"] for c in ranked}
        pool_profiles = [p for p in profiles if p["source"] == "pool"]
        assert pool_profiles
        for p in pool_profiles:
            assert p["fit"] == by_id[int(p["key"].split(":")[1])], p["name"]

    def test_sign_in_email_is_never_shown(self, client, admin_headers):
        with SessionLocal() as db:
            sarah = db.scalar(select(User).where(User.email == "sarah@cyber.io"))
            for resume in sarah.resumes:
                resume.data = {**resume.data, "personal": {**resume.data["personal"], "email": ""}}
            db.commit()
        job = admin_job(client, admin_headers, "DevOps")
        platform = next(
            p for p in self.profiles_out(client, admin_headers, job["id"])["profiles"] if p["source"] == "platform"
        )
        assert platform["email"] is None
        response = self.email(client, admin_headers, job["id"], platform["key"])
        assert response.status_code == 422 and response.json()["detail"] == "No email for this profile"

    def test_email_keeps_a_later_status_and_the_first_job(self, client, admin_headers):
        devops = admin_job(client, admin_headers, "DevOps")
        backend = admin_job(client, admin_headers, "Backend")
        profiles = self.profiles_out(client, admin_headers, devops["id"])["profiles"]
        priya = next(p for p in profiles if p["name"] == "Priya Nair")
        pool_id = int(priya["key"].split(":")[1])
        assert self.email(client, admin_headers, backend["id"], priya["key"]).status_code == 200
        client.patch(f"/api/talent/pool/{pool_id}", json={"status": "interviewing"}, headers=admin_headers)
        assert self.email(client, admin_headers, devops["id"], priya["key"]).status_code == 200
        row = next(
            r for r in client.get("/api/talent/pool", headers=admin_headers).json()["resumes"] if r["id"] == pool_id
        )
        assert row["status"] == "interviewing" and row["job_id"] == backend["id"]

    def test_email_fills_company_and_never_leaves_a_gap(self, client, admin_headers, caplog):
        job = admin_job(client, admin_headers, "DevOps")
        priya = next(
            p for p in self.profiles_out(client, admin_headers, job["id"])["profiles"] if p["name"] == "Priya Nair"
        )
        caplog.set_level("INFO", logger=mailer.__name__)
        assert self.email(client, admin_headers, job["id"], priya["key"], company="Acme Hiring").status_code == 200
        assert "DevOps Engineer (Azure) at Acme Hiring" in caplog.text
        assert hiring.matched_skills([], "DevOps Engineer") == "DevOps Engineer"
        assert hiring.matched_skills(["C#", "4+ years in DevOps or platform", "Azure", "AKS", "Bicep"], "x") == (
            "C#, Azure and AKS"
        )

    def test_expired_trial_blocks_new_hiring_work_but_not_reading(self, client, admin_headers):
        headers = employer_only(client, admin_headers)
        job = new_job(client, headers)
        with SessionLocal() as db:
            db.scalar(select(User).where(User.email == "emp@example.com")).expiry_date = utcnow() - timedelta(days=1)
            db.commit()
        base = f"/api/hiring/jobs/{job['id']}"
        calls = [
            ("post", "/api/hiring/jobs", {"json": JOB}),
            ("post", "/api/hiring/enhance", {"json": {"role": "Dev", "jd_html": JD_HTML}}),
            ("post", f"{base}/review", {}),
            ("post", f"{base}/apply-fixes", {"json": {}}),
            ("post", f"{base}/use-tailored", {"json": {"text": "x" * 40}}),
            ("get", f"{base}/profiles", {}),
            ("post", f"{base}/email", {"json": {"key": "pool:1", "subject": "Hi", "body": "Hello there you"}}),
        ]
        for method, path, kwargs in calls:
            response = getattr(client, method)(path, headers=headers, **kwargs)
            assert response.status_code == 402, path
            assert "create jobs, review them and contact candidates" in response.json()["detail"]
        assert client.get("/api/hiring/jobs", headers=headers).status_code == 200
        assert client.get(base, headers=headers).status_code == 200

    def test_expired_trial_cannot_publish_by_editing(self, client, admin_headers):
        """LOGIC-5: an edit that leaves the job showing to job seekers is publishing; taking it down never is."""
        headers = employer_only(client, admin_headers)
        live, draft = new_job(client, headers), new_job(client, headers, status="Draft")
        stale = new_job(client, headers, expiry_date="2026-01-01")
        with SessionLocal() as db:
            db.scalar(select(User).where(User.email == "emp@example.com")).expiry_date = utcnow() - timedelta(days=1)
            db.commit()

        def patch(job, **body) -> int:
            return client.patch(f"/api/hiring/jobs/{job['id']}", json=body, headers=headers).status_code

        assert patch(live, role="Another Role", jd_html=JD_HTML) == 402
        assert patch(draft, status="Open") == 402
        assert patch(stale, expiry_date=None) == 402
        saved = {j["id"]: (j["role"], j["status"]) for j in client.get("/api/hiring/jobs", headers=headers).json()}
        assert saved[live["id"]] == (JOB["role"], "Open") and saved[draft["id"]][1] == "Draft"
        assert patch(draft, role="Edited Draft") == 200
        assert patch(live, posted=False) == 200
        assert patch(live, posted=True) == 402
        assert patch(live, status="Completed") == 200

    def test_enhance_does_not_repeat_a_replacement(self, client, admin_headers):
        html = "<p>Requirements</p><p>Young rockstar ninja developer with 5 years of Java and Spring Boot.</p>"
        body = {"role": "Java Developer", "jd_html": html}
        out = client.post("/api/hiring/enhance", json=body, headers=admin_headers).json()["jd_html"]
        assert "skilled skilled" not in out.lower() and "Motivated skilled developer" in out

    def test_placeholders_are_flagged(self, client, admin_headers):
        html = (
            JD_HTML
            + "<p><b>What we offer</b></p><ul><li>[Add the salary range, benefits and working pattern]</li></ul>"
        )
        job = new_job(client, admin_headers, jd_html=html)
        review = client.post(f"/api/hiring/jobs/{job['id']}/review", headers=admin_headers).json()
        found = next(s for s in review["suggestions"] if s["id"] == "placeholders")
        assert found["severity"] == "high" and found["fixes"] == []
        assert found["evidence"] == ["[Add the salary range, benefits and working pattern]"]

    def test_location_named_in_the_title_line_is_not_flagged(self, client, admin_headers):
        html = "<p><b>Senior .NET Developer</b> · Chennai, India</p>" + JD_HTML
        job = new_job(client, admin_headers, jd_html=html)
        review = client.post(f"/api/hiring/jobs/{job['id']}/review", headers=admin_headers).json()
        assert "location" not in {s["id"] for s in review["suggestions"]}
        assert "Location is stated" in review["strengths"]


# Chrome's contenteditable saves the first line bare and each later line in its own <div>.
CHROME_JD_HTML = (
    "Senior Backend Engineer<div>We build payment services.</div><div>Requirements: 5+ years of Python</div>"
    "<div>Django, PostgreSQL</div><div>Nice to have: Kubernetes</div>"
)


class TestRichTextJd:
    def test_an_opening_block_tag_starts_a_new_line(self):
        assert html_to_text(CHROME_JD_HTML).splitlines() == [
            "Senior Backend Engineer",
            "We build payment services.",
            "Requirements: 5+ years of Python",
            "Django, PostgreSQL",
            "Nice to have: Kubernetes",
        ]
        assert html_to_text("intro<p>para</p>a<br>b<h2>Head</h2><ul><li>one</li></ul>end") == (
            "intro\npara\na\nb\nHead\n- one\nend"
        )
        assert html_to_text("<b>Bold</b> and <span>inline</span> stay together") == "Bold and inline stay together"

    def test_a_chrome_jd_finds_its_must_haves(self):
        musts = {r.label for r in parse_jd(html_to_text(CHROME_JD_HTML)).requirements if r.importance == "must"}
        assert {"Python", "Django", "PostgreSQL"} <= musts


class TestProfileStatsStayFresh:
    """ranked / strong / best_fit describe the last Suggested profiles run; once the JD or the pool changes they are
    cleared, so the Hiring dashboard never adds up numbers for an old JD or a pool that changed."""

    STATS = {"ranked": 6, "strong": 2, "best_fit": 81}

    def with_stats(self, client, admin_headers, role_prefix="Backend") -> dict:
        job = admin_job(client, admin_headers, role_prefix)
        with SessionLocal() as db:
            row = db.get(HiringJob, job["id"])
            for field, value in self.STATS.items():
                setattr(row, field, value)
            db.commit()
        return job

    def stats(self, client, admin_headers, job_id) -> dict:
        job = client.get(f"/api/hiring/jobs/{job_id}", headers=admin_headers).json()
        return {field: job[field] for field in self.STATS}

    def cleared(self, client, admin_headers, job_id) -> bool:
        return self.stats(client, admin_headers, job_id) == dict.fromkeys(self.STATS)

    def test_a_real_run_sets_them_and_a_jd_edit_clears_them(self, client, admin_headers):
        job = admin_job(client, admin_headers, "DevOps")
        assert client.get(f"/api/hiring/jobs/{job['id']}/profiles", headers=admin_headers).status_code == 200
        assert self.stats(client, admin_headers, job["id"])["ranked"] is not None
        edited = client.patch(f"/api/hiring/jobs/{job['id']}", json={"jd_html": JD_HTML}, headers=admin_headers).json()
        assert (edited["ranked"], edited["strong"], edited["best_fit"]) == (None, None, None)

    def test_other_edits_and_the_same_jd_keep_them(self, client, admin_headers):
        job = self.with_stats(client, admin_headers)
        path = f"/api/hiring/jobs/{job['id']}"
        client.patch(path, json={"status": "In Progress", "jd_html": job["jd_html"]}, headers=admin_headers)
        assert self.stats(client, admin_headers, job["id"]) == self.STATS

    def test_applied_fixes_and_a_tailored_jd_clear_them(self, client, admin_headers):
        job = self.with_stats(client, admin_headers, "DevOps")
        client.post(f"/api/hiring/jobs/{job['id']}/apply-fixes", json={}, headers=admin_headers)
        assert self.cleared(client, admin_headers, job["id"])
        job = self.with_stats(client, admin_headers)
        tailored = client.post(f"/api/hiring/jobs/{job['id']}/review", headers=admin_headers).json()["tailored_jd"]
        client.post(f"/api/hiring/jobs/{job['id']}/use-tailored", json={"text": tailored}, headers=admin_headers)
        assert self.cleared(client, admin_headers, job["id"])

    def test_a_pool_upload_clears_them(self, client, admin_headers):
        from tests.test_talent import txt, upload

        job = self.with_stats(client, admin_headers)
        assert upload(client, admin_headers, txt()).status_code == 200
        assert self.cleared(client, admin_headers, job["id"])

    def test_deleting_from_the_pool_clears_them(self, client, admin_headers):
        job = self.with_stats(client, admin_headers)
        some = client.get("/api/talent/pool", headers=admin_headers).json()["resumes"][0]["id"]
        assert client.delete(f"/api/talent/pool/{some}", headers=admin_headers).status_code == 204
        assert self.cleared(client, admin_headers, job["id"])
        job = self.with_stats(client, admin_headers)
        assert client.delete("/api/talent/pool", headers=admin_headers).status_code == 204
        assert self.cleared(client, admin_headers, job["id"])

    def test_a_status_change_in_the_pool_keeps_them(self, client, admin_headers):
        job = self.with_stats(client, admin_headers)
        some = client.get("/api/talent/pool", headers=admin_headers).json()["resumes"][0]["id"]
        client.patch(f"/api/talent/pool/{some}", json={"status": "shortlisted"}, headers=admin_headers)
        assert self.stats(client, admin_headers, job["id"]) == self.STATS

    def test_another_owners_pool_change_keeps_them(self, client, admin_headers):
        from tests.test_talent import make_recruiter, txt, upload

        job = self.with_stats(client, admin_headers)
        assert upload(client, make_recruiter(client, admin_headers), txt()).status_code == 200
        assert self.stats(client, admin_headers, job["id"]) == self.STATS


# ---------------------------------------------------------------- Job openings (job-seeker side, /api/openings)

OPENING_KEYS = {
    "id",
    "role",
    "company",
    "city",
    "country",
    "years",
    "skills",
    "snippet",
    "updated_at",
    "expiry_date",
    "applied",
    "match",
}


def days(n: int) -> str:
    return (utcnow().date() + timedelta(days=n)).isoformat()


def opening_list(client, headers, **params) -> list[dict]:
    response = client.get("/api/openings", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def opening_ids(client, headers, **params) -> set[int]:
    return {o["id"] for o in opening_list(client, headers, **params)}


def posted_job(client, headers, company: str | None = "Globex", **overrides) -> dict:
    """An Open job posted to job seekers, expiring in a month; `company` is its client."""
    body = {**JOB, "client": company, "status": "Open", "expiry_date": days(30), **overrides}
    response = client.post("/api/hiring/jobs", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def apply_to(client, headers, job_id: int, resume_id: int):
    return client.post(f"/api/openings/{job_id}/apply", json={"resume_id": resume_id}, headers=headers)


def new_seeker(client, admin_headers) -> dict:
    """Nia New (nia@example.com), who has no resumes yet."""
    body = {"name": "Nia New", "email": "nia@example.com"}
    assert client.post("/api/admin/users", json=body, headers=admin_headers).status_code == 201
    return headers_for("nia@example.com")


class TestOpeningsVisibility:
    def test_only_open_posted_unexpired_jobs_show(self, client, admin_headers, user_headers):
        shown = [
            posted_job(client, admin_headers),
            posted_job(client, admin_headers, expiry_date=None),
            posted_job(client, admin_headers, expiry_date=days(0)),
        ]
        hidden = [
            posted_job(client, admin_headers, status="Draft"),
            posted_job(client, admin_headers, status="In Progress"),
            posted_job(client, admin_headers, status="Completed"),
            posted_job(client, admin_headers, expiry_date=days(-1)),
            posted_job(client, admin_headers, posted=False),
        ]
        ids = opening_ids(client, user_headers)
        assert {j["id"] for j in shown} <= ids
        assert not ids & {j["id"] for j in hidden}
        resume = create_resume(client, user_headers)
        for job in hidden:
            assert client.get(f"/api/openings/{job['id']}", headers=user_headers).status_code == 404
            assert apply_to(client, user_headers, job["id"], resume["id"]).status_code == 404

    def test_unposting_hides_a_job(self, client, admin_headers, user_headers):
        job = posted_job(client, admin_headers)
        client.patch(f"/api/hiring/jobs/{job['id']}", json={"posted": False}, headers=admin_headers)
        assert job["id"] not in opening_ids(client, user_headers)
        client.patch(f"/api/hiring/jobs/{job['id']}", json={"posted": True}, headers=admin_headers)
        assert job["id"] in opening_ids(client, user_headers)

    def test_own_jobs_and_inactive_employers_are_not_shown(self, client, admin_headers, user_headers):
        theirs = posted_job(client, employer_only(client, admin_headers))
        mine = posted_job(client, admin_headers)
        admin_sees = opening_ids(client, admin_headers)  # the admin is a job seeker too
        assert theirs["id"] in admin_sees and mine["id"] not in admin_sees
        body = {"is_active": False}
        assert client.patch(
            f"/api/admin/users/{user_id('emp@example.com')}", json=body, headers=admin_headers
        ).is_success
        assert theirs["id"] not in opening_ids(client, user_headers)

    def test_a_revoked_employers_jobs_close(self, client, admin_headers, user_headers):
        """LOGIC-4: nobody can read applications to an employer who lost employer access."""
        job = posted_job(client, employer_only(client, admin_headers))
        late = posted_job(client, headers_for("emp@example.com"))
        resume = create_resume(client, user_headers)
        assert apply_to(client, user_headers, job["id"], resume["id"]).status_code == 201
        body = {"is_recruiter": False, "is_job_seeker": True}
        revoked = client.patch(f"/api/admin/users/{user_id('emp@example.com')}", json=body, headers=admin_headers)
        assert revoked.status_code == 200, revoked.text
        assert not {job["id"], late["id"]} & opening_ids(client, user_headers)
        assert client.get(f"/api/openings/{late['id']}", headers=user_headers).status_code == 404
        assert apply_to(client, user_headers, late["id"], resume["id"]).status_code == 404
        [mine] = client.get("/api/openings/applications", headers=user_headers).json()
        assert mine["job_status"] == "Closed"

    def test_search_and_location(self, client, admin_headers, user_headers):
        elixir = posted_job(
            client, admin_headers, role="Platform Engineer", city="Pune", skills="Elixir", company="Initech"
        )
        hooli = posted_job(client, admin_headers, company="Hooli", show_company=False)
        assert opening_ids(client, user_headers, q="elixir") == {elixir["id"]}
        assert opening_ids(client, user_headers, q="Initech") == {elixir["id"]}
        assert hooli["id"] not in opening_ids(client, user_headers, q="Hooli")  # a hidden company isn't searchable
        pune = opening_ids(client, user_headers, location="pune")
        assert elixir["id"] in pune and hooli["id"] not in pune
        assert opening_ids(client, user_headers, q="%") == set()  # no wildcards

    def test_search_words_match_any_field_best_match_first(self, client, admin_headers, user_headers):
        java = posted_job(client, admin_headers, role="Backend Engineer", skills="Java, Spring Boot, Kafka")
        kafka = posted_job(client, admin_headers, role="Data Engineer", skills="Kafka, Spark")
        other = posted_job(client, admin_headers, role="Office Manager", skills="Excel")
        # "java developer" isn't one phrase anywhere: each word is a term. Every JD says "developer", so every job
        # matches, but the Java one (a skill, not just a JD word) comes first.
        found = [o["id"] for o in opening_list(client, user_headers, q="java developer")]
        assert found[0] == java["id"] and other["id"] in found
        # Comma-separated phrases (Tech Search's names): a job matching more of them ranks higher.
        found = [o["id"] for o in opening_list(client, user_headers, q="Spring Boot, Kafka")]
        assert found.index(java["id"]) < found.index(kafka["id"]) and other["id"] not in found
        assert opening_ids(client, user_headers, q="spark,  ") == {kafka["id"]}

    def test_country_and_several_places(self, client, admin_headers, user_headers):
        pune = posted_job(client, admin_headers, city="Pune", country="India")
        london = posted_job(client, admin_headers, city="London", country="United Kingdom")
        assert {pune["id"], london["id"]} <= opening_ids(client, user_headers)
        india = opening_ids(client, user_headers, country="india")
        assert pune["id"] in india and london["id"] not in india
        assert opening_ids(client, user_headers, country="United Kingdom") >= {london["id"]}
        assert pune["id"] not in opening_ids(client, user_headers, country="United Kingdom")
        assert opening_ids(client, user_headers, country="Ind") & {pune["id"]} == set()  # the country exactly
        both = opening_ids(client, user_headers, location="Pune, London")
        assert {pune["id"], london["id"]} <= both


class TestOpeningsPrivacy:
    def test_company_name_or_confidential(self, client, admin_headers, user_headers):
        named = posted_job(client, admin_headers, company="Globex")
        unnamed = posted_job(client, admin_headers, company=None)
        hidden = posted_job(client, admin_headers, company="Globex", show_company=False)
        by_id = {o["id"]: o["company"] for o in opening_list(client, user_headers)}
        assert by_id[named["id"]] == "Globex"
        assert by_id[unnamed["id"]] == "Alex Mercer"  # no client: the employer's name
        assert by_id[hidden["id"]] == "Confidential company"
        detail = client.get(f"/api/openings/{hidden['id']}", headers=user_headers)
        assert detail.json()["company"] == "Confidential company" and "Globex" not in detail.text

    def test_the_employer_is_never_exposed(self, client, admin_headers, user_headers):
        job = posted_job(client, admin_headers)
        resume = create_resume(client, user_headers)
        listed = client.get("/api/openings", headers=user_headers)
        detail = client.get(f"/api/openings/{job['id']}", headers=user_headers)
        applied = apply_to(client, user_headers, job["id"], resume["id"])
        mine = client.get("/api/openings/applications", headers=user_headers)
        for response in (listed, detail, applied, mine):
            assert response.is_success, response.text
            assert DEMO_ADMIN_EMAIL not in response.text and "owner" not in response.text
        assert all(set(o) == OPENING_KEYS for o in listed.json())
        assert set(detail.json()) == OPENING_KEYS | {"jd_text", "my_resumes"}
        assert set(applied.json()) == {"id", "job_id", "role", "company", "resume_id", "created_at", "job_status"}

    def test_employer_only_account_is_403(self, client, admin_headers):
        employer = employer_only(client, admin_headers)
        job = posted_job(client, admin_headers)
        assert client.get("/api/openings").status_code == 401
        assert client.get("/api/openings", headers=employer).status_code == 403
        assert client.get(f"/api/openings/{job['id']}", headers=employer).status_code == 403
        assert client.get("/api/openings/applications", headers=employer).status_code == 403
        assert apply_to(client, employer, job["id"], 1).status_code == 403


class TestApplying:
    def test_apply_adds_the_resume_to_the_pool_for_that_job(self, client, admin_headers, user_headers):
        job = posted_job(client, admin_headers)
        with SessionLocal() as db:
            row = db.get(HiringJob, job["id"])
            row.ranked, row.strong, row.best_fit = 6, 2, 81
            db.commit()
        # Pat Lee's resume (pat@example.com); Sarah signs in as sarah@cyber.io.
        resume = create_resume(client, user_headers)
        response = apply_to(client, user_headers, job["id"], resume["id"])
        assert response.status_code == 201, response.text
        out = response.json()
        assert (out["job_id"], out["resume_id"], out["company"], out["job_status"]) == (
            job["id"],
            resume["id"],
            "Globex",
            "Open",
        )
        pool = client.get("/api/talent/pool", headers=admin_headers).json()
        [row] = [r for r in pool["resumes"] if r["job_id"] == job["id"]]
        assert (row["name"], row["email"], row["origin"], row["status"]) == (
            "Pat Lee",
            "pat@example.com",
            "Applicant",
            "applied",
        )
        with SessionLocal() as db:
            stored = db.get(TalentResume, row["id"])
            assert "Built Kafka consumers" in stored.resume_text
            assert utcnow() - stored.consent_at < timedelta(minutes=1)
            application = db.scalar(select(JobApplication).where(JobApplication.job_id == job["id"]))
            assert (application.user_id, application.resume_id, application.talent_resume_id) == (
                user_id("sarah@cyber.io"),
                resume["id"],
                row["id"],
            )
        employer_view = client.get(f"/api/hiring/jobs/{job['id']}", headers=admin_headers).json()
        assert (employer_view["applicants"], employer_view["candidates"]) == (1, 1)
        assert (employer_view["ranked"], employer_view["strong"], employer_view["best_fit"]) == (None, None, None)
        assert next(o for o in opening_list(client, user_headers) if o["id"] == job["id"])["applied"] is True
        assert client.get(f"/api/openings/{job['id']}", headers=user_headers).json()["applied"] is True

    def test_a_second_application_is_409(self, client, admin_headers, user_headers):
        job = posted_job(client, admin_headers)
        first, second = create_resume(client, user_headers), create_resume(client, user_headers, title="Other")
        assert apply_to(client, user_headers, job["id"], first["id"]).status_code == 201
        again = apply_to(client, user_headers, job["id"], second["id"])
        assert again.status_code == 409 and again.json()["detail"] == "You've already applied to this job"
        with SessionLocal() as db:
            assert db.query(JobApplication).filter_by(job_id=job["id"]).count() == 1

    def test_someone_elses_resume_is_404(self, client, admin_headers, user_headers):
        job = posted_job(client, employer_only(client, admin_headers))
        theirs = create_resume(client, admin_headers)
        assert apply_to(client, user_headers, job["id"], theirs["id"]).status_code == 404
        assert apply_to(client, user_headers, job["id"], 999_999).status_code == 404
        assert apply_to(client, user_headers, 999_999, theirs["id"]).status_code == 404

    def test_applying_never_touches_a_row_the_applicant_did_not_create(self, client, admin_headers, user_headers):
        """DATA-1: the email on a resume is whatever the seeker typed, so it identifies nobody. Even the same name and
        email (here the uploaded Pat Lee) leaves the employer's own row, status and notes alone."""
        victim = upload(client, admin_headers, txt(name="pat.txt", text="Pat Lee\npat@example.com\nOriginal CV text"))
        victim_id = victim.json()["results"][0]["id"]
        keep = {"status": "interviewing", "notes": "Great call"}
        client.patch(f"/api/talent/pool/{victim_id}", json=keep, headers=admin_headers)
        job = posted_job(client, admin_headers)
        fake = {**DATA, "personal": {**DATA["personal"], "name": "Mallory Fake"}}
        for resume in (create_resume(client, user_headers, data=fake), create_resume(client, user_headers)):
            job = posted_job(client, admin_headers)
            assert apply_to(client, user_headers, job["id"], resume["id"]).status_code == 201
        rows = [r for r in pool(client, admin_headers)["resumes"] if r["email"] == "pat@example.com"]
        before = next(r for r in rows if r["id"] == victim_id)
        assert (before["name"], before["file_name"], before["status"], before["notes"]) == (
            "Pat Lee",
            "pat.txt",
            "interviewing",
            "Great call",
        )
        with SessionLocal() as db:
            assert db.get(TalentResume, victim_id).resume_text.endswith("Original CV text")
        [applicant] = [r for r in rows if r["id"] != victim_id]  # both applications are one person: one row
        assert (applicant["origin"], applicant["status"], applicant["notes"]) == ("Applicant", "applied", "")

    def test_two_seekers_with_one_email_are_two_candidates(self, client, admin_headers, user_headers):
        nia = new_seeker(client, admin_headers)
        job = posted_job(client, admin_headers)
        for headers in (user_headers, nia):
            assert apply_to(client, headers, job["id"], create_resume(client, headers)["id"]).status_code == 201
        rows = [r for r in pool(client, admin_headers)["resumes"] if r["job_id"] == job["id"]]
        assert len(rows) == 2 and {r["email"] for r in rows} == {"pat@example.com"}

    def test_applying_again_refreshes_the_seekers_own_row(self, client, admin_headers, user_headers):
        first, second = posted_job(client, admin_headers), posted_job(client, admin_headers)
        assert apply_to(client, user_headers, first["id"], create_resume(client, user_headers)["id"]).status_code == 201
        [row] = [r for r in pool(client, admin_headers)["resumes"] if r["origin"] == "Applicant"]
        client.patch(f"/api/talent/pool/{row['id']}", json={"status": "shortlisted"}, headers=admin_headers)
        # Another resume with another email and name is still the same seeker.
        personal = {**DATA["personal"], "name": "Patricia Lee", "email": "patricia@example.com"}
        resume = create_resume(client, user_headers, data={**DATA, "personal": personal})
        assert apply_to(client, user_headers, second["id"], resume["id"]).status_code == 201
        [again] = [r for r in pool(client, admin_headers)["resumes"] if r["origin"] == "Applicant"]
        assert (again["id"], again["name"], again["email"]) == (row["id"], "Patricia Lee", "patricia@example.com")
        assert (again["status"], again["job_id"]) == ("shortlisted", first["id"])
        counts = {j["id"]: j["applicants"] for j in client.get("/api/hiring/jobs", headers=admin_headers).json()}
        assert (counts[first["id"]], counts[second["id"]]) == (1, 1)

    def test_a_contacted_person_who_applies_keeps_one_row(self, client, admin_headers, user_headers):
        resume = create_resume(client, user_headers)
        client.patch(f"/api/resumes/{resume['id']}", json={"open_to_employers": True}, headers=user_headers)
        job = posted_job(client, admin_headers)
        mail = {"key": f"platform:{resume['id']}", "subject": "Hello", "body": "We have a role that fits you well."}
        sent = client.post(f"/api/hiring/jobs/{job['id']}/email", json=mail, headers=admin_headers)
        assert sent.status_code == 200, sent.text
        assert apply_to(client, user_headers, job["id"], resume["id"]).status_code == 201
        [row] = [r for r in pool(client, admin_headers)["resumes"] if r["email"] == "pat@example.com"]
        assert (row["id"], row["status"], row["origin"]) == (sent.json()["pool_id"], "applied", "Skora")

    def test_losing_a_race_is_409_or_the_shared_row(self, client, admin_headers, user_headers, monkeypatch):
        """DATA-5: another request of the same seeker commits between this one's checks and its insert."""
        resume = create_resume(client, user_headers)
        same, other = posted_job(client, admin_headers), posted_job(client, admin_headers)
        real = openings._resume_name
        waiting = [same["id"]]

        def rival_first(data):  # called once this request has found no pool row of its own
            if waiting:
                with SessionLocal() as rival:
                    me = rival.get(User, user_id("sarah@cyber.io"))
                    openings._apply(rival, me, waiting.pop(), resume["id"])
            return real(data)

        monkeypatch.setattr(openings, "_resume_name", rival_first)
        again = apply_to(client, user_headers, same["id"], resume["id"])
        assert again.status_code == 409 and again.json()["detail"] == "You've already applied to this job"
        with SessionLocal() as db:  # start again, this time racing an application to another job
            db.query(JobApplication).delete()
            db.query(TalentResume).filter_by(origin="Applicant").delete()
            db.commit()
        waiting.append(same["id"])
        assert apply_to(client, user_headers, other["id"], resume["id"]).status_code == 201
        with SessionLocal() as db:
            assert db.query(JobApplication).count() == 2
            assert db.query(TalentResume).filter_by(origin="Applicant").count() == 1

    def test_applications_have_a_daily_quota(self, client, admin_headers, user_headers, monkeypatch):
        monkeypatch.setattr(limits, "APPLICATIONS_DAILY_QUOTA", 1)
        resume = create_resume(client, user_headers)
        first, second = posted_job(client, admin_headers), posted_job(client, admin_headers)
        assert apply_to(client, user_headers, first["id"], resume["id"]).status_code == 201
        assert apply_to(client, user_headers, second["id"], resume["id"]).status_code == 429

    def test_applying_needs_no_live_trial(self, client, admin_headers, user_headers):
        job = posted_job(client, admin_headers)
        resume = create_resume(client, user_headers)
        with SessionLocal() as db:
            sarah = db.get(User, user_id("sarah@cyber.io"))
            sarah.is_member, sarah.expiry_date = False, utcnow() - timedelta(days=1)
            db.commit()
        assert apply_to(client, user_headers, job["id"], resume["id"]).status_code == 201

    def test_the_seeker_sees_the_talent_match_score(self, client, admin_headers, user_headers):
        job = posted_job(client, admin_headers)
        resume = create_resume(client, user_headers)  # the newest resume: the one scored
        listed = next(o for o in opening_list(client, user_headers) if o["id"] == job["id"])
        detail = client.get(f"/api/openings/{job['id']}", headers=user_headers).json()
        assert isinstance(listed["match"], int) and detail["match"] == listed["match"]
        assert detail["my_resumes"][0] == {"id": resume["id"], "title": resume["title"]}
        assert apply_to(client, user_headers, job["id"], resume["id"]).status_code == 201
        pool_id = next(
            r["id"]
            for r in client.get("/api/talent/pool", headers=admin_headers).json()["resumes"]
            if r["job_id"] == job["id"]
        )
        body = {"jd_text": job["jd_text"], "title": job["role"], "location": job["location"], "resume_ids": [pool_id]}
        [ranked] = client.post("/api/talent/match", json=body, headers=admin_headers).json()["candidates"]
        assert ranked["overall"] == listed["match"]

    def test_no_resume_no_match(self, client, admin_headers):
        nia = new_seeker(client, admin_headers)
        job = posted_job(client, admin_headers)
        assert next(o for o in opening_list(client, nia) if o["id"] == job["id"])["match"] is None
        detail = client.get(f"/api/openings/{job['id']}", headers=nia).json()
        assert detail["match"] is None and detail["my_resumes"] == []


class TestSharedEmails:
    def test_a_seeker_cannot_hide_a_candidate_from_suggested_profiles(self, client, admin_headers):
        """A seeker open to employers replaced the pool row with their email in Suggested profiles, whoever's it was."""
        text = "Vera Victim\npat@example.com\nExperience\nBackend Engineer, Acme, 2019 - 2024\n- Built C# APIs"
        victim = upload(client, admin_headers, txt(name="v.txt", text=text)).json()["results"][0]["id"]
        twin_text = text.replace("Vera Victim", "Pat Lee")
        twin = upload(client, admin_headers, txt(name="p.txt", text=twin_text)).json()["results"][0]["id"]
        nia = new_seeker(client, admin_headers)
        resume = create_resume(client, nia)
        client.patch(f"/api/resumes/{resume['id']}", json={"open_to_employers": True}, headers=nia)
        job = posted_job(client, admin_headers)
        out = client.get(f"/api/hiring/jobs/{job['id']}/profiles", headers=admin_headers).json()["profiles"]
        keys = {p["key"] for p in out}
        assert {f"platform:{resume['id']}", f"pool:{victim}"} <= keys
        assert f"pool:{twin}" not in keys  # the same name and email: one person, shown once


class TestMyApplications:
    def test_closed_and_expired_jobs_stay_listed(self, client, admin_headers, user_headers):
        still_open, closed, expired, deleted = (posted_job(client, admin_headers, role=f"Role {n}") for n in range(4))
        resume = create_resume(client, user_headers)
        for job in (still_open, closed, expired, deleted):
            assert apply_to(client, user_headers, job["id"], resume["id"]).status_code == 201
        client.patch(f"/api/hiring/jobs/{closed['id']}", json={"status": "Completed"}, headers=admin_headers)
        client.patch(f"/api/hiring/jobs/{expired['id']}", json={"expiry_date": days(-1)}, headers=admin_headers)
        assert client.delete(f"/api/hiring/jobs/{deleted['id']}", headers=admin_headers).status_code == 204
        response = client.get("/api/openings/applications", headers=user_headers)
        assert response.status_code == 200, response.text
        by_job = {a["job_id"]: (a["role"], a["job_status"]) for a in response.json()}
        assert by_job == {
            still_open["id"]: ("Role 0", "Open"),
            closed["id"]: ("Role 1", "Closed"),
            expired["id"]: ("Role 2", "Expired"),
        }
        assert client.get("/api/openings/applications", headers=admin_headers).json() == []


class TestPostingSettings:
    def test_posted_and_show_company_are_saved(self, client, admin_headers):
        job = new_job(client, admin_headers, posted=False, show_company=False)
        assert (job["posted"], job["show_company"], job["applicants"]) == (False, False, 0)
        body = {"posted": True, "show_company": True}
        patched = client.patch(f"/api/hiring/jobs/{job['id']}", json=body, headers=admin_headers).json()
        assert (patched["posted"], patched["show_company"]) == (True, True)
        assert new_job(client, admin_headers)["posted"] is True
