"""Accounts: profiles, admin invitations and user management, settings, trial expiry, the help chatbot."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app import app_settings
from app.db import SessionLocal
from app.models import User, UserIdentity, UserSession, find_user_by_email
from app.seed import RESUME_V1, SAMPLE_JD
from tests.conftest import headers_for


def invite(client, admin_headers, email="new@example.com", **extra) -> dict:
    response = client.post("/api/admin/users", json={"email": email, **extra}, headers=admin_headers)
    assert response.status_code == 201, response.text
    return response.json()


def users_by_name(client, admin_headers) -> dict:
    return {u["name"]: u for u in client.get("/api/admin/users", headers=admin_headers).json()}


def scan(client, headers):
    body = {"title": "Lead", "jd_text": SAMPLE_JD, "resume_text": RESUME_V1}
    return client.post("/api/audits", json=body, headers=headers)


class TestProfile:
    def test_user_updates_own_details(self, client, user_headers):
        body = {"name": "Sarah C", "target_role": "CISO", "phone_country_code": "+65", "phone": "8123 4567"}
        me = client.put("/api/auth/me", json=body, headers=user_headers).json()
        assert (me["name"], me["target_role"], me["phone"]) == ("Sarah C", "CISO", "8123 4567")

    def test_user_cannot_change_own_access(self, client, user_headers):
        body = {"name": "Sarah", "is_admin": True, "is_member": True, "is_active": True}
        me = client.put("/api/auth/me", json=body, headers=user_headers).json()
        assert not me["is_admin"] and not me["is_member"]

    def test_number_needs_a_country_code_and_a_valid_shape(self, client, user_headers):
        bad_numbers = [
            {"phone": "98765"},
            {"phone_country_code": "91", "phone": "98765"},
            {"phone_country_code": "+91", "phone": "abc"},
        ]
        for bad in bad_numbers:
            assert client.put("/api/auth/me", json={"name": "Sarah", **bad}, headers=user_headers).status_code == 422


class TestAdminInvite:
    def test_invite_by_email_with_first_sign_in_defaults(self, client, admin_headers):
        user = invite(client, admin_headers, "Added.Person@Example.com")
        assert user["email"] == "added.person@example.com"
        assert user["name"] == "added.person"  # until they change it, or Google fills it in
        assert user["is_active"] and not user["is_admin"] and not user["is_member"] and user["access"] == "trial"
        expires = datetime.fromisoformat(user["expiry_date"])
        assert timedelta(days=6, hours=23) < expires - datetime.now(UTC) <= timedelta(days=7)

    def test_no_password_is_taken_or_kept(self, client, admin_headers):
        invite(client, admin_headers, name="Added Person", password="ignored-now")
        with SessionLocal() as db:
            user = find_user_by_email(db, "new@example.com")
            assert (user.name, user.password_hash) == ("Added Person", "")
            assert not db.scalar(select(func.count(UserSession.id)).where(UserSession.user_id == user.id))

    def test_trial_length_follows_the_setting(self, client, admin_headers):
        current = client.get("/api/admin/settings", headers=admin_headers).json()
        client.put("/api/admin/settings", json={**current, "trial_days": 14}, headers=admin_headers)
        expires = datetime.fromisoformat(invite(client, admin_headers)["expiry_date"])
        assert expires - datetime.now(UTC) > timedelta(days=13)

    def test_admin_sets_access_and_details_when_inviting(self, client, admin_headers):
        body = {"is_admin": True, "is_member": True, "phone_country_code": "+91", "phone": "98765 43210"}
        user = invite(client, admin_headers, **body)
        assert user["is_admin"] and user["is_member"] and user["role"] == "admin" and user["phone"] == "98765 43210"
        assert invite(client, admin_headers, "nophone@example.com")["phone"] is None

    def test_invite_needs_a_unique_valid_email_and_an_admin(self, client, admin_headers, user_headers):
        body = {"email": "new@example.com"}
        assert client.post("/api/admin/users", json=body, headers=user_headers).status_code == 403
        taken = {"email": "SARAH@cyber.io"}
        assert client.post("/api/admin/users", json=taken, headers=admin_headers).status_code == 409
        for bad in ({"email": "not-an-email"}, {}, {"email": "x@example.com", "phone": "98765"}):
            assert client.post("/api/admin/users", json=bad, headers=admin_headers).status_code == 422

    def test_invited_account_works_once_signed_in(self, client, admin_headers):
        invite(client, admin_headers)
        headers = headers_for("new@example.com")
        assert client.get("/api/auth/me", headers=headers).json()["email"] == "new@example.com"
        assert scan(client, headers).status_code == 201


class TestAdminUserManagement:
    def test_admin_edits_every_field(self, client, admin_headers):
        sarah = users_by_name(client, admin_headers)["Sarah Chen"]
        expiry = (datetime.now(UTC) + timedelta(days=30)).isoformat()
        body = {
            "name": "Sarah Chen",
            "is_member": True,
            "is_admin": True,
            "expiry_date": expiry,
            "phone_country_code": "+1",
            "phone": "555 0100",
        }
        updated = client.patch(f"/api/admin/users/{sarah['id']}", json=body, headers=admin_headers).json()
        assert updated["is_member"] and updated["is_admin"] and updated["role"] == "admin"
        assert updated["phone"] == "555 0100"

    def test_email_must_stay_unique(self, client, admin_headers):
        sarah = users_by_name(client, admin_headers)["Sarah Chen"]
        response = client.patch(
            f"/api/admin/users/{sarah['id']}", json={"email": "alex.engineer@example.com"}, headers=admin_headers
        )
        assert response.status_code == 409

    def test_email_of_an_unlinked_invite_can_be_corrected(self, client, admin_headers):
        user = invite(client, admin_headers, "typo@exmaple.com")
        response = client.patch(
            f"/api/admin/users/{user['id']}", json={"email": "Fixed@Example.com"}, headers=admin_headers
        )
        assert response.status_code == 200
        assert response.json()["email"] == "fixed@example.com"

    def test_email_of_a_linked_account_cannot_change(self, client, admin_headers):
        sarah = users_by_name(client, admin_headers)["Sarah Chen"]
        with SessionLocal() as db:
            db.add(
                UserIdentity(user_id=sarah["id"], provider="google", subject="sarah-google-id", email=sarah["email"])
            )
            db.commit()
        response = client.patch(
            f"/api/admin/users/{sarah['id']}", json={"email": "new.sarah@example.com"}, headers=admin_headers
        )
        assert response.status_code == 409
        assert "linked to a Google sign-in" in response.json()["detail"]
        assert users_by_name(client, admin_headers)["Sarah Chen"]["email"] == "sarah@cyber.io"
        # Other fields still change, and so does a resent unchanged email.
        response = client.patch(
            f"/api/admin/users/{sarah['id']}", json={"email": "sarah@cyber.io", "name": "Sarah"}, headers=admin_headers
        )
        assert response.status_code == 200 and response.json()["name"] == "Sarah"

    def test_resending_the_same_email_is_not_a_change(self, client, admin_headers):
        sarah = users_by_name(client, admin_headers)["Sarah Chen"]
        response = client.patch(
            f"/api/admin/users/{sarah['id']}", json={"email": "Sarah@Cyber.io", "name": "Sarah"}, headers=admin_headers
        )
        assert response.status_code == 200

    def test_admin_cannot_remove_own_admin_role(self, client, admin_headers):
        me = client.get("/api/auth/me", headers=admin_headers).json()
        assert (
            client.patch(f"/api/admin/users/{me['id']}", json={"is_admin": False}, headers=admin_headers).status_code
            == 400
        )

    def test_delete_user_but_never_an_admin(self, client, admin_headers, user_headers):
        scan(client, user_headers)
        users = users_by_name(client, admin_headers)
        assert client.delete(f"/api/admin/users/{users['Alex Mercer']['id']}", headers=admin_headers).status_code == 400
        assert client.delete(f"/api/admin/users/{users['Sarah Chen']['id']}", headers=admin_headers).status_code == 204
        assert "Sarah Chen" not in users_by_name(client, admin_headers)
        assert client.get("/api/auth/me", headers=user_headers).status_code == 401
        with SessionLocal() as db:
            sessions = db.scalar(
                select(func.count(UserSession.id)).where(UserSession.user_id == users["Sarah Chen"]["id"])
            )
            assert sessions == 0

    def test_expiry_date_can_be_cleared(self, client, admin_headers):
        sarah = users_by_name(client, admin_headers)["Sarah Chen"]
        response = client.patch(f"/api/admin/users/{sarah['id']}", json={"expiry_date": None}, headers=admin_headers)
        assert response.status_code == 200
        assert response.json()["expiry_date"] is None

    def test_listing_has_audit_counts(self, client, admin_headers, user_headers):
        scan(client, user_headers)
        assert users_by_name(client, admin_headers)["Sarah Chen"]["audit_count"] == 1

    def test_standard_user_cannot_manage_users_or_settings(self, client, user_headers):
        assert client.delete("/api/admin/users/1", headers=user_headers).status_code == 403
        assert client.get("/api/admin/settings", headers=user_headers).status_code == 403


class TestSettings:
    def test_defaults_and_update(self, client, admin_headers):
        values = client.get("/api/admin/settings", headers=admin_headers).json()
        assert values["trial_days"] == 7
        body = {**values, "trial_days": 10, "membership_currency": "inr", "membership_monthly_price": 499}
        updated = client.put("/api/admin/settings", json=body, headers=admin_headers).json()
        assert (updated["trial_days"], updated["membership_currency"]) == (10, "INR")
        plans = client.get("/api/auth/plans").json()
        assert (plans["currency"], plans["monthly_price"], plans["payments_enabled"]) == ("INR", 499, False)

    def test_trial_days_are_bounded(self, client, admin_headers):
        values = client.get("/api/admin/settings", headers=admin_headers).json()
        assert (
            client.put("/api/admin/settings", json={**values, "trial_days": 0}, headers=admin_headers).status_code
            == 422
        )


class TestTrialExpiry:
    def expire(self, email: str) -> None:
        with SessionLocal() as db:
            user = find_user_by_email(db, email)
            user.expiry_date = datetime.now(UTC) - timedelta(days=1)
            db.commit()

    def test_expired_user_reads_reports_but_cannot_scan(self, client, user_headers):
        audit_id = scan(client, user_headers).json()["id"]
        self.expire("sarah@cyber.io")
        me = client.get("/api/auth/me", headers=user_headers).json()
        assert (me["access"], me["can_scan"]) == ("expired", False)
        assert client.get(f"/api/audits/{audit_id}", headers=user_headers).status_code == 200
        assert scan(client, user_headers).status_code == 402
        assert client.post(f"/api/audits/{audit_id}/rescan", headers=user_headers).status_code == 402
        assert "membership" in scan(client, user_headers).json()["detail"]

    def test_membership_or_admin_lifts_the_limit(self, client, admin_headers, user_headers):
        self.expire("sarah@cyber.io")
        sarah = users_by_name(client, admin_headers)["Sarah Chen"]
        client.patch(f"/api/admin/users/{sarah['id']}", json={"is_member": True}, headers=admin_headers)
        assert scan(client, user_headers).status_code == 201
        self.expire("alex.engineer@example.com")
        assert scan(client, admin_headers).status_code == 201

    def test_bootstrap_backfills_expiry(self, client):
        # ADMIN_EMAILS is applied at a verified Google sign-in now, not at startup (see the SSO tests).
        with SessionLocal() as db:
            sarah = find_user_by_email(db, "sarah@cyber.io")
            sarah.expiry_date = None
            db.commit()
            app_settings.bootstrap_accounts(db)
            sarah = db.get(User, sarah.id)
            assert not sarah.is_admin
            assert sarah.expires_at == (sarah.created_at.replace(tzinfo=UTC) + timedelta(days=7))

    def test_no_end_date_set_by_an_admin_survives_a_restart(self, client, admin_headers):
        with SessionLocal() as db:
            app_settings.bootstrap_accounts(db)  # the first startup's one-time backfill
        sarah = users_by_name(client, admin_headers)["Sarah Chen"]
        response = client.patch(f"/api/admin/users/{sarah['id']}", json={"expiry_date": None}, headers=admin_headers)
        assert response.json()["expiry_date"] is None
        with SessionLocal() as db:
            app_settings.bootstrap_accounts(db)  # a restart
            assert find_user_by_email(db, "sarah@cyber.io").expiry_date is None


class TestHelpBot:
    def test_answers_questions_about_the_app(self, client):
        for question, title in (
            ("how is my score calculated", "How the scoring model works"),
            ("what happens when my trial ends", "Free trial and expiry"),
            ("can i download the report as pdf", "Export and download"),
        ):
            body = client.post("/api/help/ask", json={"question": question}).json()
            assert body["confident"] and body["answer"]["title"] == title

    def test_says_it_is_unsure_off_topic_and_offers_topics(self, client):
        body = client.post("/api/help/ask", json={"question": "recipe for pasta"}).json()
        assert not body["confident"] and body["answer"] is None and body["related"]

    def test_answers_by_shared_words_when_the_model_fails(self, client, monkeypatch):
        from app import help as kb

        def broken(_texts):
            raise RuntimeError("model download failed")

        monkeypatch.setattr(kb, "embed", broken)
        kb._index.cache_clear()
        try:
            body = client.post("/api/help/ask", json={"question": "how is the score calculated"}).json()
            assert body["confident"] and body["answer"]["title"] == "How the scoring model works"
            off_topic = client.post("/api/help/ask", json={"question": "recipe for pasta"}).json()
            assert not off_topic["confident"] and off_topic["related"]
        finally:
            kb._index.cache_clear()
