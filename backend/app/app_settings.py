"""Admin-editable settings (the Settings screen) and account housekeeping at startup.

Each setting has a default here; a row in app_settings overrides it. To add a setting, add it to DEFAULTS and to
SettingsIn in schemas.py; the Settings screen lists whatever the API returns.
"""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy import update as sql_update
from sqlalchemy.orm import Session

from app.models import AppSetting, User, utcnow

DEFAULTS: dict[str, object] = {
    # Free trial length for new accounts: ExpiryDate = registration date + this many days.
    "trial_days": 7,
    # Shown on the membership plans; payment is not wired up yet, so nothing is charged.
    "membership_monthly_price": 9.0,
    "membership_yearly_price": 90.0,
    "membership_currency": "USD",
}


def get_all(db: Session) -> dict[str, object]:
    stored = {row.key: row.value for row in db.scalars(select(AppSetting))}
    return {key: stored.get(key, default) for key, default in DEFAULTS.items()}


def get(db: Session, key: str) -> object:
    row = db.get(AppSetting, key)
    return DEFAULTS[key] if row is None else row.value


def update(db: Session, values: dict[str, object]) -> dict[str, object]:
    for key, value in values.items():
        if key not in DEFAULTS:
            continue
        row = db.get(AppSetting, key)
        if row is None:
            db.add(AppSetting(key=key, value=value))
        else:
            row.value = value
    db.commit()
    return get_all(db)


def trial_end(db: Session):
    return utcnow() + timedelta(days=int(get(db, "trial_days")))


# Internal marker row, not a setting: not in DEFAULTS, so the Settings screen never lists or changes it.
EXPIRY_BACKFILL_KEY = "internal.expiry_backfilled"


def bootstrap_accounts(db: Session) -> None:
    """At startup: give accounts made before trials existed an expiry date (their registration date + the trial
    length), so every non-member account follows the same rule, and mark accounts made before the
    job-seeker/employer sides existed as job seekers.

    ADMIN_EMAILS is not applied here: an account becomes an admin the first time it signs in with a provider that
    verified that email (app/sso/accounts.py), so nobody gets admin by holding the address unverified, and an
    admin's later demotion sticks across restarts."""
    # Once per database: after that, an empty expiry is an admin's "no end date" choice and must stay empty.
    if db.get(AppSetting, EXPIRY_BACKFILL_KEY) is None:
        days = int(get(db, "trial_days"))
        for user in db.scalars(select(User).where(User.expiry_date.is_(None))):
            user.expiry_date = user.created_at + timedelta(days=days)
        db.add(AppSetting(key=EXPIRY_BACKFILL_KEY, value=True))
    for user in db.scalars(select(User).where(User.is_member.is_(None))):
        user.is_member = False
    # Accounts made before the two sides existed keep the job-seeker side they always had.
    for user in db.scalars(select(User).where(User.job_seeker_flag.is_(None))):
        user.job_seeker_flag = True
    # Sign-in is Google only, so no password hash is kept from before.
    db.execute(sql_update(User).where(User.password_hash != "").values(password_hash=""))
    db.commit()
