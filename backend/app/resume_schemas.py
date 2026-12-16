"""Request and response models for the Resume builder (/api/resumes) and live job search (/api/jobs)."""

import json
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from pydantic_core import PydanticCustomError

from app.config import settings
from app.schemas import CoverLetterClaim, DbId, UtcDatetime

MAX_DATA_CHARS = 200_000
ResumeSource = Literal["form", "upload", "paste", "linkedin", "sample", "copy"]
ResumeTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)]


class ResumeData(BaseModel):
    """Profiletemplate's ResumeData. Known fields are type-checked; extra fields (skillRatings, showSkillRatings,
    anything a template adds) are kept as sent."""

    model_config = ConfigDict(extra="allow")

    domain: str = ""
    level: str = ""
    personal: dict[str, str | None] = Field(default_factory=dict)
    summary: str = ""
    experience: list[dict[str, Any]] = Field(default_factory=list)
    education: list[dict[str, Any]] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    projects: list[dict[str, Any]] = Field(default_factory=list)
    certifications: list[dict[str, Any]] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)


def _check_size(data: ResumeData) -> ResumeData:
    if len(json.dumps(data.model_dump(), ensure_ascii=False)) > MAX_DATA_CHARS:
        raise PydanticCustomError("resume_too_large", "This resume is too large")
    return data


class _HasData(BaseModel):
    data: ResumeData

    @field_validator("data")
    @classmethod
    def _small_enough(cls, value: ResumeData) -> ResumeData:
        return _check_size(value)


class ResumeIn(_HasData):
    title: ResumeTitle
    source: ResumeSource
    template_id: Short | None = None


class ResumePatch(BaseModel):
    title: ResumeTitle | None = None
    data: ResumeData | None = None
    template_id: Short | None = None
    accent: Annotated[str, StringConstraints(strip_whitespace=True, max_length=32)] | None = None
    font: Short | None = None
    open_to_employers: bool | None = None

    @field_validator("data")
    @classmethod
    def _small_enough(cls, value: ResumeData | None) -> ResumeData | None:
        return None if value is None else _check_size(value)


class LastAudit(BaseModel):
    id: int
    title: str
    overall: int
    ats: int
    recruiter: int
    version_label: str
    versions: int


class ResumeSummary(BaseModel):
    id: int
    title: str
    template_id: str | None
    accent: str | None
    font: str | None
    source: str
    ats_score: int
    completeness: int
    open_to_employers: bool
    updated_at: UtcDatetime
    last_audit: LastAudit | None = None


class ResumeOut(ResumeSummary):
    data: dict[str, Any]


class ImportOut(BaseModel):
    data: dict[str, Any]
    mode: Literal["claude", "rules"]


class TextIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=settings.max_text_chars)]


class LinkedInIn(BaseModel):
    url: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class LinkedInOut(BaseModel):
    data: dict[str, Any]
    note: str


class AnalyzeIn(_HasData):
    pass


class ImproveIn(_HasData):
    kind: Literal["summary", "bullets", "skills", "fix_all"]
    index: int | None = Field(default=None, ge=0)


class ImproveOut(BaseModel):
    before: Any
    after: Any
    mode: Literal["claude", "rules"]
    # Skills only: why each is suggested, and skills often asked for in the person's role (theirs to confirm).
    reasons: dict[str, str] = Field(default_factory=dict)
    related: list[str] = Field(default_factory=list)
    role: str = ""
    # Summary and bullets: what would make it stronger, when the rules have nothing left to change.
    tip: str = ""


class BestSkillsOut(BaseModel):
    skills: list[str]


class JdMatchIn(_HasData):
    jd: Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=settings.max_text_chars)]


class JdMatchOut(BaseModel):
    pct: int
    found: list[str]
    missing: list[str]
    total: int


class CoverIn(_HasData):
    company: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    role: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    # With either, the letter is the evidence-based one the audit report makes (mode "evidence").
    resume_id: DbId | None = None
    jd: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=settings.max_text_chars)]
        | None
    ) = None


class CoverOut(BaseModel):
    text: str
    mode: Literal["claude", "rules", "evidence"]
    # For mode "evidence": the saved scan the letter comes from (None when the JD was scanned just for the letter),
    # and the requirements it cites.
    audit_id: int | None = None
    version_label: str | None = None
    claims: list[CoverLetterClaim] = []


class ScanIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
    jd_text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=settings.max_text_chars)]


class ScanOut(BaseModel):
    audit_id: int
    version_label: str
    overall: int
    ats: int
    recruiter: int
    new_audit: bool
    # The audit used: a resume scanned against another job gets its own audit, titled with that job.
    audit_title: str = ""
    # True when nothing changed since that audit's latest version, so it is returned and no scan was run.
    unchanged: bool = False
