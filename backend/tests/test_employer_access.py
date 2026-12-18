"""Employer access requests: a user asks, the ADMIN_EMAILS admins are emailed, an admin approves or declines."""

from dataclasses import replace

import pytest

from app.config import settings
from app.studio import mailer
from tests.conftest import headers_for
from tests.test_sides import user_id

SEEKER = "sarah@cyber.io"
REQUEST = "/api/auth/me/employer-request"


@pytest.fixture
def sent(monkeypatch) -> list[tuple[str, str, str]]:
    """Emails "sent", with two admins configured."""
    outbox: list[tuple[str, str, str]] = []
    admins = ["boss@example.com", "second@example.com"]
    monkeypatch.setattr("app.employer_access.settings", replace(settings, admin_emails=admins))

    def fake_send(to, subject, body, **_):
        outbox.append((to, subject, body))
        return "resend"

    monkeypatch.setattr(mailer, "send_mail", fake_send)
    return outbox


def ask(client, email=SEEKER, company="Contoso Ltd"):
    return client.post(REQUEST, json={"company": company}, headers=headers_for(email))


def decide(client, admin_headers, action, email=SEEKER):
    return client.post(f"/api/admin/users/{user_id(email)}/employer-request/{action}", headers=admin_headers)


class TestRequest:
    def test_request_is_pending_and_emails_every_admin(self, client, sent):
        response = ask(client)
        assert response.status_code == 200, response.text
        me = response.json()
        assert me["employer_request_pending"] is True and me["is_recruiter"] is False
        assert me["employer_company"] == "Contoso Ltd" and me["employer_requested_at"]
        assert [to for to, _, _ in sent] == ["boss@example.com", "second@example.com"]
        _, subject, body = sent[0]
        assert "asked for employer access" in subject
        assert SEEKER in body and "Contoso Ltd" in body
        assert f"/admin/users/{user_id(SEEKER)}" in body

    def test_pending_account_still_cannot_open_employer_pages(self, client, sent):
        ask(client)
        assert client.get("/api/hiring/jobs", headers=headers_for(SEEKER)).status_code == 403
        assert client.get("/api/talent/pool", headers=headers_for(SEEKER)).status_code == 403

    def test_asking_switches_the_account_off_the_job_seeker_side(self, client, sent):
        me = ask(client).json()
        assert me["is_job_seeker"] is False
        assert client.get("/api/audits", headers=headers_for(SEEKER)).status_code == 403
        assert client.get("/api/openings", headers=headers_for(SEEKER)).status_code == 403

    def test_asking_again_updates_company_without_a_second_email(self, client, sent):
        ask(client)
        response = ask(client, company="Fabrikam")
        assert response.json()["employer_company"] == "Fabrikam"
        assert len(sent) == 2  # one per admin, from the first request only

    def test_company_is_required(self, client, sent):
        assert ask(client, company=" ").status_code == 422
        assert sent == []

    def test_an_employer_cannot_ask(self, client, sent, admin_headers):
        assert ask(client, email="alex.engineer@example.com").status_code == 409

    def test_signed_out_is_401(self, client):
        assert client.post(REQUEST, json={"company": "Contoso"}).status_code == 401

    def test_a_failed_email_keeps_the_request(self, client, monkeypatch):
        monkeypatch.setattr("app.employer_access.settings", replace(settings, admin_emails=["boss@example.com"]))

        def refuse(*_, **__):
            raise mailer.MailError("down")

        monkeypatch.setattr(mailer, "send_mail", refuse)
        response = ask(client)
        assert response.status_code == 200
        assert response.json()["employer_request_pending"] is True


class TestDecision:
    def test_approve_makes_an_employer_only_account(self, client, sent, admin_headers):
        ask(client)
        response = decide(client, admin_headers, "approve")
        assert response.status_code == 200, response.text
        user = response.json()
        assert user["is_recruiter"] is True and user["is_job_seeker"] is False
        assert user["employer_request_pending"] is False and user["employer_requested_at"] is None
        assert client.get("/api/hiring/jobs", headers=headers_for(SEEKER)).status_code == 200

    def test_decline_closes_the_request_and_allows_asking_again(self, client, sent, admin_headers):
        ask(client)
        response = decide(client, admin_headers, "decline")
        assert response.status_code == 200
        assert response.json()["is_recruiter"] is False and response.json()["employer_request_pending"] is False
        assert response.json()["is_job_seeker"] is True
        assert client.get("/api/hiring/jobs", headers=headers_for(SEEKER)).status_code == 403
        assert client.get("/api/audits", headers=headers_for(SEEKER)).status_code == 200
        assert ask(client).json()["employer_request_pending"] is True

    def test_deciding_without_a_request_is_409(self, client, admin_headers):
        assert decide(client, admin_headers, "approve").status_code == 409
        assert decide(client, admin_headers, "decline").status_code == 409

    def test_only_admins_decide(self, client, sent):
        ask(client)
        seeker = headers_for(SEEKER)
        assert decide(client, seeker, "approve").status_code == 403
        assert client.get("/api/auth/me", headers=seeker).json()["is_recruiter"] is False

    def test_turning_employer_access_on_settles_the_request(self, client, sent, admin_headers):
        ask(client)
        body = {"is_recruiter": True}
        response = client.patch(f"/api/admin/users/{user_id(SEEKER)}", json=body, headers=admin_headers)
        assert response.json()["employer_request_pending"] is False and response.json()["employer_requested_at"] is None

    def test_an_admin_can_edit_a_pending_account(self, client, sent, admin_headers):
        ask(client)
        body = {"name": "Sarah Lee"}
        response = client.patch(f"/api/admin/users/{user_id(SEEKER)}", json=body, headers=admin_headers)
        assert response.status_code == 200, response.text
        assert response.json()["employer_request_pending"] is True


class TestResendMailer:
    def test_sends_over_https_with_the_key(self, monkeypatch):
        import json

        seen = {}

        class Ok:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

        def fake_urlopen(request, timeout):
            seen["url"], seen["auth"] = request.full_url, request.get_header("Authorization")
            seen["body"] = json.loads(request.data)
            return Ok()

        monkeypatch.setattr(mailer, "settings", replace(settings, resend_api_key="re_test"))
        monkeypatch.setattr(mailer.urllib.request, "urlopen", fake_urlopen)
        assert mailer.send_mail("boss@example.com", "Hi", "Body", reply_to="x@example.com") == "resend"
        assert seen["url"] == mailer.RESEND_URL and seen["auth"] == "Bearer re_test"
        assert seen["body"]["to"] == ["boss@example.com"] and seen["body"]["reply_to"] == "x@example.com"

    def test_a_refusal_is_a_mail_error(self, monkeypatch):
        import io
        import urllib.error

        def refuse(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(b"not verified"))

        monkeypatch.setattr(mailer, "settings", replace(settings, resend_api_key="re_test"))
        monkeypatch.setattr(mailer.urllib.request, "urlopen", refuse)
        with pytest.raises(mailer.MailError):
            mailer.send_mail("someone@example.com", "Hi", "Body")

    def test_without_a_verified_domain_the_error_says_so(self, monkeypatch):
        import io
        import urllib.error

        said = (
            b'{"statusCode":403,"name":"validation_error","message":"You can only send testing emails to your own '
            b'email address. To send emails to other recipients, please verify a domain at resend.com/domains"}'
        )

        def refuse(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(said))

        monkeypatch.setattr(mailer, "settings", replace(settings, resend_api_key="re_test"))
        monkeypatch.setattr(mailer.urllib.request, "urlopen", refuse)
        with pytest.raises(mailer.MailError, match="until a domain is verified"):
            mailer.send_mail("candidate@example.com", "Hi", "Body")


class TestBrevoMailer:
    def test_is_used_before_resend_and_sends_from_the_verified_sender(self, monkeypatch):
        import json

        seen = {}

        class Ok:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

        def fake_urlopen(request, timeout):
            seen["url"], seen["key"] = request.full_url, request.get_header("Api-key")
            seen["body"] = json.loads(request.data)
            return Ok()

        brevo = replace(
            settings, brevo_api_key="xkeysib-test", brevo_sender="owner@example.com", resend_api_key="re_test"
        )
        monkeypatch.setattr(mailer, "settings", brevo)
        monkeypatch.setattr(mailer.urllib.request, "urlopen", fake_urlopen)
        sent = mailer.send_mail("candidate@example.com", "Hi", "Body", reply_to="hr@example.com", from_name="Hari")
        assert sent == "brevo" and seen["url"] == mailer.BREVO_URL and seen["key"] == "xkeysib-test"
        assert seen["body"] == {
            "sender": {"name": "Hari", "email": "owner@example.com"},
            "to": [{"email": "candidate@example.com"}],
            "subject": "Hi",
            "textContent": "Body",
            "replyTo": {"email": "hr@example.com"},
        }

    def test_a_refusal_is_a_mail_error(self, monkeypatch):
        import io
        import urllib.error

        def refuse(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 400, "Bad Request", {}, io.BytesIO(b"sender not valid"))

        monkeypatch.setattr(mailer, "settings", replace(settings, brevo_api_key="xkeysib-test", brevo_sender="a@b.co"))
        monkeypatch.setattr(mailer.urllib.request, "urlopen", refuse)
        with pytest.raises(mailer.MailError):
            mailer.send_mail("someone@example.com", "Hi", "Body")
