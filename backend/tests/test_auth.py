from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.config import Settings, _load, settings
from app.db import SessionLocal
from app.models import User, UserSession, find_user_by_email
from app.sessions import SESSION_COOKIE
from tests.conftest import build_schema, headers_for


def user_id(client, admin_headers, email: str) -> int:
    users = client.get("/api/admin/users", headers=admin_headers).json()
    return next(u["id"] for u in users if u["email"] == email)


def session_count(email: str) -> int:
    with SessionLocal() as db:
        user = find_user_by_email(db, email)
        return db.scalar(select(func.count(UserSession.id)).where(UserSession.user_id == user.id))


class TestNoPasswords:
    @pytest.mark.parametrize("path", ["/api/auth/login", "/api/auth/register"])
    def test_password_sign_in_and_sign_up_are_gone(self, client, path):
        body = {"name": "Someone", "email": "alex.engineer@example.com", "password": "password123"}
        assert client.post(path, json=body).status_code in (404, 405)

    def test_no_password_column_is_left(self):
        assert "password_hash" not in User.__table__.columns

    def test_nothing_password_like_is_returned(self, client, user_headers):
        me = client.get("/api/auth/me", headers=user_headers).json()
        assert not [key for key in me if "password" in key or "token" in key]
        assert "avatar_url" in me


class TestMe:
    def test_returns_the_signed_in_user(self, client, user_headers, admin_headers):
        assert client.get("/api/auth/me", headers=user_headers).json()["email"] == "sarah@cyber.io"
        assert client.get("/api/auth/me", headers=admin_headers).json()["role"] == "admin"

    def test_needs_a_session(self, client):
        assert client.get("/api/auth/me").status_code == 401
        assert client.get("/api/auth/me", headers={"Cookie": f"{SESSION_COOKIE}=junk"}).status_code == 401

    def test_user_cannot_change_own_email_or_access(self, client, user_headers):
        body = {"name": "Sarah C", "email": "someone.else@example.com", "is_admin": True, "is_member": True}
        response = client.put("/api/auth/me", json=body, headers=user_headers)
        assert response.status_code == 200
        me = response.json()
        assert me["name"] == "Sarah C"
        assert me["email"] == "sarah@cyber.io"
        assert not me["is_admin"] and not me["is_member"]


class TestLogout:
    def test_ends_the_session_and_clears_the_cookie(self, client, user_headers):
        assert session_count("sarah@cyber.io") == 1
        response = client.post("/api/auth/logout", headers=user_headers)
        assert response.status_code == 204
        cookie = response.headers["set-cookie"]
        assert cookie.startswith(f"{SESSION_COOKIE}=") and "Max-Age=0" in cookie
        assert session_count("sarah@cyber.io") == 0
        assert client.get("/api/auth/me", headers=user_headers).status_code == 401

    def test_only_this_browser_is_signed_out(self, client, user_headers):
        other_browser = headers_for("sarah@cyber.io")
        client.post("/api/auth/logout", headers=user_headers)
        assert client.get("/api/auth/me", headers=other_browser).status_code == 200

    def test_signed_out_already_is_fine(self, client):
        assert client.post("/api/auth/logout").status_code == 204


class TestPlans:
    def test_public_and_follows_the_settings(self, client, monkeypatch):
        monkeypatch.setattr("app.routers.auth.settings", replace(settings, admin_emails=[]))
        plans = client.get("/api/auth/plans").json()
        assert plans == {
            "trial_days": 7,
            "currency": "USD",
            "monthly_price": 9.0,
            "yearly_price": 90.0,
            "payments_enabled": False,
            "admin_contact": None,
        }

    def test_names_the_first_admin_email_as_the_contact(self, client, monkeypatch):
        admins = ["owner@techparity.io", "second@techparity.io"]
        monkeypatch.setattr("app.routers.auth.settings", replace(settings, admin_emails=admins))
        assert client.get("/api/auth/plans").json()["admin_contact"] == "owner@techparity.io"


class TestGuards:
    def test_protected_route_needs_a_session(self, client):
        assert client.get("/api/audits").status_code == 401

    def test_standard_user_blocked_from_admin(self, client, user_headers):
        """FR-AUTH-05."""
        assert client.get("/api/admin/users", headers=user_headers).status_code == 403

    def test_inactive_account_is_refused(self, client):
        """AC-02."""
        response = client.get("/api/auth/me", headers=headers_for("j.doe@enterprise.com"))
        assert response.status_code == 403
        assert "inactive" in response.json()["detail"]

    def test_activate_then_sign_in_but_still_not_admin(self, client, admin_headers):
        """AC-03."""
        jane_id = user_id(client, admin_headers, "j.doe@enterprise.com")
        response = client.patch(f"/api/admin/users/{jane_id}", json={"is_active": True}, headers=admin_headers)
        assert response.json()["is_active"] is True
        jane = headers_for("j.doe@enterprise.com")
        assert client.get("/api/auth/me", headers=jane).status_code == 200
        assert client.get("/api/admin/users", headers=jane).status_code == 403

    def test_deactivation_signs_the_user_out_everywhere(self, client, admin_headers, user_headers):
        second_browser = headers_for("sarah@cyber.io")
        sarah_id = user_id(client, admin_headers, "sarah@cyber.io")
        client.patch(f"/api/admin/users/{sarah_id}", json={"is_active": False}, headers=admin_headers)
        assert session_count("sarah@cyber.io") == 0
        for headers in (user_headers, second_browser):
            assert client.get("/api/auth/me", headers=headers).status_code == 401
        # Reactivating doesn't bring the old sessions back: they sign in again.
        client.patch(f"/api/admin/users/{sarah_id}", json={"is_active": True}, headers=admin_headers)
        assert client.get("/api/auth/me", headers=user_headers).status_code == 401

    def test_admin_cannot_deactivate_self(self, client, admin_headers):
        me = client.get("/api/auth/me", headers=admin_headers).json()
        response = client.patch(f"/api/admin/users/{me['id']}", json={"is_active": False}, headers=admin_headers)
        assert response.status_code == 400


PRODUCTION_ENVS = ["production", "prod", "staging"]


class TestProductionSettings:
    def prod(self, env: str = "production", **changes) -> Settings:
        """A valid production config, with `changes` on top."""
        base = {"env": env, "seed_demo_data": False, "public_base_url": "https://techparity.example.com"}
        return replace(settings, **{**base, **changes})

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

        from app.db import SessionLocal
        from app.main import app

        build_schema()
        with TestClient(app):  # runs the startup lifespan
            pass
        with SessionLocal() as db:
            return db.scalar(select(func.count(User.id)))

    def test_not_seeded_when_off(self):
        assert self.user_count_after_startup() == 0

    def test_seeded_when_enabled(self, monkeypatch):
        monkeypatch.setattr("app.main.settings", replace(settings, seed_demo_data=True))
        assert self.user_count_after_startup() == 3


class TestDatabaseUrl:
    def test_hosted_postgres_urls_use_the_installed_driver(self):
        from app.config import _driver_url

        assert _driver_url("postgres://u:p@ep-x.neon.tech/db?sslmode=require") == (
            "postgresql+psycopg://u:p@ep-x.neon.tech/db?sslmode=require"
        )
        assert _driver_url("postgresql://u@h/db") == "postgresql+psycopg://u@h/db"
        assert _driver_url("postgresql+psycopg://u@h/db") == "postgresql+psycopg://u@h/db"
        assert _driver_url("sqlite:///./techparity.db") == "sqlite:///./techparity.db"
