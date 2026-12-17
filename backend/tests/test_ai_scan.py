"""Claude scan pipeline with the API replaced by canned structured results."""

import dataclasses

import pytest

from app.ai import scan as ai
from app.ai.claude import AIUnavailable
from app.ai.schemas import JdExtraction, MatchResult
from app.db import SessionLocal
from app.engine.assess import quote_line
from app.engine.merge import NothingToMerge, auto_merge
from app.scanner import run_scan

HR_RESUME = """Results-oriented HR Generalist with 2 years of hands-on experience managing full-cycle recruitment.
• Managed end-to-end recruitment for 65+ operational and corporate roles, reducing time-to-fill by 18%.
• Administered employee profiles across 300+ records in Workday/Darwinbox with 99.8% payroll input accuracy.
• Ensured 100% completion of mandatory workplace compliance trainings."""

CLINICAL_JD = (
    "Healthcare Operations & Clinical Coordinator\n- EHR systems (Epic, Cerner)\n- HIPAA compliance\n- Workday"
)

EXTRACTION = {
    "role_title": "Healthcare Operations & Clinical Coordinator",
    "domain": "Healthcare operations",
    "seniority": "mid",
    "requirements": [
        {
            "id": "R1",
            "text": "Manage EHR records in Epic or Cerner",
            "label": "EHR systems",
            "kind": "tool",
            "importance": "must",
            "keywords": ["EHR", "Epic", "Cerner"],
        },
        {
            "id": "R2",
            "text": "Enforce HIPAA compliance",
            "label": "HIPAA compliance",
            "kind": "domain_knowledge",
            "importance": "must",
            "keywords": ["HIPAA"],
        },
        {
            "id": "R3",
            "text": "Use an HRIS such as Workday",
            "label": "HRIS",
            "kind": "tool",
            "importance": "nice",
            "keywords": ["Workday", "HRIS"],
        },
        {
            "id": "R4",
            "text": "2 years in a hospital",
            "label": "2 years in hospitals",
            "kind": "experience",
            "importance": "must",
            "keywords": [],
        },
    ],
}


def match_payload(**overrides) -> dict:
    matches = {
        "R1": {"id": "R1", "status": "missing", "evidence": [], "resume_equivalent": "", "reason": "No EHR."},
        "R2": {
            "id": "R2",
            "status": "partial",
            "evidence": ["Ensured 100% completion of mandatory workplace compliance"],
            "resume_equivalent": "Workplace compliance trainings",
            "reason": "General compliance only.",
        },
        "R3": {
            "id": "R3",
            "status": "met",
            "evidence": ["employee profiles across 300+ records in Workday/Darwinbox"],
            "resume_equivalent": "",
            "reason": "Workday named.",
        },
        "R4": {"id": "R4", "status": "missing", "evidence": [], "resume_equivalent": "", "reason": "HR, not hospital."},
    }
    matches.update(overrides)
    return {
        "resume_domain": "Human resources",
        "domain_fit": "different",
        "domain_reason": "HR generalist vs clinical coordinator",
        "matches": list(matches.values()),
        "recommendations": [{"kind": "domain", "title": "Different field", "detail": "Target HR roles."}],
    }


class FakeClaude:
    def __init__(self, match: dict | None = None, fail: bool = False):
        self.calls: list[str] = []
        self.match = match or match_payload()
        self.fail = fail

    def __call__(self, system, user, schema):
        self.calls.append(schema.__name__)
        if self.fail:
            raise AIUnavailable("Could not reach the Claude API")
        data = EXTRACTION if schema is JdExtraction else self.match
        assert schema in (JdExtraction, MatchResult)
        return schema.model_validate(data), {"model": "claude-opus-5-5", "input_tokens": 10, "output_tokens": 5}


@pytest.fixture
def db(client):
    with SessionLocal() as session:
        yield session


@pytest.fixture
def fake(monkeypatch):
    claude = FakeClaude()
    monkeypatch.setattr(ai, "structured_call", claude)
    return claude


class TestEvidence:
    def test_normalize_handles_typography(self):
        assert ai.normalize("“Led”  a team • of 6 – engineers") == '"led" a team of 6 - engineers'

    def test_quote_must_be_in_resume(self):
        resume = ai.normalize(HR_RESUME)
        assert ai.quote_in_resume("Managed end-to-end recruitment for 65+ operational", resume)
        assert ai.quote_in_resume("“managed END-to-end  recruitment”.", resume)
        assert not ai.quote_in_resume("Managed Epic EHR migration", resume)
        assert not ai.quote_in_resume("HR", resume)

    def test_hallucinated_quote_is_downgraded(self, db, monkeypatch):
        bad = {
            "id": "R1",
            "status": "met",
            "evidence": ["Administered Epic EHR for 3 hospitals"],
            "resume_equivalent": "",
            "reason": "Invented.",
        }
        monkeypatch.setattr(ai, "structured_call", FakeClaude(match_payload(R1=bad)))
        metrics = ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        r1 = metrics["bullets"][0]
        assert r1["ai_status"] == "missing"
        assert "could not be found" in r1["reason"]
        assert metrics["evidence_rejected"] == 1

    def test_requirement_without_result_counts_as_missing(self, db, monkeypatch):
        payload = match_payload()
        payload["matches"] = [m for m in payload["matches"] if m["id"] != "R3"]
        monkeypatch.setattr(ai, "structured_call", FakeClaude(payload))
        metrics = ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        assert metrics["bullets"][2]["ai_status"] == "missing"


class TestEvidenceMap:
    def test_same_keys_as_the_local_engine(self, db, fake):
        metrics = ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        assert {"views", "wording_risk"} <= metrics.keys()
        assert metrics["views"] == {
            "ats": metrics["ats"]["score"],
            "recruiter": min(ai.DOMAIN_CAP["different"], metrics["stack_parity"]),
            "must_met": 0,
            "must_total": 3,
        }
        assert metrics["domain"]["explanation"].startswith("Scores are capped at 35")
        for bullet in metrics["bullets"]:
            assert {"id", "kind", "keywords", "mergeable", "resume_equivalent", "evidence_line"} <= bullet.keys()

    def test_evidence_line_is_the_quoted_line(self, db, fake):
        bullets = {b["id"]: b for b in ai.ai_scan(db, CLINICAL_JD, HR_RESUME)["bullets"]}
        assert bullets["R2"]["evidence_line"] == 3
        assert bullets["R3"]["evidence_line"] == 2
        assert bullets["R1"]["evidence_line"] is None

    def test_wording_risk_is_a_match_without_the_keyword(self, db, fake):
        # R2 is partial on "compliance" and HIPAA is not in the resume; R3 is met and names Workday.
        assert ai.ai_scan(db, CLINICAL_JD, HR_RESUME)["wording_risk"] == ["R2"]

    def test_quote_line(self):
        resume = "Asha\n\n• “Led” a team of 6\nacross three   sites\n"
        assert quote_line('"led" a team', resume) == 2
        assert quote_line("team of 6 across three sites", resume) == 2
        assert quote_line("across three sites.", resume) == 3
        assert quote_line("Managed Epic", resume) is None
        assert quote_line("Le", resume) is None


class TestScoring:
    def test_cross_domain_is_capped(self, db, fake):
        """The HR resume vs clinical JD case that scored 88% on the rule engine."""
        metrics = ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        assert metrics["engine"] == "ai"
        assert metrics["domain"]["fit"] == "different"
        assert metrics["overall"] <= ai.DOMAIN_CAP["different"]

    def test_score_formula(self, db, fake):
        metrics = ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        # weights: R1 must 0, R2 must 0.5, R3 nice 1.0, R4 must 0  ->  (2*0.5 + 1*1) / 7
        assert metrics["stack_parity"] == round(100 * 2 / 7)
        # literal keywords present: Workday (R3) only, out of 3 requirements that have keywords
        assert metrics["keyword_exactness"] == round(100 / 3)
        assert metrics["must_coverage"] == 0
        assert metrics["seniority"] == 0

    def test_same_domain_is_not_capped(self, db, monkeypatch):
        met = {
            r["id"]: {
                "id": r["id"],
                "status": "met",
                "evidence": ["full-cycle recruitment"],
                "resume_equivalent": "",
                "reason": "ok",
            }
            for r in EXTRACTION["requirements"]
        }
        payload = match_payload(**met) | {"domain_fit": "same"}
        monkeypatch.setattr(ai, "structured_call", FakeClaude(payload))
        metrics = ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        assert metrics["stack_parity"] == 100
        assert metrics["overall"] > ai.DOMAIN_CAP["different"]

    def test_chip_statuses_and_lists(self, db, fake):
        metrics = ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        assert [t["name"] for t in metrics["matched"]] == ["HRIS"]
        assert [t["name"] for t in metrics["implicit"]] == ["HIPAA compliance"]
        assert [t["name"] for t in metrics["missing"]] == ["EHR systems", "2 years in hospitals"]

    def test_literal_hit(self):
        assert ai.literal_hit(["Electronic Health Records", "EHR"], "Maintained EHR data") == "EHR"
        assert ai.literal_hit(["Go"], "we go live") is None
        assert ai.literal_hit(["Kafka"], "kafka streams") == "Kafka"


class TestCachingAndFallback:
    def test_same_inputs_hit_the_cache(self, db, fake):
        first = ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        second = ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        assert fake.calls == ["JdExtraction", "MatchResult"]
        assert second["cache"] == {"jd": True, "match": True}
        assert first["overall"] == second["overall"]

    def test_new_resume_reuses_jd_extraction(self, db, fake):
        ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        ai.ai_scan(db, CLINICAL_JD, HR_RESUME + "\nLearned Epic basics.")
        assert fake.calls == ["JdExtraction", "MatchResult", "MatchResult"]

    def test_failure_falls_back_to_rule_engine(self, db, monkeypatch):
        monkeypatch.setattr(ai, "structured_call", FakeClaude(fail=True))
        metrics = run_scan(db, CLINICAL_JD, HR_RESUME, engine="claude")
        assert metrics["engine"] == "semantic"
        assert metrics["ai_error"] == "Could not reach the Claude API"

    def test_rule_engine_flags_low_confidence(self):
        metrics = run_scan(None, CLINICAL_JD, HR_RESUME, engine="rules")
        assert metrics["low_confidence"] is True
        assert metrics["overall"] < 50
        assert metrics["recommendations"][0]["kind"] == "domain"


class TestMergeWithAiMetrics:
    def test_only_keyword_gaps_are_merged(self, db, fake):
        metrics = ai.ai_scan(db, CLINICAL_JD, HR_RESUME)
        merged, added = auto_merge(HR_RESUME, metrics["missing"])
        assert added == ["EHR"]
        assert "2 years in hospitals" not in merged

    def test_experience_only_gaps_cannot_be_merged(self):
        gap = {"name": "2 years in hospitals", "category": "Experience", "mergeable": False}
        with pytest.raises(NothingToMerge):
            auto_merge("resume", [gap])


class TestApiWithClaude:
    @pytest.fixture
    def ai_on(self, monkeypatch, fake):
        import app.scanner as scanner

        monkeypatch.setattr(
            scanner, "settings", dataclasses.replace(scanner.settings, scan_engine="claude", anthropic_key_set=True)
        )
        return fake

    def test_create_audit_uses_claude(self, client, user_headers, ai_on):
        body = {"title": "Clinical Coordinator", "jd_text": CLINICAL_JD + " " * 30, "resume_text": HR_RESUME}
        response = client.post("/api/audits", json=body, headers=user_headers)
        assert response.status_code == 201, response.text
        metrics = response.json()["versions"][0]["metrics"]
        assert metrics["engine"] == "ai"
        assert metrics["domain"]["fit"] == "different"

    def test_rescan_adds_a_version(self, client, admin_headers, ai_on):
        [seeded] = client.get("/api/audits", headers=admin_headers).json()
        response = client.post(f"/api/audits/{seeded['id']}/rescan", headers=admin_headers)
        versions = response.json()["versions"]
        assert versions[-1]["label"] == "v1.3"
        assert versions[-1]["note"] == "Re-scan"
        assert versions[-1]["metrics"]["engine"] == "ai"


def test_two_requests_saving_the_same_answer_at_once_both_carry_on():
    """Both miss the cache and both ask Claude; the one that saves second keeps its answer and its own changes."""
    parts = ("the same scan, sent twice at once",)

    def saved_by_the_other_request_meanwhile() -> dict:
        with SessionLocal() as other:
            ai.cached(other, "race", parts, lambda: {"from": "first"})
            other.commit()
        return {"from": "second"}

    with SessionLocal() as db:
        assert ai.cached(db, "race", parts, saved_by_the_other_request_meanwhile) == ({"from": "second"}, False)
        db.commit()
        assert ai.cached(db, "race", parts, dict) == ({"from": "first"}, True)
