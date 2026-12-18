"""Google sign-in (OpenID Connect, authorization code + PKCE) against an in-process fake provider: no network."""

import base64
import hashlib
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from jwt.algorithms import RSAAlgorithm
from sqlalchemy import func, select

from app import app_settings
from app.config import _load, settings
from app.db import SessionLocal
from app.main import app
from app.models import Audit, Role, User, UserIdentity, find_user_by_email
from app.seed import DEMO_ADMIN_EMAIL
from app.sessions import SESSION_COOKIE
from app.sso import oidc
from app.sso.oidc import OIDCError
from app.sso.state import STATE_AUDIENCE, STATE_COOKIE

DISCOVERY_URL = "https://idp.test/.well-known/openid-configuration"
ISSUER = "https://idp.test"
AUTHORIZE = "https://idp.test/authorize"
TOKEN = "https://idp.test/token"
JWKS = "https://idp.test/jwks"
CLIENT_ID = "test-client.apps.example"
REDIRECT_URI = "http://localhost:5173/api/auth/google/callback"
SETTINGS_MODULES = ("app.sso.providers", "app.sso.state", "app.sso.accounts", "app.routers.sso")


def _rsa_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def signing_key() -> rsa.RSAPrivateKey:
    return _rsa_key()


class FakeIdP:
    """Discovery, JWKS and the token endpoint of an OpenID provider, answered in process."""

    def __init__(self, key: rsa.RSAPrivateKey) -> None:
        self.key = key
        self.token_key = key  # the key ID tokens are signed with; swap it to forge a signature
        self.kid = "key-1"
        self.token_kid = "key-1"
        self.nonce = ""
        self.claims: dict = {}  # overrides for the next ID token; a None value removes the claim
        self.token_requests: list[dict] = []
        self.jwks_fetches = 0
        self.fail_token = False

    def fetch_json(self, url: str) -> dict:
        if url == DISCOVERY_URL:
            return {"issuer": ISSUER, "authorization_endpoint": AUTHORIZE, "token_endpoint": TOKEN, "jwks_uri": JWKS}
        if url == JWKS:
            self.jwks_fetches += 1
            jwk = RSAAlgorithm.to_jwk(self.key.public_key(), as_dict=True)
            return {"keys": [{**jwk, "kid": self.kid, "alg": "RS256", "use": "sig"}]}
        raise OIDCError(f"unexpected GET {url}")

    def post_form(self, url: str, data: dict) -> dict:
        assert url == TOKEN
        self.token_requests.append(data)
        if self.fail_token:
            raise OIDCError("POST token returned 400 invalid_grant")
        return {"access_token": "access", "id_token": self.id_token(), "token_type": "Bearer"}

    def id_token(self) -> str:
        now = int(time.time())
        claims = {
            "iss": ISSUER,
            "aud": CLIENT_ID,
            "sub": "google-sub-1",
            "email": "new.person@gmail.com",
            "email_verified": True,
            "name": "New Person",
            "picture": "https://lh3.googleusercontent.com/a/photo",
            "nonce": self.nonce,
            "iat": now,
            "exp": now + 3600,
            **self.claims,
        }
        claims = {name: value for name, value in claims.items() if value is not None}
        return jwt.encode(claims, self.token_key, algorithm="RS256", headers={"kid": self.token_kid})


def configure(monkeypatch, **changes) -> None:
    patched = replace(settings, **changes)
    for module in SETTINGS_MODULES:
        monkeypatch.setattr(f"{module}.settings", patched)


@pytest.fixture
def idp(client: TestClient, monkeypatch, signing_key) -> FakeIdP:
    fake = FakeIdP(signing_key)
    configure(
        monkeypatch,
        google_client_id=CLIENT_ID,
        google_client_secret="test-secret",
        google_discovery_url=DISCOVERY_URL,
        public_base_url="http://localhost:5173",
        admin_emails=[],
    )
    monkeypatch.setattr(oidc, "fetch_json", fake.fetch_json)
    monkeypatch.setattr(oidc, "post_form", fake.post_form)
    oidc.clear_cache()
    yield fake
    oidc.clear_cache()


def start(client: TestClient, idp: FakeIdP, next_path: str | None = None) -> dict[str, str]:
    """GET /login; returns the authorization request's query parameters."""
    params = {"next": next_path} if next_path is not None else {}
    response = client.get("/api/auth/google/login", params=params, follow_redirects=False)
    assert response.status_code == 302, response.text
    location = urlsplit(response.headers["location"])
    assert f"{location.scheme}://{location.netloc}{location.path}" == AUTHORIZE
    query = {name: values[0] for name, values in parse_qs(location.query).items()}
    idp.nonce = query["nonce"]
    return query


def finish(client: TestClient, query: dict[str, str], **params):
    return client.get(
        "/api/auth/google/callback",
        params={"code": "auth-code", "state": query["state"], **params},
        follow_redirects=False,
    )


def sign_in(client: TestClient, idp: FakeIdP, next_path: str | None = None, **claims):
    idp.claims = claims
    return finish(client, start(client, idp, next_path))


def state_cookie(client: TestClient) -> dict:
    return jwt.decode(client.cookies[STATE_COOKIE], settings.secret_key, algorithms=["HS256"], audience=STATE_AUDIENCE)


def assert_refused(response, error: str) -> None:
    assert response.status_code == 302
    assert response.headers["location"] == f"/login?error={error}"
    assert SESSION_COOKIE not in response.cookies


def count(model) -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(model))


class TestProviders:
    def test_lists_nothing_when_google_is_not_configured(self, client, monkeypatch):
        configure(monkeypatch, google_client_id="", google_client_secret="")
        assert client.get("/api/auth/providers").json() == {"providers": [], "dev_login": False}

    def test_needs_both_client_id_and_secret(self, client, monkeypatch):
        configure(monkeypatch, google_client_id="id-only", google_client_secret="")
        assert client.get("/api/auth/providers").json()["providers"] == []

    def test_lists_google_when_configured(self, client, idp):
        body = client.get("/api/auth/providers").json()
        assert body["providers"] == [{"id": "google", "name": "Google", "login_url": "/api/auth/google/login"}]

    def test_unknown_provider_is_404(self, client, idp):
        assert client.get("/api/auth/myspace/login", follow_redirects=False).status_code == 404
        assert client.get("/api/auth/myspace/callback", follow_redirects=False).status_code == 404

    def test_unconfigured_provider_says_so(self, client, monkeypatch):
        configure(monkeypatch, google_client_id="", google_client_secret="")
        response = client.get("/api/auth/google/login", follow_redirects=False)
        assert response.headers["location"] == "/login?error=not_configured"


class TestLoginRedirect:
    def test_sends_an_authorization_code_request_with_pkce(self, client, idp):
        query = start(client, idp)
        assert query["response_type"] == "code"
        assert query["client_id"] == CLIENT_ID
        assert query["redirect_uri"] == REDIRECT_URI
        assert query["scope"] == "openid email profile"
        assert query["code_challenge_method"] == "S256"
        assert query["prompt"] == "select_account"
        assert len(query["state"]) >= 32 and len(query["nonce"]) >= 32

        attempt = state_cookie(client)
        assert attempt["state"] == query["state"] and attempt["nonce"] == query["nonce"]
        assert attempt["provider"] == "google" and attempt["next"] == "/dashboard"
        digest = hashlib.sha256(attempt["code_verifier"].encode()).digest()
        assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == query["code_challenge"]

        # The token request sends the same verifier, so the challenge it answers is the one we sent.
        assert finish(client, query).status_code == 302
        sent = idp.token_requests[-1]
        assert sent["code_verifier"] == attempt["code_verifier"]
        assert sent["code"] == "auth-code" and sent["grant_type"] == "authorization_code"
        assert sent["redirect_uri"] == REDIRECT_URI
        assert sent["client_id"] == CLIENT_ID and sent["client_secret"] == "test-secret"

    def test_state_cookie_is_short_lived_httponly_and_scoped(self, client, idp):
        response = client.get("/api/auth/google/login", follow_redirects=False)
        cookie = response.headers["set-cookie"]
        assert cookie.startswith(f"{STATE_COOKIE}=")
        for part in ("HttpOnly", "Path=/api/auth", "SameSite=lax", "Max-Age=600"):
            assert part in cookie
        assert response.headers["cache-control"] == "no-store"

    def test_every_attempt_gets_fresh_state_and_nonce(self, client, idp):
        first, second = start(client, idp), start(client, idp)
        assert first["state"] != second["state"] and first["nonce"] != second["nonce"]

    @pytest.mark.parametrize(
        ("next_path", "kept"),
        [
            ("/audits/3?tab=bridge", "/audits/3?tab=bridge"),
            ("//evil.com", "/dashboard"),
            ("//evil.com/dashboard", "/dashboard"),
            ("https://evil.com", "/dashboard"),
            ("/\\evil.com", "/dashboard"),
            ("javascript:alert(1)", "/dashboard"),
            ("dashboard", "/dashboard"),
            ("/ok\r\nSet-Cookie: x=1", "/dashboard"),
            ("", "/dashboard"),
        ],
    )
    def test_next_must_be_a_same_site_path(self, client, idp, next_path, kept):
        start(client, idp, next_path)
        assert state_cookie(client)["next"] == kept

    def test_discovery_failure_is_reported_as_failed(self, client, idp, monkeypatch):
        def down(url):
            raise OIDCError(f"GET {url} failed: timed out")

        monkeypatch.setattr(oidc, "fetch_json", down)
        response = client.get("/api/auth/google/login", follow_redirects=False)
        assert response.headers["location"] == "/login?error=failed"


class TestCallback:
    def test_first_sign_in_creates_an_account_with_a_trial(self, client, idp):
        before = datetime.now(UTC)
        response = sign_in(client, idp, "/audits/1")
        assert response.status_code == 302
        # New accounts land on the welcome step, which then goes on to the page they asked for.
        assert response.headers["location"] == "/profile?welcome=1&next=%2Faudits%2F1"
        assert response.cookies.get(SESSION_COOKIE)
        assert f'{STATE_COOKIE}=""' in "; ".join(response.headers.get_list("set-cookie"))

        with SessionLocal() as db:
            user = find_user_by_email(db, "new.person@gmail.com")
            assert user is not None
            assert user.name == "New Person"
            assert user.avatar_url == "https://lh3.googleusercontent.com/a/photo"
            assert user.role == Role.USER and user.is_active and user.is_member is False
            trial = timedelta(days=int(app_settings.get(db, "trial_days")))
            assert before + trial <= user.expiry_date <= datetime.now(UTC) + trial
            [identity] = user.identities
            assert (identity.provider, identity.subject, identity.email) == ("google", "google-sub-1", user.email)

        me = client.get("/api/auth/me")
        assert me.status_code == 200 and me.json()["email"] == "new.person@gmail.com"

    def test_name_falls_back_to_given_name_then_email(self, client, idp):
        sign_in(client, idp, name=None, given_name="Given")
        sign_in(client, idp, sub="sub-2", email="nobody@gmail.com", name=None, picture=None)
        with SessionLocal() as db:
            assert find_user_by_email(db, "new.person@gmail.com").name == "Given"
            assert find_user_by_email(db, "nobody@gmail.com").name == "nobody"
            assert find_user_by_email(db, "nobody@gmail.com").avatar_url is None

    def test_links_an_existing_account_by_verified_email(self, client, idp):
        with SessionLocal() as db:
            admin = find_user_by_email(db, DEMO_ADMIN_EMAIL)
            audits = db.scalar(select(func.count()).where(Audit.owner_id == admin.id))
            admin_id, admin_name = admin.id, admin.name
        assert audits > 0
        users = count(User)

        response = sign_in(client, idp, "/audits/1", email=DEMO_ADMIN_EMAIL.upper(), name="Google Display Name")
        assert response.headers["location"] == "/audits/1"
        assert count(User) == users
        with SessionLocal() as db:
            admin = db.get(User, admin_id)
            assert admin.is_admin and admin.name == admin_name  # the name the user chose is kept
            assert admin.avatar_url == "https://lh3.googleusercontent.com/a/photo"
            assert db.scalar(select(func.count()).where(Audit.owner_id == admin_id)) == audits
            assert [identity.provider for identity in admin.identities] == ["google"]
        assert client.get("/api/auth/me").json()["email"] == DEMO_ADMIN_EMAIL

    def test_returning_user_is_found_by_subject_even_after_an_email_change(self, client, idp):
        sign_in(client, idp)
        response = sign_in(client, idp, "/triage", email="renamed@gmail.com", picture="https://example.com/new.png")
        assert response.headers["location"] == "/triage"
        assert count(UserIdentity) == 1
        with SessionLocal() as db:
            [identity] = db.scalars(select(UserIdentity))
            assert identity.email == "renamed@gmail.com"
            assert identity.user.email == "new.person@gmail.com"
            assert identity.user.avatar_url == "https://example.com/new.png"

    @pytest.mark.parametrize("verified", [False, "false", None])
    def test_refuses_an_unverified_email(self, client, idp, verified):
        users = count(User)
        assert_refused(sign_in(client, idp, email=DEMO_ADMIN_EMAIL, email_verified=verified), "unverified_email")
        assert count(User) == users and count(UserIdentity) == 0

    def test_refuses_a_token_without_an_email(self, client, idp):
        assert_refused(sign_in(client, idp, email=None), "failed")

    def test_refuses_an_inactive_account(self, client, idp):
        assert_refused(sign_in(client, idp, email="j.doe@enterprise.com"), "inactive")

    def test_cancelled_at_the_consent_screen(self, client, idp):
        start(client, idp)
        response = client.get("/api/auth/google/callback", params={"error": "access_denied"}, follow_redirects=False)
        assert_refused(response, "cancelled")
        assert idp.token_requests == []

    def test_a_failed_sign_in_keeps_where_the_user_was_going(self, client, idp):
        query = start(client, idp, "/tech-search")
        params = {"error": "access_denied", "state": query["state"]}  # providers send the state back on errors too
        response = client.get("/api/auth/google/callback", params=params, follow_redirects=False)
        assert response.headers["location"] == "/login?error=cancelled&next=%2Ftech-search"

    def test_other_provider_errors_are_failed(self, client, idp):
        response = client.get("/api/auth/google/callback", params={"error": "server_error"}, follow_redirects=False)
        assert_refused(response, "failed")

    def test_token_endpoint_failure(self, client, idp):
        idp.fail_token = True
        assert_refused(sign_in(client, idp), "failed")


class TestLanding:
    """Where a sign-in lands when no page was asked for: the account's own side."""

    def make_employer_only(self, email: str = "sarah@cyber.io") -> None:
        with SessionLocal() as db:
            user = find_user_by_email(db, email)
            user.recruiter_enabled, user.job_seeker_enabled = True, False
            db.commit()

    def test_employer_only_account_lands_on_the_hiring_dashboard(self, client, idp):
        self.make_employer_only()
        assert sign_in(client, idp, email="sarah@cyber.io").headers["location"] == "/hiring"

    def test_employer_only_account_still_goes_where_it_asked(self, client, idp):
        self.make_employer_only()
        assert (
            sign_in(client, idp, "/hire/candidates", email="sarah@cyber.io").headers["location"] == "/hire/candidates"
        )

    def test_job_seeker_lands_on_the_application_hub(self, client, idp):
        assert sign_in(client, idp, email="sarah@cyber.io").headers["location"] == "/dashboard"

    def test_new_account_without_a_next_gets_the_plain_welcome(self, client, idp):
        assert sign_in(client, idp).headers["location"] == "/profile?welcome=1"


class TestStateCheck:
    def test_an_attempt_can_be_used_once(self, client, idp):
        """Replaying a captured attempt cookie with its callback URL is refused, even by a provider that would accept
        the same code twice."""
        query = start(client, idp)
        cookie = client.cookies[STATE_COOKIE]
        assert finish(client, query).headers["location"] == "/profile?welcome=1"
        client.cookies.clear()
        client.cookies.set(STATE_COOKIE, cookie, path="/api/auth")
        assert_refused(finish(client, query), "failed")

    def test_refuses_a_different_state(self, client, idp):
        query = start(client, idp)
        assert_refused(finish(client, {**query, "state": "forged"}), "failed")
        assert idp.token_requests == []

    def test_refuses_without_the_cookie(self, client, idp):
        query = start(client, idp)
        client.cookies.clear()
        assert_refused(finish(client, query), "failed")
        assert idp.token_requests == []

    def test_refuses_a_missing_code(self, client, idp):
        query = start(client, idp)
        response = client.get("/api/auth/google/callback", params={"state": query["state"]}, follow_redirects=False)
        assert_refused(response, "failed")

    @pytest.mark.parametrize("problem", ["none", "expired", "other_key", "other_audience", "other_provider"])
    def test_refuses_a_forged_or_stale_cookie(self, client, idp, problem):
        query = start(client, idp)
        attempt = state_cookie(client)
        key, audience = settings.secret_key, STATE_AUDIENCE
        if problem == "expired":
            attempt["exp"] = int(time.time()) - 1
        elif problem == "other_key":
            key = "a-different-secret-key-of-enough-length"
        elif problem == "other_audience":
            audience = "techparity:session"
        elif problem == "other_provider":
            attempt["provider"] = "microsoft"
        forged = jwt.encode({**attempt, "aud": audience}, key, algorithm="HS256")
        client.cookies.clear()
        response = client.get(
            "/api/auth/google/callback",
            params={"code": "auth-code", "state": query["state"]},
            headers={"Cookie": f"{STATE_COOKIE}={forged}"},
            follow_redirects=False,
        )
        if problem == "none":  # control: the same cookie, re-signed unchanged, is accepted
            assert response.headers["location"] == "/profile?welcome=1"
            return
        assert_refused(response, "failed")
        assert idp.token_requests == []


class TestIdTokenChecks:
    @pytest.mark.parametrize(
        "claims",
        [
            {"aud": "someone-else.apps.example"},
            {"iss": "https://evil.test"},
            {"nonce": "replayed-nonce"},
            {"nonce": None},
            {"exp": int(time.time()) - 3600, "iat": int(time.time()) - 7200},
            {"iat": int(time.time()) + 3600},
            {"sub": None},
            {"aud": [CLIENT_ID, "other-client"]},  # several audiences and no azp naming us
        ],
        ids=["wrong-aud", "wrong-iss", "wrong-nonce", "no-nonce", "expired", "future-iat", "no-sub", "multi-aud"],
    )
    def test_refuses_a_bad_claim(self, client, idp, claims):
        assert_refused(sign_in(client, idp, **claims), "failed")
        assert count(UserIdentity) == 0

    def test_accepts_several_audiences_when_azp_is_us(self, client, idp):
        response = sign_in(client, idp, aud=[CLIENT_ID, "other-client"], azp=CLIENT_ID)
        assert response.headers["location"] == "/profile?welcome=1"

    def test_accepts_googles_bare_issuer(self, client, idp):
        response = sign_in(client, idp, iss="accounts.google.com")
        assert response.headers["location"] == "/profile?welcome=1"

    def test_refuses_a_bad_signature(self, client, idp):
        idp.token_key = _rsa_key()
        assert_refused(sign_in(client, idp), "failed")

    def test_refuses_an_hs256_token(self, client, idp, monkeypatch):
        def hs256_token() -> str:
            return jwt.encode(
                {"iss": ISSUER, "aud": CLIENT_ID, "nonce": idp.nonce},
                "an-hmac-secret-long-enough-for-sha256!!",
                algorithm="HS256",
            )

        monkeypatch.setattr(idp, "id_token", hs256_token)
        assert_refused(sign_in(client, idp), "failed")

    def test_unknown_key_refetches_the_key_set_once(self, client, idp):
        assert sign_in(client, idp).status_code == 302
        assert idp.jwks_fetches == 1  # cached after the first sign-in

        idp.token_kid = "key-2"
        assert_refused(sign_in(client, idp, sub="sub-2", email="b@gmail.com"), "failed")
        assert idp.jwks_fetches == 2

        idp.kid = "key-2"  # the provider rotated: the refetch finds the new key
        response = sign_in(client, idp, sub="sub-3", email="c@gmail.com")
        assert response.headers["location"] == "/profile?welcome=1"
        assert idp.jwks_fetches == 3


GOOGLE = {"google_client_id": CLIENT_ID, "google_client_secret": "s", "google_discovery_url": DISCOVERY_URL}


class TestAdminEmails:
    def test_new_account_with_an_admin_email_becomes_admin(self, client, idp, monkeypatch):
        configure(
            monkeypatch,
            google_client_id=CLIENT_ID,
            google_client_secret="s",
            google_discovery_url=DISCOVERY_URL,
            admin_emails=["new.person@gmail.com"],
        )
        sign_in(client, idp)
        with SessionLocal() as db:
            assert find_user_by_email(db, "new.person@gmail.com").is_admin

    def test_an_address_added_after_the_account_was_made_counts_at_the_next_sign_in(self, client, idp, monkeypatch):
        configure(
            monkeypatch,
            google_client_id=CLIENT_ID,
            google_client_secret="s",
            google_discovery_url=DISCOVERY_URL,
            admin_emails=[],
        )
        sign_in(client, idp, email="sarah@cyber.io")
        with SessionLocal() as db:
            assert not find_user_by_email(db, "sarah@cyber.io").is_admin
        configure(
            monkeypatch,
            google_client_id=CLIENT_ID,
            google_client_secret="s",
            google_discovery_url=DISCOVERY_URL,
            admin_emails=["sarah@cyber.io"],
        )
        sign_in(client, idp, email="sarah@cyber.io")
        with SessionLocal() as db:
            assert find_user_by_email(db, "sarah@cyber.io").is_admin

    def test_a_demotion_sticks_once_the_address_is_out_of_admin_emails(self, client, idp, monkeypatch):
        configure(
            monkeypatch,
            google_client_id=CLIENT_ID,
            google_client_secret="s",
            google_discovery_url=DISCOVERY_URL,
            admin_emails=["sarah@cyber.io"],
        )
        sign_in(client, idp, email="sarah@cyber.io")
        with SessionLocal() as db:
            sarah = find_user_by_email(db, "sarah@cyber.io")
            assert sarah.is_admin  # existing account, first link
            sarah.role = Role.USER  # an admin demotes her, and her address comes out of ADMIN_EMAILS
            db.commit()
        configure(
            monkeypatch,
            google_client_id=CLIENT_ID,
            google_client_secret="s",
            google_discovery_url=DISCOVERY_URL,
            admin_emails=[],
        )
        sign_in(client, idp, email="sarah@cyber.io")
        with SessionLocal() as db:
            assert not find_user_by_email(db, "sarah@cyber.io").is_admin

    def test_startup_no_longer_promotes(self, client, monkeypatch):
        configure(monkeypatch, admin_emails=["sarah@cyber.io"])
        with TestClient(app):  # runs the startup lifespan
            pass
        with SessionLocal() as db:
            assert not find_user_by_email(db, "sarah@cyber.io").is_admin


class TestDevLogin:
    def test_off_by_default(self, client):
        response = client.post("/api/auth/dev/login", json={"email": "qa@example.test"})
        assert response.status_code == 404
        assert count(UserIdentity) == 0

    def test_signs_in_when_enabled_in_dev(self, client, monkeypatch):
        configure(monkeypatch, dev_login=True, env="dev")
        assert client.get("/api/auth/providers").json()["dev_login"] is True
        response = client.post("/api/auth/dev/login", json={"email": "QA@Example.test", "name": "QA Bot"})
        assert response.status_code == 200
        assert response.json() == {"created": True}  # a new account: the frontend shows the welcome step
        assert response.cookies.get(SESSION_COOKIE)
        me = client.get("/api/auth/me").json()
        assert me["email"] == "qa@example.test" and me["name"] == "QA Bot"
        again = client.post("/api/auth/dev/login", json={"email": "qa@example.test"})
        assert again.status_code == 200 and again.json() == {"created": False}

    def test_links_seeded_accounts_and_refuses_inactive(self, client, monkeypatch):
        configure(monkeypatch, dev_login=True, env="dev")
        seeded = client.post("/api/auth/dev/login", json={"email": DEMO_ADMIN_EMAIL})
        assert seeded.status_code == 200 and seeded.json() == {"created": False}
        assert client.get("/api/auth/me").json()["role"] == "admin"
        assert client.post("/api/auth/dev/login", json={"email": "j.doe@enterprise.com"}).status_code == 403

    def test_never_in_production_even_if_switched_on(self, client, monkeypatch):
        configure(monkeypatch, dev_login=True, env="production")
        assert client.post("/api/auth/dev/login", json={"email": "qa@example.test"}).status_code == 404

    def test_rejects_a_malformed_email(self, client, monkeypatch):
        configure(monkeypatch, dev_login=True, env="dev")
        assert client.post("/api/auth/dev/login", json={"email": "not-an-email"}).status_code == 422


class TestProductionConfig:
    def prod(self, **changes):
        base = {
            "env": "production",
            "secret_key": "x" * 40,
            "seed_demo_data": False,
            "dev_login": False,
            "google_discovery_url": "",
            "public_base_url": "https://app.techparity.example",
        }
        return replace(settings, **{**base, **changes})

    def test_a_clean_production_config_starts(self):
        assert _load(self.prod()).public_base_url == "https://app.techparity.example"

    def test_refuses_dev_login(self):
        with pytest.raises(RuntimeError, match="DEV_LOGIN"):
            _load(self.prod(dev_login=True))

    def test_refuses_a_discovery_override(self):
        with pytest.raises(RuntimeError, match="GOOGLE_DISCOVERY_URL"):
            _load(self.prod(google_discovery_url="http://127.0.0.1:9000/.well-known/openid-configuration"))

    def test_needs_an_https_public_base_url(self):
        with pytest.raises(RuntimeError, match="PUBLIC_BASE_URL"):
            _load(self.prod(public_base_url="http://localhost:5173"))

    def test_dev_allows_all_of_them(self):
        dev = replace(
            settings, env="dev", dev_login=True, google_discovery_url=DISCOVERY_URL, public_base_url="http://x"
        )
        assert _load(dev) == dev

    def test_redirect_uri_follows_public_base_url(self, monkeypatch):
        from app.sso.providers import get_provider

        configure(monkeypatch, google_client_id="id", google_client_secret="s", public_base_url="https://tp.example")
        assert get_provider("google").redirect_uri == "https://tp.example/api/auth/google/callback"

    def test_google_discovery_is_googles_unless_overridden(self, monkeypatch):
        from app.sso.providers import get_provider

        configure(monkeypatch, google_client_id="id", google_client_secret="s", google_discovery_url="")
        assert get_provider("google").discovery_url == "https://accounts.google.com/.well-known/openid-configuration"
        configure(monkeypatch, google_client_id="id", google_client_secret="s", google_discovery_url=DISCOVERY_URL)
        assert get_provider("google").discovery_url == DISCOVERY_URL


class TestHttp:
    """fetch_json and post_form over real HTTP (a local server), since the tests above replace them."""

    @pytest.fixture
    def server(self):
        import json
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer

        received: list[bytes] = []

        class Handler(BaseHTTPRequestHandler):
            def _send(self, status: int, body: object) -> None:
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self._send(200, {"issuer": "x"} if self.path == "/ok" else ["not", "an", "object"])

            def do_POST(self):
                received.append(self.rfile.read(int(self.headers["Content-Length"])))
                self._send(400, {"error": "invalid_grant", "error_description": "Bad code", "echo": "secret"})

            def log_message(self, *_):
                pass

        httpd = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        yield f"http://127.0.0.1:{httpd.server_port}", received
        httpd.shutdown()

    def test_fetch_json(self, server):
        base, _ = server
        assert oidc.fetch_json(f"{base}/ok") == {"issuer": "x"}
        with pytest.raises(OIDCError, match="not a JSON object"):
            oidc.fetch_json(f"{base}/list")

    def test_post_form_sends_a_form_and_reports_only_the_oauth_error(self, server):
        base, received = server
        with pytest.raises(OIDCError) as raised:
            oidc.post_form(f"{base}/token", {"code": "the-code", "client_secret": "s3cret"})
        assert received == [b"code=the-code&client_secret=s3cret"]
        message = str(raised.value)
        assert "400 invalid_grant Bad code" in message
        assert "the-code" not in message and "s3cret" not in message and "echo" not in message

    def test_unreachable_provider(self):
        with pytest.raises(OIDCError, match="failed"):
            oidc.fetch_json("http://127.0.0.1:9/unreachable")
