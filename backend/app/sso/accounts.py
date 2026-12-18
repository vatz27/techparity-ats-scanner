"""Finds or creates the user for a provider sign-in, linking existing accounts by verified email."""

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app import app_settings
from app.config import settings
from app.models import Role, User, UserIdentity, find_identity, find_user_by_email, utcnow

log = logging.getLogger(__name__)

NAME_MAX = 120
AVATAR_MAX = 512
SUBJECT_MAX = 255
EMAIL_MAX = 255


@dataclass(frozen=True)
class SignInProfile:
    """What a provider vouched for. Only build one from an email the provider marked verified."""

    provider: str
    subject: str
    email: str
    name: str = ""
    avatar_url: str | None = None


def _display_name(profile: SignInProfile) -> str:
    return (profile.name.strip() or profile.email.split("@")[0])[:NAME_MAX]


def _usable_avatar(url: str | None) -> str | None:
    # A cut-off URL is a broken image, so a too-long one is dropped rather than truncated.
    if url and url.startswith(("https://", "http://")) and len(url) <= AVATAR_MAX:
        return url
    return None


def _new_user(db: Session, profile: SignInProfile) -> User:
    """Active, not an admin, not a member, with a free trial of the configured length."""
    user = User(
        name=_display_name(profile),
        email=profile.email,
        role=Role.USER,
        is_active=True,
        is_member=False,
        expiry_date=app_settings.trial_end(db),
    )
    db.add(user)
    return user


def _promote(user: User, profile: SignInProfile) -> None:
    """ADMIN_EMAILS is checked at every verified sign-in, so an address added after the account was made still counts.
    To take admin away from one of these addresses, take it out of ADMIN_EMAILS first."""
    if profile.email in settings.admin_emails and user.role != Role.ADMIN:
        user.role = Role.ADMIN
        log.info("Made %s an administrator at %s sign-in (ADMIN_EMAILS)", profile.email, profile.provider)


def _link(db: Session, user: User, profile: SignInProfile) -> UserIdentity:
    identity = UserIdentity(user=user, provider=profile.provider, subject=profile.subject, email=profile.email)
    db.add(identity)
    return identity


def sign_in(db: Session, profile: SignInProfile) -> tuple[User, bool]:
    """The user for this provider account and whether it was just created. Commits.

    Matching order: the provider's stable subject id, then an existing account with the same (verified) email,
    else a new account. The user's own name is never overwritten; the picture follows the provider.
    """
    profile = SignInProfile(
        provider=profile.provider,
        subject=profile.subject[:SUBJECT_MAX],
        email=profile.email.strip().lower()[:EMAIL_MAX],
        name=profile.name,
        avatar_url=profile.avatar_url,
    )
    identity = find_identity(db, profile.provider, profile.subject)
    created = False
    if identity is not None:
        user = identity.user
    else:
        user = find_user_by_email(db, profile.email)
        created = user is None
        if user is None:
            user = _new_user(db, profile)
        identity = _link(db, user, profile)
    _promote(user, profile)
    identity.email = profile.email
    identity.last_login_at = utcnow()
    if not user.name:
        user.name = _display_name(profile)
    avatar = _usable_avatar(profile.avatar_url)
    if avatar:
        user.avatar_url = avatar
    db.commit()
    return user, created
