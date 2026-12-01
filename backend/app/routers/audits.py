from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Response, status

from app.db import DbSession
from app.engine.edits import MAX_EDITS
from app.engine.merge import NothingToMerge
from app.limits import ScanUser, require_access, scan_quota
from app.models import Resume, list_audits
from app.schemas import AnswerIn, AuditIn, AuditOut, AuditSummary, CoverLetterOut, EditsIn, MergeOut
from app.security import CurrentUser
from app.services import (
    adopt_resume,
    apply_resume_edits,
    audit_out,
    audit_summary,
    create_audit,
    get_visible_audit,
    merge_missing,
    rescan,
    save_answers,
    unchanged_notice,
    unchanged_version,
    version_cover_letter,
)

router = APIRouter(prefix="/api/audits", tags=["audits"])


@router.get("", response_model=list[AuditSummary])
def index(user: CurrentUser, db: DbSession) -> list[AuditSummary]:
    # Your own audits. Admins see another user's through /api/admin/users/{id}/audits.
    return [audit_summary(audit) for audit in list_audits(db, user.id)]


@router.post("", response_model=AuditOut, status_code=status.HTTP_201_CREATED)
def create(body: AuditIn, user: ScanUser, db: DbSession) -> AuditOut:
    """A scan of pasted or uploaded text. With resume_id it is linked to that saved resume; a job seeker's text without
    one is saved as a resume once (the same text reuses it), so the scan appears in the Application Hub."""
    file_check = body.file_check.model_dump() if body.file_check else None
    resume_id = body.resume_id
    if resume_id is not None:
        resume = db.get(Resume, resume_id)
        if resume is None or resume.owner_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not found")
    elif user.is_job_seeker:
        resume_id = adopt_resume(db, user, body.resume_text, "upload" if file_check else "paste").id
    return audit_out(
        create_audit(db, user, body.title, body.jd_text, body.resume_text, file_check=file_check, resume_id=resume_id)
    )


@router.get("/{audit_id}", response_model=AuditOut)
def show(audit_id: int, user: CurrentUser, db: DbSession) -> AuditOut:
    return audit_out(get_visible_audit(db, user, audit_id))


@router.post("/{audit_id}/auto-merge", response_model=MergeOut)
def auto_merge(audit_id: int, user: ScanUser, db: DbSession) -> MergeOut:
    audit = get_visible_audit(db, user, audit_id)
    try:
        added, resume_updated = merge_missing(db, audit)
    except NothingToMerge as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return MergeOut(audit=audit_out(audit, resume_updated), added=added)


@router.post("/{audit_id}/edits", response_model=AuditOut)
def edit_resume(audit_id: int, body: EditsIn, user: ScanUser, db: DbSession) -> AuditOut:
    """Line edits to the latest resume (accepted Parity Bridge wording, Check-in bullets), saved and rescanned as a new
    version."""
    audit = get_visible_audit(db, user, audit_id)
    _, resume_updated = apply_resume_edits(db, audit, [edit.model_dump() for edit in body.edits], body.source)
    return audit_out(audit, resume_updated)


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
    return CoverLetterOut(version_label=version.label, **version_cover_letter(audit, version))


@router.post("/{audit_id}/rescan", response_model=AuditOut)
def rescan_latest(audit_id: int, user: CurrentUser, db: DbSession) -> AuditOut:
    """Scans the latest text again. When text, job description and engine are all unchanged it returns the audit with
    a notice instead, and uses no scan quota."""
    require_access(user)
    audit = get_visible_audit(db, user, audit_id)
    same = unchanged_version(audit, audit.latest.jd_text, audit.latest.resume_text)
    if same is not None:
        return audit_out(audit, notice=unchanged_notice(same))
    scan_quota(user)
    rescan(db, audit)
    return audit_out(audit)


@router.delete("/{audit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(audit_id: int, user: CurrentUser, db: DbSession) -> Response:
    db.delete(get_visible_audit(db, user, audit_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
