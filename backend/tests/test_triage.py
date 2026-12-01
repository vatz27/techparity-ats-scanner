"""Apply-or-Skip Triage endpoint. It always runs the local semantic engine (real model, cached after the first run)."""

from dataclasses import replace

from sqlalchemy import func, select

from app.config import settings
from app.db import SessionLocal
from app.models import AiCache, Audit, AuditVersion
from evals.cases import CLINICAL_JD, HR_RESUME
from tests.test_audits import new_audit

JD = """Platform Engineer
Requirements
- Run production workloads on Kubernetes
- Terraform for infrastructure as code
- 3+ years of experience in platform engineering"""

RESUME = """Asha Rao
Platform Engineer

EXPERIENCE
Acme Cloud, Platform Engineer, 2018 - 2024
- Ran Kubernetes clusters for 12 teams and cut deploy time by 40%
- Wrote Terraform modules for every AWS account"""

KEYS = {
    "title",
    "verdict",
    "why",
    "recruiter",
    "ats",
    "must_met",
    "must_total",
    "domain_fit",
    "missing_must",
    "wording_risk_count",
    "duration_ms",
    "years",
}


def row_counts() -> tuple[int, int, int]:
    with SessionLocal() as db:
        return tuple(db.scalar(select(func.count()).select_from(model)) for model in (Audit, AuditVersion, AiCache))


def triage(client, headers, **body):
    return client.post("/api/triage/scan", json={"jd_text": JD, **body}, headers=headers)


class TestTriageScan:
    def test_compact_result_and_nothing_saved(self, client, user_headers):
        before = row_counts()
        response = triage(client, user_headers, resume_text=RESUME, title="Platform Engineer")
        assert response.status_code == 200, response.text
        result = response.json()
        assert set(result) == KEYS
        assert result["title"] == "Platform Engineer"
        assert result["verdict"] == "Apply now"
        assert result["why"].startswith("Apply now:")
        assert result["must_total"] >= 2 and result["missing_must"] == []
        expected = {
            "total": 6.9,
            "relevant": 6.9,
            "required": 3,
            "verdict": "exceeds",
            "short_by": 0,
            "label": None,
            "have": None,
            "term": None,
        }
        assert result["years"] == expected
        assert row_counts() == before

    def test_cross_domain_pair_is_skip(self, client, user_headers):
        """HR resume against a clinical job: a different field, so don't apply however many words match."""
        result = triage(client, user_headers, resume_text=HR_RESUME, jd_text=CLINICAL_JD).json()
        assert (result["verdict"], result["domain_fit"]) == ("Skip", "different")
        assert "different field" in result["why"]

    def test_saved_version_as_the_resume(self, client, user_headers):
        audit = new_audit(client, user_headers)
        latest = triage(client, user_headers, audit_id=audit["id"])
        first = triage(client, user_headers, audit_id=audit["id"], version_label="v1.0")
        assert latest.status_code == first.status_code == 200
        assert latest.json() == {**first.json(), "duration_ms": latest.json()["duration_ms"]}
        assert triage(client, user_headers, audit_id=audit["id"], version_label="v1.9").status_code == 404

    def test_other_users_audit_is_404(self, client, admin_headers, user_headers):
        audit = new_audit(client, admin_headers)
        assert triage(client, user_headers, audit_id=audit["id"]).status_code == 404

    def test_input_validation(self, client, user_headers):
        assert (
            triage(client, user_headers, resume_text=RESUME, jd_text="x" * (settings.max_text_chars + 1)).status_code
            == 422
        )
        assert triage(client, user_headers).status_code == 422  # no resume
        assert triage(client, user_headers, resume_text=RESUME, audit_id=1).status_code == 422  # two resumes

    def test_needs_sign_in(self, client):
        assert triage(client, {}, resume_text=RESUME).status_code == 401

    def test_daily_quota(self, client, user_headers, admin_headers, monkeypatch):
        monkeypatch.setattr("app.limits.settings", replace(settings, daily_triage_quota=3))
        for _ in range(3):
            assert triage(client, user_headers, resume_text=RESUME).status_code == 200
        response = triage(client, user_headers, resume_text=RESUME)
        assert response.status_code == 429
        assert "3 jobs" in response.json()["detail"] and "Retry-After" in response.headers
        # Per user, and separate from the scan quota.
        assert triage(client, admin_headers, resume_text=RESUME).status_code == 200
        assert new_audit(client, user_headers)["id"]

    def test_rule_engine_fallback_is_refused(self, client, user_headers, monkeypatch):
        def broken(*_):
            raise RuntimeError("model download failed")

        monkeypatch.setattr("app.scanner.semantic_scan", broken)
        response = triage(client, user_headers, resume_text=RESUME)
        assert response.status_code == 503
        assert row_counts()[0] == 1  # only the seeded audit


class TestLabels:
    def test_a_long_requirement_line_is_cut_to_its_first_words(self):
        from app.routers.triage import _short_label

        line = {"text": "Experience running payment systems, at scale, for regulated banks", "terms": []}
        assert _short_label(line) == "Experience running payment systems, at scale…"
        assert _short_label({"text": "Owning on-call", "terms": []}) == "Owning on-call"
        assert _short_label({"text": "Kubernetes in production", "terms": [{"name": "Kubernetes"}]}) == "Kubernetes"

    def test_several_skills_to_add_read_them(self):
        from app.routers.triage import _why

        assert _why("Tailor first: add CI/CD, Jenkins if you have used it") == (
            "Tailor first: add CI/CD, Jenkins if you have used them"
        )
        one = "Tailor first: the ATS can't see Kafka, Redis; add Terraform if you have used it"
        assert _why(one) == one

    def test_missing_must_labels_are_short_in_the_response(self, client, user_headers):
        jd = JD + "\n- Must be on call for all of our core payment APIs"
        result = triage(client, user_headers, resume_text=RESUME, jd_text=jd).json()
        assert result["missing_must"] and all(len(label.split()) <= 6 for label in result["missing_must"])
