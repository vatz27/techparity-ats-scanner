import pytest
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient

from app.db import ALEMBIC_INI, Base, SessionLocal, engine
from app.main import app
from app.models import User, find_user_by_email
from app.seed import DEMO_ADMIN_EMAIL, seed_if_empty
from app.sessions import SESSION_COOKIE, create_session_token

DEMO_USER_EMAIL = "sarah@cyber.io"
MIGRATIONS = ScriptDirectory.from_config(Config(str(ALEMBIC_INI)))


def build_schema() -> None:
    """An empty test database at the newest migration. create_all is much faster than running every migration, and
    tests/test_migrations.py checks that the migrations build exactly these tables."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        MigrationContext.configure(conn).stamp(MIGRATIONS, "head")


@pytest.fixture(autouse=True, scope="session")
def _no_claude_writing():
    """Resume writing help never calls Claude in tests, whatever key a local .env holds; a test that wants the
    Claude path patches app.studio.ai.settings itself."""
    from dataclasses import replace

    from app.studio import ai

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(ai, "settings", replace(ai.settings, anthropic_key_set=False))
        yield


@pytest.fixture
def client() -> TestClient:
    from app.limits import reset_all
    from app.sso.state import reset_used_states

    reset_all()  # rate limits and quotas are per process, so every test starts with fresh counters
    reset_used_states()
    build_schema()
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
