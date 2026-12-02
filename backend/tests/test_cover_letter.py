from dataclasses import replace

import pytest

from app.config import settings
from app.engine.cover_letter import CLOSING_NO_EVIDENCE, MAX_WORDS, MIN_WORDS, NO_EVIDENCE, cover_letter
from app.engine.merge import MERGE_HEADING
from app.seed import RESUME_V1, SAMPLE_JD
from tests.test_ai_scan import CLINICAL_JD, HR_RESUME, FakeClaude

RESUME = """Asha Rao
asha@example.com | +1 555 010 2030

SUMMARY
Platform engineer with Kafka and Kubernetes skills.

EXPERIENCE
Acme Corp, 2019 - 2024
• Managed 40+ OpenShift clusters across 3 regions, cutting deploy time by 30%
• Wrote Terraform modules adopted by 12 teams
• Built React dashboards used by 2,000 analysts
• Led a team of 6 engineers and mentored 3 juniors

SKILLS
Kubernetes, Kafka, Terraform, React, Angular, Python
"""
LINES = RESUME.splitlines()
JD = "Senior Platform Engineer\nRequirements\n- Kubernetes\n- Terraform\n- Kafka\n- GraphQL\n- Mentoring\n- Angular"


def line_of(text: str) -> int:
    return next(i for i, line in enumerate(LINES) if text in line)


def row(rid, label, status, line, *, importance="must", kind="tool", literal=None, keywords=None, equivalent=""):
    return {
        "id": rid,
        "text": label,
        "terms": [{"name": label, "status": "exact"}],
        "ai_status": status,
        "importance": importance,
        "kind": kind,
        "keywords": keywords if keywords is not None else [label],
        "literal": literal,
        "evidence": [LINES[line]] if line is not None else [],
        "evidence_line": line,
        "resume_equivalent": equivalent,
    }


def semantic_metrics() -> dict:
    return {
        "engine": "semantic",
        "domain": {"role_title": "Senior Platform Engineer", "fit": "same"},
        "bullets": [
            row("R1", "Kubernetes", "equivalent", line_of("OpenShift"), equivalent="OpenShift"),
            row("R2", "Terraform", "met", line_of("Terraform modules"), literal="Terraform"),
            # Named only in the skills list and summary: Truth Guard flags it.
            row("R3", "Kafka", "met", line_of("Kubernetes, Kafka"), literal="Kafka"),
            row("R4", "GraphQL", "missing", None),
            row("R5", "Mentoring", "met", line_of("mentored"), kind="soft_skill", keywords=[]),
            row("R6", "Angular", "equivalent", line_of("React dashboards"), importance="nice", equivalent="React"),
        ],
        "credibility": {
            "flags": [
                {
                    "kind": "unsupported_claim",
                    "requirement_id": "R3",
                    "term": "Kafka",
                    "line": line_of("Kubernetes, Kafka"),
                    "message": "",
                    "fix": "",
                }
            ]
        },
    }


def letter(metrics=None, answers=(), resume=RESUME, jd=JD, title="Platform role") -> dict:
    return cover_letter(
        resume_text=resume,
        jd_text=jd,
        metrics=semantic_metrics() if metrics is None else metrics,
        title=title,
        answers=list(answers),
        name="Asha Rao",
    )


class TestEvidence:
    def test_every_claim_quotes_a_work_line_verbatim(self):
        out = letter()
        assert [c["requirement_id"] for c in out["claims"]] == ["R2", "R5", "R1"]
        for claim in out["claims"]:
            assert claim["evidence"] in LINES[claim["line"]]
        text = out["text"]
        for quantity in ("40+ OpenShift clusters across 3 regions", "30%", "12 teams", "6 engineers", "3 juniors"):
            assert quantity in text
        assert "I wrote Terraform modules adopted by 12 teams." in text
        assert "You ask for Kubernetes, and my closest experience is with OpenShift: I managed 40+" in text

    def test_names_the_role_and_signs_off(self):
        text = letter()["text"]
        assert text.startswith("Dear Hiring Manager,")
        assert "apply for the Senior Platform Engineer role" in text
        assert text.endswith("Sincerely,\nAsha Rao")

    def test_an_equivalent_is_never_a_ramping_line(self):
        """An equivalent is already "have it" (React counts for Angular here), so nothing is being ramped up on."""
        out = letter()
        assert out["ramping"] is None
        assert "ramping up" not in out["text"]

    def test_a_partial_skill_names_the_related_technology(self):
        metrics = semantic_metrics()
        metrics["bullets"][5] = {**metrics["bullets"][5], "ai_status": "partial"}
        out = letter(metrics)
        assert out["ramping"] == "Angular"
        assert "I'm ramping up on Angular, building on my work with React." in out["text"]

    def test_a_partial_without_a_named_technology_is_left_out(self):
        metrics = semantic_metrics()
        metrics["bullets"][5] = {**metrics["bullets"][5], "ai_status": "partial", "resume_equivalent": ""}
        out = letter(metrics)
        assert out["ramping"] is None and "ramping up" not in out["text"]

    @pytest.mark.parametrize("status", ["equivalent", "partial"])
    def test_an_instance_of_the_requirement_is_never_a_ramping_line(self, status):
        """QA: "I've built with xUnit and am ramping up on Unit testing." xUnit is unit testing, not a gap."""
        metrics = semantic_metrics()
        testing = row("R7", "Unit testing", status, line_of("Terraform modules"), importance="nice", equivalent="xUnit")
        metrics["bullets"] = [*metrics["bullets"][:5], testing]
        out = letter(metrics)
        assert out["ramping"] is None and "ramping up" not in out["text"]


class TestNeverClaimed:
    def test_missing_skills_are_never_mentioned(self):
        assert "GraphQL" not in letter()["text"]

    def test_truth_guard_flagged_skill_is_never_mentioned(self):
        out = letter()
        assert "Kafka" not in out["text"]
        assert "R3" not in {c["requirement_id"] for c in out["claims"]}

    def test_no_answers_are_never_mentioned(self):
        out = letter(answers=[{"requirement_id": "R2", "label": "Terraform", "answer": "no"}])
        assert "Terraform" not in out["text"]
        assert "R2" not in {c["requirement_id"] for c in out["claims"]}

    def test_yes_answers_change_nothing(self):
        answers = [{"requirement_id": "R2", "label": "Terraform", "answer": "yes"}]
        assert letter(answers=answers)["text"] == letter()["text"]

    def test_skills_summary_jd_copy_and_auto_merge_lines_are_never_quoted(self):
        metrics = semantic_metrics()
        copied = line_of("Terraform modules")
        metrics["credibility"]["flags"].append(
            {"kind": "jd_copy", "requirement_id": "R2", "term": None, "line": copied, "message": "", "fix": ""}
        )
        resume = f"{RESUME}\n{MERGE_HEADING}\n• DevOps & IaC: Terraform, GraphQL\n"
        out = letter(metrics, resume=resume)
        assert "Terraform" not in out["text"]
        assert {c["line"] for c in out["claims"]}.isdisjoint({copied, line_of("Kubernetes, Kafka"), 4})


class TestLength:
    def test_a_letter_with_evidence_is_180_to_250_words(self):
        out = letter()
        assert MIN_WORDS <= out["word_count"] <= MAX_WORDS
        assert out["word_count"] == len(out["text"].split())

    def test_long_evidence_lines_are_trimmed_to_the_limit(self):
        long = " with ".join(["Managed Terraform modules for 12 platform teams across 4 regions"] * 3)
        resume = RESUME.replace("Wrote Terraform modules adopted by 12 teams", long)
        resume = resume.replace("Led a team of 6 engineers and mentored 3 juniors", "Led " + long[8:])
        resume = resume.replace(
            "Managed 40+ OpenShift clusters across 3 regions, cutting deploy time by 30%", "Ran OpenShift " + long[8:]
        )
        out = letter(resume=resume)
        assert out["claims"] and out["word_count"] <= MAX_WORDS

    def test_sparse_data_makes_a_short_letter_with_no_claims(self):
        """The 180-250 range applies only with evidence: with none, the letter is short and promises no examples."""
        for metrics in ({}, {"bullets": []}, {"matched": [], "implicit": [], "missing": [], "bullets": []}):
            out = letter(metrics, resume="Asha Rao\nasha@example.com", jd="", title="Data Analyst at Acme")
            assert out["claims"] == [] and out["ramping"] is None
            assert NO_EVIDENCE in out["text"] and CLOSING_NO_EVIDENCE in out["text"]
            assert "apply for the Data Analyst role" in out["text"]
            assert "example" not in out["text"]
            assert out["word_count"] < MIN_WORDS


class TestVoice:
    def test_no_sentence_talks_like_the_tool(self):
        for out in (letter(), letter({}, resume="Asha Rao\nasha@example.com", jd="")):
            assert "matched its requirements" not in out["text"]
            assert "what my resume can show" not in out["text"]
            assert "composed for this letter" not in out["text"]

    def test_the_closing_mentions_examples_only_when_there_are_some(self):
        assert "walk through these examples" in letter()["text"]
        assert "walk through these examples" not in letter({}, resume="Asha Rao\nasha@example.com", jd="")["text"]


class TestSignature:
    @pytest.mark.parametrize(
        ("first_line", "signed"),
        [
            ("Priya Sharma", "Priya Sharma"),
            ("PRIYA SHARMA", "Priya Sharma"),
            ("Mary-Jane O'Neil", "Mary-Jane O'Neil"),
            ("J. R. Smith", "J. R. Smith"),
        ],
    )
    def test_signs_with_the_name_on_the_resume(self, first_line, signed):
        resume = RESUME.replace("Asha Rao", first_line, 1)
        out = cover_letter(
            resume_text=resume, jd_text=JD, metrics=semantic_metrics(), title="", answers=[], name="acct"
        )
        assert out["text"].endswith(f"Sincerely,\n{signed}")

    @pytest.mark.parametrize(
        "first_line", ["Curriculum Vitae", "asha@example.com", "Senior Platform Engineer", "Asha", "SUMMARY"]
    )
    def test_falls_back_to_the_account_name(self, first_line):
        resume = RESUME.replace("Asha Rao", first_line, 1)
        out = cover_letter(
            resume_text=resume, jd_text=JD, metrics=semantic_metrics(), title="", answers=[], name="Acct"
        )
        assert out["text"].endswith("Sincerely,\nAcct")


class TestEngines:
    def test_rule_engine_terms(self):
        metrics = {
            "engine": "rules",
            "bullets": [{"id": "R1", "text": "Terraform", "score": 100, "terms": [], "evidence_line": None}],
            "matched": [{"id": "terraform", "name": "Terraform", "status": "exact", "found_as": "Terraform"}],
            "implicit": [
                {
                    "id": "kubernetes",
                    "name": "Kubernetes",
                    "status": "implicit",
                    "found_as": "OpenShift",
                    "via_term": "OpenShift",
                }
            ],
            "missing": [{"id": "graphql", "name": "GraphQL", "status": "missing"}],
        }
        out = letter(metrics)
        assert [c["label"] for c in out["claims"]] == ["Terraform", "Kubernetes"]
        assert "my closest experience is with OpenShift" in out["text"]
        assert "GraphQL" not in out["text"]
        # No scan title: the JD's first line names the role.
        assert "apply for the Senior Platform Engineer role" in out["text"]

    def test_old_version_without_ids_or_flags(self):
        metrics = semantic_metrics()
        del metrics["credibility"], metrics["domain"]
        metrics["bullets"] = [{k: v for k, v in b.items() if k != "id"} for b in metrics["bullets"]]
        out = letter(metrics)
        assert out["claims"] and all(c["requirement_id"].startswith("R") for c in out["claims"])


# ---- API ----


def create(client, headers, jd=SAMPLE_JD, resume=RESUME_V1) -> dict:
    response = client.post(
        "/api/audits", json={"title": "Lead Engineer", "jd_text": jd, "resume_text": resume}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


def get_letter(client, headers, audit_id: int, label: str = "v1.0"):
    return client.get(f"/api/audits/{audit_id}/versions/{label}/cover-letter", headers=headers)


def assert_backed(body: dict, resume_text: str) -> None:
    lines = resume_text.splitlines()
    assert body["word_count"] <= MAX_WORDS and body["text"].startswith("Dear Hiring Manager,")
    for claim in body["claims"]:
        assert claim["evidence"] in lines[claim["line"]] and claim["evidence"][1:] in body["text"]


class TestApi:
    @pytest.mark.parametrize("engine", ["rules", "semantic"])
    def test_local_engines(self, client, user_headers, monkeypatch, engine):
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine=engine))
        audit = create(client, user_headers)
        assert audit["versions"][0]["metrics"]["engine"] == engine
        response = get_letter(client, user_headers, audit["id"])
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["version_label"] == "v1.0" and body["claims"]
        assert MIN_WORDS <= body["word_count"] <= MAX_WORDS
        assert_backed(body, RESUME_V1)
        missing = {t["name"] for t in audit["versions"][0]["metrics"]["missing"]}
        assert not {c["label"] for c in body["claims"]} & missing

    def test_claude_engine(self, client, user_headers, monkeypatch):
        import app.ai.scan as ai
        import app.scanner as scanner

        monkeypatch.setattr(ai, "structured_call", FakeClaude())
        monkeypatch.setattr(
            scanner, "settings", replace(scanner.settings, scan_engine="claude", anthropic_key_set=True)
        )
        audit = create(client, user_headers, jd=CLINICAL_JD + " " * 30, resume=HR_RESUME)
        assert audit["versions"][0]["metrics"]["engine"] == "ai"
        body = get_letter(client, user_headers, audit["id"]).json()
        assert [c["label"] for c in body["claims"]] == ["HRIS"]
        assert "300+ records" in body["text"]
        assert "EHR" not in body["text"]  # rated missing
        # Partial with no related technology named: the honest line is left out rather than guessed.
        assert body["ramping"] is None and "HIPAA" not in body["text"]
        assert_backed(body, HR_RESUME)

    def test_seeded_versions(self, client, admin_headers):
        [seeded] = client.get("/api/audits", headers=admin_headers).json()
        detail = client.get(f"/api/audits/{seeded['id']}", headers=admin_headers).json()
        for version in detail["versions"]:
            response = get_letter(client, admin_headers, seeded["id"], version["label"])
            assert response.status_code == 200, response.text
            assert_backed(response.json(), version["resume_text"])

    def test_owner_only(self, client, admin_headers, user_headers):
        [seeded] = client.get("/api/audits", headers=admin_headers).json()
        assert get_letter(client, user_headers, seeded["id"]).status_code == 404
        assert get_letter(client, {}, seeded["id"]).status_code == 401
        assert get_letter(client, admin_headers, seeded["id"], "v9.9").status_code == 404
        assert get_letter(client, admin_headers, 999999).status_code == 404

    def test_reads_saved_data_without_scan_quota(self, client, user_headers, monkeypatch):
        monkeypatch.setattr("app.limits.settings", replace(settings, daily_scan_quota=1))
        audit = create(client, user_headers)
        assert client.post(f"/api/audits/{audit['id']}/auto-merge", headers=user_headers).status_code == 429
        assert get_letter(client, user_headers, audit["id"]).status_code == 200
        assert len(client.get(f"/api/audits/{audit['id']}", headers=user_headers).json()["versions"]) == 1


class TestRoleTitle:
    """Bug: a JD opening with a sentence made that sentence the role ("apply for the We are looking for ... role")."""

    SENTENCE_JD = (
        "We are looking for a Platform Engineer with strong Kubernetes and Terraform experience to join our team.\n"
        "Requirements\n- Kubernetes\n- Terraform\n- Kafka"
    )

    def test_an_old_saved_sentence_falls_back_to_the_audit_title(self):
        metrics = {**semantic_metrics(), "domain": {"role_title": self.SENTENCE_JD.splitlines()[0], "fit": "same"}}
        assert letter(metrics, jd=self.SENTENCE_JD, title="Platform Engineer")["role"] == "Platform Engineer"

    def test_scans_use_the_audit_title_for_the_job_field(self, client, user_headers, monkeypatch):
        monkeypatch.setattr("app.scanner.settings", replace(settings, scan_engine="semantic"))
        audit = create(client, user_headers, jd=self.SENTENCE_JD, resume=RESUME)
        domain = audit["versions"][0]["metrics"]["domain"]
        assert (domain["role_title"], domain["jd_domain"]) == ("Lead Engineer", "Lead Engineer")
        body = get_letter(client, user_headers, audit["id"]).json()
        assert body["role"] == "Lead Engineer" and "apply for the Lead Engineer role" in body["text"]
