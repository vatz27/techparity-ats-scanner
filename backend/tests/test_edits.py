"""Line edits used by Skill Check-in (insert_after_line) and Parity Bridge (replace_line), and the column step that
lets an existing database take AuditVersion.changes."""

import pytest
from sqlalchemy import create_engine, inspect, text

from app.db import Base, add_new_columns
from app.engine.edits import MAX_INSERT_CHARS, StaleEdit, apply_edits
from app.engine.semantic.engine import semantic_scan

JD = "Platform Engineer\nRequirements\n- Run production workloads on Kubernetes\n- Terraform"
RESUME = (
    "Asha Rao\nPlatform Engineer\nExperience\nAcme Corp, 2019 - 2024\nWrote Terraform modules for 12 teams\n"
    "Beta Ltd, 2016 - 2019\nRan Linux servers\nEducation\nBSc Computer Science, 2012 - 2016"
)
BULLET = "• Deployed 40 services on Kubernetes, cutting release time 30%"


def insert(line: int, old: str, text: str = BULLET) -> dict:
    return {"type": "insert_after_line", "line": line, "old": old, "text": text}


class TestInsertAfterLine:
    def test_lands_after_the_last_line_of_the_chosen_role(self):
        [first, second] = semantic_scan(JD, RESUME)["resume_map"]["roles"]
        lines = RESUME.splitlines()
        new = apply_edits(RESUME, [insert(first["end_line"], lines[first["end_line"]])]).splitlines()
        assert new[first["end_line"] + 1] == BULLET
        assert new[first["end_line"] + 2] == lines[second["line"]]
        assert new[-1] == lines[-1]
        assert len(new) == len(lines) + 1

    def test_several_inserts_and_a_replace_all_use_the_original_line_numbers(self):
        text = "Acme, 2019 - 2024\r\nRan servers\r\nBeta, 2016 - 2019"
        edits = [
            {"type": "replace_line", "line": 0, "old": "Acme, 2019 - 2024", "text": "Acme Corp, 2019 - 2024"},
            insert(1, "Ran servers", "• First"),
            insert(1, "Ran servers", "• Second"),
        ]
        assert (
            apply_edits(text, edits)
            == "Acme Corp, 2019 - 2024\r\nRan servers\r\n• First\r\n• Second\r\nBeta, 2016 - 2019"
        )

    def test_after_the_last_line_without_a_line_ending(self):
        assert apply_edits("Acme\nRan servers", [insert(1, "Ran servers", "• New")]) == "Acme\nRan servers\n• New"

    def test_stale_old_text_is_refused(self):
        with pytest.raises(StaleEdit):
            apply_edits(RESUME, [insert(4, "Wrote Ansible playbooks")])

    def test_one_line_replaced_twice_is_refused(self):
        edit = {"type": "replace_line", "line": 0, "old": "Asha Rao", "text": "A. Rao"}
        with pytest.raises(StaleEdit):
            apply_edits(RESUME, [edit, edit])

    def test_two_additions_to_one_line_combine(self):
        old = "Ran OpenShift with ARM"
        edits = [
            {"type": "replace_line", "line": 0, "old": old, "text": "Ran OpenShift (K8s) with ARM"},
            {"type": "replace_line", "line": 0, "old": old, "text": "Ran OpenShift with ARM (IaC)"},
        ]
        assert apply_edits(old, edits) == "Ran OpenShift (K8s) with ARM (IaC)"

    def test_two_additions_at_one_place_are_refused(self):
        old = "Ran OpenShift"
        edits = [
            {"type": "replace_line", "line": 0, "old": old, "text": "Ran OpenShift (K8s)"},
            {"type": "replace_line", "line": 0, "old": old, "text": "Ran OpenShift (Docker)"},
        ]
        with pytest.raises(StaleEdit):
            apply_edits(old, edits)

    def test_rescan_points_at_the_new_bullet_not_the_summary(self):
        resume = "Asha Rao\nSUMMARY\nPlatform engineer who knows Kubernetes\n" + RESUME.split("\n", 2)[2]
        end = semantic_scan(JD, resume)["resume_map"]["roles"][0]["end_line"]
        after = semantic_scan(JD, apply_edits(resume, [insert(end, resume.splitlines()[end])]))
        row = next(b for b in after["bullets"] if b["literal"] == "Kubernetes")
        assert row["evidence_line"] == end + 1

    def test_rescan_credits_the_bullet_with_no_new_credibility_flag(self):
        before = semantic_scan(JD, RESUME)
        end = before["resume_map"]["roles"][0]["end_line"]
        after = semantic_scan(JD, apply_edits(RESUME, [insert(end, RESUME.splitlines()[end])]))
        row = next(b for b in after["bullets"] if b["literal"] == "Kubernetes")
        assert (row["ai_status"], row["evidence_line"]) == ("met", end + 1)
        assert after["credibility"]["unsupported_count"] == 0


class TestEditValidation:
    def test_too_many_edits_or_a_long_bullet_is_refused(self, client, user_headers):
        from tests.test_audits import new_audit

        audit = new_audit(client, user_headers)
        first = audit["versions"][0]["resume_text"].splitlines()[0]
        url = f"/api/audits/{audit['id']}/edits"
        ok = {**insert(0, first, "• Ran Kafka"), "requirement_id": "R1"}
        for body in (
            {"edits": [ok] * 21, "source": "checkin"},
            {"edits": [{**ok, "text": "x" * (MAX_INSERT_CHARS + 1)}], "source": "checkin"},
            {"edits": [{**ok, "text": "two\nlines"}], "source": "checkin"},
        ):
            assert client.post(url, json=body, headers=user_headers).status_code == 422


class TestAddNewColumns:
    def test_adds_a_missing_nullable_column_to_an_existing_table(self, tmp_path):
        engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE audit_versions (id INTEGER PRIMARY KEY, note VARCHAR(255))"))
            conn.execute(text("INSERT INTO audit_versions (id, note) VALUES (1, 'Initial scan')"))
        add_new_columns(engine)
        Base.metadata.create_all(engine)
        assert "changes" in {c["name"] for c in inspect(engine).get_columns("audit_versions")}
        with engine.connect() as conn:
            assert conn.execute(text("SELECT note, changes FROM audit_versions")).one() == ("Initial scan", None)
        add_new_columns(engine)  # a second start changes nothing
