"""Talent Match (/api/talent): the recruiter's own resume pool, ranked against one JD by the local semantic engine."""

import io
from dataclasses import replace
from datetime import timedelta

from docx import Document
from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.engine.verdict import VERDICTS
from app.models import TalentResume, User, utcnow
from app.routers.talent import _why
from app.seed import DEMO_CANDIDATES
from app.studio import fit
from tests.conftest import headers_for

JD = """Senior Java Developer
Requirements
- 5+ years of experience building Java services
- Spring Boot microservices and REST APIs
- Event streaming with Kafka
- Deploy to Kubernetes
Location: Remote"""

RESUME = """Asha Rao
Platform Engineer | asha.rao@example.com

EXPERIENCE
Acme Cloud, Platform Engineer, 2018 - 2024
- Ran Kubernetes clusters for 12 teams and cut deploy time by 40%
- Wrote Terraform modules for every AWS account"""


def upload(client, headers, *files, consent="true", origin="Referral", job_id=None):
    data = {"origin": origin}
    if job_id is not None:
        data["job_id"] = str(job_id)
    if consent is not None:
        data["consent"] = consent
    return client.post("/api/talent/pool/upload", data=data, files=[("files", f) for f in files], headers=headers)


def txt(name="asha.txt", text=RESUME):
    return (name, text.encode(), "text/plain")


def docx_file(name="ben.docx"):
    doc = Document()
    for line in (
        "Ben Okoro",
        "Java Developer | ben.okoro@example.com",
        "EXPERIENCE",
        "Java Developer, Litware (2019 - Present)",
        "- Built Spring Boot services on Kafka",
    ):
        doc.add_paragraph(line)
    buffer = io.BytesIO()
    doc.save(buffer)
    return (name, buffer.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


def user_id(email: str) -> int:
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.email == email))


def make_recruiter(client, admin_headers, email="sarah@cyber.io") -> dict:
    response = client.patch(f"/api/admin/users/{user_id(email)}", json={"is_recruiter": True}, headers=admin_headers)
    assert response.status_code == 200, response.text
    return headers_for(email)


def pool(client, headers) -> dict:
    response = client.get("/api/talent/pool", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


class TestAccess:
    def test_standard_user_is_403(self, client, user_headers):
        assert client.get("/api/talent/pool", headers=user_headers).status_code == 403
        assert upload(client, user_headers, txt()).status_code == 403
        assert client.post("/api/talent/match", json={"jd_text": JD}, headers=user_headers).status_code == 403

    def test_needs_sign_in(self, client):
        assert client.get("/api/talent/pool").status_code == 401

    def test_admin_sets_is_recruiter(self, client, admin_headers, user_headers):
        assert client.get("/api/auth/me", headers=user_headers).json()["is_recruiter"] is False
        assert client.get("/api/auth/me", headers=admin_headers).json()["is_recruiter"] is True  # admins count
        headers = make_recruiter(client, admin_headers)
        assert client.get("/api/auth/me", headers=headers).json()["is_recruiter"] is True
        assert pool(client, headers)["total"] == 0
        sid = user_id("sarah@cyber.io")
        off = client.patch(f"/api/admin/users/{sid}", json={"is_recruiter": False}, headers=admin_headers)
        assert off.json()["is_recruiter"] is False
        assert client.get("/api/talent/pool", headers=headers).status_code == 403

    def test_admin_creates_a_recruiter(self, client, admin_headers):
        body = {"name": "Rita Recruiter", "email": "rita@example.com", "is_recruiter": True}
        response = client.post("/api/admin/users", json=body, headers=admin_headers)
        assert response.status_code == 201 and response.json()["is_recruiter"] is True

    def test_recruiters_never_see_each_others_pool(self, client, admin_headers):
        sarah = make_recruiter(client, admin_headers)
        mine = pool(client, admin_headers)["resumes"]
        assert len(mine) == len(DEMO_CANDIDATES) and pool(client, sarah)["resumes"] == []
        other = mine[0]["id"]
        assert client.patch(f"/api/talent/pool/{other}", json={"status": "hired"}, headers=sarah).status_code == 404
        assert client.delete(f"/api/talent/pool/{other}", headers=sarah).status_code == 404
        detail = client.post(f"/api/talent/candidates/{other}/detail", json={"jd_text": JD}, headers=sarah)
        assert detail.status_code == 404
        match = client.post("/api/talent/match", json={"jd_text": JD, "resume_ids": [other]}, headers=sarah)
        assert match.status_code == 200 and match.json()["candidates"] == []
        # Same email in two pools: two separate rows, never merged across owners.
        assert upload(client, sarah, txt(name="m.txt", text=DEMO_CANDIDATES[1][1])).json()["added"] == 1
        assert client.delete("/api/talent/pool", headers=sarah).status_code == 204
        assert pool(client, admin_headers)["total"] == len(DEMO_CANDIDATES)

    def test_expired_trial_is_402(self, client, admin_headers):
        sarah = make_recruiter(client, admin_headers)
        with SessionLocal() as db:
            db.get(User, user_id("sarah@cyber.io")).expiry_date = utcnow() - timedelta(days=1)
            db.commit()
        assert upload(client, sarah, txt()).status_code == 402
        assert client.post("/api/talent/match", json={"jd_text": JD}, headers=sarah).status_code == 402
        assert client.get("/api/talent/pool", headers=sarah).status_code == 200  # reading still works


class TestUpload:
    def test_txt_and_docx(self, client, admin_headers):
        response = upload(client, admin_headers, txt(), docx_file())
        assert response.status_code == 200, response.text
        body = response.json()
        assert (body["added"], body["updated"]) == (2, 0)
        assert all(r["ok"] and r["id"] for r in body["results"])
        rows = {r["email"]: r for r in pool(client, admin_headers)["resumes"]}
        asha, ben = rows["asha.rao@example.com"], rows["ben.okoro@example.com"]
        assert (asha["name"], asha["origin"], asha["status"], asha["notes"]) == ("Asha Rao", "Referral", "new", "")
        assert ben["name"] == "Ben Okoro" and ben["file_name"] == "ben.docx"
        assert asha["total_years"] > 5
        data = pool(client, admin_headers)
        assert data["retention_days"] == settings.talent_retention_days
        assert data["by_origin"] == {"Demo": len(DEMO_CANDIDATES), "Referral": 2}

    def test_same_email_updates_instead_of_duplicating(self, client, admin_headers):
        first = upload(client, admin_headers, txt()).json()["results"][0]
        client.patch(f"/api/talent/pool/{first['id']}", json={"status": "shortlisted"}, headers=admin_headers)
        again = upload(client, admin_headers, txt(name="asha-v2.txt", text=RESUME + "\n- Led on-call")).json()
        assert (again["added"], again["updated"]) == (0, 1)
        assert again["results"][0] == {**again["results"][0], "id": first["id"], "updated": True}
        rows = [r for r in pool(client, admin_headers)["resumes"] if r["email"] == "asha.rao@example.com"]
        assert len(rows) == 1 and rows[0]["file_name"] == "asha-v2.txt" and rows[0]["status"] == "shortlisted"

    def test_people_who_share_an_email_stay_apart(self, client, admin_headers):
        """DATA-2: an agency puts its own address on every resume it sends."""
        header = "Presented by BrightHire Recruiting - talent@brighthire.example\n"
        priya, tom = (
            txt(name=f"{n.split()[0]}.txt", text=f"{n}\n{header}Experience\n- Built APIs")
            for n in ("Priya Nair", "Tom Becker")
        )
        out = upload(client, admin_headers, priya, tom).json()
        assert (out["added"], out["updated"]) == (2, 0)
        assert [r["same_email_as"] for r in out["results"]] == [None, "Priya Nair"]
        # A newer copy of Tom's resume is still Tom's, and only his.
        again = upload(
            client, admin_headers, txt(name="t2.txt", text=f"TOM  Becker\n{header}- Now leads a team")
        ).json()
        assert (again["updated"], again["results"][0]["id"]) == (1, out["results"][1]["id"])
        assert again["results"][0]["same_email_as"] is None
        names = [r["name"] for r in pool(client, admin_headers)["resumes"] if r["email"] == "talent@brighthire.example"]
        assert sorted(names) == ["Priya Nair", "TOM  Becker"]

    def test_a_name_that_is_not_the_persons_never_merges(self, client, admin_headers):
        """The company at the top of every resume, or a file name, is not evidence that two resumes are one person."""
        branded = "BrightHire Recruiting\ntalent@brighthire.example\n- Worked on project {}"
        nameless = "cv@agency.example\n- Worked on project {}"
        for text in (branded, nameless):
            files = [txt(name="resume.txt", text=text.format(n)) for n in (1, 2)]
            out = upload(client, admin_headers, *files).json()
            assert (out["added"], out["updated"]) == (2, 0)
            assert out["results"][1]["same_email_as"]
            # The very same text is the same resume, whatever it says.
            assert upload(client, admin_headers, files[0]).json()["updated"] == 1

    def test_consent_is_required(self, client, admin_headers):
        assert upload(client, admin_headers, txt(), consent=None).status_code == 422
        assert upload(client, admin_headers, txt(), consent="false").status_code == 422
        assert pool(client, admin_headers)["total"] == len(DEMO_CANDIDATES)

    def test_oversize_is_413(self, client, admin_headers, monkeypatch):
        monkeypatch.setattr("app.routers.talent.settings", replace(settings, max_upload_bytes=100))
        assert upload(client, admin_headers, txt()).status_code == 413

    def test_unsupported_is_415_and_bad_files_are_reported_per_file(self, client, admin_headers):
        assert upload(client, admin_headers, ("x.exe", b"MZ", "application/octet-stream")).status_code == 415
        mixed = upload(client, admin_headers, txt(), ("x.exe", b"MZ", "application/octet-stream"))
        assert mixed.status_code == 200
        assert [r["ok"] for r in mixed.json()["results"]] == [True, False]

    def test_at_most_20_files(self, client, admin_headers):
        files = [txt(name=f"{i}.txt", text=RESUME.replace("asha.rao", f"a{i}")) for i in range(21)]
        assert upload(client, admin_headers, *files).status_code == 422


class TestUploadQuota:
    def test_every_file_of_a_batch_counts(self, client, admin_headers, monkeypatch):
        """SEC-1 and LOGIC-7: batches of 20 files had no daily limit at all."""
        monkeypatch.setattr("app.limits.settings", replace(settings, daily_talent_upload_quota=3))
        bad = ("x.exe", b"MZ", "application/octet-stream")
        assert upload(client, admin_headers, txt(), bad).status_code == 200
        parsed = []
        monkeypatch.setattr("app.routers.talent.extract_text", lambda name, _: parsed.append(name) or RESUME)
        over = upload(client, admin_headers, txt(), docx_file())
        assert over.status_code == 429 and int(over.headers["Retry-After"]) > 0
        assert "3 candidate resumes a day" in over.json()["detail"] and parsed == []
        assert upload(client, admin_headers, txt()).status_code == 200  # the refused batch used nothing
        assert upload(client, admin_headers, txt()).status_code == 429
        other = make_recruiter(client, admin_headers)
        assert upload(client, other, txt()).status_code == 200

    def test_a_refused_request_uses_none(self, client, admin_headers, monkeypatch):
        monkeypatch.setattr("app.limits.settings", replace(settings, daily_talent_upload_quota=1))
        assert upload(client, admin_headers, txt(), consent=None).status_code == 422
        assert upload(client, admin_headers, txt()).status_code == 200


class TestPool:
    def test_patch_status_and_notes(self, client, admin_headers):
        rid = pool(client, admin_headers)["resumes"][0]["id"]
        response = client.patch(
            f"/api/talent/pool/{rid}",
            json={"status": "interviewing", "notes": "Strong on Kafka"},
            headers=admin_headers,
        )
        assert response.status_code == 200
        assert (response.json()["status"], response.json()["notes"]) == ("interviewing", "Strong on Kafka")
        assert (
            client.patch(f"/api/talent/pool/{rid}", json={"status": "skip"}, headers=admin_headers).status_code == 422
        )

    def test_delete_one_and_all(self, client, admin_headers):
        rid = pool(client, admin_headers)["resumes"][0]["id"]
        assert client.delete(f"/api/talent/pool/{rid}", headers=admin_headers).status_code == 204
        assert pool(client, admin_headers)["total"] == len(DEMO_CANDIDATES) - 1
        assert client.delete(f"/api/talent/pool/{rid}", headers=admin_headers).status_code == 404
        assert client.delete("/api/talent/pool", headers=admin_headers).status_code == 204
        assert pool(client, admin_headers)["total"] == 0

    def test_expired_resumes_are_purged_on_access(self, client, admin_headers):
        rid = pool(client, admin_headers)["resumes"][0]["id"]
        with SessionLocal() as db:
            db.get(TalentResume, rid).expires_at = utcnow() - timedelta(minutes=1)
            db.commit()
        assert rid not in {r["id"] for r in pool(client, admin_headers)["resumes"]}
        with SessionLocal() as db:
            assert db.get(TalentResume, rid) is None

    def test_retention_window(self, client, admin_headers):
        resume = pool(client, admin_headers)["resumes"][0]
        from datetime import datetime

        created = datetime.fromisoformat(resume["created_at"])
        expires = datetime.fromisoformat(resume["expires_at"])
        assert abs((expires - created) - timedelta(days=settings.talent_retention_days)) < timedelta(minutes=1)


class TestMatch:
    def test_ranks_everyone_and_explains(self, client, admin_headers):
        response = client.post("/api/talent/match", json={"jd_text": JD}, headers=admin_headers)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["skipped"] == 0
        assert body["jd"]["title"] == "Senior Java Developer" and body["jd"]["years_required"] == 5
        assert body["jd"]["must_total"] >= 3
        assert body["review"]["quality"] > 0 and "suggestions" in body["review"]
        candidates = body["candidates"]
        assert len(candidates) == len(DEMO_CANDIDATES)  # nobody is filtered out
        order = [(VERDICTS.index(c["verdict"]), -c["recruiter"], -c["ats"]) for c in candidates]
        assert order == sorted(order)
        top = candidates[0]
        assert top["email"] == "marco.silva@example.com" and top["origin"] == "Demo"
        assert set(top) >= {"years", "matched", "equivalent", "missing_must", "why", "flags", "domain_fit"}
        assert set(top["years"]) == {"total", "relevant", "required", "verdict", "short_by", "label"}
        assert top["why"].startswith(f"{top['must_met']}/{top['must_total']} must-haves")
        assert any("≈" in e for c in candidates for e in c["equivalent"])  # OpenShift for Kubernetes, at least
        for c in candidates:
            if c["missing_must"]:
                assert "missing" in c["why"]

    def test_resume_ids_limit_the_run(self, client, admin_headers):
        ids = [r["id"] for r in pool(client, admin_headers)["resumes"]][:2]
        body = client.post("/api/talent/match", json={"jd_text": JD, "resume_ids": ids}, headers=admin_headers).json()
        assert sorted(c["resume_id"] for c in body["candidates"]) == sorted(ids)

    def test_daily_quota_counts_runs(self, client, admin_headers, monkeypatch):
        monkeypatch.setattr("app.limits.settings", replace(settings, daily_talent_quota=1))
        ids = [pool(client, admin_headers)["resumes"][0]["id"]]
        assert (
            client.post("/api/talent/match", json={"jd_text": JD, "resume_ids": ids}, headers=admin_headers).status_code
            == 200
        )
        response = client.post("/api/talent/match", json={"jd_text": JD, "resume_ids": ids}, headers=admin_headers)
        assert response.status_code == 429 and "Retry-After" in response.headers
        # Reading the pool doesn't count.
        assert client.get("/api/talent/pool", headers=admin_headers).status_code == 200

    def test_rule_engine_fallback_is_refused(self, client, admin_headers, monkeypatch):
        def broken(*_):
            raise RuntimeError("model download failed")

        monkeypatch.setattr("app.scanner.semantic_scan", broken)
        fit.clear_match_cache()  # earlier tests may have cached these exact scans
        assert client.post("/api/talent/match", json={"jd_text": JD}, headers=admin_headers).status_code == 503
        rid = pool(client, admin_headers)["resumes"][0]["id"]
        detail = client.post(f"/api/talent/candidates/{rid}/detail", json={"jd_text": JD}, headers=admin_headers)
        assert detail.status_code == 503

    def test_candidate_detail(self, client, admin_headers):
        resume = pool(client, admin_headers)["resumes"][0]
        response = client.post(
            f"/api/talent/candidates/{resume['id']}/detail", json={"jd_text": JD}, headers=admin_headers
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["resume"]["id"] == resume["id"] and body["resume_text"]
        assert body["metrics"]["engine"] == "semantic" and body["metrics"]["bullets"]

    def test_jd_review_comes_with_the_match(self, client, admin_headers):
        assert client.post("/api/talent/jd-review", json={"jd_text": JD}, headers=admin_headers).status_code == 404
        body = {"jd_text": JD + "\n- Culture fit and young team", "title": "Java Dev", "resume_ids": []}
        review = client.post("/api/talent/match", json=body, headers=admin_headers).json()["review"]
        assert set(review) == {
            "title",
            "level",
            "years_required",
            "skills",
            "quality",
            "suggestions",
            "strengths",
            "tailored_jd",
        }
        assert "inclusive" in {s["id"] for s in review["suggestions"]}
        assert "Kafka" in review["skills"]

    def test_reviewers_agree_on_location(self, client, admin_headers):
        """The Hiring Hub and Talent Match share one reviewer: a JD whose title line names the job's city isn't told
        to say where the job is, in either place."""
        jd = "Senior Java Developer · Chennai, India\nRequirements\n- 5+ years of Java and Spring Boot\n- Kafka"
        body = {"jd_text": jd, "title": "Senior Java Developer", "location": "Chennai, India", "resume_ids": []}
        review = client.post("/api/talent/match", json=body, headers=admin_headers).json()["review"]
        assert "location" not in {s["id"] for s in review["suggestions"]}
        without = client.post("/api/talent/match", json={**body, "location": None}, headers=admin_headers).json()
        assert "location" in {s["id"] for s in without["review"]["suggestions"]}

    def test_years_why_names_the_requirement(self):
        years = {
            "total": 10.9,
            "relevant": 0.0,
            "required": 6,
            "verdict": "short",
            "short_by": 6.0,
            "label": "6+ years C#",
        }
        assert _why(1, 5, [], 26, years).endswith("; 6y short of 6+ years C#")
        assert _why(1, 5, [], 26, {**years, "label": None}).endswith("; 6y short of 6+ years")


class TestUploadForAJob:
    def test_upload_links_new_people_to_the_job(self, client, admin_headers):
        job = client.get("/api/hiring/jobs", headers=admin_headers).json()[0]
        out = upload(client, admin_headers, txt(), job_id=job["id"]).json()
        row = next(r for r in pool(client, admin_headers)["resumes"] if r["id"] == out["results"][0]["id"])
        assert row["job_id"] == job["id"] and row["job_role"] == job["role"]

    def test_unknown_job_is_404(self, client, admin_headers):
        assert upload(client, admin_headers, txt(), job_id=9999).status_code == 404
