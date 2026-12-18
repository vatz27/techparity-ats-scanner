"""Request and response models for the Hiring Hub (/api/hiring)."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.schemas import UtcDatetime

JobStatus = Literal["Draft", "Open", "In Progress", "Completed"]
Role = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
Client = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
Country = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
City = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
Skills = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
JdHtml = Annotated[str, StringConstraints(max_length=200_000)]
Years = Annotated[int, Field(ge=0, le=50)]


class HiringJobIn(BaseModel):
    role: Role
    client: Client | None = None
    country: Country
    city: City | None = None
    status: JobStatus = "Draft"
    expiry_date: date | None = None
    years: Years | None = None
    skills: Skills | None = None
    jd_html: JdHtml
    # Set by the form after "Enhance with AI".
    enhanced: bool | None = None
    # Job openings: shown to job seekers while Open and unexpired; the company name or "Confidential company".
    posted: bool = True
    show_company: bool = True


class HiringJobPatch(BaseModel):
    role: Role | None = None
    client: Client | None = None
    country: Country | None = None
    city: City | None = None
    status: JobStatus | None = None
    expiry_date: date | None = None
    years: Years | None = None
    skills: Skills | None = None
    jd_html: JdHtml | None = None
    enhanced: bool | None = None
    posted: bool | None = None
    show_company: bool | None = None


class HiringJobOut(BaseModel):
    id: int
    role: str
    client: str | None
    country: str
    city: str | None
    location: str
    status: JobStatus
    expiry_date: date | None
    years: int | None
    skills: str | None
    jd_html: str
    jd_text: str
    enhanced: bool
    quality: int | None
    candidates: int
    posted: bool
    show_company: bool
    # Job seekers who applied through Job openings.
    applicants: int
    ranked: int | None
    strong: int | None
    best_fit: int | None
    updated_at: UtcDatetime


class EnhanceIn(BaseModel):
    role: Role
    location: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] | None = None
    jd_html: JdHtml
    skills: Skills | None = None
    years: Years | None = None


class EnhanceOut(BaseModel):
    jd_html: str
    mode: Literal["claude", "rules"]


class SkillVia(BaseModel):
    skill: str
    via: str


class RoleMatch(BaseModel):
    title: str
    domain: str
    level: str
    pct: int
    matched: list[str]
    missing: list[str]


class Fix(BaseModel):
    op: Literal["line", "word", "prepend", "append"]
    find: str | None = None
    to: str


class Suggestion(BaseModel):
    id: str
    severity: Literal["high", "med", "low"]
    title: str
    desc: str
    evidence: list[str]
    fixes: list[Fix]


class Category(BaseModel):
    name: str
    skills: list[str]


class ReviewOut(BaseModel):
    quality: int
    level: str
    years: int | None
    words: int
    skills: list[str]
    categories: list[Category]
    suggestions: list[Suggestion]
    strengths: list[str]
    roles: list[RoleMatch]
    tailored_jd: str
    mode: Literal["claude", "rules"]


class FixesIn(BaseModel):
    ids: list[Annotated[str, StringConstraints(max_length=40)]] = Field(default_factory=list, max_length=100)


class TailoredIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=60_000)]


class JobAndReview(BaseModel):
    job: HiringJobOut
    review: ReviewOut


class Profile(BaseModel):
    key: str
    source: Literal["pool", "platform"]
    name: str
    headline: str
    location: str
    email: str | None
    fit: int
    label: str
    matched: list[str]
    partial: list[SkillVia]
    missing: list[str]
    total_years: float
    relevant_years: float
    contacted: bool


class ProfilesOut(BaseModel):
    profiles: list[Profile]
    # "log": SMTP isn't set up, so outreach email is only written to the server log.
    email_mode: Literal["brevo", "resend", "smtp", "log"]


class EmailIn(BaseModel):
    key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=40)]
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=10_000)]
    from_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    # {company}; empty: the job's client, else the employer's name.
    company: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] = ""
    # Empty: the employer's account email.
    reply_to: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254)] = ""


class EmailOut(BaseModel):
    sent: bool
    mode: Literal["brevo", "resend", "smtp", "log"]
    pool_id: int
