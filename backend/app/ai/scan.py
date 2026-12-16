"""Claude-powered scan for any field (tech, healthcare, HR...).

Pipeline:
  1. Claude extracts the JD's requirements (cached per JD, so every resume and version is judged on the same list).
  2. Claude rates each requirement against the resume and must quote the resume as evidence.
  3. Code verifies every quote is really in the resume; unverifiable matches are downgraded to missing.
  4. Code computes every score from the verified statuses (app/engine/assess.py), so the maths is fixed.
"""

import hashlib
import logging
import time
from collections.abc import Callable

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai import prompts
from app.ai.claude import structured_call
from app.ai.schemas import JdExtraction, MatchResult, Requirement
from app.config import settings
from app.engine.assess import DOMAIN_CAP, build_metrics, literal_hit, normalize, quote_in_resume, quote_line
from app.models import AiCache

__all__ = ["DOMAIN_CAP", "ai_scan", "literal_hit", "normalize", "quote_in_resume"]

log = logging.getLogger(__name__)


def _hash(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def cached(db: Session, kind: str, parts: tuple[str, ...], compute: Callable[[], dict]) -> tuple[dict, bool]:
    key = _hash(prompts.PROMPT_VERSION, settings.ai_model, kind, *parts)
    row = db.get(AiCache, key)
    if row is not None:
        return row.payload, True
    payload = compute()
    try:
        with db.begin_nested():
            db.add(AiCache(key=key, kind=kind, payload=payload))
    except IntegrityError:
        log.info("The same %s answer was just saved by another request", kind)
    return payload, False


def _verify(requirement: Requirement, match: dict | None, normalized_resume: str) -> dict:
    if match is None:
        return {
            "status": "missing",
            "evidence": [],
            "resume_equivalent": "",
            "reason": "Not assessed.",
            "rejected": False,
        }
    evidence = [q for q in match["evidence"] if quote_in_resume(q, normalized_resume)]
    if match["status"] != "missing" and not evidence:
        return {
            "status": "missing",
            "evidence": [],
            "resume_equivalent": "",
            "reason": "Downgraded: the supporting quote could not be found in the resume.",
            "rejected": True,
        }
    return {**match, "evidence": evidence, "rejected": False}


def ai_scan(db: Session, jd_text: str, resume_text: str) -> dict:
    started = time.perf_counter()
    usage: list[dict] = []

    def extract() -> dict:
        result, info = structured_call(prompts.EXTRACT_SYSTEM, prompts.extract_user(jd_text), JdExtraction)
        usage.append({"call": "extract", **info})
        return result.model_dump()

    extraction_payload, jd_cached = cached(db, "extract", (jd_text,), extract)
    extraction = JdExtraction.model_validate(extraction_payload)
    requirements_json = [r.model_dump() for r in extraction.requirements]

    def match() -> dict:
        user = prompts.match_user(requirements_json, resume_text, extraction.role_title, extraction.domain)
        result, info = structured_call(prompts.MATCH_SYSTEM, user, MatchResult)
        usage.append({"call": "match", **info})
        return result.model_dump()

    match_payload, match_cached = cached(db, "match", (jd_text, resume_text), match)
    result = MatchResult.model_validate(match_payload)

    normalized_resume = normalize(resume_text)
    by_id = {m.id: m.model_dump() for m in result.matches}
    rows = []
    for req in extraction.requirements:
        verified = _verify(req, by_id.get(req.id), normalized_resume)
        evidence = verified["evidence"]
        rows.append(
            {
                **req.model_dump(),
                **verified,
                "literal": literal_hit(req.keywords, resume_text),
                "evidence_line": quote_line(evidence[0], resume_text) if evidence else None,
            }
        )

    return build_metrics(
        rows,
        engine="ai",
        engine_version=f"ai-{prompts.PROMPT_VERSION}",
        model=settings.ai_model,
        domain={
            "role_title": extraction.role_title,
            "jd_domain": extraction.domain,
            "jd_seniority": extraction.seniority,
            "resume_domain": result.resume_domain,
            "fit": result.domain_fit,
            "reason": result.domain_reason,
        },
        recommendations=[r.model_dump() for r in result.recommendations],
        resume_text=resume_text,
        started=started,
        extra={"cache": {"jd": jd_cached, "match": match_cached}, "usage": usage},
    )
