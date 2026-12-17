"""The signed-in user's own account. Signing in is Google only (see app/routers/sso.py); there are no passwords."""

from fastapi import APIRouter, Request, Response, status

from app import app_settings, employer_access
from app.config import settings
from app.db import DbSession
from app.models import User
from app.schemas import EmployerRequestIn, PlansOut, ProfileIn, UserOut
from app.security import CurrentUser
from app.sessions import end_session

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


@router.put("/me", response_model=UserOut)
def update_me(body: ProfileIn, user: CurrentUser, db: DbSession) -> User:
    """Any user's own details. The email comes from Google; access (active, admin, member, expiry) is admin-only."""
    user.name = body.name
    user.target_role = body.target_role or None
    user.phone = body.phone or None
    user.phone_country_code = body.phone_country_code if body.phone else None
    db.commit()
    return user


@router.post("/me/employer-request", response_model=UserOut)
def request_employer_access(body: EmployerRequestIn, user: CurrentUser, db: DbSession) -> User:
    """Asks an administrator for the employer side. The admins in ADMIN_EMAILS are emailed; an admin approves or
    declines it in User management. Asking again while a request is open only updates the company."""
    return employer_access.request_access(db, user, body.company)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, db: DbSession) -> Response:
    """Signs this browser out: its session is deleted and the cookie cleared. Safe to call when already signed out."""
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    end_session(db, request, response)
    return response


@router.get("/plans", response_model=PlansOut)
def plans(db: DbSession) -> PlansOut:
    """Membership plans for the home and profile pages. Public: shown before sign-in too."""
    values = app_settings.get_all(db)
    return PlansOut(
        trial_days=int(values["trial_days"]),
        currency=str(values["membership_currency"]),
        monthly_price=float(values["membership_monthly_price"]),
        yearly_price=float(values["membership_yearly_price"]),
        admin_contact=settings.admin_emails[0] if settings.admin_emails else None,
    )
