import hashlib
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from fastapi import Request, Response
from sqlalchemy import func, select

from app import main, sessions
from app.config import settings
from app.db import SessionLocal
from app.models import User, UserSession, find_user_by_email
from app.sessions import (
    SESSION_COOKIE,
    create_session_token,
    end_session,
    revoke_user_sessions,
    session_user,
    start_session,
)
from tests.conftest import DEMO_USER_EMAIL, headers_for

ME = "/api/auth/me"


def _request(cookie: str | None = None) -> Request:
    headers = [(b"user-agent", b"pytest-browser")]
    if cookie:
        headers.append((b"cookie", f"{SESSION_COOKIE}={cookie}".encode()))
    return Request({"type": "http", "method": "POST", "path": "/", "headers": headers, "client": ("203.0.113.7", 1)})


def _set_cookie(response: Response) -> str:
    return response.headers["set-cookie"].lower()


def _sessions_of(db, user_id: int) -> int:
    return db.scalar(select(func.count()).select_from(UserSession).where(UserSession.user_id == user_id))


def _sarah(db) -> User:
    return find_user_by_email(db, DEMO_USER_EMAIL)


class TestStartSession:
    def test_sets_an_httponly_lax_cookie_without_secure_in_dev(self, client):
        response = Response()
        with SessionLocal() as db:
            token = start_session(db, _sarah(db), _request(), response)
        cookie = _set_cookie(response)
        assert cookie.startswith(f"{SESSION_COOKIE}={token.lower()}")
        assert "httponly" in cookie
        assert "samesite=lax" in cookie
        assert "path=/" in cookie
        assert f"max-age={settings.session_ttl_hours * 3600}" in cookie
        assert "secure" not in cookie

    def test_cookie_is_secure_in_production(self, client, monkeypatch):
        monkeypatch.setattr(sessions, "settings", replace(settings, env="production"))
        response = Response()
        with SessionLocal() as db:
            start_session(db, _sarah(db), _request(), response)
        assert "secure" in _set_cookie(response)

    def test_stores_the_token_hash_and_request_details_never_the_raw_token(self, client):
        with SessionLocal() as db:
            token = start_session(db, _sarah(db), _request(), Response())
            row = db.scalar(select(UserSession))
        assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert row.token_hash != token
        assert row.user_agent == "pytest-browser"
        assert row.ip == "203.0.113.7"

    def test_the_cookie_signs_the_user_in(self, client):
        with SessionLocal() as db:
            token = start_session(db, _sarah(db), _request(), Response())
        response = client.get(ME, headers={"Cookie": f"{SESSION_COOKIE}={token}"})
        assert response.status_code == 200
        assert response.json()["email"] == DEMO_USER_EMAIL


class TestCurrentUser:
    def test_no_cookie_is_401(self, client):
        response = client.get(ME)
        assert response.status_code == 401
        assert response.json()["detail"] == "Sign in to continue"

    def test_unknown_token_is_401(self, client):
        assert client.get(ME, headers={"Cookie": f"{SESSION_COOKIE}=junk"}).status_code == 401

    def test_bearer_tokens_are_no_longer_accepted(self, client):
        assert client.get(ME, headers={"Authorization": "Bearer anything"}).status_code == 401

    def test_expired_session_is_401_and_the_row_is_deleted(self, client, user_headers):
        with SessionLocal() as db:
            row = db.scalar(select(UserSession))
            row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            db.commit()
        response = client.get(ME, headers=user_headers)
        assert response.status_code == 401
        assert response.json()["detail"] == "Sign in to continue"
        with SessionLocal() as db:
            assert db.scalar(select(func.count()).select_from(UserSession)) == 0

    def test_inactive_user_is_403(self, client):
        response = client.get(ME, headers=headers_for("j.doe@enterprise.com"))
        assert response.status_code == 403
        assert "inactive" in response.json()["detail"]

    def test_admin_and_user_fixtures_are_the_seeded_accounts(self, client, admin_headers, user_headers):
        admin = client.get(ME, headers=admin_headers).json()
        user = client.get(ME, headers=user_headers).json()
        assert admin["email"] == "alex.engineer@example.com"
        assert user["email"] == DEMO_USER_EMAIL
        assert client.get("/api/admin/users", headers=user_headers).status_code == 403


class TestSessionUser:
    def test_last_seen_is_refreshed_only_after_the_interval(self, client):
        with SessionLocal() as db:
            token = create_session_token(db, _sarah(db))
            row = db.scalar(select(UserSession))
            stale = datetime.now(UTC) - timedelta(minutes=10)
            recent = datetime.now(UTC) - timedelta(minutes=1)
            row.last_seen_at = recent
            db.commit()
            assert session_user(db, token).email == DEMO_USER_EMAIL
            db.refresh(row)
            assert row.last_seen_at.replace(tzinfo=UTC) == recent
            row.last_seen_at = stale
            db.commit()
            session_user(db, token)
            db.refresh(row)
            assert row.last_seen_at.replace(tzinfo=UTC) > stale + timedelta(minutes=9)

    def test_empty_token_is_none(self, client):
        with SessionLocal() as db:
            assert session_user(db, None) is None
            assert session_user(db, "") is None


class TestEndSession:
    def test_deletes_the_row_and_clears_the_cookie(self, client):
        with SessionLocal() as db:
            sarah = _sarah(db)
            token = create_session_token(db, sarah)
            other = create_session_token(db, sarah)
            response = Response()
            end_session(db, _request(token), response)
            assert _sessions_of(db, sarah.id) == 1  # only this browser is signed out
        cookie = _set_cookie(response)
        assert cookie.startswith(f'{SESSION_COOKIE}=""') or cookie.startswith(f"{SESSION_COOKIE}=;")
        assert "max-age=0" in cookie
        assert client.get(ME, headers={"Cookie": f"{SESSION_COOKIE}={token}"}).status_code == 401
        assert client.get(ME, headers={"Cookie": f"{SESSION_COOKIE}={other}"}).status_code == 200

    def test_without_a_cookie_it_only_clears_the_cookie(self, client):
        response = Response()
        with SessionLocal() as db:
            end_session(db, _request(), response)
        assert "max-age=0" in _set_cookie(response)


class TestRevoke:
    def test_revoke_user_sessions_signs_out_everywhere_for_that_user_only(self, client, admin_headers):
        with SessionLocal() as db:
            sarah = _sarah(db)
            tokens = [create_session_token(db, sarah) for _ in range(2)]
            revoke_user_sessions(db, sarah.id)
            assert _sessions_of(db, sarah.id) == 0
        for token in tokens:
            assert client.get(ME, headers={"Cookie": f"{SESSION_COOKIE}={token}"}).status_code == 401
        assert client.get(ME, headers=admin_headers).status_code == 200

    def test_deleting_a_user_deletes_their_sessions(self, client, user_headers):
        with SessionLocal() as db:
            sarah = _sarah(db)
            db.delete(sarah)
            db.commit()
            assert db.scalar(select(func.count()).select_from(UserSession)) == 0


class TestOriginCheck:
    def test_foreign_origin_on_a_post_is_refused(self, client, user_headers):
        response = client.post("/api/audits", json={}, headers={**user_headers, "Origin": "https://evil.example"})
        assert response.status_code == 403
        assert response.json()["detail"] == "Cross-site request refused"

    def test_listed_origin_passes(self, client, user_headers):
        origin = settings.cors_origins[0]
        response = client.post("/api/audits", json={}, headers={**user_headers, "Origin": origin})
        assert response.status_code != 403

    def test_no_origin_passes(self, client, user_headers):
        assert client.post("/api/audits", json={}, headers=user_headers).status_code != 403

    def test_safe_methods_are_not_checked(self, client, user_headers):
        assert client.get(ME, headers={**user_headers, "Origin": "https://evil.example"}).status_code == 200

    def test_public_base_url_origin_passes(self, client, user_headers, monkeypatch):
        fake = SimpleNamespace(cors_origins=[], public_base_url="https://app.example.com/some/path")
        monkeypatch.setattr(main, "settings", fake)
        allowed = client.post("/api/audits", json={}, headers={**user_headers, "Origin": "https://app.example.com"})
        refused = client.put(ME, json={}, headers={**user_headers, "Origin": "http://localhost:5173"})
        assert allowed.status_code != 403
        assert refused.status_code == 403
