"""Interview prep: questions this job is likely to raise, built from templates and the scan's evidence map.

Deterministic and local for every engine. Talking points are only the resume's own evidence quotes, checked against
the resume text again here, so nothing the resume doesn't say can reach the page. A missing requirement is never
claimed: its answer pattern says so plainly, points to the nearest real evidence in the same category if there is
any, and offers a learning plan.

    met must-have          "Tell me about your experience with X", quotes, and a STAR outline (asks for a number)
    equivalent / partial   the probing question and an honest bridge from what the resume does show
    missing must-have      "How would you handle not having X?" and an honest answer pattern
"""

import re

from app.engine.assess import keyword_pattern, normalize, quote_in_resume
from app.engine.scan import find_terms

MAX_QUESTIONS = 8
MAX_POINTS = 3
# A quote shorter than this is a heading or a bare title ("SKILLS", "Platform Engineer"), not something to talk about.
MIN_PROOF_WORDS = 3
_NUMBER = re.compile(r"\d")
_PROBED = {"equivalent", "partial"}
# Kinds whose label is a phrase rather than a product name.
_DESCRIBED = {"experience", "education", "soft_skill"}
# A label the parser shortened ("SQL Server and Entity Framework Core…") ends with this; it is never put in a sentence.
CUT = "…"
# A resume equivalent longer than this is a whole resume line (a match by meaning), not the name of a technology.
MAX_EQUIVALENT_WORDS = 4


def proof_quotes(row: dict, normalized_resume: str) -> list[str]:
    """The row's evidence quotes that are really in the resume and long enough to stand as a talking point."""
    quotes = []
    for quote in row.get("evidence") or []:
        text = quote.strip()
        if len(text.split()) >= MIN_PROOF_WORDS and quote_in_resume(text, normalized_resume) and text not in quotes:
            quotes.append(text)
    return quotes[:MAX_POINTS]


def requirement_name(row: dict) -> str:
    """The requirement inside a sentence: "strong communication skills", but "Kubernetes" and "AWS" as written. A
    label cut short with "…" is replaced by the requirement's full text in quotes."""
    label = row["label"]
    if label.endswith(CUT):
        return f'"{(row.get("text") or label).strip().rstrip(".;:")}"'
    if row["kind"] not in _DESCRIBED or label[:2] == label[:2].upper():
        return label
    return label[:1].lower() + label[1:]


def equivalent_name(row: dict) -> str:
    """What the resume has instead (React for Angular, OpenShift for Kubernetes); "" when unknown or when the engine
    saved a whole resume line there."""
    equivalent = (row.get("resume_equivalent") or "").strip()
    return equivalent if 0 < len(equivalent.split()) <= MAX_EQUIVALENT_WORDS else ""


def other_technology(label: str, equivalent: str) -> bool:
    """True when the resume's item is another technology (React for Angular), not the requirement under another
    name or a kind of it (xUnit for Unit testing, Compliance for HIPAA), nor a whole resume line."""
    label, equivalent = label.strip(), equivalent.strip()
    if not equivalent or len(equivalent.split()) > MAX_EQUIVALENT_WORDS:
        return False
    a, b = label.lower(), equivalent.lower()
    if a in b or b in a or keyword_pattern(label).search(equivalent) or keyword_pattern(equivalent).search(label):
        return False
    return not set(find_terms(label)) & set(find_terms(equivalent))


def _experience_question(row: dict) -> str:
    name = requirement_name(row)
    if row["kind"] == "experience":
        return f"The role asks for {name}. Walk me through the experience that covers it."
    if row["kind"] == "education":
        return f"The role asks for {name}. How does your education cover it?"
    if row["kind"] == "soft_skill":
        return f"Tell me about a time you showed {name}."
    return f"Tell me about your experience with {name}."


def _star(points: list[str]) -> list[dict]:
    if any(_NUMBER.search(point) for point in points):
        result = "What changed, with the number from your resume line."
    elif points:
        result = "What changed? Your resume line has no number, so have one ready: time saved, users, cost or % change."
    else:
        result = "What changed? Have a number ready: time saved, users, cost or % change."
    return [
        {"step": "Situation", "prompt": "Where you were and what was at stake, in one sentence."},
        {"step": "Task", "prompt": "What you were responsible for."},
        {"step": "Action", "prompt": "What you did yourself, step by step (say I, not we)."},
        {"step": "Result", "prompt": result},
    ]


def _quoted(points: list[str]) -> str:
    return f' ("{points[0]}")' if points else ""


def _probe(row: dict, points: list[str]) -> tuple[str, str]:
    # A partial found through another technology (React for Angular) names it too, rather than "touches on Angular".
    label, equivalent = requirement_name(row), equivalent_name(row)
    if equivalent and not other_technology(row["label"], equivalent):
        # xUnit for Unit testing: the resume has the thing itself, under a more specific name.
        question = f"Your resume shows {equivalent} for {label}. Walk me through that work."
        answer = (
            f"Describe what you did with {equivalent}{_quoted(points)}, and say {label} by name too: it is the "
            "job's word for that work."
        )
        return question, answer
    if equivalent:
        question = f"The role uses {label}; you've used {equivalent}. How would you ramp up?"
        answer = (
            f"Be direct that your hands-on work is with {equivalent}{_quoted(points)}. Explain what carries over to "
            f"{label}, what is different, and how you would close that gap in your first weeks."
        )
        return question, answer
    question = f"Your resume touches on {label}. How deep is your experience with it?"
    answer = (
        f"Describe exactly what you have done{_quoted(points)} and be clear about where it stops. Then say how you "
        f"would go deeper with {label}: what you would learn first and how you would practise it on the job."
    )
    return question, answer


def _gap(row: dict, adjacent: dict | None) -> tuple[str, str]:
    name, kind = requirement_name(row), row["kind"]
    question = f"This role needs {name}. How would you handle not having it yet?"
    bridge = (
        f' Point to the closest thing you have done, {adjacent["label"]} ("{adjacent["quote"]}"), '
        "and what carries over."
        if adjacent
        else ""
    )
    if kind == "experience":
        answer = (
            f"Give your real number of years and don't round up.{bridge} Then show the depth of what you have done: "
            "scope, ownership and results."
        )
    elif kind in ("education", "certification"):
        answer = (
            f"Say plainly that you don't have {name}.{bridge} Then show how your work covers what it would prove, "
            "and if you are working towards it, say when you will finish."
        )
    else:
        answer = (
            f"Say plainly that you haven't used {name} yet; don't stretch other work to sound like it.{bridge} "
            f"Finish with a short learning plan: what you would study first, a small project you would build with "
            f"{name}, and when you expect to be productive."
        )
    return question, answer


def _adjacent(row: dict, rows: list[dict], normalized_resume: str) -> dict | None:
    """The first met or equivalent requirement in the same category that has a real resume quote."""
    for other in rows:
        if other is row or other.get("category") != row.get("category") or other["status"] not in ("met", "equivalent"):
            continue
        quotes = proof_quotes(other, normalized_resume)
        if quotes:
            return {"label": requirement_name(other), "quote": quotes[0]}
    return None


def _question(row: dict, rows: list[dict], normalized_resume: str) -> dict:
    points = proof_quotes(row, normalized_resume) if row["status"] != "missing" else []
    base = {
        "id": row["id"],
        "label": row["label"],
        "category": row.get("category") or "",
        "importance": row["importance"],
        "status": row["status"],
        "talking_points": points,
        "star": [],
        "answer": None,
    }
    if row["status"] == "met":
        return {**base, "type": "experience", "question": _experience_question(row), "star": _star(points)}
    if row["status"] in _PROBED:
        question, answer = _probe(row, points)
        return {**base, "type": "probe", "question": question, "answer": answer}
    question, answer = _gap(row, _adjacent(row, rows, normalized_resume))
    return {**base, "type": "gap", "question": question, "answer": answer}


def _asked(row: dict) -> bool:
    """Met and missing must-haves and responsibilities, and every equivalent or partial requirement."""
    return row["importance"] != "nice" or row["status"] in _PROBED


def interview_prep(rows: list[dict], resume_text: str) -> dict:
    """metrics.interview: {questions, total}. Must-haves first, then the JD's order; at most MAX_QUESTIONS."""
    normalized_resume = normalize(resume_text)
    asked = [row for row in rows if _asked(row)]
    ranked = sorted(asked, key=lambda r: r["importance"] != "must")  # stable: the JD's order within each group
    return {
        "questions": [_question(row, rows, normalized_resume) for row in ranked[:MAX_QUESTIONS]],
        "total": len(asked),
    }
