"""Employer access requests. A user asks for the employer side (sign-up's "I'm hiring", or the employer page); each
ADMIN_EMAILS address is emailed a link to the user's page in User management, where an admin approves or declines.

A job seeker and an employer are separate accounts: asking switches the account to the employer side (it loses the
job-seeker pages, and waits on the employer pages until approval); a declined request makes it a job seeker again.

The request is saved before any email goes out, and a failed email doesn't fail it: User management lists open
requests either way."""

import logging

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.models import User, utcnow
from app.studio import mailer

log = logging.getLogger(__name__)


def _notice(user: User) -> tuple[str, str]:
    review = f"{settings.public_base_url}/admin/users/{user.id}"
    subject = f"Skora: {user.name} asked for employer access"
    body = (
        f"{user.name} ({user.email}) asked for employer access on Skora.\n\n"
        f"Company: {user.employer_company or 'not given'}\n\n"
        f"Approve or decline it here (sign in as an administrator):\n{review}\n\n"
        "Until an administrator approves, this account can't open the Hiring dashboard, Talent Match or the "
        "candidate pool.\n"
    )
    return subject, body


def _notify_admins(user: User) -> None:
    if not settings.admin_emails:
        log.warning("Employer access request from %s, but ADMIN_EMAILS is empty, so nobody was emailed", user.email)
        return
    subject, body = _notice(user)
    for address in settings.admin_emails:
        try:
            mailer.send_mail(address, subject, body, reply_to=user.email)
        except mailer.MailError:
            log.warning("Employer access request from %s: the email to %s failed", user.email, address)


def request_access(db: Session, user: User, company: str) -> User:
    """Opens a request, or updates the company on an open one (no second email). Employers can't ask again."""
    if user.is_recruiter:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Your account already has employer access")
    already_open = user.employer_requested_at is not None
    user.employer_company = company
    user.job_seeker_enabled = False
    if not already_open:
        user.employer_requested_at = utcnow()
    db.commit()
    if not already_open:
        _notify_admins(user)
    return user


def approve(db: Session, user: User) -> None:
    if user.employer_requested_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This account has no open employer access request")
    user.recruiter_enabled = True
    user.job_seeker_enabled = False
    user.employer_requested_at = None
    db.commit()


def decline(db: Session, user: User) -> None:
    if user.employer_requested_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This account has no open employer access request")
    user.employer_requested_at = None
    user.job_seeker_enabled = True
    db.commit()
