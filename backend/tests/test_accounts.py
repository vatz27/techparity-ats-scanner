"""Accounts: registration defaults, profiles, admin user management, settings, trial expiry, the help chatbot."""

from datetime import UTC, datetime, timedelta

from app import app_settings
from app.db import SessionLocal
from app.models import User, find_user_by_email
from app.seed import RESUME_V1, SAMPLE_JD
from tests.conftest import login


def register(client, email="new@example.com", **extra) -> dict:
    body = {"name": "New Person", "email": email, "password": "longenough1", **extra}
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def users_by_name(client, admin_headers) -> dict:
    return {u["name"]: u for u in client.get("/api/admin/users", headers=admin_headers).json()}


def scan(client, headers):
    body = {"title": "Lead", "jd_text": SAMPLE_JD, "resume_text": RESUME_V1}
    return client.post("/api/audits", json=body, headers=headers)


class TestRegistration:
    def test_defaults_active_not_admin_not_member_trial_of_seven_days(self, client):
        user = register(client)["user"]
        assert user["is_active"] and not user["is_admin"] and not user["is_member"]
        assert user["access"] == "trial" and user["can_scan"]
        expires = datetime.fromisoformat(user["expiry_date"])
        assert timedelta(days=6, hours=23) < expires - datetime.now(UTC) <= timedelta(days=7)

    def test_trial_length_follows_the_setting(self, client, admin_headers):
        current = client.get("/api/admin/settings", headers=admin_headers).json()
        client.put("/api/admin/settings", json={**current, "trial_days": 14}, headers=admin_headers)
        expires = datetime.fromisoformat(register(client)["user"]["expiry_date"])
        assert expires - datetime.now(UTC) > timedelta(days=13)

    def test_optional_contact_number_with_country_code(self, client):
        user = register(client, phone_country_code="+91", phone="98765 43210")["user"]
        assert (user["phone_country_code"], user["phone"]) == ("+91", "98765 43210")
        assert register(client, email="nophone@example.com")["user"]["phone"] is None

    def test_number_needs_a_country_code_and_a_valid_shape(self, client):
        body = {"name": "New Person", "email": "x@example.com", "password": "longenough1"}
        assert client.post("/api/auth/register", json={**body, "phone": "98765"}).status_code == 422
        bad = {**body, "phone_country_code": "91", "phone": "98765"}
        assert client.post("/api/auth/register", json=bad).status_code == 422
        assert (
            client.post("/api/auth/register", json={**body, "phone_country_code": "+91", "phone": "abc"}).status_code
            == 422
        )


class TestProfile:
    def test_user_updates_own_details(self, client, user_headers):
        body = {"name": "Sarah C", "target_role": "CISO", "phone_country_code": "+65", "phone": "8123 4567"}
        me = client.put("/api/auth/me", json=body, headers=user_headers).json()
        assert (me["name"], me["target_role"], me["phone"]) == ("Sarah C", "CISO", "8123 4567")

    def test_user_cannot_change_own_access(self, client, user_headers):
        body = {"name": "Sarah", "is_admin": True, "is_member": True, "is_active": True}
        me = client.put("/api/auth/me", json=body, headers=user_headers).json()
        assert not me["is_admin"] and not me["is_member"]


class TestAdminUserManagement:
    NEW = {"name": "Added Person", "email": "Added@Example.com", "password": "longenough1"}

    def test_admin_adds_a_user_with_registration_defaults_who_can_sign_in(self, client, admin_headers):
        response = client.post("/api/admin/users", json=self.NEW, headers=admin_headers)
        assert response.status_code == 201, response.text
        user = response.json()
        assert user["email"] == "added@example.com"
        assert user["is_active"] and not user["is_admin"] and not user["is_member"] and user["access"] == "trial"
        assert datetime.fromisoformat(user["expiry_date"]) - datetime.now(UTC) > timedelta(days=6)
        assert login(client, "added@example.com", "longenough1")

    def test_admin_sets_access_when_adding(self, client, admin_headers):
        body = {**self.NEW, "is_admin": True, "is_member": True, "phone_country_code": "+91", "phone": "98765 43210"}
        user = client.post("/api/admin/users", json=body, headers=admin_headers).json()
        assert user["is_admin"] and user["is_member"] and user["role"] == "admin" and user["phone"] == "98765 43210"

    def test_adding_needs_a_unique_email_and_an_admin(self, client, admin_headers, user_headers):
        assert client.post("/api/admin/users", json=self.NEW, headers=user_headers).status_code == 403
        taken = {**self.NEW, "email": "sarah@cyber.io"}
        assert client.post("/api/admin/users", json=taken, headers=admin_headers).status_code == 409
        assert (
            client.post("/api/admin/users", json={**self.NEW, "password": "short"}, headers=admin_headers).status_code
            == 422
        )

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

    def test_bootstrap_makes_admins_and_backfills_expiry(self, client, monkeypatch):
        from dataclasses import replace

        import app.app_settings as module

        monkeypatch.setattr(module, "settings", replace(module.settings, admin_emails=["sarah@cyber.io"]))
        with SessionLocal() as db:
            sarah = find_user_by_email(db, "sarah@cyber.io")
            sarah.expiry_date = None
            db.commit()
            app_settings.bootstrap_accounts(db)
            sarah = db.get(User, sarah.id)
            assert sarah.is_admin
            assert sarah.expires_at == (sarah.created_at.replace(tzinfo=UTC) + timedelta(days=7))
        assert login(client, "sarah@cyber.io")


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
