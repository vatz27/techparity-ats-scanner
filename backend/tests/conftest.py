import pytest
from fastapi.testclient import TestClient

from app.db import Base, SessionLocal, engine
from app.main import app
from app.seed import DEMO_ADMIN_EMAIL, DEMO_PASSWORD, seed_if_empty


@pytest.fixture
def client() -> TestClient:
    from app.limits import reset_all

    reset_all()  # rate limits and quotas are per process, so every test starts with fresh counters
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_if_empty(db)
    return TestClient(app)


def login(client: TestClient, email: str, password: str = DEMO_PASSWORD) -> dict:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture
def admin_headers(client: TestClient) -> dict:
    return login(client, DEMO_ADMIN_EMAIL)


@pytest.fixture
def user_headers(client: TestClient) -> dict:
    return login(client, "sarah@cyber.io")
