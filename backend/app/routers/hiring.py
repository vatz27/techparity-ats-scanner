"""Hiring Hub (employer side): job openings, JD review and enhancement, Suggested profiles and outreach email.

Every route needs the employer side (or an admin), and every job is private to its owner, admins included.
"""

import re
from datetime import timedelta

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import settings
from app.db import DbSession
from app.hiring_schemas import (
    EmailIn,
    EmailOut,
    EnhanceIn,
    EnhanceOut,
    FixesIn,
    HiringJobIn,
    HiringJobOut,
    HiringJobPatch,
    JobAndReview,
    ProfilesOut,
    ReviewOut,
    TailoredIn,
)
from app.limits import HiringUser, hiring_access
from app.models import HiringJob, JobApplication, TalentResume, User, lock_pool, pool_row_of, utcnow
from app.security import EmployerUser
from app.studio import fit, hiring, mailer
from app.studio.fit import ResumeIndex
from app.studio.text import render_text, sanitize_html

router = APIRouter(prefix="/api/hiring", tags=["hiring"])

MIN_JD_CHARS = 30
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _get_job(db: Session, owner: User, job_id: int) -> HiringJob:
    job = db.get(HiringJob, job_id)
    # Another owner's job is reported as missing, not forbidden.
    if job is None or job.owner_id != owner.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


def _candidate_counts(db: Session, owner: User) -> dict[int, int]:
    query = (
        select(TalentResume.job_id, func.count(TalentResume.id))
        .where(TalentResume.owner_id == owner.id, TalentResume.job_id.is_not(None))
        .group_by(TalentResume.job_id)
    )
    return dict(db.execute(query).all())


def _applicant_counts(db: Session, owner: User) -> dict[int, int]:
    query = (
        select(JobApplication.job_id, func.count(JobApplication.id))
        .join(HiringJob, JobApplication.job_id == HiringJob.id)
        .where(HiringJob.owner_id == owner.id)
        .group_by(JobApplication.job_id)
    )
    return dict(db.execute(query).all())


def _out(job: HiringJob, candidates: int, applicants: int) -> HiringJobOut:
    return HiringJobOut(
        id=job.id,
        role=job.role,
        client=job.client,
        country=job.country,
        city=job.city,
        location=job.location,
        status=job.status,
        expiry_date=job.expiry_date,
        years=job.years,
        skills=job.skills,
        jd_html=job.jd_html,
        jd_text=job.jd_text,
        enhanced=bool(job.enhanced),
        quality=job.quality,
        candidates=candidates,
        posted=bool(job.posted),
        show_company=bool(job.show_company),
        applicants=applicants,
        ranked=job.ranked,
        strong=job.strong,
        best_fit=job.best_fit,
        updated_at=job.updated_at,
    )


def _job_out(db: Session, owner: User, job: HiringJob) -> HiringJobOut:
    return _out(job, _candidate_counts(db, owner).get(job.id, 0), _applicant_counts(db, owner).get(job.id, 0))


def _store_jd(job: HiringJob, jd_html: str) -> None:
    """Saves the JD and its plain text. A changed text makes the last Suggested profiles numbers stale."""
    jd_text = hiring.jd_text_of(jd_html)
    if jd_text != job.jd_text:
        job.forget_profile_stats()
    job.jd_html, job.jd_text = jd_html, jd_text


def _set_jd(job: HiringJob, jd_html: str) -> None:
    _store_jd(job, sanitize_html(jd_html))


def _needs_jd(job: HiringJob) -> None:
    if len(job.jd_text.strip()) < MIN_JD_CHARS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Add a job description of at least {MIN_JD_CHARS} characters first",
        )


def _review(db: Session, job: HiringJob) -> dict:
    _needs_jd(job)
    result = hiring.review(job)
    job.quality = result["quality"]
    db.commit()
    return result


# ---------------------------------------------------------------- jobs


@router.get("/jobs", response_model=list[HiringJobOut])
def jobs(user: EmployerUser, db: DbSession) -> list[HiringJobOut]:
    query = select(HiringJob).where(HiringJob.owner_id == user.id)
    rows = db.scalars(query.order_by(HiringJob.updated_at.desc(), HiringJob.id.desc()))
    counts, applicants = _candidate_counts(db, user), _applicant_counts(db, user)
    return [_out(job, counts.get(job.id, 0), applicants.get(job.id, 0)) for job in rows]


@router.post("/jobs", response_model=HiringJobOut, status_code=status.HTTP_201_CREATED)
def create_job(body: HiringJobIn, user: HiringUser, db: DbSession) -> HiringJobOut:
    now = utcnow()
    job = HiringJob(
        owner_id=user.id,
        role=body.role,
        client=body.client or None,
        country=body.country,
        city=body.city or None,
        status=body.status,
        expiry_date=body.expiry_date,
        years=body.years,
        skills=body.skills or None,
        enhanced=bool(body.enhanced),
        posted=body.posted,
        show_company=body.show_company,
        created_at=now,
        updated_at=now,
    )
    _set_jd(job, body.jd_html)
    db.add(job)
    db.commit()
    return _out(job, 0, 0)


@router.get("/jobs/{job_id}", response_model=HiringJobOut)
def show_job(job_id: int, user: EmployerUser, db: DbSession) -> HiringJobOut:
    return _job_out(db, user, _get_job(db, user, job_id))


@router.patch("/jobs/{job_id}", response_model=HiringJobOut)
def update_job(job_id: int, body: HiringJobPatch, user: EmployerUser, db: DbSession) -> HiringJobOut:
    """Without a live trial or membership an employer can still edit, unpost or close a job, but no change may leave
    it showing to job seekers: that is publishing, as creating one is."""
    job = _get_job(db, user, job_id)
    changes = body.model_dump(exclude_unset=True)
    for field in ("role", "country", "status"):
        if changes.get(field):
            setattr(job, field, changes[field])
    for field in ("client", "city", "skills"):
        if field in changes:
            setattr(job, field, changes[field] or None)
    for field in ("expiry_date", "years"):
        if field in changes:
            setattr(job, field, changes[field])
    for field in ("enhanced", "posted", "show_company"):
        if changes.get(field) is not None:
            setattr(job, field, changes[field])
    if changes.get("jd_html") is not None:
        _set_jd(job, changes["jd_html"])
    if job.shows_to_seekers(utcnow().date()):
        hiring_access(user)
    job.updated_at = utcnow()
    db.commit()
    return _job_out(db, user, job)


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: int, user: EmployerUser, db: DbSession) -> Response:
    """The job goes; candidates contacted for it stay in the pool, no longer linked to a job."""
    job = _get_job(db, user, job_id)
    db.execute(update(TalentResume).where(TalentResume.job_id == job.id).values(job_id=None))
    db.delete(job)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- JD work


@router.post("/enhance", response_model=EnhanceOut)
def enhance(body: EnhanceIn, _: HiringUser) -> EnhanceOut:
    skills = [s.strip() for s in (body.skills or "").split(",") if s.strip()]
    jd_html, mode = hiring.enhance(body.role, body.location or "", sanitize_html(body.jd_html), skills, body.years)
    return EnhanceOut(jd_html=jd_html, mode=mode)


@router.post("/jobs/{job_id}/review", response_model=ReviewOut)
def review(job_id: int, user: HiringUser, db: DbSession) -> dict:
    return _review(db, _get_job(db, user, job_id))


@router.post("/jobs/{job_id}/apply-fixes", response_model=JobAndReview)
def apply_fixes(job_id: int, body: FixesIn, user: HiringUser, db: DbSession) -> JobAndReview:
    job = _get_job(db, user, job_id)
    _needs_jd(job)
    current = hiring.review(job)
    text = hiring.apply_fixes(job.jd_text, current["suggestions"], body.ids)
    _store_jd(job, hiring.html_of(text))
    job.updated_at = utcnow()
    result = _review(db, job)
    return JobAndReview(job=_job_out(db, user, job), review=result)


@router.post("/jobs/{job_id}/use-tailored", response_model=JobAndReview)
def use_tailored(job_id: int, body: TailoredIn, user: HiringUser, db: DbSession) -> JobAndReview:
    job = _get_job(db, user, job_id)
    _store_jd(job, hiring.html_of(body.text))
    job.updated_at = utcnow()
    result = _review(db, job)
    return JobAndReview(job=_job_out(db, user, job), review=result)


# ---------------------------------------------------------------- profiles and email


@router.get("/jobs/{job_id}/profiles", response_model=ProfilesOut)
def profiles(job_id: int, user: HiringUser, db: DbSession) -> ProfilesOut:
    """A plain def: scoring every resume is CPU work for the threadpool."""
    job = _get_job(db, user, job_id)
    _needs_jd(job)
    try:
        found = hiring.score_profiles(db, user, job)
    except fit.EngineNotReady as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    return ProfilesOut(profiles=found, email_mode=mailer.mode())


def _first_name(name: str) -> str:
    return (name or "there").split()[0]


@router.post("/jobs/{job_id}/email", response_model=EmailOut)
def email(job_id: int, body: EmailIn, user: HiringUser, db: DbSession) -> EmailOut:
    """Emails one suggested profile, then adds them to this employer's pool. A new person is "contacted" for this
    job; someone already in the pool keeps a later status, and stays linked to the job they were first linked to."""
    job = _get_job(db, user, job_id)
    try:
        profile = hiring.find_profile(db, user, job, body.key)
    except fit.EngineNotReady as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Profile not found")
    to = (profile["email"] or "").strip().lower()
    if not to or not _EMAIL.match(to):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="No email for this profile")
    reply_to = body.reply_to or user.email
    if not _EMAIL.match(reply_to):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Reply-to must be a valid email address")
    values = {
        "first_name": _first_name(profile["name"]),
        "candidate": profile["name"] or "there",
        "role": job.role,
        "company": body.company or job.client or user.name,
        "location": job.location,
        "matched_skills": hiring.matched_skills(profile["matched"], job.role),
        "from_name": body.from_name or user.name,
    }
    subject = " ".join(hiring.fill(body.subject, values).split())  # one line: no header injection
    text = hiring.fill(body.body, values)
    try:
        mode = mailer.send_mail(to, subject, text, reply_to=reply_to, from_name=values["from_name"])
    except mailer.MailError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    row = profile.get("row")
    if row is None:
        lock_pool(db, user.id)
        pool = db.scalars(select(TalentResume).where(TalentResume.owner_id == user.id)).all()
        row = pool_row_of(pool, profile["user"].id, to, profile["name"])
    now = utcnow()
    if row is None:
        resume = profile["resume"]
        resume_text = render_text(resume.data)
        row = TalentResume(
            owner_id=user.id,
            applicant_id=profile["user"].id,
            name=profile["name"][:160],
            email=to,
            file_name=f"{resume.title} (Skora)"[:255],
            origin="Skora",
            resume_text=resume_text,
            total_years=round(float(ResumeIndex(resume.data).years), 1),
            status="new",
            notes="",
            consent_at=now,
            created_at=now,
            expires_at=now + timedelta(days=settings.talent_retention_days),
        )
        db.add(row)
    if row.job_id is None:
        row.job_id = job.id
    if row.status == "new":
        row.status = "contacted"
    db.commit()
    return EmailOut(sent=True, mode=mode, pool_id=row.id)
