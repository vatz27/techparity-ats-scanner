"""Server-side sign-in sessions, carried in an httpOnly cookie.

The browser holds a random token; the database holds only its SHA-256, so a leaked database can't be replayed.
Deleting a row signs that browser out on its next request.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Request, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import User, UserSession

SESSION_COOKIE = "tp_session"
# last_seen_at is written at most this often, so an active user doesn't cost a write per request.
LAST_SEEN_INTERVAL = timedelta(minutes=5)
TOKEN_BYTES = 32
USER_AGENT_MAX = 255
IP_MAX = 64
SECONDS_PER_HOUR = 3600


def _hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def _aware(value: datetime) -> datetime:
    # SQLite drops the timezone on read; stored times are UTC.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _ttl() -> timedelta:
    return timedelta(hours=settings.session_ttl_hours)


def _create(db: Session, user: User, user_agent: str | None = None, ip: str | None = None) -> str:
    raw_token = secrets.token_urlsafe(TOKEN_BYTES)
    now = datetime.now(UTC)
    db.add(
        UserSession(
            token_hash=_hash(raw_token),
            user_id=user.id,
            created_at=now,
            expires_at=now + _ttl(),
            last_seen_at=now,
            user_agent=user_agent[:USER_AGENT_MAX] if user_agent else None,
            ip=ip[:IP_MAX] if ip else None,
        )
    )
    # Housekeeping: the user's own expired rows go when they sign in again.
    db.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at < now))
    db.commit()
    return raw_token


def _cookie_args() -> dict:
    return {"path": "/", "httponly": True, "samesite": "lax", "secure": settings.is_production}


def start_session(db: Session, user: User, request: Request, response: Response) -> str:
    """Signs the user in on this browser: stores a session row and sets the cookie. Returns the raw token."""
    raw_token = _create(
        db,
        user,
        user_agent=request.headers.get("user-agent"),
        ip=request.client.host if request.client else None,
    )
    max_age = settings.session_ttl_hours * SECONDS_PER_HOUR
    response.set_cookie(SESSION_COOKIE, raw_token, max_age=max_age, **_cookie_args())
    return raw_token


def end_session(db: Session, request: Request, response: Response) -> None:
    """Signs this browser out: deletes its session row (if any) and clears the cookie."""
    raw_token = request.cookies.get(SESSION_COOKIE)
    if raw_token:
        db.execute(delete(UserSession).where(UserSession.token_hash == _hash(raw_token)))
        db.commit()
    response.delete_cookie(SESSION_COOKIE, **_cookie_args())


def revoke_user_sessions(db: Session, user_id: int) -> None:
    """Signs the user out everywhere, e.g. when an admin deactivates the account."""
    db.execute(delete(UserSession).where(UserSession.user_id == user_id))
    db.commit()


def session_user(db: Session, raw_token: str | None) -> User | None:
    """The user of a valid, unexpired session, or None. An expired row is deleted when met."""
    if not raw_token:
        return None
    row = db.scalar(select(UserSession).where(UserSession.token_hash == _hash(raw_token)))
    if row is None:
        return None
    now = datetime.now(UTC)
    if _aware(row.expires_at) <= now:
        db.delete(row)
        db.commit()
        return None
    if now - _aware(row.last_seen_at) >= LAST_SEEN_INTERVAL:
        row.last_seen_at = now
        db.commit()
    return row.user


def create_session_token(db: Session, user: User) -> str:
    """A session without a response, for tests and dev tooling. Returns the raw token for the cookie."""
    return _create(db, user)
