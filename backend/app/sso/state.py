"""The short-lived signed cookie that carries one sign-in attempt from the redirect to the provider to its return.

It holds the provider, state, nonce, PKCE code verifier and where to go afterwards. It is signed (HS256 with
SECRET_KEY) so it can't be forged or edited, HttpOnly so page scripts can't read it, and scoped to /api/auth.
"""

import hmac
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Response

from app.config import settings

STATE_COOKIE = "tp_oauth"
STATE_COOKIE_PATH = "/api/auth"
STATE_TTL = timedelta(minutes=10)
# Marks the token as a sign-in attempt, so no other token signed with SECRET_KEY can stand in for it.
STATE_AUDIENCE = "techparity:oauth-state"
STATE_ALGORITHM = "HS256"
RANDOM_BYTES = 32
# States already used by a callback, until their cookie would have expired anyway. In process memory, like the
# rate limits in limits.py: enough for one API process; several processes would need a shared store.
_used_states: dict[str, float] = {}
_used_lock = threading.Lock()
DEFAULT_NEXT = "/dashboard"
NEXT_MAX = 512


def random_token() -> str:
    return secrets.token_urlsafe(RANDOM_BYTES)


def safe_next(value: str | None) -> str:
    """A same-site path to return to, or the dashboard. Anything that could leave the site is refused:
    absolute URLs, scheme-relative "//host", "/\\host" (browsers read \\ as /) and control characters."""
    if not value or len(value) > NEXT_MAX or not value.startswith("/") or value.startswith("//"):
        return DEFAULT_NEXT
    if "\\" in value or any(ord(char) < 0x20 or ord(char) == 0x7F for char in value):
        return DEFAULT_NEXT
    return value


def _cookie_args() -> dict:
    return {
        "path": STATE_COOKIE_PATH,
        "httponly": True,
        "samesite": "lax",
        "secure": settings.public_base_url.startswith("https://"),
    }


def set_state_cookie(response: Response, attempt: dict[str, str]) -> None:
    now = datetime.now(UTC)
    payload = {**attempt, "aud": STATE_AUDIENCE, "iat": now, "exp": now + STATE_TTL}
    token = jwt.encode(payload, settings.secret_key, algorithm=STATE_ALGORITHM)
    response.set_cookie(STATE_COOKIE, token, max_age=int(STATE_TTL.total_seconds()), **_cookie_args())


def clear_state_cookie(response: Response) -> None:
    response.delete_cookie(STATE_COOKIE, **_cookie_args())


def read_state_cookie(cookie: str | None, provider_id: str, state: str | None) -> dict | None:
    """The attempt this callback belongs to, or None if the cookie is missing, forged, expired, for another
    provider, or its state doesn't match the one the provider sent back."""
    if not cookie or not state:
        return None
    try:
        attempt = jwt.decode(cookie, settings.secret_key, algorithms=[STATE_ALGORITHM], audience=STATE_AUDIENCE)
    except jwt.PyJWTError:
        return None
    fields = ("provider", "state", "nonce", "code_verifier", "next")
    if not all(isinstance(attempt.get(name), str) for name in fields):
        return None
    if attempt["provider"] != provider_id or not hmac.compare_digest(attempt["state"].encode(), state.encode()):
        return None
    return attempt


def claim_state(state: str) -> bool:
    """True the first time a sign-in attempt's state comes back, False on any replay of the same attempt (the signed
    cookie alone is stateless, so without this a captured cookie + callback URL could be played twice)."""
    now = time.monotonic()
    with _used_lock:
        for used, expires in list(_used_states.items()):
            if expires <= now:
                del _used_states[used]
        if state in _used_states:
            return False
        _used_states[state] = now + STATE_TTL.total_seconds()
        return True


def reset_used_states() -> None:
    with _used_lock:
        _used_states.clear()
