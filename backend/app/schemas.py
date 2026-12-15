from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

from app.config import settings
from app.db import as_utc
from app.engine.edits import MAX_EDITS, MAX_INSERT_CHARS, MAX_LINE_CHARS
from app.models import MAX_DB_ID

# Every time the API sends or takes is UTC with an explicit offset: a time without one is read as local time by the
# browser. Database times are already UTC (app.db.UTCDateTime); an input with another offset is converted.
UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]
# A row id in a request body, form or query. Ids in the path are checked by app.request_text.known_ids.
DbId = Annotated[int, Field(ge=1, le=MAX_DB_ID)]


def _one_line(text: str) -> str:
    if text and text.splitlines() != [text]:
        raise PydanticCustomError("not_one_line", "An edit replaces one line, so its text can't contain a line break")
    return text


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=settings.max_text_chars)]


TargetRole = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
# "+91", "+1", "+65": a plus and 1-4 digits.
CountryCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+\d{1,4}$")]
# The number without its country code: digits, spaces, dashes and brackets, 4-20 characters.
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9][0-9 ()-]{3,19}$")]


def _phone_needs_code(phone: str | None, code: str | None) -> None:
    if phone and not code:
        raise PydanticCustomError("country_code_missing", "Choose a country code for the contact number")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str
    is_admin: bool
    # Employer side (Talent Match, Hiring dashboard); always true for admins.
    is_recruiter: bool = False
    # Job-seeker side (Application Hub, Resume builder); always true for admins.
    is_job_seeker: bool = True
    is_active: bool
    target_role: str | None
    created_at: UtcDatetime
    phone_country_code: str | None = None
    phone: str | None = None
    is_member: bool | None = False
    expiry_date: UtcDatetime | None = None
    # admin, member, trial or expired (see User.access); only expired blocks new scans.
    access: str
    can_scan: bool
    # The Google profile picture, set when the user signs in with Google.
    avatar_url: str | None = None
    # Asked for employer access and waiting for an admin (see User.employer_request_pending).
    employer_request_pending: bool = False
    employer_requested_at: UtcDatetime | None = None
    employer_company: str | None = None


class AdminUserOut(UserOut):
    audit_count: int = 0
    last_audit_at: UtcDatetime | None = None


class ProfileIn(BaseModel):
    """What any user may change on their own profile. The email comes from Google and can't be changed here; access
    fields (active, admin, member, expiry) are admin-only."""

    name: Name
    target_role: TargetRole | None = None
    phone_country_code: CountryCode | None = None
    phone: Phone | None = None

    @model_validator(mode="after")
    def _check_phone(self) -> "ProfileIn":
        _phone_needs_code(self.phone, self.phone_country_code)
        return self


class EmployerRequestIn(BaseModel):
    """A user's request for employer access: the company they hire for, shown to the admin who decides."""

    company: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]


class AdminUserIn(BaseModel):
    """An admin's edit of any account. Every field is optional: only the ones sent change. The email can only change
    while no Google account is linked yet, since signing in matches on it."""

    name: Name | None = None
    email: EmailStr | None = None
    target_role: TargetRole | None = None
    phone_country_code: CountryCode | None = None
    phone: Phone | None = None
    is_active: bool | None = None
    is_admin: bool | None = None
    is_member: bool | None = None
    is_recruiter: bool | None = None
    is_job_seeker: bool | None = None
    expiry_date: UtcDatetime | None = None


class AdminUserCreate(BaseModel):
    """An admin invites someone by email. They sign in with Google and are linked to this account by that verified
    email. Defaults match a first Google sign-in; the admin may set any access field."""

    email: EmailStr
    # None: the part of the email before the @.
    name: Name | None = None
    target_role: TargetRole | None = None
    # Optional contact number, stored as country code + number.
    phone_country_code: CountryCode | None = None
    phone: Phone | None = None
    is_active: bool = True
    is_admin: bool = False
    is_member: bool = False
    is_recruiter: bool = False
    is_job_seeker: bool = True
    # None: invitation date + the configured trial length.
    expiry_date: UtcDatetime | None = None

    @model_validator(mode="after")
    def _check_phone(self) -> "AdminUserCreate":
        _phone_needs_code(self.phone, self.phone_country_code)
        return self


class SettingsIn(BaseModel):
    trial_days: int = Field(ge=1, le=365)
    membership_monthly_price: float = Field(ge=0, le=100_000)
    membership_yearly_price: float = Field(ge=0, le=1_000_000)
    membership_currency: Annotated[
        str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z]{3}$")
    ]


class PlansOut(BaseModel):
    trial_days: int
    currency: str
    monthly_price: float
    yearly_price: float
    payments_enabled: bool = False
    # Who to ask for a membership or employer access while there is no online payment: the first ADMIN_EMAILS entry.
    admin_contact: str | None = None


class HelpIn(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=500)]


class HelpAnswer(BaseModel):
    title: str
    answer: str
    link: str | None = None
    link_label: str | None = None


class HelpOut(BaseModel):
    answer: HelpAnswer | None
    related: list[HelpAnswer]
    confident: bool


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
    # The saved resume this text comes from. Without it a job seeker's text is saved as a resume (or matched to the
    # saved one with the same text), so the scan appears in the Application Hub.
    resume_id: DbId | None = None


class TriageIn(BaseModel):
    """One job description against either pasted resume text or a saved audit version (the latest if no label)."""

    jd_text: LongText
    title: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    resume_text: LongText | None = None
    audit_id: DbId | None = None
    version_label: Annotated[str, StringConstraints(max_length=16)] | None = None

    @model_validator(mode="after")
    def _one_resume(self) -> "TriageIn":
        if (self.resume_text is None) == (self.audit_id is None):
            raise PydanticCustomError("one_resume", "Send exactly one of resume_text or audit_id")
        return self


class YearsSummary(BaseModel):
    """Total, relevant and required years from a scan's experience block (frontend lib/experience.ts)."""

    total: float
    relevant: float
    required: float | None
    verdict: Literal["meets", "exceeds", "short"] | None
    short_by: float
    label: str | None = None
    # With label (years stated per skill only): that skill's years and name.
    have: float | None = None
    term: str | None = None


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
    years: YearsSummary | None = None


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
    updated_at: UtcDatetime
    version_count: int
    first: VersionSummary
    latest: VersionSummary
    # The Resume builder resume this audit scans, if any.
    resume_id: int | None = None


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
    updated_at: UtcDatetime
    versions: list[VersionOut]
    answers: list[AnswerOut] = []
    resume_id: int | None = None
    # After a report edit: whether it also reached the linked saved resume. False: some of it couldn't be placed
    # there, so the saved resume wasn't updated for it. None: no linked resume, or not an edit (Auto-Merge included).
    resume_updated: bool | None = None
    # A rescan that would repeat the latest version says so here instead of making a new version.
    notice: str | None = None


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


class CoverLetterClaim(BaseModel):
    requirement_id: str
    label: str
    status: Literal["met", "equivalent"]
    line: int  # 0-based index into the version's resume lines
    evidence: str


class CoverLetterOut(BaseModel):
    version_label: str
    role: str
    text: str
    word_count: int
    claims: list[CoverLetterClaim]
    # The partial or equivalent skill the letter is honest about ("ramping up on"), if any.
    ramping: str | None


class FileTextOut(BaseModel):
    filename: str
    text: str
    chars: int
    file_check: FileCheck | None = None
