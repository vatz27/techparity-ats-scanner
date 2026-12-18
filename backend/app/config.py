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


def _driver_url(url: str) -> str:
    """Hosted Postgres (Neon, Render) hands out postgres:// or postgresql:// URLs, which SQLAlchemy maps to psycopg2.
    The installed driver is psycopg 3, so name it; every other URL is returned as it is."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    env: str = os.getenv("ENV", "production").strip().lower()
    database_url: str = _driver_url(os.getenv("DATABASE_URL", "sqlite:///./techparity.db"))
    secret_key: str = os.getenv("SECRET_KEY", "")
    cors_origins: list[str] = field(
        default_factory=lambda: _split(os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"))
    )
    # Demo accounts anyone can sign in as: local dev only (dev.sh turns it on), never in production.
    seed_demo_data: bool = os.getenv("SEED_DEMO_DATA", "false").lower() == "true"
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
    max_text_chars: int = int(os.getenv("MAX_TEXT_CHARS", "60000"))
    # Scan engine: "semantic" (local and free, the default), "claude" (needs ANTHROPIC_API_KEY) or "rules" (tech only).
    scan_engine: str = os.getenv("SCAN_ENGINE", "semantic")
    anthropic_key_set: bool = bool(os.getenv("ANTHROPIC_API_KEY"))
    ai_model: str = os.getenv("AI_MODEL", "claude-haiku-5-5")
    ai_effort: str = os.getenv("AI_EFFORT", "medium")
    # Claude checks the few lines of a scan the local engine is unsure about (app/ai/second_look.py). Needs
    # ANTHROPIC_API_KEY. Off by default because it sends resume lines to Anthropic's API and costs money.
    ai_second_look: bool = os.getenv("AI_SECOND_LOOK", "false").lower() == "true"
    ai_timeout_seconds: float = float(os.getenv("AI_TIMEOUT_SECONDS", "180"))
    # Abuse limits, counted in process memory (per worker, reset on restart). See app/limits.py.
    # Google sign-in start and callback requests, per client IP.
    sso_attempts_per_minute: int = int(os.getenv("SSO_ATTEMPTS_PER_MINUTE", "20"))
    daily_scan_quota: int = int(os.getenv("DAILY_SCAN_QUOTA", "30"))
    daily_upload_quota: int = int(os.getenv("DAILY_UPLOAD_QUOTA", "40"))
    # Files uploaded to the candidate pool (employer side), each file of a batch counted.
    daily_talent_upload_quota: int = int(os.getenv("DAILY_TALENT_UPLOAD_QUOTA", "100"))
    # Apply-or-Skip Triage counts one per job description. There are no paid plans yet, so one limit for everyone.
    daily_triage_quota: int = int(os.getenv("DAILY_TRIAGE_QUOTA", "60"))
    # Talent Match (employer side): one match run per unit, resumes kept TALENT_RETENTION_DAYS, at most
    # TALENT_MAX_POOL resumes ranked per run.
    daily_talent_quota: int = int(os.getenv("DAILY_TALENT_QUOTA", "40"))
    talent_retention_days: int = int(os.getenv("TALENT_RETENTION_DAYS", "180"))
    talent_max_pool: int = int(os.getenv("TALENT_MAX_POOL", "200"))
    max_versions_per_audit: int = int(os.getenv("MAX_VERSIONS_PER_AUDIT", "50"))
    # Accounts made administrators the first time they sign in with a provider that verified this email
    # (comma-separated). Later role changes by an admin stick. Set it in backend/.env.
    admin_emails: list[str] = field(default_factory=lambda: [e.lower() for e in _split(os.getenv("ADMIN_EMAILS", ""))])
    # The help chatbot answers anyone, signed in or not, so it has its own per-IP limit.
    help_questions_per_minute: int = int(os.getenv("HELP_QUESTIONS_PER_MINUTE", "20"))
    # How long a sign-in cookie lasts (default 7 days). Sessions are server-side rows, see app/sessions.py.
    session_ttl_hours: int = int(os.getenv("SESSION_TTL_HOURS", "168"))
    # Daily cleanup (app/cleanup.py): expired sessions and talent resumes, and Claude results older than
    # AI_CACHE_MAX_AGE_DAYS (they hold quotes from resumes). CLEANUP_INTERVAL_HOURS=0 turns the in-process run off,
    # e.g. when cron runs `python -m app.cleanup` instead.
    ai_cache_max_age_days: int = int(os.getenv("AI_CACHE_MAX_AGE_DAYS", "30"))
    cleanup_interval_hours: float = float(os.getenv("CLEANUP_INTERVAL_HOURS", "24"))
    # Where people open the web app (scheme + host, no path). Sign-in providers redirect back to
    # {public_base_url}/api/auth/{provider}/callback, so register exactly that URL with each provider.
    public_base_url: str = os.getenv("PUBLIC_BASE_URL", "http://localhost:5173").strip().rstrip("/")
    # Google sign-in (OpenID Connect). Both must be set for the Google button to appear. Put them in backend/.env.
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    # Tests and local QA only: point Google sign-in at another OpenID provider (a fake IdP). Refused in production.
    google_discovery_url: str = os.getenv("GOOGLE_DISCOVERY_URL", "").strip()
    # Local QA only: POST /api/auth/dev/login signs in as any email without a provider. Refused in production.
    dev_login: bool = os.getenv("DEV_LOGIN", "false").lower() == "true"
    # Hiring Hub outreach email. Without SMTP_HOST, emails are written to the server log instead of sent.
    smtp_host: str = os.getenv("SMTP_HOST", "").strip()
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from: str = os.getenv("SMTP_FROM", "no-reply@techparity.local")
    # "true" (default): STARTTLS on the plain port. Set false only for a local relay such as MailHog.
    smtp_starttls: bool = os.getenv("SMTP_STARTTLS", "true").lower() == "true"
    # Email over Resend's HTTPS API (resend.com), used instead of SMTP when set: Render's free plan blocks the SMTP
    # ports. Without a verified domain Resend only delivers to the Resend account's own address, which is enough for
    # the admin notices; RESEND_FROM then has to stay on onboarding@resend.dev.
    resend_api_key: str = os.getenv("RESEND_API_KEY", "").strip()
    resend_from: str = os.getenv("RESEND_FROM", "Skora <onboarding@resend.dev>").strip()
    # Email over Brevo's HTTPS API (brevo.com), used before Resend when set. BREVO_SENDER is an address verified in the
    # Brevo account (Senders); it can be a Gmail address, so no domain is needed and any recipient can be reached.
    brevo_api_key: str = os.getenv("BREVO_API_KEY", "").strip()
    brevo_sender: str = os.getenv("BREVO_SENDER", "").strip()

    # Optional: Adzuna's free job search API (developer.adzuna.com), which adds jobs of every kind in most countries to
    # Job openings. Without both, the key-less sources are used alone.
    adzuna_app_id: str = os.getenv("ADZUNA_APP_ID", "").strip()
    adzuna_app_key: str = os.getenv("ADZUNA_APP_KEY", "").strip()

    @property
    def is_production(self) -> bool:
        return self.env not in DEV_ENVS


def _check_sign_in(settings: Settings) -> None:
    """Production refuses the test-only sign-in switches, and needs HTTPS for the provider redirect."""
    if settings.google_discovery_url:
        raise RuntimeError(f"GOOGLE_DISCOVERY_URL is for tests only and must be unset when ENV={settings.env}")
    if settings.dev_login:
        raise RuntimeError(f"DEV_LOGIN must be off when ENV={settings.env}")
    if not settings.public_base_url.startswith("https://"):
        raise RuntimeError(f"ENV={settings.env} needs PUBLIC_BASE_URL set to the app's https:// address")


def _load(settings: Settings) -> Settings:
    if settings.is_production:
        # Refuse to start rather than run with a guessable key or the published demo logins.
        if len(settings.secret_key) < 32:
            raise RuntimeError(f"ENV={settings.env} needs SECRET_KEY set to at least 32 characters")
        if settings.seed_demo_data:
            raise RuntimeError(f"SEED_DEMO_DATA must be off when ENV={settings.env}")
        _check_sign_in(settings)
        return settings
    if settings.secret_key:
        return settings
    # A random key keeps dev working, but every restart logs everyone out. Set SECRET_KEY outside local dev.
    log.warning("SECRET_KEY is not set; using a random key for this process only")
    return replace(settings, secret_key=secrets.token_urlsafe(48))


settings = _load(Settings())
