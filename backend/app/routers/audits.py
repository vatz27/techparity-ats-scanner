from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Response, status

from app.db import DbSession
from app.engine.cover_letter import cover_letter
from app.engine.edits import MAX_EDITS
from app.engine.merge import NothingToMerge
from app.limits import ScanUser
from app.models import list_audits
from app.schemas import AnswerIn, AuditIn, AuditOut, AuditSummary, CoverLetterOut, EditsIn, MergeOut
from app.security import CurrentUser
from app.services import (
    apply_resume_edits,
    audit_out,
    audit_summary,
    create_audit,
    get_visible_audit,
    merge_missing,
    rescan,
    save_answers,
)

router = APIRouter(prefix="/api/audits", tags=["audits"])


@router.get("", response_model=list[AuditSummary])
def index(user: CurrentUser, db: DbSession) -> list[AuditSummary]:
    # Your own audits. Admins see another user's through /api/admin/users/{id}/audits.
    return [audit_summary(audit) for audit in list_audits(db, user.id)]


@router.post("", response_model=AuditOut, status_code=status.HTTP_201_CREATED)
def create(body: AuditIn, user: ScanUser, db: DbSession) -> AuditOut:
    file_check = body.file_check.model_dump() if body.file_check else None
    return audit_out(create_audit(db, user, body.title, body.jd_text, body.resume_text, file_check=file_check))


@router.get("/{audit_id}", response_model=AuditOut)
def show(audit_id: int, user: CurrentUser, db: DbSession) -> AuditOut:
    return audit_out(get_visible_audit(db, user, audit_id))


@router.post("/{audit_id}/auto-merge", response_model=MergeOut)
def auto_merge(audit_id: int, user: ScanUser, db: DbSession) -> MergeOut:
    audit = get_visible_audit(db, user, audit_id)
    try:
        added = merge_missing(db, audit)
    except NothingToMerge as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return MergeOut(audit=audit_out(audit), added=added)


@router.post("/{audit_id}/edits", response_model=AuditOut)
def edit_resume(audit_id: int, body: EditsIn, user: ScanUser, db: DbSession) -> AuditOut:
    """Line edits to the latest resume (accepted Parity Bridge wording, Check-in bullets), saved and rescanned as a new
    version."""
    audit = get_visible_audit(db, user, audit_id)
    apply_resume_edits(db, audit, [edit.model_dump() for edit in body.edits], body.source)
    return audit_out(audit)


@router.put("/{audit_id}/answers", response_model=AuditOut)
def answer(
    audit_id: int,
    body: Annotated[list[AnswerIn], Body(min_length=1, max_length=MAX_EDITS)],
    user: CurrentUser,
    db: DbSession,
) -> AuditOut:
    """Skill Check-in answers ("Have you done this?"). No scan and no new version, so no scan quota."""
    audit = get_visible_audit(db, user, audit_id)
    save_answers(db, audit, [item.model_dump() for item in body])
    return audit_out(audit)


@router.get("/{audit_id}/versions/{label}/cover-letter", response_model=CoverLetterOut)
def cover_letter_draft(audit_id: int, label: str, user: CurrentUser, db: DbSession) -> CoverLetterOut:
    """A cover letter draft from one version's saved scan and the Check-in answers. Reads saved data only: no scan,
    so no scan quota."""
    audit = get_visible_audit(db, user, audit_id)
    version = next((v for v in audit.versions if v.label == label), None)
    if version is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Version not found")
    letter = cover_letter(
        resume_text=version.resume_text,
        jd_text=version.jd_text,
        metrics=version.metrics,
        title=audit.title,
        answers=[{"requirement_id": a.requirement_id, "label": a.label, "answer": a.answer} for a in audit.answers],
        name=audit.owner.name,
    )
    return CoverLetterOut(version_label=version.label, **letter)


@router.post("/{audit_id}/rescan", response_model=AuditOut)
def rescan_latest(audit_id: int, user: ScanUser, db: DbSession) -> AuditOut:
    audit = get_visible_audit(db, user, audit_id)
    rescan(db, audit)
    return audit_out(audit)


@router.delete("/{audit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(audit_id: int, user: CurrentUser, db: DbSession) -> Response:
    db.delete(get_visible_audit(db, user, audit_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
