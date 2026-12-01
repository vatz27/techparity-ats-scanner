"""Admin-editable settings (the Settings screen).

Each setting has a default here; a row in app_settings overrides it. To add a setting, add it to DEFAULTS and to
SettingsIn in schemas.py; the Settings screen lists whatever the API returns.
"""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AppSetting, utcnow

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
