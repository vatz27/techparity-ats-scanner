"""In-process abuse limits: per-IP rate limits on sign-in and sign-up, and per-user daily quotas on scans, uploads
and triage.

Counters live in this process's memory, so they are per worker and reset on restart. That is enough to stop
scripted abuse of a single small deployment without new infrastructure.
"""

import threading
import time
from collections import deque
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.config import settings
from app.models import User
from app.security import CurrentUser, RecruiterUser

# Above this many tracked IPs, idle ones are dropped so the table can't grow without bound.
_MAX_TRACKED_KEYS = 10_000


class RateLimiter:
    """Sliding window: at most `limit` hits per key in any `window` seconds."""

    def __init__(self, window: float) -> None:
        self.window = window
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int) -> bool:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > _MAX_TRACKED_KEYS:
                self._hits = {k: q for k, q in self._hits.items() if q and q[-1] > now - self.window}
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class DailyQuota:
    """At most `limit` uses per user per UTC day."""

    def __init__(self) -> None:
        self._day = ""
        self._used: dict[int, int] = {}
        self._lock = threading.Lock()

    def take(self, user_id: int, limit: int) -> bool:
        today = datetime.now(UTC).date().isoformat()
        with self._lock:
            if today != self._day:
                self._day, self._used = today, {}
            if self._used.get(user_id, 0) >= limit:
                return False
            self._used[user_id] = self._used.get(user_id, 0) + 1
            return True

    def reset(self) -> None:
        with self._lock:
            self._day, self._used = "", {}


login_attempts = RateLimiter(window=60)
registrations = RateLimiter(window=3600)
help_questions = RateLimiter(window=60)
scans = DailyQuota()
uploads = DailyQuota()
triage_scans = DailyQuota()
talent_matches = DailyQuota()


def reset_all() -> None:
    for limiter in (login_attempts, registrations, help_questions, scans, uploads, triage_scans, talent_matches):
        limiter.reset()


def require_access(user: User) -> None:
    """New scans, uploads and triage need a live trial or a membership. Reading saved reports never does."""
    if not user.can_scan:
        ended = user.expires_at.strftime("%d %b %Y") if user.expires_at else "already"
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Your free trial ended on {ended}. Choose a membership to run new scans; your saved reports "
            "are still available",
        )


def _too_many(detail: str, retry_after: int) -> HTTPException:
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail=detail, headers={"Retry-After": str(retry_after)})


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def limit_login(request: Request) -> None:
    if not login_attempts.hit(_client_ip(request), settings.login_attempts_per_minute):
        raise _too_many("Too many sign-in attempts. Wait a minute and try again", 60)


def limit_register(request: Request) -> None:
    if not registrations.hit(_client_ip(request), settings.registrations_per_hour):
        raise _too_many("Too many accounts created from this network. Try again in an hour", 3600)


def limit_help(request: Request) -> None:
    if not help_questions.hit(_client_ip(request), settings.help_questions_per_minute):
        raise _too_many("Too many questions at once. Wait a minute and ask again", 60)


def _seconds_to_midnight_utc() -> int:
    now = datetime.now(UTC)
    return 86400 - (now.hour * 3600 + now.minute * 60 + now.second)


def scan_quota(user: CurrentUser) -> User:
    """Counts one scan (new audit, rescan, Auto-Merge) for every engine, Claude included."""
    require_access(user)
    if not scans.take(user.id, settings.daily_scan_quota):
        raise _too_many(
            f"You've used today's {settings.daily_scan_quota} scans. The limit resets at midnight UTC",
            _seconds_to_midnight_utc(),
        )
    return user


def upload_quota(user: CurrentUser) -> User:
    require_access(user)
    if not uploads.take(user.id, settings.daily_upload_quota):
        raise _too_many(
            f"You've used today's {settings.daily_upload_quota} file uploads. The limit resets at midnight UTC",
            _seconds_to_midnight_utc(),
        )
    return user


def triage_quota(user: CurrentUser) -> User:
    """Counts one triaged job description. Separate from the scan quota, since triage saves nothing."""
    require_access(user)
    if not triage_scans.take(user.id, settings.daily_triage_quota):
        raise _too_many(
            f"You've triaged today's {settings.daily_triage_quota} jobs. The limit resets at midnight UTC",
            _seconds_to_midnight_utc(),
        )
    return user


def talent_access(user: RecruiterUser) -> User:
    """A recruiter with a live trial or membership: uploads, JD reviews and candidate details."""
    require_access(user)
    return user


def talent_quota(user: RecruiterUser) -> User:
    """Counts one Talent Match run, however many resumes it ranks."""
    require_access(user)
    if not talent_matches.take(user.id, settings.daily_talent_quota):
        raise _too_many(
            f"You've run today's {settings.daily_talent_quota} talent matches. The limit resets at midnight UTC",
            _seconds_to_midnight_utc(),
        )
    return user


ScanUser = Annotated[User, Depends(scan_quota)]
UploadUser = Annotated[User, Depends(upload_quota)]
TriageUser = Annotated[User, Depends(triage_quota)]
TalentUser = Annotated[User, Depends(talent_access)]
TalentMatchUser = Annotated[User, Depends(talent_quota)]
