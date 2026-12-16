"""A second look at a local scan: Claude judges only the lines the local engine is unsure about.

The local engine decides everything else, and code still computes every score. Claude sees only the resume lines
closest to those requirements and must name the line that shows each one, so the evidence is always the person's own
words. If Claude fails, the local result stands.
"""

import logging

from sqlalchemy.orm import Session

from app.ai import prompts
from app.ai.claude import AIUnavailable, structured_call
from app.ai.privacy import mask_contacts
from app.ai.scan import cached
from app.ai.schemas import SecondLook
from app.engine.semantic.engine import Nearest, short_evidence

log = logging.getLogger(__name__)

TIMEOUT_SECONDS = 25.0
MAX_ASKED = 12
LINES_EACH = 4
_REASONS = {
    "met": "This resume line shows it in other words.",
    "equivalent": "This resume line shows something interchangeable.",
    "partial": "This resume line shows part of it.",
    "missing": "Not found in the resume.",
}


def unsure(row: dict) -> bool:
    """A partial match, or a described requirement ("build reliable services") the engine found no line for. Years are
    worked out from the dates, and a named skill that isn't there isn't there, so neither needs a second look."""
    if row["years"] is not None:
        return False
    return row["status"] == "partial" or (row["status"] == "missing" and not row["mergeable"])


def second_look(db: Session | None, role_title: str, rows: list[dict], nearest: Nearest) -> dict:
    """Updates `rows` in place; `nearest(text, n)` gives the n resume lines closest to a text. Returns {"checked",
    "changed", "usage"} and, when Claude failed, "error"."""
    asked = [row for row in rows if unsure(row)][:MAX_ASKED]
    lines = list(dict.fromkeys(line for row in asked for line in nearest(row["text"], LINES_EACH)))
    if not lines:
        return {"checked": 0, "changed": 0, "usage": []}
    usage: list[dict] = []
    user = prompts.second_look_user(asked, [mask_contacts(line) for line, _ in lines], role_title)

    def look() -> dict:
        system = prompts.SECOND_LOOK_SYSTEM
        result, info = structured_call(system, user, SecondLook, timeout=TIMEOUT_SECONDS, quick=True)
        usage.append({"call": "second_look", **info})
        return result.model_dump()

    try:
        payload = look() if db is None else cached(db, "second_look", (user,), look)[0]
    except AIUnavailable as exc:
        log.warning("Second look failed, keeping the local result: %s", exc)
        return {"checked": 0, "changed": 0, "usage": usage, "error": str(exc)}
    found = {match["id"]: match for match in payload["matches"]}
    changed = sum(_apply(row, found.get(row["id"]), lines) for row in asked)
    return {"checked": len(asked), "changed": changed, "usage": usage}


def _apply(row: dict, match: dict | None, lines: list[tuple[str, int]]) -> bool:
    """Whether the row changed. Without a line that was really sent, only "missing" is believed. Weak evidence for
    something the local engine found no sign of changes nothing: in the eval that was wrong more often than right."""
    if match is None or match["status"] == row["status"]:
        return False
    if row["status"] == "missing" and match["status"] == "partial":
        return False
    missing = match["status"] == "missing"
    if not missing and not 1 <= match["line"] <= len(lines):
        return False
    line, number = ("", None) if missing else lines[match["line"] - 1]
    row.update(
        status=match["status"],
        evidence=[short_evidence(line)] if line else [],
        evidence_line=number,
        resume_equivalent="",
        reason=_REASONS[match["status"]],
        second_look=True,
    )
    return True
