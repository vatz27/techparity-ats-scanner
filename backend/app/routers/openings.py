"""Job openings (job-seeker side): the jobs employers posted, each with the seeker's fit, and applying to one.

A job shows only while it is Open, not past its expiry date, posted to job seekers ("Post to job seekers") and its
employer's account is active and still has employer access; a seeker never sees their own jobs. The employer is never
named beyond the company ("Confidential company" when they hide it): no email, no user id.

Applying copies the chosen Resume builder resume, as text, into the employer's candidate pool for that job (status
"applied", origin "Applicant"); applying is the seeker's consent. One application per seeker and job: a second one
is refused with 409.
"""

from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import ColumnElement, Select, and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import DbSession
from app.limits import ApplyUser
from app.models import (
    HiringJob,
    JobApplication,
    Resume,
    Role,
    TalentResume,
    User,
    clear_profile_stats,
    lock_pool,
    utcnow,
)
from app.opening_schemas import ApplicationOut, ApplyIn, OpeningDetail, OpeningOut, ResumeChoice
from app.security import SeekerUser
from app.studio import fit, hiring
from app.studio.fit import ResumeIndex
from app.studio.text import plain, render_text

router = APIRouter(prefix="/api/openings", tags=["openings"])

MAX_OPENINGS = 50
MAX_TERMS = 8
SNIPPET_CHARS = 220
CONFIDENTIAL = "Confidential company"
APPLICANT_ORIGIN = "Applicant"
# Pool statuses an application moves on to "applied"; a later one (shortlisted, interviewing, ...) is kept.
BEFORE_APPLIED = ("new", "contacted")

Term = Annotated[str, Query(max_length=80)]


# The employer can still open the applications: an active account with employer access (User.is_recruiter in SQL).
EMPLOYER_ACTIVE = and_(User.is_active.is_(True), or_(User.role == Role.ADMIN, User.recruiter_enabled.is_(True)))


def _today() -> date:
    return utcnow().date()


def _visible(today: date) -> tuple[ColumnElement[bool], ...]:
    return (
        HiringJob.status == "Open",
        HiringJob.posted.is_(True),
        or_(HiringJob.expiry_date.is_(None), HiringJob.expiry_date >= today),
        EMPLOYER_ACTIVE,
    )


def _openings(user: User, today: date) -> Select:
    """(job, employer name) for every job this seeker may see; never their own."""
    query = select(HiringJob, User.name).join(User, HiringJob.owner_id == User.id)
    return query.where(*_visible(today), HiringJob.owner_id != user.id)


def company(job: HiringJob, employer_name: str) -> str:
    if not job.show_company:
        return CONFIDENTIAL
    return job.client or employer_name


def job_status(job: HiringJob, employer_active: bool, today: date) -> str:
    """What a seeker who applied sees: Open (still visible), Expired, or Closed (anything else)."""
    if job.status == "Open" and job.expiry_date is not None and job.expiry_date < today:
        return "Expired"
    if job.status == "Open" and job.posted and employer_active:
        return "Open"
    return "Closed"


def _skills(job: HiringJob) -> list[str]:
    return [s.strip() for s in (job.skills or "").split(",") if s.strip()]


def _snippet(text: str) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= SNIPPET_CHARS else flat[:SNIPPET_CHARS].rstrip() + "…"


def _my_resumes(db: Session, user: User) -> list[Resume]:
    query = select(Resume).where(Resume.owner_id == user.id)
    return list(db.scalars(query.order_by(Resume.updated_at.desc(), Resume.id.desc())))


def _latest_resume_text(db: Session, user: User) -> str | None:
    query = select(Resume).where(Resume.owner_id == user.id).order_by(Resume.updated_at.desc(), Resume.id.desc())
    resume = db.scalar(query.limit(1))
    return render_text(resume.data) if resume is not None else None


def _match(job: HiringJob, resume_text: str | None) -> int | None:
    """The Talent Match score (fit.match_scan, cached), so the seeker and the employer see one number."""
    jd = hiring.match_text(job)
    if resume_text is None or not jd:
        return None
    try:
        return int(fit.match_scan(jd, resume_text)["overall"])
    except fit.EngineNotReady:
        return None


def _applied_job_ids(db: Session, user: User) -> set[int]:
    return set(db.scalars(select(JobApplication.job_id).where(JobApplication.user_id == user.id)))


def _fields(job: HiringJob, employer_name: str, applied: bool, match: int | None) -> dict:
    return {
        "id": job.id,
        "role": job.role,
        "company": company(job, employer_name),
        "city": job.city,
        "country": job.country,
        "years": job.years,
        "skills": _skills(job),
        "snippet": _snippet(job.jd_text),
        "updated_at": job.updated_at,
        "expiry_date": job.expiry_date,
        "applied": applied,
        "match": match,
    }


def _get_visible(db: Session, user: User, opening_id: int) -> tuple[HiringJob, str]:
    found = db.execute(_openings(user, _today()).where(HiringJob.id == opening_id)).first()
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job not found")
    return found[0], found[1]


def _application_out(
    application: JobApplication, job: HiringJob, employer_name: str, employer_active: bool
) -> ApplicationOut:
    return ApplicationOut(
        id=application.id,
        job_id=job.id,
        role=job.role,
        company=company(job, employer_name),
        resume_id=application.resume_id,
        created_at=application.created_at,
        job_status=job_status(job, employer_active, _today()),
    )


# ---------------------------------------------------------------- seeker routes


def search_terms(q: str) -> list[str]:
    """What a search looks for: the comma-separated phrases ("Spring Boot, Kafka"), or else each word ("java
    developer"). Lower-cased, deduplicated, at most MAX_TERMS."""
    parts = q.split(",") if "," in q else q.split()
    terms = [" ".join(part.split()).lower() for part in parts]
    return list(dict.fromkeys(t for t in terms if t))[:MAX_TERMS]


def _term_filter(term: str) -> ColumnElement[bool]:
    return or_(
        HiringJob.role.icontains(term, autoescape=True),
        HiringJob.skills.icontains(term, autoescape=True),
        HiringJob.jd_text.icontains(term, autoescape=True),
        # A hidden company name is never searchable.
        and_(HiringJob.show_company.is_(True), HiringJob.client.icontains(term, autoescape=True)),
    )


def _hits(job: HiringJob, terms: list[str]) -> int:
    """How well a job matches the search: a term in the role or skills counts more than one only in the JD."""
    role, skills, jd = job.role.lower(), (job.skills or "").lower(), job.jd_text.lower()
    client = (job.client or "").lower() if job.show_company else ""
    return sum(3 if t in role or t in skills else 1 if t in jd or t in client else 0 for t in terms)


@router.get("", response_model=list[OpeningOut])
def openings(
    user: SeekerUser, db: DbSession, q: Term = "", location: Term = "", country: Term = ""
) -> list[OpeningOut]:
    """A plain def: scoring is CPU work for the threadpool. Jobs matching any search term, the best matches first
    (then the newest), at most MAX_OPENINGS, each scored. `location` matches the city or country, any of several
    comma-separated places; `country` is the job's country exactly."""
    query = _openings(user, _today())
    terms = search_terms(q)
    if terms:
        query = query.where(or_(*(_term_filter(t) for t in terms)))
    places = [p.strip() for p in location.split(",") if p.strip()]
    if places:
        query = query.where(
            or_(
                *(
                    or_(HiringJob.city.icontains(p, autoescape=True), HiringJob.country.icontains(p, autoescape=True))
                    for p in places
                )
            )
        )
    if country.strip():
        query = query.where(func.lower(HiringJob.country) == country.strip().lower())
    newest_first = query.order_by(HiringJob.updated_at.desc(), HiringJob.id.desc())
    rows = db.execute(newest_first.limit(MAX_OPENINGS * 4 if terms else MAX_OPENINGS)).all()
    if terms:  # a stable sort keeps the newest first among equal matches
        rows = sorted(rows, key=lambda row: _hits(row[0], terms), reverse=True)[:MAX_OPENINGS]
    applied = _applied_job_ids(db, user)
    resume_text = _latest_resume_text(db, user)
    return [OpeningOut(**_fields(job, name, job.id in applied, _match(job, resume_text))) for job, name in rows]


@router.get("/applications", response_model=list[ApplicationOut])
def applications(user: SeekerUser, db: DbSession) -> list[ApplicationOut]:
    """The seeker's own applications, newest first, closed and expired jobs included."""
    query = (
        select(JobApplication, HiringJob, User.name, EMPLOYER_ACTIVE)
        .join(HiringJob, JobApplication.job_id == HiringJob.id)
        .join(User, HiringJob.owner_id == User.id)
        .where(JobApplication.user_id == user.id)
        .order_by(JobApplication.created_at.desc(), JobApplication.id.desc())
    )
    return [_application_out(a, job, name, active) for a, job, name, active in db.execute(query).all()]


@router.get("/{opening_id}", response_model=OpeningDetail)
def opening(opening_id: int, user: SeekerUser, db: DbSession) -> OpeningDetail:
    job, name = _get_visible(db, user, opening_id)
    resumes = _my_resumes(db, user)
    match = _match(job, render_text(resumes[0].data) if resumes else None)
    return OpeningDetail(
        **_fields(job, name, job.id in _applied_job_ids(db, user), match),
        jd_text=job.jd_text,
        my_resumes=[ResumeChoice(id=r.id, title=r.title) for r in resumes],
    )


def _resume_name(data: dict) -> str:
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    return plain(personal.get("name")).strip() or "Candidate"


def _pool_row(db: Session, job: HiringJob, resume: Resume, now: datetime) -> TalentResume:
    """The applicant in the employer's pool: a new row for this job, or the row already linked to this seeker
    refreshed, which keeps the job it was first linked to and any status later than "applied". Never a row found by
    the email on the resume: the seeker types that, so it could be anyone's."""
    data = resume.data if isinstance(resume.data, dict) else {}
    mine = (TalentResume.owner_id == job.owner_id, TalentResume.applicant_id == resume.owner_id)
    row = db.scalar(select(TalentResume).where(*mine))
    if row is None:
        row = TalentResume(
            owner_id=job.owner_id,
            applicant_id=resume.owner_id,
            origin=APPLICANT_ORIGIN,
            status="applied",
            notes="",
            job_id=job.id,
            created_at=now,
        )
        db.add(row)
    else:
        if row.job_id is None:
            row.job_id = job.id
        if row.status in BEFORE_APPLIED:
            row.status = "applied"
    row.name = _resume_name(data)[:160]
    row.email = hiring.resume_email(resume)[:255] or None  # only the resume's own email, never the sign-in one
    row.file_name = f"{resume.title} (Skora)"[:255]
    row.resume_text = render_text(data)
    row.total_years = round(float(ResumeIndex(data).years), 1)
    row.consent_at = now  # applying is consent
    row.expires_at = now + timedelta(days=settings.talent_retention_days)
    db.flush()
    return row


def _apply(db: Session, user: User, opening_id: int, resume_id: int) -> ApplicationOut:
    job, name = _get_visible(db, user, opening_id)
    resume = db.get(Resume, resume_id)
    if resume is None or resume.owner_id != user.id:  # another user's resume is reported as missing
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not found")
    lock_pool(db, job.owner_id)
    taken = select(JobApplication.id).where(JobApplication.job_id == job.id, JobApplication.user_id == user.id)
    if db.scalar(taken) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="You've already applied to this job")
    now = utcnow()
    row = _pool_row(db, job, resume, now)
    application = JobApplication(
        job_id=job.id, user_id=user.id, resume_id=resume.id, talent_resume_id=row.id, created_at=now
    )
    db.add(application)
    # A new person in the employer's pool: Suggested profiles numbers are stale, as after any pool change.
    clear_profile_stats(db, {job.owner_id})
    db.commit()
    return _application_out(application, job, name, True)


@router.post("/{opening_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def apply(opening_id: int, body: ApplyIn, user: ApplyUser, db: DbSession) -> ApplicationOut:
    try:
        return _apply(db, user, opening_id, body.resume_id)
    except IntegrityError:
        # Without row locks (SQLite) another request of the same seeker can get in first. It has committed by now, so
        # the second try finds its rows: a 409 for the same job, the shared pool row for another one.
        db.rollback()
        return _apply(db, user, opening_id, body.resume_id)
