"""Resume builder (job-seeker side): saved resumes, imports, ATS readiness, writing help and scans.

Each resume is its owner's; an admin may read any resume but changes only their own. Every route needs the
job-seeker side (or an admin).
"""

import copy
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import DbSession
from app.engine.cover_letter import cover_letter as evidence_letter
from app.limits import require_access, scan_quota, upload_quota
from app.models import Audit, Resume, User, utcnow
from app.parsing import UnreadableFile, UnsupportedFile, extract_links, extract_text
from app.request_text import clean_text
from app.resume_schemas import (
    AnalyzeIn,
    BestSkillsOut,
    CoverIn,
    CoverOut,
    ImportOut,
    ImproveIn,
    ImproveOut,
    JdMatchIn,
    JdMatchOut,
    LastAudit,
    LinkedInIn,
    LinkedInOut,
    ResumeIn,
    ResumeOut,
    ResumePatch,
    ResumeSummary,
    ScanIn,
    ScanOut,
    TextIn,
)
from app.scanner import run_scan
from app.security import SeekerUser
from app.services import (
    add_scan_version,
    create_audit,
    score_resume,
    unchanged_version,
    version_cover_letter,
    version_summary,
)
from app.studio import ai, importers, skill_list
from app.studio.catalog import completeness, find_keywords, infer_level, match_roles, years_experience
from app.studio.readiness import ats
from app.studio.text import plain_data, render_text

router = APIRouter(prefix="/api/resumes", tags=["resumes"])

MIN_SCAN_CHARS = 30


def _last_audits(db: Session, resume_ids: list[int]) -> dict[int, Audit]:
    if not resume_ids:
        return {}
    latest: dict[int, Audit] = {}
    query = select(Audit).where(Audit.resume_id.in_(resume_ids)).order_by(Audit.updated_at.desc(), Audit.id.desc())
    for audit in db.scalars(query):
        latest.setdefault(audit.resume_id, audit)
    return latest


def _last_audit(audit: Audit | None) -> LastAudit | None:
    if audit is None or not audit.versions:
        return None
    summary = version_summary(audit.latest)
    return LastAudit(
        id=audit.id,
        title=audit.title,
        overall=summary.overall,
        ats=summary.ats_view,
        recruiter=summary.recruiter_view,
        version_label=summary.label,
        versions=len(audit.versions),
    )


def _summary_fields(resume: Resume, audit: Audit | None) -> dict:
    return {
        "id": resume.id,
        "title": resume.title,
        "template_id": resume.template_id,
        "accent": resume.accent,
        "font": resume.font,
        "source": resume.source,
        "ats_score": resume.ats_score,
        "completeness": resume.completeness,
        "open_to_employers": resume.open_to_employers,
        "updated_at": resume.updated_at,
        "last_audit": _last_audit(audit),
    }


def _out(db: Session, resume: Resume) -> ResumeOut:
    audit = _last_audits(db, [resume.id]).get(resume.id)
    return ResumeOut(**_summary_fields(resume, audit), data=resume.data)


def _visible(db: Session, user: User, resume_id: int) -> Resume:
    resume = db.get(Resume, resume_id)
    # 404 rather than 403 for someone else's resume, so ids can't be probed. Admins may read any.
    if resume is None or (resume.owner_id != user.id and not user.is_admin):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return resume


def _own(db: Session, user: User, resume_id: int) -> Resume:
    resume = db.get(Resume, resume_id)
    if resume is None or resume.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return resume


# ---------------------------------------------------------------- imports and analysis (before /{resume_id})


@router.post("/import/upload", response_model=ImportOut)
def import_upload(user: SeekerUser, file: Annotated[UploadFile, File()]) -> ImportOut:
    """A plain def, so PDF and DOCX parsing (and Claude, when configured) run in the threadpool."""
    upload_quota(user)
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        limit_mb = settings.max_upload_bytes // (1024 * 1024)
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, detail=f"File is larger than {limit_mb} MB")
    try:
        text = clean_text(extract_text(file.filename or "resume", data, paragraphs=True))[: settings.max_text_chars]
    except UnsupportedFile as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc
    except UnreadableFile as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    if len(text.strip()) < MIN_SCAN_CHARS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="We couldn't find enough text in this file. Upload a text-based PDF or DOCX",
        )
    parsed, mode = ai.extract_resume(text, extract_links(file.filename or "resume", data))
    return ImportOut(data=parsed, mode=mode)


@router.post("/import/text", response_model=ImportOut)
def import_text(body: TextIn, user: SeekerUser) -> ImportOut:
    require_access(user)
    parsed, mode = ai.extract_resume(body.text)
    return ImportOut(data=parsed, mode=mode)


@router.post("/import/linkedin", response_model=LinkedInOut)
def import_linkedin(body: LinkedInIn, user: SeekerUser) -> LinkedInOut:
    require_access(user)
    try:
        return LinkedInOut(**importers.linkedin_import(body.url))
    except importers.BadLinkedInUrl as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc


@router.post("/analyze")
def analyze(body: AnalyzeIn, _: SeekerUser) -> dict:
    data = body.data.model_dump()
    return {
        "ats": ats(data),
        "roles": match_roles(data),
        "level": infer_level(data),
        "years": years_experience(data),
        "completeness": completeness(data),
        "domain": data.get("domain") or None,
    }


@router.post("/ai/improve", response_model=ImproveOut)
def improve(body: ImproveIn, user: SeekerUser) -> ImproveOut:
    require_access(user)
    try:
        return ImproveOut(**ai.improve(body.kind, body.data.model_dump(), body.index))
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc


@router.post("/skills/best", response_model=BestSkillsOut)
def best_skills(body: AnalyzeIn, _: SeekerUser) -> BestSkillsOut:
    """The skills the resume backs up best, at most the list's limit, in the person's own order."""
    return BestSkillsOut(skills=skill_list.limit(body.data.model_dump())["skills"])


@router.post("/ai/jd-match", response_model=JdMatchOut)
def jd_match(body: JdMatchIn, user: SeekerUser) -> JdMatchOut:
    require_access(user)
    wanted = find_keywords(body.jd)
    text = render_text(body.data.model_dump())
    found = find_keywords(text)
    have = [k for k in wanted if k in found]
    missing = [k for k in wanted if k not in found]
    pct = round(len(have) / len(wanted) * 100) if wanted else 0
    return JdMatchOut(pct=pct, found=have, missing=missing, total=len(wanted))


@router.post("/ai/cover-letter", response_model=CoverOut)
def cover_letter(body: CoverIn, user: SeekerUser, db: DbSession) -> CoverOut:
    """With a saved resume that has a scan (the one for this JD, if given) the letter is that scan's evidence-based
    letter, the same as the audit report's, and free like it. With only a JD, the JD is scanned for the letter, which
    counts as a scan. With neither, it is the writing-help letter (Claude when configured), which needs access."""
    audit = _cover_audit(db, user, body.resume_id, body.jd) if body.resume_id is not None else None
    if audit is not None:
        letter = version_cover_letter(audit, audit.latest)
        return CoverOut(
            text=letter["text"],
            mode="evidence",
            audit_id=audit.id,
            version_label=audit.latest.label,
            claims=letter["claims"],
        )
    if body.jd:
        scan_quota(user)
        resume_text = render_text(plain_data(body.data.model_dump()))[: settings.max_text_chars]
        metrics = run_scan(db, body.jd, resume_text, title=body.role)
        letter = evidence_letter(
            resume_text=resume_text, jd_text=body.jd, metrics=metrics, title=body.role, answers=[], name=user.name
        )
        return CoverOut(text=letter["text"], mode="evidence", claims=letter["claims"])
    require_access(user)
    return CoverOut(**ai.cover_letter(body.data.model_dump(), body.company, body.role))


def _same(a: str, b: str) -> bool:
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def _cover_audit(db: Session, user: User, resume_id: int, jd: str | None) -> Audit | None:
    _own(db, user, resume_id)
    audits = db.scalars(select(Audit).where(Audit.resume_id == resume_id).order_by(Audit.updated_at.desc()))
    return next((a for a in audits if a.versions and (jd is None or _same(a.latest.jd_text, jd))), None)


# ---------------------------------------------------------------- saved resumes


@router.get("", response_model=list[ResumeSummary])
def index(user: SeekerUser, db: DbSession) -> list[ResumeSummary]:
    query = select(Resume).where(Resume.owner_id == user.id).order_by(Resume.updated_at.desc(), Resume.id.desc())
    resumes = list(db.scalars(query))
    audits = _last_audits(db, [r.id for r in resumes])
    return [ResumeSummary(**_summary_fields(r, audits.get(r.id))) for r in resumes]


@router.post("", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
def create(body: ResumeIn, user: SeekerUser, db: DbSession) -> ResumeOut:
    now = utcnow()
    resume = Resume(
        owner_id=user.id,
        title=body.title,
        source=body.source,
        template_id=body.template_id or None,
        data=body.data.model_dump(),
        open_to_employers=False,
        created_at=now,
        updated_at=now,
    )
    score_resume(resume)
    db.add(resume)
    db.commit()
    return _out(db, resume)


@router.get("/{resume_id}", response_model=ResumeOut)
def show(resume_id: int, user: SeekerUser, db: DbSession) -> ResumeOut:
    return _out(db, _visible(db, user, resume_id))


@router.patch("/{resume_id}", response_model=ResumeOut)
def update(resume_id: int, body: ResumePatch, user: SeekerUser, db: DbSession) -> ResumeOut:
    resume = _own(db, user, resume_id)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("title"):
        resume.title = changes["title"]
    if body.data is not None:
        resume.data = body.data.model_dump()
    for field in ("template_id", "accent", "font"):
        if field in changes:
            setattr(resume, field, changes[field] or None)
    if changes.get("open_to_employers") is not None:
        resume.open_to_employers = changes["open_to_employers"]
    score_resume(resume)
    resume.updated_at = utcnow()
    db.commit()
    return _out(db, resume)


@router.post("/{resume_id}/duplicate", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
def duplicate(resume_id: int, user: SeekerUser, db: DbSession) -> ResumeOut:
    source = _own(db, user, resume_id)
    now = utcnow()
    copy_ = Resume(
        owner_id=user.id,
        title=f"{source.title} (copy)"[:200],
        template_id=source.template_id,
        accent=source.accent,
        font=source.font,
        source="copy",
        data=copy.deepcopy(source.data),
        open_to_employers=False,
        created_at=now,
        updated_at=now,
    )
    score_resume(copy_)
    db.add(copy_)
    db.commit()
    return _out(db, copy_)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(resume_id: int, user: SeekerUser, db: DbSession) -> Response:
    """Deletes the resume and every audit that scanned it."""
    resume = _own(db, user, resume_id)
    for audit in db.scalars(select(Audit).where(Audit.resume_id == resume.id)):
        db.delete(audit)
    db.delete(resume)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{resume_id}/scan", response_model=ScanOut)
def scan(resume_id: int, body: ScanIn, user: SeekerUser, db: DbSession) -> ScanOut:
    """Scans the resume's plain text against a job description. A scan for the same job (title and JD) as one of the
    resume's audits adds a version to it, or returns its latest version unchanged when nothing changed; a scan for
    another job makes a new audit linked to the resume, so versions and Check-in answers stay with their job."""
    resume = _own(db, user, resume_id)
    resume_text = render_text(plain_data(resume.data))[: settings.max_text_chars]
    if len(resume_text) < MIN_SCAN_CHARS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Add more to your resume before scanning it")
    require_access(user)
    # One scan of a resume at a time, so a double click finds the first scan's result instead of adding a second one.
    db.execute(select(Resume.id).where(Resume.id == resume.id).with_for_update(key_share=True))
    query = select(Audit).where(Audit.resume_id == resume.id, Audit.owner_id == user.id)
    audits = db.scalars(query.order_by(Audit.updated_at.desc(), Audit.id.desc()))
    audit = next(
        (a for a in audits if a.versions and _same(a.title, body.title) and _same(a.latest.jd_text, body.jd_text)), None
    )
    unchanged = audit is not None and unchanged_version(audit, body.jd_text, resume_text) is not None
    new_audit = audit is None
    if audit is None:
        scan_quota(user)
        audit = create_audit(db, user, body.title, body.jd_text, resume_text, resume_id=resume.id)
    elif not unchanged:
        scan_quota(user)
        add_scan_version(db, audit, body.jd_text, resume_text, f"Resume builder scan: {body.title}"[:255])
    summary = version_summary(audit.latest)
    return ScanOut(
        audit_id=audit.id,
        version_label=summary.label,
        overall=summary.overall,
        ats=summary.ats_view,
        recruiter=summary.recruiter_view,
        new_audit=new_audit,
        audit_title=audit.title,
        unchanged=unchanged,
    )
