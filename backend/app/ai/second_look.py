"""A second look at a local scan: Claude judges only the lines the local engine is unsure about.

The local engine decides everything else, and code still computes every score. Claude must quote the resume, and code
checks each quote, so a claim the resume doesn't support changes nothing. If Claude fails, the local result stands.
"""

import logging

from sqlalchemy.orm import Session

from app.ai import prompts
from app.ai.claude import AIUnavailable, structured_call
from app.ai.privacy import mask_contacts
from app.ai.scan import cached
from app.ai.schemas import SecondLook
from app.engine.assess import normalize, quote_in_resume, quote_line

log = logging.getLogger(__name__)

TIMEOUT_SECONDS = 25.0
MAX_LINES = 12


def unsure(row: dict) -> bool:
    """A partial match, or a described requirement ("build reliable services") the engine found no line for. Years are
    worked out from the dates, and a named skill that isn't there isn't there, so neither needs a second look."""
    if row["years"] is not None:
        return False
    return row["status"] == "partial" or (row["status"] == "missing" and not row["mergeable"])


def second_look(db: Session | None, role_title: str, rows: list[dict], resume_text: str) -> dict:
    """Updates `rows` in place. Returns {"checked", "changed", "usage"} and, when Claude failed, "error"."""
    asked = [row for row in rows if unsure(row)][:MAX_LINES]
    if not asked:
        return {"checked": 0, "changed": 0, "usage": []}
    usage: list[dict] = []
    user = prompts.second_look_user(
        [{"id": row["id"], "text": row["text"]} for row in asked], mask_contacts(resume_text), role_title
    )

    def look() -> dict:
        result, info = structured_call(prompts.SECOND_LOOK_SYSTEM, user, SecondLook, timeout=TIMEOUT_SECONDS)
        usage.append({"call": "second_look", **info})
        return result.model_dump()

    try:
        payload = look() if db is None else cached(db, "second_look", (user,), look)[0]
    except AIUnavailable as exc:
        log.warning("Second look failed, keeping the local result: %s", exc)
        return {"checked": 0, "changed": 0, "usage": usage, "error": str(exc)}
    found = {match["id"]: match for match in payload["matches"]}
    resume = normalize(resume_text)
    changed = sum(_apply(row, found.get(row["id"]), resume, resume_text) for row in asked)
    return {"checked": len(asked), "changed": changed, "usage": usage}


def _apply(row: dict, match: dict | None, normalized_resume: str, resume_text: str) -> bool:
    """Whether the row changed. Without a quote that is really in the resume, only "missing" is believed."""
    if match is None or match["status"] == row["status"]:
        return False
    quotes = [quote for quote in match["evidence"] if quote_in_resume(quote, normalized_resume)]
    if match["status"] != "missing" and not quotes:
        return False
    row.update(
        status=match["status"],
        evidence=quotes if match["status"] != "missing" else [],
        evidence_line=quote_line(quotes[0], resume_text) if quotes and match["status"] != "missing" else None,
        resume_equivalent=match["resume_equivalent"],
        reason=match["reason"],
        second_look=True,
    )
    return True
