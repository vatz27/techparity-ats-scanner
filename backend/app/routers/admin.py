"""User management and settings, for administrators only.

Admins have full access to every account and, through the audits routes, to every user's audits.
"""

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select

from app import app_settings, employer_access
from app.db import DbSession
from app.models import Audit, Role, User, find_user_by_email, has_identity, list_audits, list_users
from app.schemas import AdminUserCreate, AdminUserIn, AdminUserOut, AuditSummary, SettingsIn
from app.security import AdminUser
from app.services import audit_summary
from app.sessions import revoke_user_sessions

router = APIRouter(prefix="/api/admin", tags=["admin"])

NO_SIDE = "Choose For job seekers, For employers, or both"


def _check_sides(is_admin: bool, is_job_seeker: bool, is_recruiter: bool) -> None:
    """Every account uses Skora as a job seeker, an employer or both. Admins are always both."""
    if not is_admin and not is_job_seeker and not is_recruiter:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=NO_SIDE)


def _get_user(db: DbSession, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


def _with_audit_stats(db: DbSession, users: list[User]) -> list[AdminUserOut]:
    stats = {
        owner: (count, last)
        for owner, count, last in db.execute(
            select(Audit.owner_id, func.count(Audit.id), func.max(Audit.updated_at)).group_by(Audit.owner_id)
        )
    }
    out = []
    for user in users:
        count, last = stats.get(user.id, (0, None))
        row = AdminUserOut.model_validate(user)
        out.append(AdminUserOut.model_validate({**row.model_dump(), "audit_count": count, "last_audit_at": last}))
    return out


@router.get("/users", response_model=list[AdminUserOut])
def users(_: AdminUser, db: DbSession) -> list[AdminUserOut]:
    return _with_audit_stats(db, list_users(db))


def _name_from_email(email: str) -> str:
    """An invited account's name until the person changes it: the part before the @, or the whole email if that
    is shorter than a name may be."""
    local = email.split("@")[0]
    return (local if len(local) >= 2 else email)[:120]


def _change_email(db: DbSession, user: User, new_email: str) -> None:
    email = new_email.strip().lower()
    if email == user.email:
        return
    other = find_user_by_email(db, email)
    if other is not None and other.id != user.id:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Another account already uses this email")
    if has_identity(db, user.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="This account is already linked to a Google sign-in, so its email can't be changed. The email "
            "follows the Google account",
        )
    user.email = email


@router.post("/users", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED)
def create_user(body: AdminUserCreate, _: AdminUser, db: DbSession) -> AdminUserOut:
    """An admin invites someone by email. No password: when they sign in with Google, the verified Google email
    links them to this account."""
    email = body.email.strip().lower()
    _check_sides(body.is_admin, body.is_job_seeker, body.is_recruiter)
    if find_user_by_email(db, email):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="An account with this email already exists")
    user = User(
        name=body.name or _name_from_email(email),
        email=email,
        role=Role.ADMIN if body.is_admin else Role.USER,
        is_active=body.is_active,
        is_member=body.is_member,
        recruiter_enabled=body.is_recruiter,
        job_seeker_enabled=body.is_job_seeker,
        expiry_date=body.expiry_date or app_settings.trial_end(db),
        target_role=body.target_role or None,
        phone_country_code=body.phone_country_code if body.phone else None,
        phone=body.phone or None,
    )
    db.add(user)
    db.commit()
    return _with_audit_stats(db, [user])[0]


@router.get("/users/{user_id}", response_model=AdminUserOut)
def show_user(user_id: int, _: AdminUser, db: DbSession) -> AdminUserOut:
    return _with_audit_stats(db, [_get_user(db, user_id)])[0]


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(user_id: int, body: AdminUserIn, admin: AdminUser, db: DbSession) -> AdminUserOut:
    user = _get_user(db, user_id)
    changes = body.model_dump(exclude_unset=True)
    if user.id == admin.id and (changes.get("is_active") is False or changes.get("is_admin") is False):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail="You can't deactivate your own account or remove your own admin role"
        )
    if changes.get("email"):
        _change_email(db, user, changes["email"])
    if changes.get("is_admin") is not None:
        user.role = Role.ADMIN if changes["is_admin"] else Role.USER
    for field in ("name", "is_active", "is_member"):
        if changes.get(field) is not None:
            setattr(user, field, changes[field])
    if "expiry_date" in changes:  # null clears it: no end date
        user.expiry_date = changes["expiry_date"]
    if changes.get("is_recruiter") is not None:
        user.recruiter_enabled = changes["is_recruiter"]
        if user.recruiter_enabled:  # turning employer access on settles an open request
            user.employer_requested_at = None
    if changes.get("is_job_seeker") is not None:
        user.job_seeker_enabled = changes["is_job_seeker"]
    # An open employer request counts as the employer side: the account is waiting for it.
    if (
        not user.is_admin
        and not user.job_seeker_enabled
        and not user.recruiter_enabled
        and not user.employer_requested_at
    ):
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=NO_SIDE)
    if "target_role" in changes:
        user.target_role = changes["target_role"] or None
    if "phone" in changes or "phone_country_code" in changes:
        phone = changes.get("phone", user.phone) or None
        code = changes.get("phone_country_code", user.phone_country_code)
        if phone and not code:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a country code for the number")
        user.phone, user.phone_country_code = phone, (code if phone else None)
    db.commit()
    if changes.get("is_active") is False:
        revoke_user_sessions(db, user.id)  # signed out everywhere, not just refused on the next request
    return _with_audit_stats(db, [user])[0]


@router.post("/users/{user_id}/employer-request/approve", response_model=AdminUserOut)
def approve_employer(user_id: int, _: AdminUser, db: DbSession) -> AdminUserOut:
    """Approves an open employer access request: the account becomes an employer (employer side only)."""
    user = _get_user(db, user_id)
    employer_access.approve(db, user)
    return _with_audit_stats(db, [user])[0]


@router.post("/users/{user_id}/employer-request/decline", response_model=AdminUserOut)
def decline_employer(user_id: int, _: AdminUser, db: DbSession) -> AdminUserOut:
    """Declines an open employer access request: the account is a job seeker again and may ask again."""
    user = _get_user(db, user_id)
    employer_access.decline(db, user)
    return _with_audit_stats(db, [user])[0]


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, _: AdminUser, db: DbSession) -> Response:
    """Deletes the account and all its audits. Admin accounts can't be deleted: remove the admin role first."""
    user = _get_user(db, user_id)
    if user.is_admin:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Admin accounts can't be deleted")
    revoke_user_sessions(db, user.id)
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/users/{user_id}/audits", response_model=list[AuditSummary])
def user_audits(user_id: int, _: AdminUser, db: DbSession) -> list[AuditSummary]:
    """One user's dashboard, as an admin sees it."""
    return [audit_summary(audit) for audit in list_audits(db, _get_user(db, user_id).id)]


@router.get("/settings")
def get_settings(_: AdminUser, db: DbSession) -> dict:
    return app_settings.get_all(db)


@router.put("/settings")
def put_settings(body: SettingsIn, _: AdminUser, db: DbSession) -> dict:
    return app_settings.update(db, body.model_dump())
