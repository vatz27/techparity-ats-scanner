"""Request and response models for Talent Match (/api/talent). Field for field with frontend/src/lib/talentTypes.ts."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.config import settings
from app.schemas import UtcDatetime

CandidateStatus = Literal["new", "applied", "shortlisted", "contacted", "interviewing", "rejected", "hired"]
JdText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=settings.max_text_chars)]
OptionalTitle = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class PoolResume(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str | None
    file_name: str
    origin: str
    total_years: float
    status: CandidateStatus
    notes: str
    created_at: UtcDatetime
    expires_at: UtcDatetime
    # The hiring job this person was contacted for (Hiring Hub), if any.
    job_id: int | None = None
    job_role: str | None = None


class PoolOut(BaseModel):
    total: int
    by_origin: dict[str, int]
    retention_days: int
    resumes: list[PoolResume]


class UploadResult(BaseModel):
    file: str
    ok: bool
    error: str | None = None
    id: int | None = None
    updated: bool | None = None
    # Added although someone in the pool has the same email: their name, so the recruiter can check for a duplicate.
    same_email_as: str | None = None


class UploadOut(BaseModel):
    added: int
    updated: int
    results: list[UploadResult]


class PoolPatch(BaseModel):
    status: CandidateStatus | None = None
    notes: Annotated[str, StringConstraints(max_length=4000)] | None = None


class YearsSummary(BaseModel):
    total: float
    relevant: float
    required: float | None
    verdict: Literal["meets", "exceeds", "short"] | None
    short_by: float
    label: str | None = None


class MatchCandidate(BaseModel):
    resume_id: int
    name: str
    email: str | None
    origin: str
    status: CandidateStatus
    overall: int
    recruiter: int
    ats: int
    must_met: int
    must_total: int
    domain_fit: Literal["same", "adjacent", "different"]
    years: YearsSummary
    matched: list[str]
    equivalent: list[str]
    missing_must: list[str]
    verdict: str
    why: str
    flags: list[str]


class JdFix(BaseModel):
    op: Literal["line", "word", "prepend", "append"]
    find: str | None = None
    to: str


class JdSuggestion(BaseModel):
    id: str
    severity: Literal["high", "medium", "low"]
    title: str
    desc: str
    evidence: str | None = None
    fixes: list[JdFix]


class JdReview(BaseModel):
    title: str
    level: str
    years_required: int | None
    skills: list[str]
    quality: int
    suggestions: list[JdSuggestion]
    strengths: list[str]
    tailored_jd: str


class MatchJd(BaseModel):
    title: str
    must_total: int
    years_required: int | None


class MatchOut(BaseModel):
    jd: MatchJd
    review: JdReview
    candidates: list[MatchCandidate]
    skipped: int


class MatchIn(BaseModel):
    jd_text: JdText
    title: OptionalTitle | None = None
    # None: the whole pool (up to TALENT_MAX_POOL resumes).
    resume_ids: list[int] | None = Field(default=None, max_length=1000)
    # The job's location when matching a Hiring Hub job, so the JD review's location check knows it.
    location: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] | None = None


class DetailIn(BaseModel):
    jd_text: JdText


class CandidateDetail(BaseModel):
    resume: PoolResume
    resume_text: str
    metrics: dict
