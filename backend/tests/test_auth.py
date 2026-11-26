from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, _load, settings
from app.seed import DEMO_PASSWORD
from tests.conftest import login


def jane_id(client, admin_headers) -> int:
    users = client.get("/api/admin/users", headers=admin_headers).json()
    return next(u["id"] for u in users if u["email"] == "j.doe@enterprise.com")


class TestLogin:
    def test_admin_login(self, client):
        response = client.post(
            "/api/auth/login", json={"email": "alex.engineer@example.com", "password": DEMO_PASSWORD}
        )
        assert response.status_code == 200
        assert response.json()["user"]["role"] == "admin"

    def test_email_is_case_insensitive(self, client):
        response = client.post(
            "/api/auth/login", json={"email": "Alex.Engineer@Example.com", "password": DEMO_PASSWORD}
        )
        assert response.status_code == 200

    def test_wrong_password(self, client):
        response = client.post("/api/auth/login", json={"email": "alex.engineer@example.com", "password": "nope"})
        assert response.status_code == 401
        assert response.json()["detail"] == "Incorrect email or password"

    def test_inactive_account_is_rejected(self, client):
        """AC-02."""
        response = client.post("/api/auth/login", json={"email": "j.doe@enterprise.com", "password": DEMO_PASSWORD})
        assert response.status_code == 403
        assert "inactive" in response.json()["detail"]

    def test_passwords_are_not_stored_in_plain_text(self, client, admin_headers):
        from app.db import SessionLocal
        from app.models import find_user_by_email

        with SessionLocal() as db:
            user = find_user_by_email(db, "sarah@cyber.io")
            assert user.password_hash != DEMO_PASSWORD
            assert user.password_hash.startswith("$2")


class TestRegister:
    def test_new_user_is_active_standard_user(self, client):
        """FR-AUTH-03."""
        body = {"name": "New Person", "email": "new@example.com", "password": "longenough1", "target_role": "SRE"}
        response = client.post("/api/auth/register", json=body)
        assert response.status_code == 201
        user = response.json()["user"]
        assert (user["role"], user["is_active"], user["target_role"]) == ("user", True, "SRE")

    def test_duplicate_email(self, client):
        body = {"name": "Dupe", "email": "SARAH@cyber.io", "password": "longenough1"}
        assert client.post("/api/auth/register", json=body).status_code == 409

    def test_short_password_rejected(self, client):
        body = {"name": "Short", "email": "short@example.com", "password": "123"}
        assert client.post("/api/auth/register", json=body).status_code == 422


class TestGuards:
    def test_protected_route_needs_token(self, client):
        assert client.get("/api/audits").status_code == 401

    def test_bad_token(self, client):
        assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401

    def test_standard_user_blocked_from_admin(self, client, user_headers):
        """FR-AUTH-05."""
        assert client.get("/api/admin/users", headers=user_headers).status_code == 403

    def test_activate_then_login_but_still_not_admin(self, client, admin_headers):
        """AC-03."""
        response = client.patch(
            f"/api/admin/users/{jane_id(client, admin_headers)}", json={"is_active": True}, headers=admin_headers
        )
        assert response.json()["is_active"] is True
        jane = login(client, "j.doe@enterprise.com")
        assert client.get("/api/admin/users", headers=jane).status_code == 403

    def test_deactivation_cuts_off_open_sessions(self, client, admin_headers, user_headers):
        users = client.get("/api/admin/users", headers=admin_headers).json()
        sarah = next(u for u in users if u["email"] == "sarah@cyber.io")
        client.patch(f"/api/admin/users/{sarah['id']}", json={"is_active": False}, headers=admin_headers)
        assert client.get("/api/auth/me", headers=user_headers).status_code == 403

    def test_admin_cannot_deactivate_self(self, client, admin_headers):
        me = client.get("/api/auth/me", headers=admin_headers).json()
        response = client.patch(f"/api/admin/users/{me['id']}", json={"is_active": False}, headers=admin_headers)
        assert response.status_code == 400


class TestLongPasswords:
    """bcrypt reads at most 72 bytes; longer passwords must be a clean 422 or 401, never a 500."""

    def register(self, client, password: str):
        return client.post(
            "/api/auth/register", json={"name": "Long", "email": "long@example.com", "password": password}
        )

    def test_72_bytes_is_accepted(self, client):
        assert self.register(client, "a" * 72).status_code == 201
        response = client.post("/api/auth/login", json={"email": "long@example.com", "password": "a" * 72})
        assert response.status_code == 200

    @pytest.mark.parametrize("password", ["a" * 73, "é" * 37])  # 37 accented letters are 74 bytes
    def test_over_72_bytes_is_rejected_on_register(self, client, password):
        response = self.register(client, password)
        assert response.status_code == 422
        assert "at most 72 characters" in response.json()["detail"][0]["msg"]

    def test_over_72_bytes_on_login_is_a_wrong_password(self, client):
        response = client.post("/api/auth/login", json={"email": "alex.engineer@example.com", "password": "a" * 100})
        assert response.status_code == 401
        assert response.json()["detail"] == "Incorrect email or password"


class TestRateLimits:
    def test_login_is_limited_per_ip(self, client):
        wrong = {"email": "alex.engineer@example.com", "password": "nope"}
        for _ in range(settings.login_attempts_per_minute):
            assert client.post("/api/auth/login", json=wrong).status_code == 401
        right = {"email": "alex.engineer@example.com", "password": DEMO_PASSWORD}
        response = client.post("/api/auth/login", json=right)
        assert response.status_code == 429
        assert "Too many sign-in attempts" in response.json()["detail"]
        assert response.headers["Retry-After"] == "60"

    def test_register_is_limited_per_ip(self, client):
        for n in range(settings.registrations_per_hour):
            body = {"name": "Bulk", "email": f"bulk{n}@example.com", "password": "longenough1"}
            assert client.post("/api/auth/register", json=body).status_code == 201
        body = {"name": "Bulk", "email": "one-more@example.com", "password": "longenough1"}
        response = client.post("/api/auth/register", json=body)
        assert response.status_code == 429
        assert "Try again in an hour" in response.json()["detail"]


PRODUCTION_ENVS = ["production", "prod", "staging"]


class TestProductionSettings:
    def prod(self, env: str = "production", **changes) -> Settings:
        return replace(settings, **{"env": env, "seed_demo_data": False, **changes})

    @pytest.mark.parametrize("env", PRODUCTION_ENVS)
    @pytest.mark.parametrize("secret_key", ["", "too-short"])
    def test_refuses_to_start_without_a_strong_secret_key(self, env, secret_key):
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            _load(self.prod(env, secret_key=secret_key))

    @pytest.mark.parametrize("env", PRODUCTION_ENVS)
    def test_refuses_to_start_with_demo_accounts(self, env):
        with pytest.raises(RuntimeError, match="SEED_DEMO_DATA"):
            _load(self.prod(env, seed_demo_data=True))

    def test_any_env_outside_the_dev_list_is_production(self):
        for env in ("dev", "development", "local", "test"):
            assert not replace(settings, env=env).is_production
        for env in PRODUCTION_ENVS:
            assert replace(settings, env=env).is_production

    def test_dev_allows_a_short_key_and_demo_accounts(self):
        dev = replace(settings, env="dev", secret_key="short", seed_demo_data=True)
        assert _load(dev) == dev

    def test_starts_with_a_strong_key(self):
        assert _load(self.prod()).secret_key == settings.secret_key

    def test_dev_falls_back_to_a_random_key(self):
        assert len(_load(replace(settings, secret_key="")).secret_key) >= 32

    @pytest.mark.parametrize("env", PRODUCTION_ENVS)
    def test_docs_are_hidden_in_production(self, env, monkeypatch):
        from app import main

        monkeypatch.setattr(main, "settings", self.prod(env))
        prod_client = TestClient(main.create_app())
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert prod_client.get(path).status_code == 404
        assert prod_client.get("/api/health").status_code == 200

    def test_docs_are_served_in_dev(self, client):
        assert client.get("/openapi.json").status_code == 200

    def test_security_headers(self, client):
        for response in (client.get("/api/health"), client.get("/api/audits")):
            assert response.headers["X-Content-Type-Options"] == "nosniff"
            assert response.headers["X-Frame-Options"] == "DENY"
            assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

    def test_health_reports_demo_mode(self, client, monkeypatch):
        assert client.get("/api/health").json()["demo_mode"] is False
        monkeypatch.setattr("app.main.settings", replace(settings, seed_demo_data=True))
        assert client.get("/api/health").json()["demo_mode"] is True


class TestDemoSeeding:
    def user_count_after_startup(self) -> int:
        from sqlalchemy import func, select

        from app.db import Base, SessionLocal, engine
        from app.main import app
        from app.models import User

        Base.metadata.drop_all(engine)
        with TestClient(app):  # runs the startup lifespan
            pass
        with SessionLocal() as db:
            return db.scalar(select(func.count(User.id)))

    def test_not_seeded_when_off(self):
        assert self.user_count_after_startup() == 0

    def test_seeded_when_enabled(self, monkeypatch):
        monkeypatch.setattr("app.main.settings", replace(settings, seed_demo_data=True))
        assert self.user_count_after_startup() == 3
