"""The help chatbot answers questions about every part of the app with the right entry."""

import pytest

from app import help as kb

QUESTIONS = [
    ("what is talent match", "Talent Match and candidate pool"),
    ("resume studio", "Resume builder (Resume Studio)"),
    ("how do I post a job", "Hiring Hub and job openings"),
    ("job search", "Live job search"),
    ("hiring hub", "Hiring Hub and job openings"),
    ("cover letter", "Cover letter"),
    ("interview prep", "Interview prep"),
    ("path to 85", "Path to 85%"),
    ("what is tech search", "Tech Search"),
    ("who can see my resume", "Privacy"),
    ("how many scans per day", "Limits"),
    ("what happens when my trial ends", "Free trial and expiry"),
]


@pytest.mark.parametrize(("question", "title"), QUESTIONS)
def test_answers_with_the_right_entry(client, question, title):
    body = client.post("/api/help/ask", json={"question": question}).json()
    assert body["confident"], body
    assert body["answer"]["title"] == title


@pytest.mark.parametrize(("question", "title"), QUESTIONS[:9])
def test_right_entry_by_shared_words_when_the_model_fails(monkeypatch, question, title):
    def broken(_texts):
        raise RuntimeError("model download failed")

    monkeypatch.setattr(kb, "embed", broken)
    kb._index.cache_clear()
    try:
        best, _, confident = kb.ask(question)
        assert confident and best is not None and best.title == title
    finally:
        kb._index.cache_clear()


def entry(title: str) -> kb.Entry:
    return next(e for e in kb.KB if e.title == title)


def test_privacy_says_opted_in_resumes_reach_employers():
    answer = entry("Privacy").answer
    assert "Let employers on TechParity find this resume" in answer
    assert "Suggested profiles" in answer


def test_trial_and_limits_cover_both_sides():
    assert "Talent Match" in entry("Free trial and expiry").answer
    assert "change templates" in entry("Free trial and expiry").answer
    assert "40 Talent Match runs" in entry("Limits").answer
