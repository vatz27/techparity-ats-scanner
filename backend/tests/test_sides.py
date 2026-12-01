"""Job seeker / employer sides on accounts: is_job_seeker in the API, admin create/patch rules and the backfill."""

from sqlalchemy import select

from app.app_settings import bootstrap_accounts
from app.db import SessionLocal
from app.models import User
from app.sso.accounts import SignInProfile, sign_in
from tests.conftest import headers_for

NO_SIDE = "Choose For job seekers, For employers, or both"


def new_user(client, admin_headers, email="pat@example.com", **sides):
    body = {"name": "Pat Lee", "email": email, **sides}
    return client.post("/api/admin/users", json=body, headers=admin_headers)


def user_id(email: str) -> int:
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.email == email))


class TestUserOut:
    def test_seeker_by_default_and_admin_is_both(self, client, admin_headers, user_headers):
        me = client.get("/api/auth/me", headers=user_headers).json()
        assert me["is_job_seeker"] is True and me["is_recruiter"] is False
        admin = client.get("/api/auth/me", headers=admin_headers).json()
        assert admin["is_job_seeker"] is True and admin["is_recruiter"] is True

    def test_a_new_google_account_is_a_job_seeker(self, client):
        with SessionLocal() as db:
            user, created = sign_in(db, SignInProfile("google", "sub-new", "new@example.com", "New Person"))
            assert created
        me = client.get("/api/auth/me", headers=headers_for(user)).json()
        assert me["is_job_seeker"] is True and me["is_recruiter"] is False


class TestAdminCreate:
    def test_employer_only(self, client, admin_headers):
        response = new_user(client, admin_headers, is_job_seeker=False, is_recruiter=True)
        assert response.status_code == 201, response.text
        assert response.json()["is_job_seeker"] is False and response.json()["is_recruiter"] is True

    def test_neither_side_is_422(self, client, admin_headers):
        response = new_user(client, admin_headers, is_job_seeker=False, is_recruiter=False)
        assert response.status_code == 422
        assert response.json()["detail"] == NO_SIDE

    def test_admin_with_neither_is_fine(self, client, admin_headers):
        response = new_user(client, admin_headers, is_job_seeker=False, is_recruiter=False, is_admin=True)
        assert response.status_code == 201, response.text
        assert response.json()["is_job_seeker"] is True and response.json()["is_recruiter"] is True

    def test_side_must_be_bool(self, client, admin_headers):
        assert new_user(client, admin_headers, is_job_seeker="maybe").status_code == 422


class TestAdminPatch:
    def test_switch_to_employer_only(self, client, admin_headers):
        uid = user_id("sarah@cyber.io")
        body = {"is_job_seeker": False, "is_recruiter": True}
        response = client.patch(f"/api/admin/users/{uid}", json=body, headers=admin_headers)
        assert response.status_code == 200, response.text
        assert response.json()["is_job_seeker"] is False
        assert client.get("/api/resumes", headers=headers_for("sarah@cyber.io")).status_code == 403

    def test_removing_the_only_side_is_422_and_changes_nothing(self, client, admin_headers):
        uid = user_id("sarah@cyber.io")
        body = {"is_job_seeker": False, "name": "Changed Name"}
        response = client.patch(f"/api/admin/users/{uid}", json=body, headers=admin_headers)
        assert response.status_code == 422
        assert response.json()["detail"] == NO_SIDE
        user = client.get(f"/api/admin/users/{uid}", headers=admin_headers).json()
        assert user["is_job_seeker"] is True and user["name"] == "Sarah Chen"


class TestBackfill:
    def test_accounts_without_a_side_become_job_seekers(self, client):
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == "sarah@cyber.io"))
            user.job_seeker_flag = None
            db.commit()
            bootstrap_accounts(db)
            db.refresh(user)
            assert user.job_seeker_flag is True
