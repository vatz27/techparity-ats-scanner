"""Skill Check-in's gain estimate (metrics.gaps) and its skills-line edit, which needs a Yes or Some answer."""

from dataclasses import replace

from app.config import settings
from app.engine.assess import score_rows
from app.engine.gain import gains
from app.engine.semantic.engine import semantic_scan
from app.engine.skills_line import appends_terms

JD = "Platform Engineer\nRequirements\n- Run production workloads on Kubernetes\n- Terraform"
RESUME = (
    "Asha Rao\nPlatform Engineer\nSKILLS\nPython, Linux\nExperience\nAcme Corp, 2019 - 2024\n"
    "Wrote Terraform modules for 12 teams\nBeta Ltd, 2016 - 2019\nRan Linux servers"
)
BULLET = "• Deployed 40 services on Kubernetes, cutting release time 30%"


def row(rid: str, status: str, importance: str = "must", kind: str = "tool", **extra) -> dict:
    return {
        "id": rid,
        "label": rid,
        "kind": kind,
        "importance": importance,
        "keywords": [rid],
        "status": status,
        "literal": rid if status == "met" else None,
        **extra,
    }


class TestGains:
    ROWS = [
        row("Kubernetes", "missing"),
        row("Terraform", "met"),
        row("Helm", "partial", "nice"),
        row("Leading", "equivalent", kind="experience", category="Leadership"),
    ]

    def test_each_gain_matches_a_real_recompute(self):
        before = score_rows(self.ROWS, "same")["overall"]
        for gap in gains(self.ROWS, "same"):
            # Met as Check-in makes it: the job's word, in a bullet under a role.
            met = {"status": "met", "literal_in_role": True}
            after = [{**r, **met, "literal": r["keywords"][0]} if r["id"] == gap["id"] else r for r in self.ROWS]
            assert gap["gain_overall"] == score_rows(after, "same")["overall"] - before

    def test_only_not_met_largest_gain_first_with_category_before_and_after(self):
        gaps = gains(self.ROWS, "same")
        assert [g["id"] for g in gaps] == ["Kubernetes", "Helm", "Leading"]
        assert [g["gain_overall"] for g in gaps] == sorted((g["gain_overall"] for g in gaps), reverse=True)
        kube = gaps[0]
        assert (kube["category"], kube["importance"]) == ("Tools & platforms", "must")
        # Tools: Kubernetes 2*0 + Terraform 2*1 + Helm 1*0.5 over weight 5.
        assert (kube["category_before"], kube["category_after"]) == (50, 90)
        assert gaps[2]["category"] == "Leadership"
        assert (gaps[2]["category_before"], gaps[2]["category_after"]) == (80, 100)

    def test_the_domain_cap_limits_the_gain(self):
        assert all(g["gain_overall"] == 0 for g in gains(self.ROWS, "different"))

    def test_a_scan_carries_gaps(self):
        metrics = semantic_scan(JD, RESUME)
        not_met = {b["id"] for b in metrics["bullets"] if b["ai_status"] != "met"}
        assert {g["id"] for g in metrics["gaps"]} == not_met
        assert all(g["gain_overall"] >= 0 for g in metrics["gaps"])


class TestAppendsTerms:
    def test_only_answered_terms_appended(self):
        terms = {"kubernetes", "helm"}
        assert appends_terms("Python, Linux", "Python, Linux, Kubernetes", terms)
        assert appends_terms("Python, Linux", "Python, Linux, Kubernetes, Helm", terms)
        assert not appends_terms("Python, Linux", "Python, Linux, Kubernetes, Go", terms)
        assert not appends_terms("Python, Linux", "Python, Kubernetes", terms)
        assert not appends_terms("Python, Linux", "Python, Linux", terms)


class TestSkillsLineEdit:
    def audit(self, client, headers, monkeypatch) -> dict:
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        body = {"title": "Platform", "jd_text": JD, "resume_text": RESUME}
        response = client.post("/api/audits", json=body, headers=headers)
        assert response.status_code == 201, response.text
        return response.json()

    def edits(self, version: dict, term: str = "Kubernetes") -> list[dict]:
        lines = version["resume_text"].splitlines()
        end = version["metrics"]["resume_map"]["roles"][0]["end_line"]
        skills = version["metrics"]["resume_map"]["skills_lines"][0]
        return [
            {"type": "insert_after_line", "line": end, "old": lines[end], "text": BULLET, "requirement_id": "R1"},
            {"type": "replace_line", "line": skills, "old": lines[skills], "text": f"{lines[skills]}, {term}"}
            | {"requirement_id": "R1"},
        ]

    def post(self, client, headers, audit_id: int, edits: list[dict]):
        body = {"edits": edits, "source": "checkin"}
        return client.post(f"/api/audits/{audit_id}/edits", json=body, headers=headers)

    def answer(self, client, headers, audit_id: int, answer: str):
        body = [{"requirement_id": "R1", "label": "Kubernetes", "answer": answer}]
        assert client.put(f"/api/audits/{audit_id}/answers", json=body, headers=headers).status_code == 200

    def test_yes_adds_the_term_to_the_skills_line_with_no_unsupported_claim(self, client, user_headers, monkeypatch):
        audit = self.audit(client, user_headers, monkeypatch)
        self.answer(client, user_headers, audit["id"], "yes")
        response = self.post(client, user_headers, audit["id"], self.edits(audit["versions"][0]))
        assert response.status_code == 200, response.text
        latest = response.json()["versions"][-1]
        assert "Python, Linux, Kubernetes" in latest["resume_text"].splitlines()
        assert latest["note"] == "Skill Check-in: added 1 bullet"
        flags = latest["metrics"]["credibility"]["flags"]
        assert not [f for f in flags if f["kind"] == "unsupported_claim" and f["term"] == "Kubernetes"]
        assert not any(g["id"] == "R1" for g in latest["metrics"]["gaps"])

    def test_needs_a_yes_or_some(self, client, user_headers, monkeypatch):
        audit = self.audit(client, user_headers, monkeypatch)
        skills_only = self.edits(audit["versions"][0])[1:]
        assert self.post(client, user_headers, audit["id"], skills_only).status_code == 422
        self.answer(client, user_headers, audit["id"], "no")
        assert self.post(client, user_headers, audit["id"], skills_only).status_code == 422

    def test_only_the_answered_term_may_be_added(self, client, user_headers, monkeypatch):
        audit = self.audit(client, user_headers, monkeypatch)
        self.answer(client, user_headers, audit["id"], "some")
        response = self.post(client, user_headers, audit["id"], self.edits(audit["versions"][0], "Go"))
        assert response.status_code == 422
        assert "skills line" in response.json()["detail"]
