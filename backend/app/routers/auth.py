from fastapi import APIRouter, Depends, HTTPException, status

from app import app_settings
from app.db import DbSession
from app.limits import limit_login, limit_register
from app.models import Role, User, find_user_by_email
from app.schemas import LoginIn, PlansOut, ProfileIn, RegisterIn, SessionOut, UserOut
from app.security import CurrentUser, create_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _session(user: User) -> SessionOut:
    return SessionOut(token=create_token(user), user=UserOut.model_validate(user))


@router.post("/login", response_model=SessionOut, dependencies=[Depends(limit_login)])
def login(body: LoginIn, db: DbSession) -> SessionOut:
    user = find_user_by_email(db, body.email)
    # One message for unknown email and wrong password, so accounts can't be enumerated.
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="This account is inactive. Ask an administrator to reactivate it"
        )
    return _session(user)


@router.post(
    "/register",
    response_model=SessionOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_register)],
)
def register(body: RegisterIn, db: DbSession) -> SessionOut:
    """A new account is active, not an admin, not a member, with a free trial of the configured length."""
    email = body.email.strip().lower()
    if find_user_by_email(db, email):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="An account with this email already exists")
    user = User(
        name=body.name,
        email=email,
        password_hash=hash_password(body.password),
        role=Role.USER,
        is_active=True,
        is_member=False,
        expiry_date=app_settings.trial_end(db),
        target_role=body.target_role or None,
        phone_country_code=body.phone_country_code if body.phone else None,
        phone=body.phone or None,
    )
    db.add(user)
    db.commit()
    return _session(user)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


@router.put("/me", response_model=UserOut)
def update_me(body: ProfileIn, user: CurrentUser, db: DbSession) -> User:
    """Any user's own details. Access (active, admin, member, expiry) is changed by an admin only."""
    user.name = body.name
    user.target_role = body.target_role or None
    user.phone = body.phone or None
    user.phone_country_code = body.phone_country_code if body.phone else None
    db.commit()
    return user


@router.get("/plans", response_model=PlansOut)
def plans(db: DbSession) -> PlansOut:
    """Membership plans for the home and profile pages. Public: shown before sign-up too."""
    values = app_settings.get_all(db)
    return PlansOut(
        trial_days=int(values["trial_days"]),
        currency=str(values["membership_currency"]),
        monthly_price=float(values["membership_monthly_price"]),
        yearly_price=float(values["membership_yearly_price"]),
    )
