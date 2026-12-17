"""Talent Match (employer side): rank a recruiter's own uploaded resumes against one job description.

Every query is scoped to the signed-in recruiter's owner_id: no route reads another owner's pool, admins included.
Fairness: nobody is filtered out, the score comes only from the resume's skills and experience evidence (the
engine never reads name, photo, age or location), and gaps are shown, never penalised here.
"""

import logging
import math
import re
from collections import Counter
from datetime import timedelta
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.cleanup import purge_expired_talent
from app.config import settings
from app.db import DbSession
from app.engine.experience import experience_summary
from app.engine.verdict import missing_musts, requirement_label, verdict
from app.limits import TalentMatchUser, TalentUser, take_talent_uploads
from app.models import HiringJob, TalentResume, User, clear_profile_stats, lock_pool, same_name, utcnow
from app.parsing import UnreadableFile, UnsupportedFile, extract_text
from app.request_text import clean_text
from app.schemas import DbId
from app.security import RecruiterUser
from app.studio import fit
from app.studio import hiring as hiring_studio
from app.talent_schemas import (
    CandidateDetail,
    DetailIn,
    MatchCandidate,
    MatchIn,
    MatchOut,
    PoolOut,
    PoolPatch,
    PoolResume,
    UploadOut,
    UploadResult,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/talent", tags=["talent"])

MAX_FILES = 20
SHORT_LABEL_WORDS = 6
# A word of a name this long that is also in the email's domain marks a company ("BrightHire" @brighthire.example).
MIN_COMPANY_WORD = 4
MAX_WHY_NAMES = 3
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_NOT_A_NAME = re.compile(r"\b(resume|résumé|curriculum vitae|cv|profile|summary)\b", re.I)


# ---------------------------------------------------------------- pool helpers


def _purge_expired(db: Session) -> None:
    """Retention: resumes past expires_at are deleted on any pool access, as well as by the daily cleanup."""
    if purge_expired_talent(db):
        db.commit()


def _pool(db: Session, owner: User) -> list[TalentResume]:
    _purge_expired(db)
    query = select(TalentResume).where(TalentResume.owner_id == owner.id)
    return list(db.scalars(query.order_by(TalentResume.created_at.desc(), TalentResume.id.desc())))


def _get_resume(db: Session, owner: User, resume_id: int) -> TalentResume:
    _purge_expired(db)
    row = db.get(TalentResume, resume_id)
    if row is None or row.owner_id != owner.id:  # another owner's resume is reported as missing, not forbidden
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return row


def name_in(text: str) -> str | None:
    """The first short line that reads like a name ("Asha Rao", "Asha Rao | Platform Engineer"), if there is one."""
    for raw in text.splitlines()[:5]:
        line = re.split(r"[|•·,]", raw)[0].strip(" -\t")
        words = line.split()
        if (
            1 < len(words) <= 5
            and len(line) <= 60
            and not _EMAIL.search(line)
            and not re.search(r"\d", line)
            and not _NOT_A_NAME.search(line)
        ):
            return line
    return None


def guess_name(text: str, file_name: str) -> str:
    """The name in the resume, else the file name."""
    return name_in(text) or Path(file_name).stem.replace("_", " ").replace("-", " ").strip()[:160] or "Candidate"


def guess_email(text: str) -> str | None:
    match = _EMAIL.search(text)
    return match.group(0).lower()[:255] if match else None


def _same_person(row: TalentResume, name: str | None, email: str, text: str) -> bool:
    """Whether an uploaded resume with this row's email is clearly the same person: the same text, or the same name
    read from the resume (not from the file name), unless that "name" is the company the email belongs to."""
    if row.resume_text == text:
        return True
    domain = email.partition("@")[2]
    if name is None or any(len(w) >= MIN_COMPANY_WORD and w in domain for w in name.lower().split()):
        return False
    return same_name(row.name, name)


def find_upload(db: Session, owner: User, text: str) -> tuple[TalentResume | None, TalentResume | None]:
    """(the uploaded row this resume is a newer copy of, another row with its email that may be the same person).
    A row linked to a Skora user is theirs to refresh, so an upload never replaces it."""
    email = guess_email(text)
    if not email:
        return None, None
    query = select(TalentResume).where(TalentResume.owner_id == owner.id, TalentResume.email == email)
    rows = db.scalars(query.order_by(TalentResume.id)).all()
    name = name_in(text)
    same = next((r for r in rows if r.applicant_id is None and _same_person(r, name, email, text)), None)
    return same, next((r for r in rows if r is not same), None)


def total_years(text: str) -> float:
    """Total dated years, as the years engine counts them (the scan's metrics["experience"]["total_years"])."""
    try:
        from app.engine.experience import experience_for_text

        return round(float(experience_for_text("", text)["total_years"]), 1)
    except Exception:  # the years engine is optional here; fall back to the resume parser's count
        pass
    try:
        from app.engine.semantic.parse import parse_resume

        return round(float(parse_resume(text).years), 1)
    except Exception:  # a parse failure must not block the upload
        log.exception("Could not read years from an uploaded resume")
        return 0.0


def add_resume(db: Session, owner: User, *, file_name: str, origin: str, text: str) -> tuple[TalentResume, bool]:
    """Adds one resume to the owner's pool, or updates the same person's uploaded one. Returns (row, updated)."""
    now = utcnow()
    row, _ = find_upload(db, owner, text)
    updated = row is not None
    if row is None:
        row = TalentResume(owner_id=owner.id, email=guess_email(text), status="new", notes="", created_at=now)
        db.add(row)
    row.name = guess_name(text, file_name)[:160]
    row.file_name = file_name[:255]
    row.origin = origin
    row.resume_text = text
    row.total_years = total_years(text)
    row.consent_at = now
    row.expires_at = now + timedelta(days=settings.talent_retention_days)
    # A new or changed resume in the pool changes who Suggested profiles would rank.
    clear_profile_stats(db, {owner.id})
    db.flush()
    return row, updated


def _pool_out(rows: list[TalentResume]) -> PoolOut:
    return PoolOut(
        total=len(rows),
        by_origin=dict(Counter(row.origin for row in rows)),
        retention_days=settings.talent_retention_days,
        resumes=[PoolResume.model_validate(row) for row in rows],
    )


def _read_file(file: UploadFile) -> tuple[str, str, tuple[int, str] | None]:
    """(file name, text, error) of one uploaded file; the error is its HTTP status and message."""
    name = clean_text(file.filename or "resume")
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        limit_mb = settings.max_upload_bytes // (1024 * 1024)
        return name, "", (status.HTTP_413_CONTENT_TOO_LARGE, f"File is larger than {limit_mb} MB")
    try:
        return name, clean_text(extract_text(name, data))[: settings.max_text_chars], None
    except UnsupportedFile as exc:
        return name, "", (status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, str(exc))
    except UnreadableFile as exc:
        return name, "", (status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))


# ---------------------------------------------------------------- pool routes


@router.get("/pool", response_model=PoolOut)
def pool(user: RecruiterUser, db: DbSession) -> PoolOut:
    return _pool_out(_pool(db, user))


@router.post("/pool/upload", response_model=UploadOut)
def upload(
    user: TalentUser,
    db: DbSession,
    files: Annotated[list[UploadFile], File()],
    origin: Annotated[str, Form(max_length=80)] = "",
    consent: Annotated[str, Form()] = "",
    job_id: Annotated[DbId | None, Form()] = None,
) -> UploadOut:
    """A plain def, so PDF and DOCX parsing runs in the threadpool. Per-file problems are reported in `results`;
    when no file at all could be added, the request fails with the first file's status (413, 415 or 422).

    A resume updates an earlier upload only when it is clearly the same person (same email and name). Anyone else who
    shares an email is added, and `same_email_as` names the person to compare them with.

    With `job_id` (uploading from a job's candidate page), new people are linked to that job; someone already linked
    to another job stays linked to it."""
    job = db.get(HiringJob, job_id) if job_id is not None else None
    if job_id is not None and (job is None or job.owner_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job not found")
    if consent.strip().lower() != "true":
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Confirm you obtained these resumes lawfully for recruiting before uploading",
        )
    if len(files) > MAX_FILES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"Upload at most {MAX_FILES} files at once")
    take_talent_uploads(user, len(files))
    origin = clean_text(origin).strip() or "Upload"
    read = [_read_file(file) for file in files]  # the slow part, before the pool is locked
    _purge_expired(db)
    lock_pool(db, user.id)
    pool_size = len(db.scalars(select(TalentResume.id).where(TalentResume.owner_id == user.id)).all())
    results: list[UploadResult] = []
    first_error: tuple[int, str] | None = None
    added = updated = 0
    for name, text, problem in read:
        earlier = lookalike = None
        if problem is None:
            earlier, lookalike = find_upload(db, user, text)
            if earlier is None and pool_size >= settings.talent_max_pool:
                full = f"Your pool is full ({settings.talent_max_pool} resumes). Delete some to add more"
                problem = (status.HTTP_422_UNPROCESSABLE_CONTENT, full)
        if problem is not None:
            code, error = problem
            results.append(UploadResult(file=name, ok=False, error=error))
            first_error = first_error or (code, f"{name}: {error}")
            continue
        row, was_update = add_resume(db, user, file_name=name, origin=origin, text=text)
        if job is not None and row.job_id is None:
            row.job_id = job.id
        if was_update:
            updated += 1
        else:
            added += 1
            pool_size += 1
        same_email_as = lookalike.name if lookalike is not None and not was_update else None
        results.append(UploadResult(file=name, ok=True, id=row.id, updated=was_update, same_email_as=same_email_as))
    db.commit()
    if not added and not updated and first_error:
        raise HTTPException(first_error[0], detail=first_error[1])
    return UploadOut(added=added, updated=updated, results=results)


@router.patch("/pool/{resume_id}", response_model=PoolResume)
def update_resume(resume_id: int, body: PoolPatch, user: RecruiterUser, db: DbSession) -> PoolResume:
    row = _get_resume(db, user, resume_id)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("status") is not None:
        row.status = changes["status"]
    if changes.get("notes") is not None:
        row.notes = changes["notes"]
    db.commit()
    return PoolResume.model_validate(row)


@router.delete("/pool/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: int, user: RecruiterUser, db: DbSession) -> Response:
    db.delete(_get_resume(db, user, resume_id))
    clear_profile_stats(db, {user.id})
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/pool", status_code=status.HTTP_204_NO_CONTENT)
def delete_pool(user: RecruiterUser, db: DbSession) -> Response:
    db.execute(delete(TalentResume).where(TalentResume.owner_id == user.id))
    clear_profile_stats(db, {user.id})
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- matching


def _scan(jd_text: str, resume_text: str) -> dict:
    try:
        return fit.match_scan(jd_text, resume_text)
    except fit.EngineNotReady as exc:
        # The rule-engine fallback has no must-haves or domain fit, so a ranking from it would mislead.
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


def _short_label(bullet: dict) -> str:
    words = requirement_label(bullet).split()
    if len(words) <= SHORT_LABEL_WORDS:
        return " ".join(words)
    return " ".join(words[:SHORT_LABEL_WORDS]).rstrip(",;:.") + "…"


def _years_verdict(have: float, need: float | None) -> tuple[str | None, float]:
    """The plan's rule: meets if have >= need - 0.25, exceeds if have >= need + 2, else short (ceil to 0.5)."""
    if need is None:
        return None, 0.0
    if have >= need + 2:
        return "exceeds", 0.0
    if have >= need - 0.25:
        return "meets", 0.0
    return "short", math.ceil((need - have) * 2) / 2


def years_summary(metrics: dict, resume_years: float, required: int | None) -> dict:
    """The scan's years block; without one (the years match failed), the resume's own total against the JD."""
    summary = experience_summary(metrics)
    if summary:
        return dict(summary)
    verdict_, short_by = _years_verdict(resume_years, required)
    return {
        "total": resume_years,
        "relevant": resume_years,
        "required": required,
        "verdict": verdict_,
        "short_by": short_by,
    }


def _years_asked(years: dict) -> str:
    """ "6+ years C#" when the JD states years per skill, else "6+ years"."""
    return years.get("label") or f"{years['required']:g}+ years"


def _why(must_met: int, must_total: int, missing: list[str], recruiter: int, years: dict) -> str:
    if must_total:
        why = f"{must_met}/{must_total} must-haves"
        if missing:
            names = ", ".join(missing[:MAX_WHY_NAMES])
            more = f" +{len(missing) - MAX_WHY_NAMES} more" if len(missing) > MAX_WHY_NAMES else ""
            why += f", missing {names}{more}"
    else:
        why = f"No must-haves stated; recruiter view {recruiter}"
    if years.get("verdict") == "short" and years.get("required") is not None:
        why += f"; {years['short_by']:g}y short of {_years_asked(years)}"
    return why


def evidence(metrics: dict) -> tuple[list[str], list[tuple[str, str]], list[str]]:
    """(matched requirements, (resume tool, requirement) equivalents, missing must-haves) from one scan."""
    bullets = metrics["bullets"]
    matched = list(dict.fromkeys(requirement_label(b) for b in bullets if b.get("ai_status") == "met"))
    equivalents = list(
        dict.fromkeys(
            (b["resume_equivalent"], requirement_label(b))
            for b in bullets
            if b.get("ai_status") == "equivalent" and b.get("resume_equivalent")
        )
    )
    missing = list(dict.fromkeys(_short_label(b) for b in missing_musts(metrics)))
    return matched, equivalents, missing


def candidate(row: TalentResume, metrics: dict, required_years: int | None) -> MatchCandidate:
    views = metrics["views"]
    matched, equivalents, missing = evidence(metrics)
    equivalent = [f"{tool} ≈ {need}" for tool, need in equivalents]
    years = years_summary(metrics, row.total_years, required_years)
    flags = [f["message"] for f in (metrics.get("credibility") or {}).get("flags", [])]
    return MatchCandidate(
        resume_id=row.id,
        name=row.name,
        email=row.email,
        origin=row.origin,
        status=row.status,
        overall=metrics["overall"],
        recruiter=views["recruiter"],
        ats=views["ats"],
        must_met=views["must_met"],
        must_total=views["must_total"],
        domain_fit=metrics["domain"]["fit"],
        years=years,
        matched=matched,
        equivalent=equivalent,
        missing_must=missing,
        verdict=verdict(metrics)["verdict"],
        why=_why(views["must_met"], views["must_total"], missing, views["recruiter"], years),
        flags=flags,
    )


def rank(candidates: list[MatchCandidate]) -> list[MatchCandidate]:
    """Best match first: overall score, then relevant years, then recruiter and ATS views; resume id keeps it stable.

    The verdict is only a label here. Ranking by it put a 59% "Stretch" above a 68% candidate missing one must-have."""

    def key(c: MatchCandidate) -> tuple:
        return (-c.overall, -(c.years.relevant if c.years else 0), -c.recruiter, -c.ats, c.resume_id)

    return sorted(candidates, key=key)


def _jd_facts(jd_text: str, title: str | None, review: dict) -> tuple[str, int | None]:
    try:
        from app.engine.semantic.parse import parse_jd

        parsed_title = parse_jd(jd_text).title
    except Exception:
        parsed_title = ""
    return (title or review["title"] or parsed_title or "Job"), review["years_required"]


@router.post("/match", response_model=MatchOut)
def match(body: MatchIn, user: TalentMatchUser, db: DbSession) -> MatchOut:
    """A plain def, so the CPU-bound scans run in the threadpool. One quota unit per run, however many resumes."""
    rows = sorted(_pool(db, user), key=lambda r: r.id)
    if body.resume_ids is not None:
        wanted = set(body.resume_ids)
        rows = [r for r in rows if r.id in wanted]
    rows = rows[: settings.talent_max_pool]
    # The same reviewer as the Hiring Hub, so a job's JD gets the same suggestions in both places.
    review = hiring_studio.shared_review(body.jd_text, body.title, body.location or "")
    title, required_years = _jd_facts(body.jd_text, body.title, review)
    candidates: list[MatchCandidate] = []
    skipped = 0
    must_total = None
    for row in rows:
        try:
            metrics = fit.match_scan(body.jd_text, row.resume_text)
        except fit.EngineNotReady as exc:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
        except Exception:
            log.exception("Talent Match could not score resume %s", row.id)
            skipped += 1
            continue
        try:
            item = candidate(row, metrics, required_years)
        except Exception:
            log.exception("Talent Match could not read the scan of resume %s", row.id)
            skipped += 1
            continue
        must_total = item.must_total if must_total is None else must_total
        candidates.append(item)
    if must_total is None:
        try:
            from app.engine.semantic.engine import choice_counts
            from app.engine.semantic.parse import parse_jd

            musts = [r for r in parse_jd(body.jd_text).requirements if r.importance == "must"]
            must_total = round(sum(1 / n for n in choice_counts(musts).values()))
        except Exception:
            must_total = 0
    return MatchOut(
        jd={"title": title, "must_total": must_total, "years_required": required_years},
        review=review,
        candidates=rank(candidates),
        skipped=skipped,
    )


@router.post("/candidates/{resume_id}/detail", response_model=CandidateDetail)
def detail(resume_id: int, body: DetailIn, user: TalentUser, db: DbSession) -> CandidateDetail:
    row = _get_resume(db, user, resume_id)
    metrics = _scan(body.jd_text, row.resume_text)
    return CandidateDetail(resume=PoolResume.model_validate(row), resume_text=row.resume_text, metrics=metrics)
