"""Claude's writing help and second look, with canned answers for the API: what is sent, and what is believed."""

import dataclasses

import pytest

from app.ai import second_look as look
from app.ai.claude import AIUnavailable
from app.ai.privacy import mask_contacts
from app.config import settings
from app.db import SessionLocal
from app.engine.semantic.engine import semantic_scan
from app.scanner import run_scan
from app.studio import ai, rules

DATA = {
    "personal": {
        "name": "Pat Lee",
        "headline": "Backend Engineer",
        "email": "pat.lee@example.com",
        "phone": "+91 98765 43210",
        "location": "Chennai",
        "linkedin": "linkedin.com/in/patlee",
    },
    "summary": "Pat Lee builds payment services in Go. Reach me at pat.lee@example.com.",
    "experience": [
        {
            "role": "Engineer",
            "company": "Globex",
            "start": "2022-01",
            "end": "2024-01",
            "bullets": ["Worked on payment services in Go, cutting errors by 20%", "Helped the support team"],
        }
    ],
    "skills": ["Go"],
}
SECRETS = ("Pat Lee", "pat.lee@example.com", "98765", "patlee")


class Claude:
    """Answers each schema from `answers` and remembers every prompt."""

    def __init__(self, **answers):
        self.answers = answers
        self.sent: list[str] = []

    def __call__(self, system, user, schema, timeout=None, quick=False):
        assert timeout and quick, "someone is waiting on this call"
        self.sent.append(user)
        answer = self.answers[schema.__name__]
        if isinstance(answer, Exception):
            raise answer
        return schema.model_validate(answer), {"model": "test", "input_tokens": 1, "output_tokens": 1}


@pytest.fixture
def claude(monkeypatch):
    def use(**answers) -> Claude:
        fake = Claude(**answers)
        monkeypatch.setattr(ai, "claude_enabled", lambda: True)
        monkeypatch.setattr(ai, "structured_call", fake)
        return fake

    return use


def test_contacts_are_masked_but_dates_and_figures_are_not():
    text = (
        "PAT  LEE\npat.lee@example.com | +91 98765 43210 | https://pat.dev | github.com/pat\n"
        "Globex, 2019 - 2023\nCut 1,200,000 errors"
    )
    masked = mask_contacts(text, "Pat Lee")
    assert masked == "[name]\n[email] | [phone] | [link] | [link]\nGlobex, 2019 - 2023\nCut 1,200,000 errors"


class TestWriting:
    def test_names_and_contacts_are_never_sent(self, claude):
        fake = claude(
            _Summary={"summary": "x"},
            _Bullets={"bullets": ["a", "b"]},
            _Skills={"skills": []},
            _AllBullets={"experiences": [{"bullets": ["a", "b"]}]},
            _Letter={"text": "x"},
        )
        for kind in ("summary", "bullets", "skills", "fix_all"):
            ai.improve(kind, DATA, 0)
        ai.cover_letter(DATA, "Initech", "Engineer")
        assert len(fake.sent) >= 5
        assert not [s for s in SECRETS for sent in fake.sent if s.lower() in sent.lower()]
        assert "Globex" in fake.sent[0], "the work itself is sent"

    def test_a_bullet_with_a_made_up_number_or_skill_falls_back_to_the_rules(self, claude):
        good = "Built payment services in Go, cutting errors by 20%"
        claude(_Bullets={"bullets": [good, "Resolved 500 tickets with Zendesk"]})
        out = ai.improve("bullets", DATA, 0)
        assert out["after"] == [good, rules.improve_bullet("Helped the support team")]
        assert out["mode"] == "claude"

    def test_better_words_for_the_same_facts_are_kept(self, claude):
        data = {"experience": [{"bullets": ["worked on slow sql query fixing", "helped juniors"]}]}
        written = ["Optimized slow SQL queries", "Mentored junior engineers"]
        claude(_Bullets={"bullets": written})
        assert ai.improve("bullets", data, 0)["after"] == written

    def test_a_placeholder_for_a_number_is_fine(self, claude):
        asked = "Supported a team of [N] people, improving response time by [X%]"
        claude(_Bullets={"bullets": ["Built payment services in Go, cutting errors by 35%", asked]})
        after = ai.improve("bullets", DATA, 0)["after"]
        assert after[1] == asked and "35" not in after[0]

    def test_a_summary_may_use_the_years_but_no_new_figure(self, claude):
        claude(_Summary={"summary": "Backend Engineer with 2 years building payment services in Go."})
        assert ai.improve("summary", DATA, None)["mode"] == "claude"
        claude(_Summary={"summary": "Backend Engineer with 9 years building payment services in Go."})
        assert ai.improve("summary", DATA, None)["mode"] == "rules"

    def test_a_skill_the_resume_does_not_show_is_only_a_related_idea(self, claude):
        claude(_Skills={"skills": ["Payment services", "Kubernetes"]})
        out = ai.improve("skills", DATA, None)
        assert out["after"] == ["Payment services"] and "Kubernetes" in out["related"]

    def test_the_letter_is_signed_here(self, claude):
        claude(_Letter={"text": "Dear Hiring Manager,\n\nI build Go services.\n\nSincerely,\n[Your name]"})
        text = ai.cover_letter(DATA, "Initech", "Engineer")["text"]
        assert text.endswith("Sincerely,\nPat Lee\npat.lee@example.com · +91 98765 43210")


JD = "Platform Engineer\nRequirements\n- Go\n- Keep production systems healthy during peak demand"
PROOF = "Kept checkout running through festival sale traffic"
RESUME = (
    f"Pat Lee\npat.lee@example.com\nExperience\nEngineer, Globex, Jan 2022 - Jan 2024\n- Wrote Go services\n- {PROOF}"
)


class SecondLook(Claude):
    """Says the unclear line is shown by the resume line about festival sales."""

    def __init__(self, status="met", line=None):
        super().__init__()
        self.status, self.line = status, line

    def __call__(self, system, user, schema, timeout=None, quick=False):
        number = next(int(text.split(".")[0]) for text in user.splitlines() if text.endswith(PROOF))
        line = number if self.line is None else self.line
        self.answers = {"SecondLook": {"matches": [{"id": "R2", "status": self.status, "line": line}]}}
        return super().__call__(system, user, schema, timeout, quick)


class TestSecondLook:
    @pytest.fixture
    def claude(self, monkeypatch):
        def use(fake):
            monkeypatch.setattr(look, "structured_call", fake)
            return fake

        return use

    def scan(self):
        metrics = semantic_scan(JD, RESUME, second_look=lambda *args: look.second_look(None, *args))
        return metrics, next(b for b in metrics["bullets"] if b["text"].startswith("Keep production"))

    def test_only_the_unclear_line_is_sent_without_contacts(self, claude):
        assert next(b for b in semantic_scan(JD, RESUME)["bullets"] if b["text"].startswith("Keep"))["id"] == "R2"
        fake = claude(SecondLook())
        metrics, row = self.scan()
        assert (
            row["ai_status"] == "met"
            and row["evidence"] == [PROOF]
            and row["reason"] == "This resume line shows it in other words."
        )
        assert RESUME.splitlines()[row["evidence_line"]].endswith(PROOF)
        assert metrics["second_look"] == {"checked": 1, "changed": 1}
        assert metrics["overall"] > semantic_scan(JD, RESUME)["overall"]
        asked = fake.sent[0].split("Resume lines:")[0]
        assert "R2: Keep production" in asked and "R1" not in asked
        assert "pat.lee" not in fake.sent[0]

    def test_a_line_that_was_never_sent_changes_nothing(self, claude):
        claude(SecondLook(line=99))
        metrics, row = self.scan()
        assert metrics["second_look"]["changed"] == 0
        assert metrics["overall"] == semantic_scan(JD, RESUME)["overall"]

    def test_weak_evidence_for_a_missing_line_changes_nothing(self, claude):
        assert next(b for b in semantic_scan(JD, RESUME)["bullets"] if b["id"] == "R2")["ai_status"] == "missing"
        claude(SecondLook(status="partial"))
        metrics, row = self.scan()
        assert metrics["second_look"]["changed"] == 0 and row["ai_status"] == "missing"

    def test_if_claude_fails_the_local_scan_stands(self, claude):

        def rejected(*args, **kwargs):
            raise AIUnavailable("The Claude API key was rejected")

        claude(rejected)
        metrics, _ = self.scan()
        assert metrics["second_look"]["error"] == "The Claude API key was rejected"
        assert metrics["overall"] == semantic_scan(JD, RESUME)["overall"]

    def test_it_is_off_until_turned_on_and_a_rescan_asks_once(self, client, claude, monkeypatch):
        fake = claude(SecondLook())
        with SessionLocal() as db:
            assert "second_look" not in run_scan(db, JD, RESUME) and not fake.sent
            on = dataclasses.replace(settings, ai_second_look=True, anthropic_key_set=True, scan_engine="semantic")
            monkeypatch.setattr("app.scanner.settings", on)
            first, again = run_scan(db, JD, RESUME), run_scan(db, JD, RESUME)
            assert first["overall"] == again["overall"] and len(fake.sent) == 1
            # Ranking many jobs or candidates stays local.
            assert "second_look" not in run_scan(None, JD, RESUME)
