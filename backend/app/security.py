from datetime import UTC, datetime, timedelta
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings
from app.db import DbSession
from app.models import User

ALGORITHM = "HS256"
# bcrypt only reads the first 72 bytes of a password and bcrypt 5 raises ValueError past that.
MAX_PASSWORD_BYTES = 72
_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=settings.bcrypt_rounds)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        return False  # it can't have been registered, so it is simply wrong
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_token(user: User) -> str:
    now = datetime.now(UTC)
    payload = {"sub": str(user.id), "iat": now, "exp": now + timedelta(minutes=settings.token_ttl_minutes)}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def current_user(creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)], db: DbSession) -> User:
    if creds is None:
        raise _unauthorized("Sign in to continue")
    try:
        payload = jwt.decode(creds.credentials, settings.secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError as exc:
        raise _unauthorized("Your session has expired. Sign in again") from exc
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise _unauthorized("Account not found")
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
