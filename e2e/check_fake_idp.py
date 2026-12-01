"""Self-check for fake_idp.py: drives the code + PKCE flow over HTTP the way the backend will, and checks every
attack mode produces a token that a correct verifier rejects. Exits non-zero on the first failure.

  backend/.venv/bin/python e2e/check_fake_idp.py [--idp http://127.0.0.1:9100]
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import secrets
import sys
import urllib.error
import urllib.request
from urllib.parse import parse_qs, urlencode, urlsplit

import jwt

CLIENT_ID, CLIENT_SECRET = "e2e-client", "e2e-secret"
REDIRECT_URI = "http://localhost:5174/api/auth/google/callback"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def request(
    url: str, data: dict | None = None, as_json: bool = False, headers: dict | None = None
) -> tuple[int, dict, str]:
    body, headers = None, dict(headers or {})
    if data is not None:
        body = json.dumps(data).encode() if as_json else urlencode(data).encode()
        headers["Content-Type"] = "application/json" if as_json else "application/x-www-form-urlencoded"
    try:
        with OPENER.open(urllib.request.Request(url, data=body, headers=headers)) as response:
            return response.status, dict(response.headers), response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read().decode()


def check(label: str, ok: bool, detail: object = "") -> None:
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  ({detail})" if detail and not ok else ""))
    if not ok:
        sys.exit(1)


def start_login(idp: str) -> tuple[str, str, str, str]:
    """Open /authorize and return (txn, state, nonce, code_verifier)."""
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state, nonce = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
    params = {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    status, _, page = request(f"{idp}/authorize?{urlencode(params)}")
    txn = re.search(r'name="txn" value="([^"]+)"', page)
    check("authorize renders the account picker", status == 200 and txn is not None and "alice@example.com" in page)
    return txn.group(1), state, nonce, verifier


def pick(idp: str, txn: str, **form: str) -> dict[str, str]:
    status, headers, _ = request(f"{idp}/authorize/decide", {"txn": txn, **form})
    check("picking an account redirects to redirect_uri", status == 302, status)
    location = headers["Location"]
    check("redirect goes to the registered redirect_uri", location.startswith(REDIRECT_URI + "?"), location)
    return {key: values[0] for key, values in parse_qs(urlsplit(location).query).items()}


def token(idp: str, code: str, verifier: str, **overrides: str) -> tuple[int, dict]:
    form = {
        "grant_type": "authorization_code",
        "code": code,
        "code_verifier": verifier,
        "redirect_uri": REDIRECT_URI,
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        **overrides,
    }
    status, _, body = request(f"{idp}/token", form)
    return status, json.loads(body)


def verify(idp: str, id_token: str, nonce: str) -> dict:
    """What the backend must do: JWKS signature, RS256 only, iss, aud, exp, nonce, email_verified."""
    key = jwt.PyJWKClient(f"{idp}/jwks").get_signing_key_from_jwt(id_token).key
    claims = jwt.decode(id_token, key, algorithms=["RS256"], audience=CLIENT_ID, issuer=idp)
    if claims.get("nonce") != nonce:
        raise jwt.InvalidTokenError("nonce mismatch")
    return claims


def sign_in(idp: str, account: str = "alice@example.com") -> tuple[dict, str, str]:
    txn, state, nonce, verifier = start_login(idp)
    query = pick(idp, txn, account=account)
    check("callback carries the same state", query.get("state") == state)
    return query, nonce, verifier


def set_mode(idp: str, mode: str) -> None:
    status, _, _ = request(f"{idp}/_control", {"mode": mode}, as_json=True)
    check(f"control: mode={mode}", status == 200)


def check_happy_path(idp: str) -> None:
    query, nonce, verifier = sign_in(idp)
    status, body = token(idp, query["code"], verifier)
    check("token exchange with PKCE succeeds", status == 200 and "id_token" in body, body)
    claims = verify(idp, body["id_token"], nonce)
    check("id_token verifies against /jwks with iss, aud, exp, nonce", claims["email"] == "alice@example.com")
    expected = {"iss", "aud", "sub", "email", "email_verified", "name", "picture", "nonce", "iat", "exp"}
    check("id_token has every claim", expected <= claims.keys(), expected - claims.keys())
    auth = {"Authorization": f"Bearer {body['access_token']}"}
    status, _, info = request(f"{idp}/userinfo", headers=auth)
    check("access_token works on /userinfo", status == 200 and json.loads(info)["sub"] == claims["sub"], info)
    status, body = token(idp, query["code"], verifier)
    check("a used code is rejected (single use)", status == 400 and body["error"] == "invalid_grant", body)


def check_client_errors(idp: str) -> None:
    query, _, verifier = sign_in(idp)
    status, body = token(idp, query["code"], verifier, client_secret="wrong")
    check("wrong client_secret is invalid_client", status == 401 and body["error"] == "invalid_client", body)
    status, body = token(idp, query["code"], "not-the-verifier")
    check("wrong code_verifier is invalid_grant", status == 400 and body["error"] == "invalid_grant", body)
    query, _, verifier = sign_in(idp)
    status, body = token(idp, query["code"], verifier, redirect_uri="http://localhost:5174/other")
    check("wrong redirect_uri is invalid_grant", status == 400 and body["error"] == "invalid_grant", body)
    status, body = token(idp, "made-up-code", verifier)
    check("an unknown code is invalid_grant", status == 400 and body["error"] == "invalid_grant", body)


def check_cancel_and_unverified(idp: str) -> None:
    txn, state, _, _ = start_login(idp)
    query = pick(idp, txn, decision="cancel")
    check("cancel redirects with error=access_denied and state", query == {"error": "access_denied", "state": state})
    query, nonce, verifier = sign_in(idp, "unverified@example.com")
    _, body = token(idp, query["code"], verifier)
    check(
        "unverified account has email_verified=false", verify(idp, body["id_token"], nonce)["email_verified"] is False
    )


def check_attack_modes(idp: str) -> None:
    for mode in ("wrong_aud", "wrong_iss", "bad_signature", "alg_none", "expired", "wrong_nonce"):
        set_mode(idp, mode)
        query, nonce, verifier = sign_in(idp)
        status, body = token(idp, query["code"], verifier)
        try:
            verify(idp, body["id_token"], nonce)
            rejected = False
        except jwt.PyJWTError as error:
            rejected, reason = True, type(error).__name__
        check(f"mode {mode}: token issued but a correct verifier rejects it", status == 200 and rejected)
        print(f"      rejected with {reason}")
    set_mode(idp, "allow_replay")
    query, _, verifier = sign_in(idp)
    first, second = token(idp, query["code"], verifier)[0], token(idp, query["code"], verifier)[0]
    check("mode allow_replay: the same code redeems twice", first == second == 200)
    set_mode(idp, "normal")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--idp", default="http://127.0.0.1:9100")
    idp = parser.parse_args().idp.rstrip("/")
    status, _, body = request(f"{idp}/.well-known/openid-configuration")
    doc = json.loads(body)
    check("discovery document", status == 200 and doc["issuer"] == idp and doc["jwks_uri"] == f"{idp}/jwks")
    set_mode(idp, "normal")
    check_happy_path(idp)
    check_client_errors(idp)
    check_cancel_and_unverified(idp)
    check_attack_modes(idp)
    print("fake IdP self-check passed")


if __name__ == "__main__":
    main()
