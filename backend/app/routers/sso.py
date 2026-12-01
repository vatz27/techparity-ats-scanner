"""Sign-in with Google (and later other OpenID Connect providers): the authorization-code flow with PKCE, state
and nonce, run on the server. The browser only ever sees the redirects and, at the end, the session cookie.

Every failure on the way back sends the browser to /login?error=<code>, where <code> is one of cancelled,
unverified_email, inactive, failed or not_configured. The reason is logged; codes and tokens never are.
"""

import logging
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import DbSession
from app.limits import limit_sso
from app.models import User
from app.sessions import start_session
from app.sso import oidc
from app.sso.accounts import SignInProfile, sign_in
from app.sso.oidc import OIDCError
from app.sso.providers import Provider, enabled_providers, get_provider, known
from app.sso.state import (
    DEFAULT_NEXT,
    STATE_COOKIE,
    claim_state,
    clear_state_cookie,
    random_token,
    read_state_cookie,
    safe_next,
    set_state_cookie,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])

NEW_USER_LANDING = "/profile?welcome=1"
# Where an account lands when no page was asked for: its side's home. DEFAULT_NEXT (the job seeker's
# Application Hub) is what an attempt without a next carries, so it also reads as "nothing asked for".
EMPLOYER_HOME = "/hiring"
DEV_PROVIDER = "dev"


def dev_login_enabled() -> bool:
    return settings.dev_login and not settings.is_production


def _redirect(url: str) -> RedirectResponse:
    response = RedirectResponse(url, status_code=status.HTTP_302_FOUND)
    response.headers["Cache-Control"] = "no-store"
    return response


def _to_login(error: str, next_path: str | None = None) -> RedirectResponse:
    """/login?error=<code>, keeping where the user was going so a retry still lands there."""
    keep = safe_next(next_path)
    query = urlencode({"error": error, **({"next": keep} if next_path and keep != DEFAULT_NEXT else {})})
    response = _redirect(f"/login?{query}")
    clear_state_cookie(response)
    return response


def _known_or_404(provider_id: str) -> None:
    if not known(provider_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown sign-in provider")


@router.get("/providers")
def providers() -> dict:
    """The sign-in buttons to show: configured providers only, plus whether dev sign-in is on."""
    return {
        "providers": [{"id": p.id, "name": p.name, "login_url": p.login_url} for p in enabled_providers()],
        "dev_login": dev_login_enabled(),
    }


class DevLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=255, pattern=r"^[^@\s]+@[^@\s]+$")
    name: str = Field(default="", max_length=120)


def _require_dev_login() -> None:
    if not dev_login_enabled():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not Found")


class DevLoginOut(BaseModel):
    # A new account: the frontend shows the welcome step, as the Google sign-in's redirect does.
    created: bool


@router.post("/dev/login", response_model=DevLoginOut, dependencies=[Depends(_require_dev_login)])
def dev_login(body: DevLoginIn, request: Request, db: DbSession) -> Response:
    """Local QA only (ENV in the dev list and DEV_LOGIN=true): signs in as any email, as if a provider verified it.
    Google's consent screen can't be automated, so end-to-end tests sign in here."""
    email = body.email.strip().lower()
    user, created = sign_in(db, SignInProfile(provider=DEV_PROVIDER, subject=email, email=email, name=body.name))
    if not user.is_active:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="This account is inactive. Ask an administrator to reactivate it"
        )
    response = JSONResponse(DevLoginOut(created=created).model_dump())
    start_session(db, user, request, response)
    return response


@router.get("/{provider_id}/login", dependencies=[Depends(limit_sso)])
def login(provider_id: str, next_path: Annotated[str | None, Query(alias="next")] = None) -> RedirectResponse:
    """Starts a sign-in: remembers this attempt in the tp_oauth cookie and sends the browser to the provider."""
    _known_or_404(provider_id)
    provider = get_provider(provider_id)
    if provider is None:
        return _to_login("not_configured")
    try:
        discovery = oidc.discover(provider)
    except OIDCError as exc:
        log.warning("%s sign-in could not start: %s", provider_id, exc)
        return _to_login("failed")
    attempt = {
        "provider": provider.id,
        "state": random_token(),
        "nonce": random_token(),
        "code_verifier": oidc.new_code_verifier(),
        "next": safe_next(next_path),
    }
    url = oidc.authorization_url(
        provider, discovery, state=attempt["state"], nonce=attempt["nonce"], code_verifier=attempt["code_verifier"]
    )
    response = _redirect(url)
    set_state_cookie(response, attempt)
    return response


def _name_from(claims: dict) -> str:
    for claim in ("name", "given_name"):
        value = claims.get(claim)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _verified_profile(provider: Provider, code: str, attempt: dict) -> SignInProfile | None:
    """The signed-in account from a checked ID token, or None when the provider hasn't verified the email."""
    discovery = oidc.discover(provider)
    id_token = oidc.exchange_code(provider, discovery, code=code, code_verifier=attempt["code_verifier"])
    claims = oidc.verify_id_token(provider, discovery, id_token, nonce=attempt["nonce"])
    email = claims.get("email")
    if not isinstance(email, str) or "@" not in email:
        raise OIDCError("ID token has no email")
    # Linking by email is only safe for an address the provider has proved the user owns.
    if claims.get("email_verified") not in (True, "true"):
        return None
    picture = claims.get("picture")
    return SignInProfile(
        provider=provider.id,
        subject=str(claims["sub"]),
        email=email,
        name=_name_from(claims),
        avatar_url=picture if isinstance(picture, str) else None,
    )


def _landing(user: User, created: bool, next_path: str | None) -> str:
    """Where a sign-in lands. A new account sees the welcome step first and carries the page it asked for (the
    welcome step goes on there). Without an asked-for page, an employer-only account goes to the Hiring dashboard
    rather than the job seeker's Application Hub, which it can't open."""
    asked = safe_next(next_path)
    explicit = asked != DEFAULT_NEXT
    if created:
        return f"{NEW_USER_LANDING}&{urlencode({'next': asked})}" if explicit else NEW_USER_LANDING
    if not explicit and user.is_recruiter and not user.is_job_seeker:
        return EMPLOYER_HOME
    return asked


def _finish(db: Session, request: Request, profile: SignInProfile, next_path: str) -> RedirectResponse:
    try:
        user, created = sign_in(db, profile)
    except IntegrityError:  # the same account signing in twice at once
        db.rollback()
        log.warning("%s sign-in for %s collided with another sign-in", profile.provider, profile.email)
        return _to_login("failed")
    if not user.is_active:
        return _to_login("inactive")
    response = _redirect(_landing(user, created, next_path))
    start_session(db, user, request, response)
    clear_state_cookie(response)
    return response


@router.get("/{provider_id}/callback", dependencies=[Depends(limit_sso)])
def callback(
    provider_id: str,
    request: Request,
    db: DbSession,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    """Where the provider sends the browser back. Checks the attempt, trades the code, verifies the ID token, then
    signs in the linked account (creating it on first sign-in)."""
    _known_or_404(provider_id)
    provider = get_provider(provider_id)
    if provider is None:
        return _to_login("not_configured")
    attempt = read_state_cookie(request.cookies.get(STATE_COOKIE), provider.id, state)
    next_path = attempt["next"] if attempt else None
    if error:
        log.info("%s sign-in returned error=%r", provider_id, error[:64])
        return _to_login("cancelled" if error == "access_denied" else "failed", next_path)
    if attempt is None or not code:
        log.warning("%s sign-in callback without a matching attempt (missing, expired or wrong state)", provider_id)
        return _to_login("failed")
    if not claim_state(attempt["state"]):
        log.warning("%s sign-in callback replayed an attempt that was already used", provider_id)
        return _to_login("failed")
    try:
        profile = _verified_profile(provider, code, attempt)
    except OIDCError as exc:
        log.warning("%s sign-in failed: %s", provider_id, exc)
        return _to_login("failed", next_path)
    if profile is None:
        return _to_login("unverified_email", next_path)
    return _finish(db, request, profile, next_path)
