import pytest
from fastapi.testclient import TestClient

from app.db import Base, SessionLocal, engine
from app.main import app
from app.models import User, find_user_by_email
from app.seed import DEMO_ADMIN_EMAIL, seed_if_empty
from app.sessions import SESSION_COOKIE, create_session_token

DEMO_USER_EMAIL = "sarah@cyber.io"


@pytest.fixture
def client() -> TestClient:
    from app.limits import reset_all
    from app.sso.state import reset_used_states

    reset_all()  # rate limits and quotas are per process, so every test starts with fresh counters
    reset_used_states()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_if_empty(db)
    return TestClient(app)


def headers_for(user: User | str) -> dict:
    """Request headers signed in as this user (a User or an email), via a fresh session row: no login flow."""
    with SessionLocal() as db:
        found = find_user_by_email(db, user) if isinstance(user, str) else db.get(User, user.id)
        assert found is not None, f"no such user: {user}"
        return {"Cookie": f"{SESSION_COOKIE}={create_session_token(db, found)}"}


@pytest.fixture
def admin_headers(client: TestClient) -> dict:
    """The seeded admin, Alex Mercer."""
    return headers_for(DEMO_ADMIN_EMAIL)


@pytest.fixture
def user_headers(client: TestClient) -> dict:
    """The seeded active regular user, Sarah Chen."""
    return headers_for(DEMO_USER_EMAIL)
