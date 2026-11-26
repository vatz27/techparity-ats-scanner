from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

from app.config import settings
from app.engine.edits import MAX_EDITS, MAX_INSERT_CHARS, MAX_LINE_CHARS
from app.security import MAX_PASSWORD_BYTES


def _as_utc(value: datetime) -> datetime:
    # SQLite drops the timezone on read, so a stored UTC time comes back naive. Mark it UTC again, or the
    # browser reads it as local time.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]


def _fits_bcrypt(password: str) -> str:
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        raise PydanticCustomError(
            "password_too_long",
            f"Password is too long: use at most {MAX_PASSWORD_BYTES} characters (fewer with accents or emoji)",
        )
    return password


def _one_line(text: str) -> str:
    if text and text.splitlines() != [text]:
        raise PydanticCustomError("not_one_line", "An edit replaces one line, so its text can't contain a line break")
    return text


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128), AfterValidator(_fits_bcrypt)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=settings.max_text_chars)]


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RegisterIn(BaseModel):
    name: Name
    email: EmailStr
    password: Password
    target_role: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str
    is_active: bool
    target_role: str | None
    created_at: UtcDatetime


class SessionOut(BaseModel):
    token: str
    user: UserOut


class UserStatusIn(BaseModel):
    is_active: bool


class HealthCheckIn(BaseModel):
    """One Resume health layout check, as the upload returned it."""

    model_config = ConfigDict(extra="forbid")

    # Only the layout checks inspect_file makes; the text checks (contact, headings, ...) are rerun on every scan.
    id: Literal["tables", "columns", "text_boxes", "images", "header_footer", "icons", "small_font", "pages"]
    group: Literal["parse"]
    label: str = Field(max_length=80)
    status: Literal["pass", "warn", "fail"]
    detail: str = Field(max_length=400)
    fix: str = Field(max_length=400)


class FileCheck(BaseModel):
    """Layout checks of an uploaded resume file (Resume health), sent back with the audit so health can show them."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["pdf", "docx", "txt"]
    pages: int | None = Field(default=None, ge=0, le=1000)
    checks: list[HealthCheckIn] = Field(max_length=8)

    @model_validator(mode="after")
    def _one_of_each(self) -> "FileCheck":
        if len({c.id for c in self.checks}) < len(self.checks):
            raise PydanticCustomError("duplicate_check", "Each file check can appear only once")
        return self


class AuditIn(BaseModel):
    title: Title
    jd_text: LongText
    resume_text: LongText
    file_check: FileCheck | None = None


class TriageIn(BaseModel):
    """One job description against either pasted resume text or a saved audit version (the latest if no label)."""

    jd_text: LongText
    title: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    resume_text: LongText | None = None
    audit_id: int | None = None
    version_label: Annotated[str, StringConstraints(max_length=16)] | None = None

    @model_validator(mode="after")
    def _one_resume(self) -> "TriageIn":
        if (self.resume_text is None) == (self.audit_id is None):
            raise PydanticCustomError("one_resume", "Send exactly one of resume_text or audit_id")
        return self


class TriageOut(BaseModel):
    title: str | None
    verdict: Literal["Apply now", "Tailor first", "Stretch", "Skip"]
    why: str
    recruiter: int
    ats: int
    must_met: int
    must_total: int
    domain_fit: str
    missing_must: list[str]
    wording_risk_count: int
    duration_ms: float


class VersionOut(BaseModel):
    id: int
    label: str
    note: str
    jd_text: str
    resume_text: str
    metrics: dict
    changes: list[dict] | None = None
    created_at: UtcDatetime


class VersionSummary(BaseModel):
    label: str
    overall: int
    stack_parity: int
    keyword_exactness: int
    seniority: int
    ats_view: int
    recruiter_view: int
    missing_count: int
    created_at: UtcDatetime


class AuditSummary(BaseModel):
    id: int
    title: str
    owner_id: int
    owner_name: str
    created_at: UtcDatetime
    updated_at: datetime
    version_count: int
    first: VersionSummary
    latest: VersionSummary


class AnswerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    requirement_id: str
    label: str
    answer: str


class AuditOut(BaseModel):
    id: int
    title: str
    owner_id: int
    owner_name: str
    created_at: UtcDatetime
    updated_at: datetime
    versions: list[VersionOut]
    answers: list[AnswerOut] = []


RequirementId = Annotated[str, StringConstraints(min_length=1, max_length=16)]


class EditIn(BaseModel):
    type: Literal["replace_line", "insert_after_line"]
    # 0-based, like evidence_line; `old` must be the line's current text or the edit is refused as stale (409).
    line: int = Field(ge=0)
    old: str = Field(max_length=MAX_LINE_CHARS)
    # Empty only for source "truthguard", where it deletes a line that held nothing but the removed skill.
    text: Annotated[str, StringConstraints(max_length=MAX_LINE_CHARS), AfterValidator(_one_line)]
    # The requirement a Check-in bullet answers; needed for source "checkin".
    requirement_id: RequirementId | None = None

    @model_validator(mode="after")
    def _short_insert(self) -> "EditIn":
        if self.type == "insert_after_line" and len(self.text) > MAX_INSERT_CHARS:
            raise PydanticCustomError("bullet_too_long", f"A new bullet can be at most {MAX_INSERT_CHARS} characters")
        return self


class EditsIn(BaseModel):
    edits: list[EditIn] = Field(min_length=1, max_length=MAX_EDITS)
    # "truthguard": remove a skill the resume lists but never shows in a role from its flagged line.
    source: Literal["bridge", "checkin", "truthguard"]

    @model_validator(mode="after")
    def _text_needed(self) -> "EditsIn":
        if self.source != "truthguard" and any(not edit.text for edit in self.edits):
            raise PydanticCustomError("empty_text", "An edit needs the text it puts on the line")
        return self


class AnswerIn(BaseModel):
    requirement_id: RequirementId
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    answer: Literal["yes", "some", "no"]


class MergeOut(BaseModel):
    audit: AuditOut
    added: list[str]


class FileTextOut(BaseModel):
    filename: str
    text: str
    chars: int
    file_check: FileCheck | None = None


class TermOut(BaseModel):
    id: str
    name: str
    category: str
    aliases: list[str]
    parity: list[str]
    modern: str
    description: str


class KbOut(BaseModel):
    categories: list[str]
    total: int
    terms: list[TermOut]
