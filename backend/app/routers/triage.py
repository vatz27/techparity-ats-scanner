"""Apply-or-Skip Triage: scan one job description against a resume and return a verdict. Nothing is saved."""

import re

from fastapi import APIRouter, HTTPException, status

from app.db import DbSession
from app.engine.experience import experience_summary
from app.engine.verdict import missing_musts, requirement_label, verdict
from app.limits import TriageUser
from app.models import User
from app.scanner import run_scan
from app.schemas import TriageIn, TriageOut
from app.services import get_visible_audit

router = APIRouter(prefix="/api/triage", tags=["triage"])

# A must-have with no named term is labelled by its JD line; a chip or CSV cell shows only its first words.
SHORT_LABEL_WORDS = 6
_SEVERAL_TO_ADD = re.compile(r"(add [^;]*, [^;]*) if you have used it\b")


def _short_label(bullet: dict) -> str:
    words = requirement_label(bullet).split()
    if len(words) <= SHORT_LABEL_WORDS:
        return " ".join(words)
    return " ".join(words[:SHORT_LABEL_WORDS]).rstrip(",;:.") + "…"


def _why(text: str) -> str:
    """The verdict's "add CI/CD, Jenkins if you have used it" names several skills: "if you have used them"."""
    return _SEVERAL_TO_ADD.sub(r"\1 if you have used them", text)


def _resume_text(db: DbSession, user: User, body: TriageIn) -> str:
    if body.resume_text is not None:
        return body.resume_text
    audit = get_visible_audit(db, user, body.audit_id)
    label = body.version_label or audit.latest.label
    version = next((v for v in audit.versions if v.label == label), None)
    if version is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"No version {label} in this audit")
    return version.resume_text


@router.post("/scan", response_model=TriageOut)
def scan(body: TriageIn, user: TriageUser, db: DbSession) -> TriageOut:
    """A plain def, so the CPU-bound scan runs in the threadpool. The JD text is used for this scan only."""
    metrics = run_scan(None, body.jd_text, _resume_text(db, user, body), engine="semantic", title=body.title or "")
    if metrics["engine"] != "semantic":
        # The rule-engine fallback has no must-haves or domain fit, so a verdict from it would mislead.
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, detail="The local scan engine isn't ready. Try again in a minute"
        )
    views = metrics["views"]
    result = verdict(metrics)
    return TriageOut(
        title=body.title or None,
        verdict=result["verdict"],
        why=_why(result["why"]),
        recruiter=views["recruiter"],
        ats=views["ats"],
        must_met=views["must_met"],
        must_total=views["must_total"],
        domain_fit=metrics["domain"]["fit"],
        missing_must=[_short_label(b) for b in missing_musts(metrics)],
        wording_risk_count=len(metrics["wording_risk"]),
        duration_ms=metrics["duration_ms"],
        years=experience_summary(metrics),
    )
