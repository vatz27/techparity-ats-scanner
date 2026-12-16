"""Chooses the scan engine and falls back gracefully: Claude -> local semantic -> rules."""

import logging
from functools import partial

from sqlalchemy.orm import Session

from app.ai.claude import AIUnavailable
from app.ai.scan import ai_scan
from app.ai.second_look import second_look
from app.config import settings
from app.engine import assess
from app.engine import scan as rules
from app.engine.cover_letter import MAX_TITLE_WORDS
from app.engine.experience import experience_for_text
from app.engine.health import jd_title
from app.engine.merge import split_merged
from app.engine.scan import scan as rules_scan
from app.engine.semantic.engine import semantic_scan

log = logging.getLogger(__name__)

ENGINES = ("semantic", "claude", "rules")


def effective_engine() -> str:
    if settings.scan_engine == "claude" and not settings.anthropic_key_set:
        return "semantic"
    return settings.scan_engine if settings.scan_engine in ENGINES else "semantic"


def second_look_on() -> bool:
    return settings.ai_second_look and settings.anthropic_key_set and effective_engine() == "semantic"


def _semantic_or_rules(jd_text: str, resume_text: str, db: Session | None = None) -> dict:
    """With a db (a person's own scan, not a list of jobs or candidates being ranked), Claude may take a second look."""
    look = partial(second_look, db) if db is not None and second_look_on() else None
    try:
        return semantic_scan(jd_text, resume_text, second_look=look)
    # The local engine can fail in many ways (model download, ONNX runtime, O*NET download); the scan must not.
    except Exception as exc:
        log.exception("Local semantic scan failed, using the rule engine")
        metrics = rules_scan(jd_text, resume_text)
        metrics["ai_error"] = f"local engine unavailable ({type(exc).__name__})"
        return metrics


def _with_experience(metrics: dict, jd_text: str, resume_text: str) -> dict:
    """Every engine carries the years block; the semantic engine builds its own, the others get it here."""
    if "experience" not in metrics:
        try:
            metrics["experience"] = experience_for_text(jd_text, resume_text, metrics.get("bullets"))
        except Exception:  # the years block is extra; it must never fail a scan
            log.exception("Years match failed")
    return metrics


def _with_title(metrics: dict, title: str) -> dict:
    """The semantic engine takes the JD's first line as the role title. When that line is a sentence ("We are looking
    for a Platform Engineer with...") the user's own title for the job is used instead."""
    domain = metrics.get("domain")
    found = (domain or {}).get("role_title") or ""
    short = jd_title(title, "")
    if domain and short and (not found or len(found.split()) > MAX_TITLE_WORDS or found.rstrip().endswith((".", ":"))):
        metrics["domain"] = {**domain, "role_title": short, "jd_domain": short}
    return metrics


def run_scan(db: Session | None, jd_text: str, resume_text: str, engine: str | None = None, title: str = "") -> dict:
    """Scans the resume without the keyword block Auto-Merge adds, then credits that block in the ATS view only."""
    own, keywords = split_merged(resume_text)
    metrics = _with_experience(_run_scan(db, jd_text, own, engine), jd_text, own)
    if keywords:
        requirement_based = "ats" in metrics
        metrics = (
            assess.credit_listed(metrics, resume_text, keywords)
            if requirement_based
            else rules.credit_listed(metrics, keywords)
        )
    return _with_title(metrics, title)


def _run_scan(db: Session | None, jd_text: str, resume_text: str, engine: str | None = None) -> dict:
    engine = engine or effective_engine()
    if engine == "rules":
        return rules_scan(jd_text, resume_text)
    if engine == "claude":
        try:
            return ai_scan(db, jd_text, resume_text)
        except AIUnavailable as exc:
            log.warning("Claude scan failed, using the local engine: %s", exc)
            metrics = _semantic_or_rules(jd_text, resume_text)
            metrics["ai_error"] = str(exc)
            return metrics
    return _semantic_or_rules(jd_text, resume_text, db)
