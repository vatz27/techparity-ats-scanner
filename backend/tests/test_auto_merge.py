"""Auto-Merge lists keywords; it doesn't prove them. A scan credits its block in the ATS view only."""

from dataclasses import replace

import pytest

from app.config import settings
from app.engine.assess import LISTED_REASON
from app.engine.merge import MERGE_HEADING, NothingToMerge, auto_merge, split_merged
from app.scanner import run_scan
from app.studio import fit
from tests.test_resumes import DATA, create, hub_scan

JD = """Platform Engineer
Requirements
- Run production workloads on Kubernetes
- Terraform
- Kafka
- Prometheus
- Experience with observability tooling such as Grafana dashboards and alerting"""
RESUME = """Asha Rao
Platform Engineer | asha@example.com

EXPERIENCE
Platform Engineer, Acme Cloud, 2019 - 2024
- Wrote Terraform modules for 12 teams and cut deploy time by 40%
- Ran Linux servers for the payments platform"""


def scan_before_and_after(engine: str) -> tuple[dict, dict, str, list[str]]:
    before = run_scan(None, JD, RESUME, engine)
    merged, added = auto_merge(RESUME, before["missing"])
    return before, run_scan(None, JD, merged, engine), merged, added


class TestSplitMerged:
    def test_blanks_the_block_and_keeps_line_numbers(self):
        merged, added = auto_merge(RESUME, [{"name": "Kafka", "category": "Backend & APIs"}])
        own, keywords = split_merged(merged)
        assert added == ["Kafka"] and keywords == "Kafka"
        assert own.splitlines()[: len(RESUME.splitlines())] == RESUME.splitlines()
        assert len(own.split("\n")) == len(merged.splitlines()) and "Kafka" not in own

    def test_stops_at_the_first_line_that_is_not_a_list(self):
        text = f"{RESUME}\n\n{MERGE_HEADING}\n\n• Data: Redis\nEDUCATION\nBE, Anna University\nSkills: Kafka"
        own, keywords = split_merged(text)
        assert keywords == "Redis" and own.endswith("EDUCATION\nBE, Anna University\nSkills: Kafka")

    def test_a_resume_without_a_block_is_untouched(self):
        assert split_merged(RESUME + "\n") == (RESUME + "\n", "")

    def test_a_later_merge_gets_its_own_block_when_the_first_is_no_longer_last(self):
        first, _ = auto_merge("Resume", [{"name": "Kafka", "category": "Data"}])
        again, _ = auto_merge(first + "\nEDUCATION\nBE 2015", [{"name": "Redis", "category": "Data"}])
        own, keywords = split_merged(again)
        assert keywords.split() == ["Kafka", "Redis"] and "BE 2015" in own


@pytest.mark.parametrize("engine", ["semantic", "rules"])
class TestScoring:
    def test_only_the_ats_view_rises(self, engine):
        before, after, _, added = scan_before_and_after(engine)
        assert {"Kafka", "Kubernetes", "Prometheus"} <= set(added)
        for key in ("recruiter", "must_met", "must_total"):
            assert after["views"][key] == before["views"][key], key
        assert after["views"]["ats"] > before["views"]["ats"]
        assert 0 < after["overall"] - before["overall"] < 30  # the ATS view's share of the score at most

    def test_the_keywords_stay_missing_and_are_not_offered_again(self, engine):
        before, after, merged, _ = scan_before_and_after(engine)
        assert [t["id"] for t in after["missing"]] == [t["id"] for t in before["missing"]]
        assert {t["name"] for t in after["missing"] if t.get("listed")} >= {"Kafka", "Kubernetes", "Prometheus"}
        with pytest.raises(NothingToMerge):
            auto_merge(merged, after["missing"])


class TestReport:
    def test_wording_agrees_with_the_numbers(self):
        _, after, merged, _ = scan_before_and_after("semantic")
        kafka = next(b for b in after["bullets"] if b["terms"][0]["name"] == "Kafka")
        assert (kafka["ai_status"], kafka["literal"], kafka["reason"]) == ("missing", "Kafka", LISTED_REASON)
        flags = after["credibility"]["flags"]
        assert "Kafka" in {f["term"] for f in flags if f["kind"] == "unsupported_claim"}
        assert flags[-1]["kind"] == "legacy_block" and merged.splitlines()[flags[-1]["line"]] == MERGE_HEADING
        assert not any("not found" in r["title"] for r in after["recommendations"])
        assert kafka["id"] in {g["id"] for g in after["gaps"]}  # proof is still worth something
        assert after["lift"]["start"] == after["overall"]

    def test_evidence_in_a_role_counts(self):
        _, _, merged, _ = scan_before_and_after("semantic")
        proven = merged.replace("- Ran Linux", "- Built Kafka consumers for 2M events a day\n- Ran Linux")
        kafka = next(b for b in run_scan(None, JD, proven, "semantic")["bullets"] if b["terms"][0]["name"] == "Kafka")
        assert kafka["ai_status"] == "met" and kafka["literal_in_role"]

    def test_employers_see_the_same_numbers(self):
        before, after, merged, _ = scan_before_and_after("semantic")
        assert fit.match_scan(JD, merged)["views"] == after["views"]
        assert after["views"]["recruiter"] == before["views"]["recruiter"]

    def test_a_resume_that_is_only_a_block_scans(self):
        merged, _ = auto_merge("", [{"name": "Kafka", "category": "Data"}])
        assert run_scan(None, JD, merged, "semantic")["views"]["must_met"] == 0


class TestSavedResume:
    def merged(self, client, headers, monkeypatch) -> tuple[dict, dict, dict]:
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        resume = create(client, headers)
        scanned = hub_scan(client, headers, resume["id"], "Platform Engineer", JD)
        response = client.post(f"/api/audits/{scanned['audit_id']}/auto-merge", headers=headers)
        assert response.status_code == 200, response.text
        return resume, scanned, response.json()

    def test_auto_merge_never_changes_it(self, client, user_headers, monkeypatch):
        resume, scanned, merged = self.merged(client, user_headers, monkeypatch)
        assert merged["added"] and merged["audit"]["resume_updated"] is None
        saved = client.get(f"/api/resumes/{resume['id']}", headers=user_headers).json()
        assert saved["data"]["skills"] == DATA["skills"] and saved["updated_at"] == resume["updated_at"]
        # Health checks (length, format) are part of the ATS view, the recruiter's numbers come from the evidence.
        first, last = (v["metrics"]["views"] for v in merged["audit"]["versions"])
        assert (first["recruiter"], first["must_met"]) == (last["recruiter"], last["must_met"])
        assert last["ats"] > first["ats"] and scanned["recruiter"] == last["recruiter"]

    def test_cutting_a_listed_keyword_is_not_a_failed_sync(self, client, user_headers, monkeypatch):
        _, _, merged = self.merged(client, user_headers, monkeypatch)
        version = merged["audit"]["versions"][-1]
        lines = version["resume_text"].splitlines()
        flag = next(f for f in version["metrics"]["credibility"]["flags"] if f["term"] == "Terraform")
        old = lines[flag["line"]]
        edit = {
            "type": "replace_line",
            "line": flag["line"],
            "old": old,
            "text": old.replace(", Terraform", "").replace("Terraform, ", ""),
            "requirement_id": flag["requirement_id"],
        }
        body = {"edits": [edit], "source": "truthguard"}
        response = client.post(f"/api/audits/{merged['audit']['id']}/edits", json=body, headers=user_headers)
        assert response.status_code == 200, response.text
        assert response.json()["resume_updated"] is None

    def test_scanning_merged_text_does_not_save_the_keywords_as_skills(self, client, user_headers):
        merged = scan_before_and_after("semantic")[2]
        body = {"title": "Platform Engineer", "jd_text": JD, "resume_text": merged}
        audit = client.post("/api/audits", json=body, headers=user_headers).json()
        saved = client.get(f"/api/resumes/{audit['resume_id']}", headers=user_headers)
        assert "Kafka" not in saved.text and "Terraform modules" in saved.text
