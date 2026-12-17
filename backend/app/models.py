from collections.abc import Collection
from datetime import UTC, date, datetime
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    select,
    true,
    update,
)
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.db import Base, UTCDateTime

# The largest id an Integer column holds. Postgres refuses to compare the column with anything larger.
MAX_DB_ID = 2**31 - 1

# The allowed values of each string "enum" column, enforced by a CHECK constraint. The API's Literal types must list
# the same values (tests/test_schema.py checks they match).
ROLES = ("admin", "user")
RESUME_SOURCES = ("form", "upload", "paste", "linkedin", "sample", "copy")
# "applied": a job seeker applied to one of the employer's posted jobs (Job openings).
CANDIDATE_STATUSES = ("new", "applied", "shortlisted", "contacted", "interviewing", "rejected", "hired")
JOB_STATUSES = ("Draft", "Open", "In Progress", "Completed")
ANSWERS = ("yes", "some", "no")


def one_of(column: str, values: tuple[str, ...], name: str) -> CheckConstraint:
    """CHECK (column IN (...)): plain SQL, the same on SQLite and Postgres."""
    allowed = ", ".join("'" + value.replace("'", "''") + "'" for value in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=name)


def utcnow() -> datetime:
    return datetime.now(UTC)


class Role(StrEnum):
    ADMIN = "admin"
    USER = "user"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (one_of("role", ROLES, "ck_users_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(16), default=Role.USER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    target_role: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    phone_country_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_member: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # End of the free trial (registration + the configured trial days). None: no end date, an admin's choice.
    expiry_date: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    # Profile picture from the sign-in provider, refreshed on every sign-in. None: no picture.
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # Talent Match (employer side) access, set by an admin. Admins are recruiters whatever this says (is_recruiter).
    recruiter_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Job-seeker side (Application Hub, Resume builder). Admins are job seekers whatever this says (is_job_seeker).
    job_seeker_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    # When the user asked for employer access (sign-up's "I'm hiring", or the employer page). Cleared when an admin
    # approves or declines it. None: no open request.
    employer_requested_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    # The company they said they hire for, shown to the admin who decides. Kept after the decision.
    employer_company: Mapped[str | None] = mapped_column(String(160), nullable=True)

    audits: Mapped[list["Audit"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    identities: Mapped[list["UserIdentity"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    talent_resumes: Mapped[list["TalentResume"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, foreign_keys="TalentResume.owner_id"
    )
    resumes: Mapped[list["Resume"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    hiring_jobs: Mapped[list["HiringJob"]] = relationship(cascade="all, delete-orphan")

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @property
    def is_recruiter(self) -> bool:
        return self.is_admin or self.recruiter_enabled

    @property
    def is_job_seeker(self) -> bool:
        return self.is_admin or self.job_seeker_enabled

    @property
    def employer_request_pending(self) -> bool:
        """Asked for employer access and an admin hasn't decided yet."""
        return self.employer_requested_at is not None and not self.is_recruiter

    @property
    def access(self) -> str:
        """admin, member, trial or expired. Only "expired" blocks new scans; reading old reports always works."""
        if self.is_admin:
            return "admin"
        if self.is_member:
            return "member"
        if self.expiry_date is None or self.expiry_date >= utcnow():
            return "trial"
        return "expired"

    @property
    def can_scan(self) -> bool:
        return self.access != "expired"


class AppSetting(Base):
    """Admin-editable configuration (Settings screen), one row per key with a JSON value. Defaults live in
    app/app_settings.py, so a missing row means the default."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict | list | str | int | float | bool | None] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)


class Audit(Base):
    __tablename__ = "audits"
    # Dashboards list one owner's audits, newest first.
    __table_args__ = (Index("ix_audits_owner_id_updated_at", "owner_id", "updated_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)
    # The Resume builder resume this audit scans, if any. Deleting the resume deletes its audits (routers/resumes.py);
    # the database only unlinks them, should a resume ever go some other way.
    resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("resumes.id", ondelete="SET NULL", name="fk_audits_resume_id_resumes"), nullable=True, index=True
    )

    owner: Mapped[User] = relationship(back_populates="audits")
    versions: Mapped[list["AuditVersion"]] = relationship(
        back_populates="audit", cascade="all, delete-orphan", order_by="AuditVersion.index"
    )
    answers: Mapped[list["SkillAnswer"]] = relationship(cascade="all, delete-orphan", order_by="SkillAnswer.id")

    @property
    def latest(self) -> "AuditVersion":
        return self.versions[-1]


class AuditVersion(Base):
    """One immutable snapshot of an audit: the inputs and the scan result computed from them."""

    __tablename__ = "audit_versions"
    __table_args__ = (UniqueConstraint("audit_id", "index", name="uq_audit_version_index"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), index=True)
    index: Mapped[int] = mapped_column(Integer)
    note: Mapped[str] = mapped_column(String(255))
    jd_text: Mapped[str] = mapped_column(Text)
    resume_text: Mapped[str] = mapped_column(Text)
    metrics: Mapped[dict] = mapped_column(JSON)
    # The line edits that made this version, each with its source (checkin, bridge); None for scans and Auto-Merge.
    # none_as_null: None is stored as SQL NULL, not the JSON text 'null'.
    changes: Mapped[list | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    audit: Mapped[Audit] = relationship(back_populates="versions")

    @property
    def label(self) -> str:
        return f"v1.{self.index}"


class SkillAnswer(Base):
    """Skill Check-in: the user's answer to "Have you done this?" for one requirement of an audit."""

    __tablename__ = "skill_answers"
    __table_args__ = (
        UniqueConstraint("audit_id", "requirement_id", name="uq_skill_answer_requirement"),
        one_of("answer", ANSWERS, "ck_skill_answers_answer"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), index=True)
    requirement_id: Mapped[str] = mapped_column(String(16))
    label: Mapped[str] = mapped_column(String(200))
    answer: Mapped[str] = mapped_column(String(8))  # yes, some or no
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class AiCache(Base):
    """Claude results keyed by a hash of (prompt version, model, inputs): the same input returns the same output."""

    __tablename__ = "ai_cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict] = mapped_column(JSON)
    # Indexed for the daily cleanup, which deletes old rows (app/cleanup.py).
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)


class TalentResume(Base):
    """One resume in a recruiter's own Talent Match pool. Private to its owner, admins included, and deleted
    after the retention period. Only text is kept: never a photo or date of birth."""

    __tablename__ = "talent_resumes"
    __table_args__ = (
        # One row per applicant in each pool (NULLs never collide, so uploads are not limited).
        UniqueConstraint("owner_id", "applicant_id", name="uq_talent_owner_applicant"),
        one_of("status", CANDIDATE_STATUSES, "ck_talent_resumes_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    # The Skora user this row was copied from: they applied, or were contacted from Suggested profiles. Only this link
    # lets an application refresh a row; the name and email on a resume are whatever its author typed. None: uploaded.
    applicant_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL", name="fk_talent_resumes_applicant_id_users"), nullable=True
    )
    # Not unique: an agency puts its own address on every resume it sends, and anyone can type anyone's address.
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_name: Mapped[str] = mapped_column(String(255))
    origin: Mapped[str] = mapped_column(String(80))
    resume_text: Mapped[str] = mapped_column(Text)
    total_years: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(16), default="new")
    notes: Mapped[str] = mapped_column(Text, default="")
    consent_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    # The hiring job this person was contacted for (Hiring Hub email), if any.
    job_id: Mapped[int | None] = mapped_column(
        ForeignKey("hiring_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )

    job: Mapped["HiringJob | None"] = relationship()

    @property
    def job_role(self) -> str | None:
        return self.job.role if self.job is not None else None


class Resume(Base):
    """A structured resume built in the Resume builder (job-seeker side). `data` is the ResumeData JSON; ats_score and
    completeness are recomputed from it on every save."""

    __tablename__ = "resumes"
    __table_args__ = (
        one_of("source", RESUME_SOURCES, "ck_resumes_source"),
        Index("ix_resumes_owner_id_updated_at", "owner_id", "updated_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    template_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    accent: Mapped[str | None] = mapped_column(String(32), nullable=True)
    font: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="form")
    data: Mapped[dict] = mapped_column(JSON)
    ats_score: Mapped[int] = mapped_column(Integer, default=0)
    completeness: Mapped[int] = mapped_column(Integer, default=0)
    # Employers on Skora may see this resume in Suggested profiles only while this is true.
    open_to_employers: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    owner: Mapped[User] = relationship(back_populates="resumes")


class HiringJob(Base):
    """An employer's job opening (Hiring dashboard). Private to its owner."""

    __tablename__ = "hiring_jobs"
    __table_args__ = (
        one_of("status", JOB_STATUSES, "ck_hiring_jobs_status"),
        Index("ix_hiring_jobs_owner_id_updated_at", "owner_id", "updated_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(160))
    client: Mapped[str | None] = mapped_column(String(160), nullable=True)
    country: Mapped[str] = mapped_column(String(80))
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="Draft")
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    skills: Mapped[str | None] = mapped_column(String(500), nullable=True)
    jd_html: Mapped[str] = mapped_column(Text, default="")
    # Plain text derived from jd_html on every save; reviews and matching read this.
    jd_text: Mapped[str] = mapped_column(Text, default="")
    enhanced: Mapped[bool] = mapped_column(Boolean, default=False)
    quality: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # From the last Suggested profiles run; cleared when the JD or the owner's pool changes (clear_profile_stats).
    ranked: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strong: Mapped[int | None] = mapped_column(Integer, nullable=True)
    best_fit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    # Job openings (job-seeker side): an Open, unexpired job shows to job seekers only while `posted` is true; with
    # `show_company` off they see "Confidential company" instead of the client or the employer's name.
    posted: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    show_company: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())

    @property
    def location(self) -> str:
        return f"{self.city.strip()}, {self.country}" if self.city and self.city.strip() else self.country

    def shows_to_seekers(self, today: date) -> bool:
        """Open, posted and not past its expiry date, as Job openings lists it (routers/openings.py)."""
        return self.status == "Open" and self.posted and (self.expiry_date is None or self.expiry_date >= today)

    def forget_profile_stats(self) -> None:
        """The last Suggested profiles numbers no longer describe this job (its JD or its owner's pool changed)."""
        self.ranked = self.strong = self.best_fit = None


class JobApplication(Base):
    """A job seeker's application to a posted job (Job openings). The resume they chose is copied into the
    employer's candidate pool as `talent_resume`; this row remembers the application itself, one per seeker and job."""

    __tablename__ = "job_applications"
    __table_args__ = (UniqueConstraint("job_id", "user_id", name="uq_job_applications_job_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("hiring_jobs.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    resume_id: Mapped[int | None] = mapped_column(ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    talent_resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("talent_resumes.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


def clear_profile_stats(db: Session, owner_ids: Collection[int]) -> None:
    """Forgets the Suggested profiles numbers of these owners' jobs, whose pools changed, so the Hiring dashboard
    never adds up stale counts. The next Suggested profiles run sets them again."""
    if owner_ids:
        db.execute(
            update(HiringJob)
            .where(HiringJob.owner_id.in_(list(owner_ids)))
            .values(ranked=None, strong=None, best_fit=None)
        )


def same_name(a: str, b: str) -> bool:
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def lock_pool(db: Session, owner_id: int) -> None:
    """Holds an employer's candidate pool until commit, so two requests at once can't both miss a row and add it twice.
    SQLite has no row locks (the statement is a plain read there); uq_talent_owner_applicant still holds."""
    db.execute(select(User.id).where(User.id == owner_id).with_for_update(key_share=True))


def pool_row_of(pool: Collection[TalentResume], user_id: int, email: str | None, name: str) -> TalentResume | None:
    """The pool row of a Skora user: the one linked to them, else an uploaded one with the same email and name."""
    linked = next((row for row in pool if row.applicant_id == user_id), None)
    if linked is not None or not email:
        return linked
    uploaded = (row for row in pool if row.applicant_id is None and (row.email or "").lower() == email)
    return next((row for row in uploaded if same_name(row.name, name)), None)


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))


def list_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at, User.id)))


def list_audits(db: Session, owner_id: int | None) -> list[Audit]:
    """One owner's audits, newest first. Routes always pass the signed-in user's id: resumes are private, admins
    included, so no route lists every user's audits."""
    query = select(Audit).order_by(Audit.updated_at.desc(), Audit.id.desc())
    if owner_id is not None:
        query = query.where(Audit.owner_id == owner_id)
    return list(db.scalars(query))


class UserSession(Base):
    """One signed-in browser. Only the SHA-256 of the cookie token is stored; see app/sessions.py."""

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    # Indexed for the daily cleanup of expired sessions (app/cleanup.py).
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions")


class UserIdentity(Base):
    """A sign-in provider account (Google today) linked to a user. One user can have several; (provider, subject)
    is the provider's stable id for the account, so a changed email at the provider still finds the same user."""

    __tablename__ = "user_identities"
    __table_args__ = (UniqueConstraint("provider", "subject", name="uq_user_identity_provider_subject"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(32))
    subject: Mapped[str] = mapped_column(String(255))
    # The email the provider verified at the last sign-in.
    email: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    last_login_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    user: Mapped[User] = relationship(back_populates="identities")


def find_identity(db: Session, provider: str, subject: str) -> UserIdentity | None:
    return db.scalar(select(UserIdentity).where(UserIdentity.provider == provider, UserIdentity.subject == subject))


def has_identity(db: Session, user_id: int) -> bool:
    return db.scalar(select(UserIdentity.id).where(UserIdentity.user_id == user_id).limit(1)) is not None
