from dataclasses import replace

import pytest

from app.config import settings
from app.models import AuditVersion, utcnow
from app.seed import RESUME_V1, SAMPLE_JD
from app.services import _removes_flagged_skill, version_summary


def new_audit(client, headers, title="Lead Engineer") -> dict:
    response = client.post(
        "/api/audits", json={"title": title, "jd_text": SAMPLE_JD, "resume_text": RESUME_V1}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


class TestSeededHistory:
    def test_admin_owns_enterprise_audit_with_three_versions(self, client, admin_headers):
        [audit] = client.get("/api/audits", headers=admin_headers).json()
        assert audit["version_count"] == 3
        assert audit["latest"]["label"] == "v1.2"
        detail = client.get(f"/api/audits/{audit['id']}", headers=admin_headers).json()
        assert [v["label"] for v in detail["versions"]] == ["v1.0", "v1.1", "v1.2"]

    def test_seeded_versions_improve(self, client, admin_headers):
        [audit] = client.get("/api/audits", headers=admin_headers).json()
        versions = client.get(f"/api/audits/{audit['id']}", headers=admin_headers).json()["versions"]
        scores = [v["metrics"]["overall"] for v in versions]
        assert scores == sorted(scores) and scores[0] < scores[-1]

    def test_new_user_has_no_audits(self, client, user_headers):
        assert client.get("/api/audits", headers=user_headers).json() == []


class TestCreateAndRead:
    def test_create_runs_scan_as_v1_0(self, client, user_headers):
        audit = new_audit(client, user_headers)
        [version] = audit["versions"]
        assert version["label"] == "v1.0"
        assert version["note"] == "Initial scan"
        assert version["metrics"]["jd_term_count"] > 0

    def test_input_validation(self, client, user_headers):
        body = {"title": "x", "jd_text": "too short", "resume_text": "too short"}
        assert client.post("/api/audits", json=body, headers=user_headers).status_code == 422

    def test_other_users_audit_is_hidden(self, client, admin_headers, user_headers):
        [seeded] = client.get("/api/audits", headers=admin_headers).json()
        assert client.get(f"/api/audits/{seeded['id']}", headers=user_headers).status_code == 404

    def test_admin_has_full_access_to_other_users_audits(self, client, admin_headers, user_headers):
        audit_id = new_audit(client, user_headers)["id"]
        assert client.get(f"/api/audits/{audit_id}", headers=admin_headers).status_code == 200
        assert client.post(f"/api/audits/{audit_id}/auto-merge", headers=admin_headers).status_code == 200
        assert client.get(f"/api/audits/{audit_id}", headers=user_headers).json()["versions"][-1]["label"] == "v1.1"
        assert client.delete(f"/api/audits/{audit_id}", headers=admin_headers).status_code == 204
        assert client.get(f"/api/audits/{audit_id}", headers=user_headers).status_code == 404

    def test_admin_dashboard_is_own_audits_and_user_audits_are_under_admin(self, client, admin_headers, user_headers):
        new_audit(client, user_headers, title="Sarah's audit")
        assert {a["owner_name"] for a in client.get("/api/audits", headers=admin_headers).json()} == {"Alex Mercer"}
        sarah = next(
            u for u in client.get("/api/admin/users", headers=admin_headers).json() if u["name"] == "Sarah Chen"
        )
        listed = client.get(f"/api/admin/users/{sarah['id']}/audits", headers=admin_headers).json()
        assert [a["title"] for a in listed] == ["Sarah's audit"]
        assert client.get(f"/api/admin/users/{sarah['id']}/audits", headers=user_headers).status_code == 403

    def test_delete(self, client, user_headers):
        audit = new_audit(client, user_headers)
        assert client.delete(f"/api/audits/{audit['id']}", headers=user_headers).status_code == 204
        assert client.get(f"/api/audits/{audit['id']}", headers=user_headers).status_code == 404


class TestVersionSummary:
    def test_views_come_from_metrics(self, client, user_headers):
        audit = new_audit(client, user_headers)
        views = audit["versions"][0]["metrics"]["views"]
        [summary] = client.get("/api/audits", headers=user_headers).json()
        assert (summary["latest"]["ats_view"], summary["latest"]["recruiter_view"]) == (
            views["ats"],
            views["recruiter"],
        )

    def test_old_version_without_views_still_serialises(self):
        old = {"overall": 60, "stack_parity": 80, "keyword_exactness": 40, "seniority": 50, "missing": []}
        summary = version_summary(AuditVersion(index=0, metrics=old, created_at=utcnow()))
        assert (summary.ats_view, summary.recruiter_view) == (40, 80)
        capped = {**old, "domain": {"cap": 75}}
        assert version_summary(AuditVersion(index=0, metrics=capped, created_at=utcnow())).recruiter_view == 75


class TestAutoMerge:
    def test_merge_saves_next_version_with_higher_score(self, client, admin_headers):
        """AC-04: v1.2 -> v1.3, missing keywords appended, score goes up (what that counts for: test_auto_merge.py)."""
        [seeded] = client.get("/api/audits", headers=admin_headers).json()
        response = client.post(f"/api/audits/{seeded['id']}/auto-merge", headers=admin_headers)
        assert response.status_code == 200
        body = response.json()
        versions = body["audit"]["versions"]
        previous, latest = versions[-2], versions[-1]
        assert latest["label"] == "v1.3"
        assert body["added"] and all(name in latest["resume_text"] for name in body["added"])
        assert all(term["listed"] for term in latest["metrics"]["missing"])
        assert latest["metrics"]["overall"] > previous["metrics"]["overall"]

    def test_earlier_versions_are_unchanged(self, client, admin_headers):
        [seeded] = client.get("/api/audits", headers=admin_headers).json()
        before = client.get(f"/api/audits/{seeded['id']}", headers=admin_headers).json()["versions"]
        after = client.post(f"/api/audits/{seeded['id']}/auto-merge", headers=admin_headers).json()["audit"]["versions"]
        assert after[: len(before)] == before

    def test_merge_with_nothing_missing(self, client, user_headers):
        audit = new_audit(client, user_headers)
        assert client.post(f"/api/audits/{audit['id']}/auto-merge", headers=user_headers).status_code == 200
        assert client.post(f"/api/audits/{audit['id']}/auto-merge", headers=user_headers).status_code == 409


class TestLimits:
    def test_daily_scan_quota_covers_create_rescan_and_merge(self, client, user_headers, admin_headers, monkeypatch):
        monkeypatch.setattr("app.limits.settings", replace(settings, daily_scan_quota=2))
        audit_id = new_audit(client, user_headers)["id"]
        assert client.post(f"/api/audits/{audit_id}/auto-merge", headers=user_headers).status_code == 200
        # A rescan that would repeat the latest version uses no quota; one with another engine does.
        assert client.post(f"/api/audits/{audit_id}/rescan", headers=user_headers).status_code == 200
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        for action in ("rescan", "auto-merge"):
            response = client.post(f"/api/audits/{audit_id}/{action}", headers=user_headers)
            assert response.status_code == 429
            assert "today's 2 scans" in response.json()["detail"]
            assert int(response.headers["Retry-After"]) > 0
        body = {"title": "Another role", "jd_text": SAMPLE_JD, "resume_text": RESUME_V1}
        assert client.post("/api/audits", json=body, headers=user_headers).status_code == 429
        # Reading is not a scan, and the quota is per user.
        assert client.get(f"/api/audits/{audit_id}", headers=user_headers).status_code == 200
        new_audit(client, admin_headers)

    def test_rescan_with_nothing_changed_makes_no_version(self, client, user_headers, monkeypatch):
        """Bug: the same text, JD and engine scanned again added an identical version and used scan quota."""
        audit_id = new_audit(client, user_headers)["id"]
        monkeypatch.setattr("app.limits.settings", replace(settings, daily_scan_quota=1))
        response = client.post(f"/api/audits/{audit_id}/rescan", headers=user_headers)
        assert response.status_code == 200
        assert response.json()["notice"].startswith("Nothing changed since v1.0")
        assert [v["label"] for v in response.json()["versions"]] == ["v1.0"]

    def test_versions_per_audit_are_capped(self, client, user_headers, monkeypatch):
        monkeypatch.setattr("app.services.settings", replace(settings, max_versions_per_audit=2))
        audit_id = new_audit(client, user_headers)["id"]
        assert client.post(f"/api/audits/{audit_id}/auto-merge", headers=user_headers).status_code == 200
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        response = client.post(f"/api/audits/{audit_id}/rescan", headers=user_headers)
        assert response.status_code == 409
        assert "limit of 2 versions" in response.json()["detail"]
        assert len(client.get(f"/api/audits/{audit_id}", headers=user_headers).json()["versions"]) == 2


class TestEdits:
    JD = "Platform Engineer\nRequirements\n- Run production workloads on Kubernetes\n- Terraform"
    RESUME = (
        "Asha Rao\nPlatform Engineer\nExperience\nAcme Corp, 2019 - 2024\nManaged OpenShift clusters\nWrote Terraform"
    )

    def bridged_audit(self, client, headers, monkeypatch) -> dict:
        # Bridges come from the local semantic engine; the other API tests use the rule engine.
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        body = {"title": "Platform", "jd_text": self.JD, "resume_text": self.RESUME}
        response = client.post("/api/audits", json=body, headers=headers)
        assert response.status_code == 201, response.text
        return response.json()

    def test_accepting_a_bridge_rescans_with_the_term_named(self, client, user_headers, monkeypatch):
        audit = self.bridged_audit(client, user_headers, monkeypatch)
        before = audit["versions"][0]["metrics"]
        [bridge] = before["bridges"]
        assert bridge["requirement_id"] in before["wording_risk"]
        edit = {"type": "replace_line", "line": bridge["line"], "old": bridge["old"], "text": bridge["new"]}
        response = client.post(
            f"/api/audits/{audit['id']}/edits", json={"edits": [edit], "source": "bridge"}, headers=user_headers
        )
        assert response.status_code == 200, response.text
        latest = response.json()["versions"][-1]
        assert latest["label"] == "v1.1"
        assert latest["note"] == "Parity Bridge: reworded 1 line"
        row = next(b for b in latest["metrics"]["bullets"] if b["id"] == bridge["requirement_id"])
        assert row["literal"] == "Kubernetes"
        assert bridge["requirement_id"] not in latest["metrics"]["wording_risk"]
        assert latest["metrics"]["views"]["ats"] > before["views"]["ats"]
        assert latest["metrics"]["bridges"] == []
        old_lines, new_lines = self.RESUME.splitlines(), latest["resume_text"].splitlines()
        assert [i for i, (a, b) in enumerate(zip(old_lines, new_lines, strict=True)) if a != b] == [bridge["line"]]

    def test_bridge_edit_must_be_a_suggested_bridge(self, client, user_headers, monkeypatch):
        audit = self.bridged_audit(client, user_headers, monkeypatch)
        [bridge] = audit["versions"][0]["metrics"]["bridges"]
        url = f"/api/audits/{audit['id']}/edits"
        real = {"type": "replace_line", "line": bridge["line"], "old": bridge["old"], "text": bridge["new"]}
        stuffing = {**real, "type": "insert_after_line", "text": "- Kubernetes Terraform Kubernetes Terraform"}
        for edit in (
            stuffing,
            {**real, "type": "insert_after_line"},
            {**real, "text": bridge["new"] + " and Kubernetes"},
            {**real, "line": 0, "old": "Asha Rao"},
            {**real, "requirement_id": "R9"},
        ):
            response = client.post(url, json={"edits": [edit], "source": "bridge"}, headers=user_headers)
            assert response.status_code == 422, edit
            assert "rewordings this report suggests" in response.json()["detail"]
        assert len(client.get(f"/api/audits/{audit['id']}", headers=user_headers).json()["versions"]) == 1
        edit = {**real, "requirement_id": bridge["requirement_id"]}
        response = client.post(url, json={"edits": [edit], "source": "bridge"}, headers=user_headers)
        assert response.status_code == 200, response.text

    def test_stale_edit_is_refused(self, client, user_headers, monkeypatch):
        audit = self.bridged_audit(client, user_headers, monkeypatch)
        [bridge] = audit["versions"][0]["metrics"]["bridges"]
        edit = {"type": "replace_line", "line": bridge["line"], "old": "not this line", "text": bridge["new"]}
        response = client.post(
            f"/api/audits/{audit['id']}/edits", json={"edits": [edit], "source": "bridge"}, headers=user_headers
        )
        assert response.status_code == 409
        assert "has changed" in response.json()["detail"]
        assert len(client.get(f"/api/audits/{audit['id']}", headers=user_headers).json()["versions"]) == 1

    def test_invalid_edits(self, client, user_headers):
        audit = new_audit(client, user_headers)
        first = audit["versions"][0]["resume_text"].splitlines()[0]
        edit = {"type": "replace_line", "line": 0, "old": first, "text": "New text"}
        url = f"/api/audits/{audit['id']}/edits"
        for body in (
            {"edits": [edit] * 21, "source": "bridge"},
            {"edits": [], "source": "bridge"},
            {"edits": [{**edit, "text": "two\nlines"}], "source": "bridge"},
            {"edits": [{**edit, "type": "delete_line"}], "source": "bridge"},
            {"edits": [edit], "source": "auto-merge"},
        ):
            assert client.post(url, json=body, headers=user_headers).status_code == 422

    def test_other_users_audit_is_hidden(self, client, user_headers, admin_headers):
        audit = new_audit(client, admin_headers)
        edit = {"type": "replace_line", "line": 0, "old": "x", "text": "y"}
        response = client.post(
            f"/api/audits/{audit['id']}/edits", json={"edits": [edit], "source": "bridge"}, headers=user_headers
        )
        assert response.status_code == 404


class TestTruthGuardRemove:
    JD = "Platform Engineer\nRequirements\n- Run production workloads on Kubernetes\n- Terraform"
    RESUME = (
        "Asha Rao\nPlatform Engineer\nExperience\nAcme Corp, 2019 - 2024\nWrote Terraform modules for 12 teams\n"
        "Skills\nKubernetes, Terraform, Python"
    )

    def audit(self, client, headers, monkeypatch, resume: str = RESUME) -> dict:
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        body = {"title": "Platform", "jd_text": self.JD, "resume_text": resume}
        response = client.post("/api/audits", json=body, headers=headers)
        assert response.status_code == 201, response.text
        return response.json()

    def post(self, client, headers, audit: dict, text: str, **changes):
        [flag] = audit["versions"][-1]["metrics"]["credibility"]["flags"]
        old = audit["versions"][-1]["resume_text"].splitlines()[flag["line"]]
        edit = {"type": "replace_line", "line": flag["line"], "old": old, "text": text, **changes}
        return client.post(
            f"/api/audits/{audit['id']}/edits", json={"edits": [edit], "source": "truthguard"}, headers=headers
        )

    def test_removing_the_flagged_skill_rescans_without_the_flag(self, client, user_headers, monkeypatch):
        audit = self.audit(client, user_headers, monkeypatch)
        [flag] = audit["versions"][0]["metrics"]["credibility"]["flags"]
        assert (flag["kind"], flag["term"]) == ("unsupported_claim", "Kubernetes")
        response = self.post(client, user_headers, audit, "Terraform, Python", requirement_id=flag["requirement_id"])
        assert response.status_code == 200, response.text
        latest = response.json()["versions"][-1]
        assert latest["note"] == "Truth Guard: removed 1 unsupported skill"
        assert latest["changes"][0]["source"] == "truthguard"
        assert latest["resume_text"].splitlines()[flag["line"]] == "Terraform, Python"
        assert latest["metrics"]["credibility"]["unsupported_count"] == 0

    def test_a_line_holding_only_the_skill_is_deleted(self, client, user_headers, monkeypatch):
        resume = self.RESUME.replace("Kubernetes, Terraform, Python", "- Kubernetes\nTerraform, Python")
        audit = self.audit(client, user_headers, monkeypatch, resume)
        assert self.post(client, user_headers, audit, "- ").status_code == 422
        response = self.post(client, user_headers, audit, "")
        assert response.status_code == 200, response.text
        assert response.json()["versions"][-1]["resume_text"] == resume.replace("- Kubernetes\n", "")

    def test_anything_but_removing_the_skill_is_refused(self, client, user_headers, monkeypatch):
        audit = self.audit(client, user_headers, monkeypatch)
        for text, changes in (
            ("Kubernetes, Terraform, Python, Kafka", {}),
            ("Terraform, Python, Kafka", {}),
            ("Terraform", {}),
            ("", {}),
            ("Terraform, Python", {"type": "insert_after_line"}),
            ("Terraform, Python", {"requirement_id": "R2"}),
            ("Wrote Terraform modules", {"line": 4, "old": "Wrote Terraform modules for 12 teams"}),
        ):
            response = self.post(client, user_headers, audit, text, **changes)
            assert response.status_code == 422, (text, changes)
        assert len(client.get(f"/api/audits/{audit['id']}", headers=user_headers).json()["versions"]) == 1

    # The web app's removeSkillEdit (frontend/src/lib/truthguard.test.ts) makes these; the API must accept each one.
    @pytest.mark.parametrize(
        ("old", "text"),
        [
            ("Kubernetes, Terraform, Python", "Terraform, Python"),
            ("Skills: Kubernetes, Terraform", "Skills: Terraform"),
            ("- Kubernetes, Terraform", "- Terraform"),
            ("• Kubernetes | Terraform", "• Terraform"),
            ("Docker/Kubernetes/Helm", "Docker/Helm"),
            ("Containers (Kubernetes, EKS)", "Containers (EKS)"),
            ("  - Kubernetes ", ""),
        ],
    )
    def test_the_web_apps_removals_are_accepted(self, old, text):
        flag = {"kind": "unsupported_claim", "term": "Kubernetes", "line": 3, "requirement_id": "R1"}
        edit = {"type": "replace_line", "line": 3, "old": old, "text": text}
        assert _removes_flagged_skill(edit, [flag])
        assert not _removes_flagged_skill({**edit, "line": 2}, [flag])

    def test_empty_text_is_only_for_truth_guard(self, client, user_headers):
        audit = new_audit(client, user_headers)
        first = audit["versions"][0]["resume_text"].splitlines()[0]
        edit = {"type": "replace_line", "line": 0, "old": first, "text": "", "requirement_id": "R1"}
        for source in ("bridge", "checkin"):
            body = {"edits": [edit], "source": source}
            response = client.post(f"/api/audits/{audit['id']}/edits", json=body, headers=user_headers)
            assert response.status_code == 422


class TestSkillCheckIn:
    JD = "Platform Engineer\nRequirements\n- Run production workloads on Kubernetes\n- Terraform"
    RESUME = (
        "Asha Rao\nPlatform Engineer\nExperience\nAcme Corp, 2019 - 2024\nWrote Terraform modules for 12 teams\n"
        "Beta Ltd, 2016 - 2019\nRan Linux servers"
    )
    BULLET = "• Deployed 40 services on Kubernetes, cutting release time 30%"

    def audit(self, client, headers, monkeypatch) -> dict:
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        body = {"title": "Platform", "jd_text": self.JD, "resume_text": self.RESUME}
        response = client.post("/api/audits", json=body, headers=headers)
        assert response.status_code == 201, response.text
        return response.json()

    def answer(self, client, headers, audit_id: int, answer: str, requirement_id: str = "R1"):
        body = [{"requirement_id": requirement_id, "label": "Kubernetes", "answer": answer}]
        return client.put(f"/api/audits/{audit_id}/answers", json=body, headers=headers)

    def bullet_edit(self, version: dict) -> dict:
        end = version["metrics"]["resume_map"]["roles"][0]["end_line"]
        old = version["resume_text"].splitlines()[end]
        return {"type": "insert_after_line", "line": end, "old": old, "text": self.BULLET, "requirement_id": "R1"}

    def test_yes_then_apply_adds_the_bullet_in_the_role_and_credits_it(self, client, user_headers, monkeypatch):
        audit = self.audit(client, user_headers, monkeypatch)
        first = audit["versions"][0]
        row = next(b for b in first["metrics"]["bullets"] if b["id"] == "R1")
        assert row["ai_status"] == "missing" and row["mergeable"]
        assert self.answer(client, user_headers, audit["id"], "yes").status_code == 200
        edit = self.bullet_edit(first)
        response = client.post(
            f"/api/audits/{audit['id']}/edits", json={"edits": [edit], "source": "checkin"}, headers=user_headers
        )
        assert response.status_code == 200, response.text
        latest = response.json()["versions"][-1]
        assert (latest["label"], latest["note"]) == ("v1.1", "Skill Check-in: added 1 bullet")
        assert latest["changes"][0]["source"] == "checkin"
        assert latest["changes"][0]["requirement_id"] == "R1"
        assert latest["resume_text"].splitlines()[edit["line"] + 1] == self.BULLET
        row = next(b for b in latest["metrics"]["bullets"] if b["id"] == "R1")
        assert (row["ai_status"], row["evidence_line"]) == ("met", edit["line"] + 1)
        assert latest["metrics"]["credibility"]["unsupported_count"] == 0
        assert latest["metrics"]["views"]["recruiter"] > first["metrics"]["views"]["recruiter"]

    def test_no_answer_or_no_means_no_bullet(self, client, user_headers, monkeypatch):
        audit = self.audit(client, user_headers, monkeypatch)
        url = f"/api/audits/{audit['id']}/edits"
        body = {"edits": [self.bullet_edit(audit["versions"][0])], "source": "checkin"}
        assert client.post(url, json=body, headers=user_headers).status_code == 422
        self.answer(client, user_headers, audit["id"], "no")
        response = client.post(url, json=body, headers=user_headers)
        assert response.status_code == 422
        assert "Yes or Some" in response.json()["detail"]
        assert len(client.get(f"/api/audits/{audit['id']}", headers=user_headers).json()["versions"]) == 1

    def test_no_persists_is_returned_and_is_idempotent(self, client, user_headers, monkeypatch):
        audit = self.audit(client, user_headers, monkeypatch)
        for _ in range(2):
            response = self.answer(client, user_headers, audit["id"], "no")
            assert response.status_code == 200
            assert response.json()["answers"] == [{"requirement_id": "R1", "label": "Kubernetes", "answer": "no"}]
        detail = client.get(f"/api/audits/{audit['id']}", headers=user_headers).json()
        assert detail["answers"] == [{"requirement_id": "R1", "label": "Kubernetes", "answer": "no"}]
        # Answering again replaces the earlier answer; it saves no version.
        assert self.answer(client, user_headers, audit["id"], "some").json()["answers"][0]["answer"] == "some"
        assert len(detail["versions"]) == 1

    def test_invalid_answers(self, client, user_headers):
        audit_id = new_audit(client, user_headers)["id"]
        url = f"/api/audits/{audit_id}/answers"
        good = {"requirement_id": "R1", "label": "Kubernetes", "answer": "yes"}
        for body in ([], [{**good, "answer": "maybe"}], [{**good, "label": ""}], [good] * 21):
            assert client.put(url, json=body, headers=user_headers).status_code == 422
        response = client.put(url, json=[{**good, "requirement_id": "R99"}], headers=user_headers)
        assert response.status_code == 422
        assert "R99" in response.json()["detail"]

    def test_other_users_audit_is_hidden(self, client, user_headers, admin_headers):
        audit_id = new_audit(client, admin_headers)["id"]
        assert self.answer(client, user_headers, audit_id, "no").status_code == 404
        assert client.get(f"/api/audits/{audit_id}", headers=admin_headers).json()["answers"] == []

    def test_answers_go_with_the_audit(self, client, user_headers, monkeypatch):
        audit = self.audit(client, user_headers, monkeypatch)
        self.answer(client, user_headers, audit["id"], "no")
        assert client.delete(f"/api/audits/{audit['id']}", headers=user_headers).status_code == 204
        from app.db import SessionLocal
        from app.models import SkillAnswer

        with SessionLocal() as db:
            assert db.query(SkillAnswer).count() == 0

    def test_auto_merge_skips_a_no_answer(self, client, user_headers, monkeypatch):
        audit = self.audit(client, user_headers, monkeypatch)
        assert [t["id"] for t in audit["versions"][0]["metrics"]["missing"]] == ["R1"]
        self.answer(client, user_headers, audit["id"], "no")
        response = client.post(f"/api/audits/{audit['id']}/auto-merge", headers=user_headers)
        assert response.status_code == 409
        assert "haven't done" in response.json()["detail"]
        assert len(client.get(f"/api/audits/{audit['id']}", headers=user_headers).json()["versions"]) == 1

    def test_bridge_versions_record_their_cause(self, client, user_headers, monkeypatch):
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        body = {"title": "Platform", "jd_text": TestEdits.JD, "resume_text": TestEdits.RESUME}
        audit = client.post("/api/audits", json=body, headers=user_headers).json()
        [bridge] = audit["versions"][0]["metrics"]["bridges"]
        edit = {"type": "replace_line", "line": bridge["line"], "old": bridge["old"], "text": bridge["new"]}
        response = client.post(
            f"/api/audits/{audit['id']}/edits", json={"edits": [edit], "source": "bridge"}, headers=user_headers
        )
        versions = response.json()["versions"]
        assert versions[0]["changes"] is None
        assert [c["source"] for c in versions[-1]["changes"]] == ["bridge"]


def test_times_read_back_from_the_database_are_utc(client, user_headers):
    audit = new_audit(client, user_headers)
    fetched = client.get(f"/api/audits/{audit['id']}", headers=user_headers).json()
    assert fetched["created_at"].endswith(("Z", "+00:00"))
    assert fetched["versions"][0]["created_at"].endswith(("Z", "+00:00"))
    # The dashboard shows updated_at: without an offset the browser reads it as local time.
    assert fetched["updated_at"].endswith(("Z", "+00:00"))
    [summary] = [a for a in client.get("/api/audits", headers=user_headers).json() if a["id"] == audit["id"]]
    assert summary["updated_at"].endswith(("Z", "+00:00"))
    assert summary["latest"]["created_at"].endswith(("Z", "+00:00"))
