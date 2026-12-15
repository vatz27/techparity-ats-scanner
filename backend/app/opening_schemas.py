"""Request and response models for Job openings (/api/openings). Field for field with
frontend/src/lib/openingTypes.ts. Nothing here names the employer: no email, no user id."""

from datetime import date
from typing import Literal

from pydantic import BaseModel

from app.schemas import DbId, UtcDatetime

# What a seeker sees of a job they applied to: still Open, past its expiry date, or Closed (anything else: the
# employer moved it on from Open or stopped posting it).
ApplicationJobStatus = Literal["Open", "Closed", "Expired"]


class OpeningOut(BaseModel):
    id: int
    role: str
    # The client or the employer's name, or "Confidential company" when the employer hides it.
    company: str
    city: str | None
    country: str
    years: int | None
    skills: list[str]
    snippet: str
    updated_at: UtcDatetime
    expiry_date: date | None
    applied: bool
    # The seeker's fit against their most recently updated resume (the Talent Match score); None without a resume.
    match: int | None


class ResumeChoice(BaseModel):
    id: int
    title: str


class OpeningDetail(OpeningOut):
    jd_text: str
    # Newest first; `match` is scored against the first one.
    my_resumes: list[ResumeChoice]


class ApplyIn(BaseModel):
    resume_id: DbId


class ApplicationOut(BaseModel):
    id: int
    job_id: int
    role: str
    company: str
    resume_id: int | None
    created_at: UtcDatetime
    job_status: ApplicationJobStatus
