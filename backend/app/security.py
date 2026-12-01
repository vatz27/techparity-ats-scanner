from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status

from app.db import DbSession
from app.models import User
from app.sessions import SESSION_COOKIE, session_user


def current_user(db: DbSession, session_token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> User:
    user = session_user(db, session_token)
    if user is None:
        # Missing, unknown and expired sessions look the same, so a token can't be probed.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Sign in to continue")
    # Checked on every request, so deactivating an account cuts off sessions that are already open.
    if not user.is_active:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="This account is inactive. Ask an administrator to reactivate it"
        )
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Administrator access required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def require_recruiter(user: CurrentUser) -> User:
    """Talent Match (employer side): recruiters, and admins, who count as recruiters."""
    if not user.is_recruiter:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="Talent Match is for recruiter accounts. Ask an administrator for access"
        )
    return user


RecruiterUser = Annotated[User, Depends(require_recruiter)]


def require_job_seeker(user: CurrentUser) -> User:
    """Job-seeker side (Application Hub, Resume builder, job search): job seekers, and admins."""
    if not user.is_job_seeker:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="This is for job seeker accounts. Ask an administrator for access"
        )
    return user


SeekerUser = Annotated[User, Depends(require_job_seeker)]


def require_employer(user: CurrentUser) -> User:
    """Employer side (Hiring dashboard, job openings): recruiters, and admins."""
    if not user.is_recruiter:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="This is for employer accounts. Ask an administrator for access"
        )
    return user


EmployerUser = Annotated[User, Depends(require_employer)]
