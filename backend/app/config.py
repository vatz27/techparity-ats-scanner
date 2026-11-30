"""Runtime settings, read once from the environment."""

import logging
import os
import secrets
from dataclasses import dataclass, field, replace
from pathlib import Path

from dotenv import load_dotenv

# backend/.env (gitignored) is where the local ANTHROPIC_API_KEY and SECRET_KEY live. Real env vars win.
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

log = logging.getLogger(__name__)


# Local environments. Every other ENV, unset included, runs the production checks in _load and hides the API docs.
DEV_ENVS = {"dev", "development", "local", "test"}


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    env: str = os.getenv("ENV", "production").strip().lower()
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./techparity.db")
    secret_key: str = os.getenv("SECRET_KEY", "")
    token_ttl_minutes: int = int(os.getenv("TOKEN_TTL_MINUTES", "720"))
    cors_origins: list[str] = field(
        default_factory=lambda: _split(os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"))
    )
    # Demo accounts with a published password: local dev only (dev.sh turns it on), never in production.
    seed_demo_data: bool = os.getenv("SEED_DEMO_DATA", "false").lower() == "true"
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
    max_text_chars: int = int(os.getenv("MAX_TEXT_CHARS", "60000"))
    bcrypt_rounds: int = int(os.getenv("BCRYPT_ROUNDS", "12"))
    # Scan engine: "semantic" (local and free, the default), "claude" (needs ANTHROPIC_API_KEY) or "rules" (tech only).
    scan_engine: str = os.getenv("SCAN_ENGINE", "semantic")
    anthropic_key_set: bool = bool(os.getenv("ANTHROPIC_API_KEY"))
    ai_model: str = os.getenv("AI_MODEL", "claude-opus-5-5")
    ai_effort: str = os.getenv("AI_EFFORT", "high")
    ai_timeout_seconds: float = float(os.getenv("AI_TIMEOUT_SECONDS", "180"))
    # Abuse limits, counted in process memory (per worker, reset on restart). See app/limits.py.
    login_attempts_per_minute: int = int(os.getenv("LOGIN_ATTEMPTS_PER_MINUTE", "10"))
    registrations_per_hour: int = int(os.getenv("REGISTRATIONS_PER_HOUR", "5"))
    daily_scan_quota: int = int(os.getenv("DAILY_SCAN_QUOTA", "30"))
    daily_upload_quota: int = int(os.getenv("DAILY_UPLOAD_QUOTA", "40"))
    # Apply-or-Skip Triage counts one per job description. There are no paid plans yet, so one limit for everyone.
    daily_triage_quota: int = int(os.getenv("DAILY_TRIAGE_QUOTA", "60"))
    # Talent Match (employer side): one match run per unit, resumes kept TALENT_RETENTION_DAYS, at most
    # TALENT_MAX_POOL resumes ranked per run.
    daily_talent_quota: int = int(os.getenv("DAILY_TALENT_QUOTA", "40"))
    talent_retention_days: int = int(os.getenv("TALENT_RETENTION_DAYS", "180"))
    talent_max_pool: int = int(os.getenv("TALENT_MAX_POOL", "200"))
    max_versions_per_audit: int = int(os.getenv("MAX_VERSIONS_PER_AUDIT", "50"))
    # Accounts made administrators at startup (comma-separated emails). Set it in backend/.env.
    admin_emails: list[str] = field(
        default_factory=lambda: [e.lower() for e in _split(os.getenv("ADMIN_EMAILS", ""))]
    )
    # The help chatbot answers anyone, signed in or not, so it has its own per-IP limit.
    help_questions_per_minute: int = int(os.getenv("HELP_QUESTIONS_PER_MINUTE", "20"))
    # Hiring Hub outreach email. Without SMTP_HOST, emails are written to the server log instead of sent.
    smtp_host: str = os.getenv("SMTP_HOST", "").strip()
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from: str = os.getenv("SMTP_FROM", "no-reply@techparity.local")
    # "true" (default): STARTTLS on the plain port. Set false only for a local relay such as MailHog.
    smtp_starttls: bool = os.getenv("SMTP_STARTTLS", "true").lower() == "true"

    @property
    def is_production(self) -> bool:
        return self.env not in DEV_ENVS


def _load(settings: Settings) -> Settings:
    if settings.is_production:
        # Refuse to start rather than run with a guessable key or the published demo logins.
        if len(settings.secret_key) < 32:
            raise RuntimeError(f"ENV={settings.env} needs SECRET_KEY set to at least 32 characters")
        if settings.seed_demo_data:
            raise RuntimeError(f"SEED_DEMO_DATA must be off when ENV={settings.env}")
        return settings
    if settings.secret_key:
        return settings
    # A random key keeps dev working, but every restart logs everyone out. Set SECRET_KEY outside local dev.
    log.warning("SECRET_KEY is not set; using a random key for this process only")
    return replace(settings, secret_key=secrets.token_urlsafe(48))


settings = _load(Settings())
