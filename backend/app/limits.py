"""In-process abuse limits: per-IP rate limits on Google sign-in and the help chatbot, and per-user daily quotas on
scans, uploads and triage.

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
from app.security import CurrentUser, EmployerUser, RecruiterUser, SeekerUser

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

    def take(self, user_id: int, limit: int, count: int = 1) -> bool:
        """Counts `count` uses, or none of them when they would go over the limit."""
        today = datetime.now(UTC).date().isoformat()
        with self._lock:
            if today != self._day:
                self._day, self._used = today, {}
            if self._used.get(user_id, 0) + count > limit:
                return False
            self._used[user_id] = self._used.get(user_id, 0) + count
            return True

    def reset(self) -> None:
        with self._lock:
            self._day, self._used = "", {}


sso_attempts = RateLimiter(window=60)
help_questions = RateLimiter(window=60)
scans = DailyQuota()
uploads = DailyQuota()
talent_uploads = DailyQuota()
triage_scans = DailyQuota()
talent_matches = DailyQuota()
# Tech Search live web lookups. Small: the sources are shared and keyless, and answers are cached for a day anyway.
TECH_INSIGHTS_DAILY_QUOTA = 40
TECH_LOOKUPS_DAILY_QUOTA = 60
tech_insights = DailyQuota()
tech_lookups = DailyQuota()
# Job openings: applications per seeker per day. Generous for a real search, small enough to stop scripted spam.
APPLICATIONS_DAILY_QUOTA = 20
applications = DailyQuota()


def reset_all() -> None:
    limiters = (
        sso_attempts,
        help_questions,
        scans,
        uploads,
        talent_uploads,
        triage_scans,
        talent_matches,
        tech_insights,
        tech_lookups,
        applications,
    )
    for limiter in limiters:
        limiter.reset()


def require_access(user: User) -> None:
    """Anything that runs a scan or JD match, may call Claude, or brings in new content (uploads, imports, triage)
    needs a live trial or a membership. Reading, editing, copying and deleting your own saved work never does."""
    if not user.can_scan:
        ended = f"ended on {user.expiry_date.strftime('%d %b %Y')}" if user.expiry_date else "has ended"
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Your free trial {ended}. Choose a membership to keep using Skora; your saved work is still here",
        )


def _too_many(detail: str, retry_after: int) -> HTTPException:
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail=detail, headers={"Retry-After": str(retry_after)})


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def limit_sso(request: Request) -> None:
    """For the Google sign-in start and callback routes: each one counts as an attempt."""
    if not sso_attempts.hit(_client_ip(request), settings.sso_attempts_per_minute):
        raise _too_many("Too many sign-in attempts. Wait a minute and try again", 60)


def limit_help(request: Request) -> None:
    if not help_questions.hit(_client_ip(request), settings.help_questions_per_minute):
        raise _too_many("Too many questions at once. Wait a minute and ask again", 60)


def _seconds_to_midnight_utc() -> int:
    now = datetime.now(UTC)
    return 86400 - (now.hour * 3600 + now.minute * 60 + now.second)


def scan_quota(user: SeekerUser) -> User:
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


def triage_quota(user: SeekerUser) -> User:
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


def take_talent_uploads(user: User, files: int) -> None:
    """Counts every file of one upload to the candidate pool. All or nothing: a batch over the limit reads no file."""
    if not talent_uploads.take(user.id, settings.daily_talent_upload_quota, files):
        raise _too_many(
            f"You can upload {settings.daily_talent_upload_quota} candidate resumes a day, and these "
            f"{files} would go over that. The limit resets at midnight UTC",
            _seconds_to_midnight_utc(),
        )


def talent_quota(user: RecruiterUser) -> User:
    """Counts one Talent Match run, however many resumes it ranks."""
    require_access(user)
    if not talent_matches.take(user.id, settings.daily_talent_quota):
        raise _too_many(
            f"You've run today's {settings.daily_talent_quota} talent matches. The limit resets at midnight UTC",
            _seconds_to_midnight_utc(),
        )
    return user


def tech_insights_quota(user: CurrentUser) -> User:
    """Counts one load of the user's technology insights. Reading only, so no trial or membership is needed."""
    if not tech_insights.take(user.id, TECH_INSIGHTS_DAILY_QUOTA):
        raise _too_many(
            f"You've used today's {TECH_INSIGHTS_DAILY_QUOTA} live technology insight loads. The limit resets at "
            "midnight UTC",
            _seconds_to_midnight_utc(),
        )
    return user


def tech_lookup_quota(user: CurrentUser) -> User:
    """Counts one live lookup of a searched technology."""
    if not tech_lookups.take(user.id, TECH_LOOKUPS_DAILY_QUOTA):
        raise _too_many(
            f"You've used today's {TECH_LOOKUPS_DAILY_QUOTA} live technology lookups. The limit resets at midnight UTC",
            _seconds_to_midnight_utc(),
        )
    return user


def application_quota(user: SeekerUser) -> User:
    """Counts one job application. No trial or membership needed: applying runs no AI and brings in nothing new."""
    if not applications.take(user.id, APPLICATIONS_DAILY_QUOTA):
        raise _too_many(
            f"You've sent today's {APPLICATIONS_DAILY_QUOTA} applications. The limit resets at midnight UTC",
            _seconds_to_midnight_utc(),
        )
    return user


ScanUser = Annotated[User, Depends(scan_quota)]
UploadUser = Annotated[User, Depends(upload_quota)]
TriageUser = Annotated[User, Depends(triage_quota)]
TalentUser = Annotated[User, Depends(talent_access)]
TalentMatchUser = Annotated[User, Depends(talent_quota)]
TechInsightsUser = Annotated[User, Depends(tech_insights_quota)]
TechLookupUser = Annotated[User, Depends(tech_lookup_quota)]
ApplyUser = Annotated[User, Depends(application_quota)]


def hiring_access(user: EmployerUser) -> User:
    """An employer with a live trial or membership: creating jobs, AI and JD work, Suggested profiles and email.
    Reading your own jobs never needs it."""
    if not user.can_scan:
        ended = user.expiry_date.strftime("%d %b %Y") if user.expiry_date else "already"
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Your free trial ended on {ended}. Choose a membership to create jobs, review them and contact "
            "candidates; your saved jobs are still available",
        )
    return user


HiringUser = Annotated[User, Depends(hiring_access)]
