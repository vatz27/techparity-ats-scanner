"""Chooses the scan engine and falls back gracefully: Claude -> local semantic -> rules."""

import logging

from sqlalchemy.orm import Session

from app.ai.claude import AIUnavailable
from app.ai.scan import ai_scan
from app.config import settings
from app.engine.scan import scan as rules_scan
from app.engine.semantic.engine import semantic_scan

log = logging.getLogger(__name__)

ENGINES = ("semantic", "claude", "rules")


def effective_engine() -> str:
    if settings.scan_engine == "claude" and not settings.anthropic_key_set:
        return "semantic"
    return settings.scan_engine if settings.scan_engine in ENGINES else "semantic"


def _semantic_or_rules(jd_text: str, resume_text: str) -> dict:
    try:
        return semantic_scan(jd_text, resume_text)
    # The local engine can fail in many ways (model download, ONNX runtime, O*NET download); the scan must not.
    except Exception as exc:
        log.exception("Local semantic scan failed, using the rule engine")
        metrics = rules_scan(jd_text, resume_text)
        metrics["ai_error"] = f"local engine unavailable ({type(exc).__name__})"
        return metrics


def run_scan(db: Session | None, jd_text: str, resume_text: str, engine: str | None = None) -> dict:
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
    return _semantic_or_rules(jd_text, resume_text)
