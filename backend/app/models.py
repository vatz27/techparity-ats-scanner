from datetime import UTC, date, datetime
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    select,
)
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Role(StrEnum):
    ADMIN = "admin"
    USER = "user"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    # Unused since Google sign-in replaced passwords; always "" (bootstrap_accounts clears old hashes). Kept because
    # SQLite can't drop a NOT NULL column without a migration.
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    role: Mapped[str] = mapped_column(String(16), default=Role.USER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    target_role: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Added after launch, so nullable: add_new_columns can only add nullable columns to an existing table.
    phone_country_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_member: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=False)
    # End of the free trial (registration + the configured trial days). None: no end date (accounts made before
    # trials existed get one at startup, see backfill_accounts).
    expiry_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Profile picture from the sign-in provider, refreshed on every sign-in. None: no picture.
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # Talent Match (employer side) access, set by an admin. Admins are recruiters whatever this says.
    recruiter_flag: Mapped[bool | None] = mapped_column("is_recruiter", Boolean, nullable=True, default=False)
    # Job-seeker side (Application Hub, Resume builder). Accounts made before sides existed are backfilled to True at
    # startup (bootstrap_accounts). Admins are job seekers whatever this says.
    job_seeker_flag: Mapped[bool | None] = mapped_column("is_job_seeker", Boolean, nullable=True, default=True)

    audits: Mapped[list["Audit"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    identities: Mapped[list["UserIdentity"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    talent_resumes: Mapped[list["TalentResume"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    resumes: Mapped[list["Resume"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    hiring_jobs: Mapped[list["HiringJob"]] = relationship(cascade="all, delete-orphan")

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @property
    def is_recruiter(self) -> bool:
        return self.is_admin or bool(self.recruiter_flag)

    @property
    def is_job_seeker(self) -> bool:
        return self.is_admin or self.job_seeker_flag is not False

    @property
    def expires_at(self) -> datetime | None:
        # SQLite drops the timezone on read; stored times are UTC.
        if self.expiry_date is None:
            return None
        return self.expiry_date if self.expiry_date.tzinfo else self.expiry_date.replace(tzinfo=UTC)

    @property
    def access(self) -> str:
        """admin, member, trial or expired. Only "expired" blocks new scans; reading old reports always works."""
        if self.is_admin:
            return "admin"
        if self.is_member:
            return "member"
        if self.expires_at is None or self.expires_at >= utcnow():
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
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Audit(Base):
    __tablename__ = "audits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    # The Resume builder resume this audit scans, if any. Deleting the resume deletes its audits (routers/resumes.py).
    resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True, index=True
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
    changes: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    audit: Mapped[Audit] = relationship(back_populates="versions")

    @property
    def label(self) -> str:
        return f"v1.{self.index}"


class SkillAnswer(Base):
    """Skill Check-in: the user's answer to "Have you done this?" for one requirement of an audit."""

    __tablename__ = "skill_answers"
    __table_args__ = (UniqueConstraint("audit_id", "requirement_id", name="uq_skill_answer_requirement"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), index=True)
    requirement_id: Mapped[str] = mapped_column(String(16))
    label: Mapped[str] = mapped_column(String(200))
    answer: Mapped[str] = mapped_column(String(8))  # yes, some or no
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AiCache(Base):
    """Claude results keyed by a hash of (prompt version, model, inputs): the same input returns the same output."""

    __tablename__ = "ai_cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TalentResume(Base):
    """One resume in a recruiter's own Talent Match pool. Private to its owner, admins included, and deleted
    after the retention period. Only text is kept: never a photo or date of birth."""

    __tablename__ = "talent_resumes"
    __table_args__ = (UniqueConstraint("owner_id", "email", name="uq_talent_owner_email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    # Unique per owner (NULLs never collide), so a re-upload of the same person updates their row.
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_name: Mapped[str] = mapped_column(String(255))
    origin: Mapped[str] = mapped_column(String(80))
    resume_text: Mapped[str] = mapped_column(Text)
    total_years: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(16), default="new")
    notes: Mapped[str] = mapped_column(Text, default="")
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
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
    # Employers on TechParity may see this resume in Suggested profiles only while this is true.
    open_to_employers: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    owner: Mapped[User] = relationship(back_populates="resumes")


class HiringJob(Base):
    """An employer's job opening (Hiring dashboard). Private to its owner."""

    __tablename__ = "hiring_jobs"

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
    # From the last Suggested profiles run.
    ranked: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strong: Mapped[int | None] = mapped_column(Integer, nullable=True)
    best_fit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    @property
    def location(self) -> str:
        return f"{self.city.strip()}, {self.country}" if self.city and self.city.strip() else self.country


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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_login_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="identities")


def find_identity(db: Session, provider: str, subject: str) -> UserIdentity | None:
    return db.scalar(select(UserIdentity).where(UserIdentity.provider == provider, UserIdentity.subject == subject))


def has_identity(db: Session, user_id: int) -> bool:
    return db.scalar(select(UserIdentity.id).where(UserIdentity.user_id == user_id).limit(1)) is not None
