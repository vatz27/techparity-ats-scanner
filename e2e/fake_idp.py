"""A tiny OpenID Connect provider for the Google sign-in end-to-end tests. Never run it anywhere but a test box.

It plays Google's part of the authorization-code flow with PKCE:

  /.well-known/openid-configuration   discovery document (point GOOGLE_DISCOVERY_URL here)
  /authorize                          account picker page; picking one redirects to redirect_uri?code=..&state=..
  /token                              code + PKCE verifier -> RS256 id_token and access_token
  /jwks                               the public signing key
  /userinfo                           the claims for an access_token

and adds a test-only control API, so a test can make the next tokens misbehave:

  GET  /_control                      current mode and the recorded authorize and token requests
  POST /_control  {"mode": "..."}     set the mode (see MODES); {"reset": true} also clears the records

Only the Python standard library plus PyJWT and cryptography (both in backend/.venv). Run:

  backend/.venv/bin/python e2e/fake_idp.py --port 9100
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import secrets
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

CODE_TTL_SECONDS = 60
TOKEN_TTL_SECONDS = 600
KEY_ID = "fake-idp-key-1"

# How the next token responses misbehave. "normal" is a well-behaved provider.
MODES = {
    "normal": "well-behaved provider",
    "wrong_aud": "id_token aud is another client",
    "wrong_iss": "id_token iss is another issuer",
    "bad_signature": "id_token signed by a key that is not in /jwks (same kid)",
    "alg_none": "id_token unsigned (alg=none)",
    "expired": "id_token exp is in the past",
    "wrong_nonce": "id_token nonce does not match the authorize request",
    "allow_replay": "codes stay valid after use, so only the app can stop a replayed callback",
}

DEFAULT_ACCOUNTS = [
    {"email": "alice@example.com", "name": "Alice Example", "email_verified": True},
    {"email": "bob@example.com", "name": "Bob Example", "email_verified": True},
    {"email": "carol@example.com", "name": "Carol Example", "email_verified": True},
    {"email": "admin@example.com", "name": "Admin Example", "email_verified": True},
    {"email": "unverified@example.com", "name": "Unverified Example", "email_verified": False},
]


def _b64url_sha256(value: str) -> str:
    digest = hashlib.sha256(value.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _new_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def subject_for(email: str) -> str:
    """A stable, Google-like numeric subject per email, so a returning account keeps its sub."""
    return str(int(hashlib.sha256(email.lower().encode()).hexdigest()[:15], 16))


@dataclass
class PendingAuth:
    client_id: str
    redirect_uri: str
    state: str | None
    nonce: str | None
    code_challenge: str
    scope: str


@dataclass
class IssuedCode:
    auth: PendingAuth
    account: dict
    expires_at: float
    used: bool = False


@dataclass
class Provider:
    issuer: str
    client_id: str
    client_secret: str
    accounts: list[dict]
    mode: str = "normal"
    key: rsa.RSAPrivateKey = field(default_factory=_new_key)
    rogue_key: rsa.RSAPrivateKey = field(default_factory=_new_key)
    pending: dict[str, PendingAuth] = field(default_factory=dict)
    codes: dict[str, IssuedCode] = field(default_factory=dict)
    access_tokens: dict[str, dict] = field(default_factory=dict)
    authorize_log: list[dict] = field(default_factory=list)
    token_log: list[dict] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def discovery(self) -> dict:
        return {
            "issuer": self.issuer,
            "authorization_endpoint": f"{self.issuer}/authorize",
            "token_endpoint": f"{self.issuer}/token",
            "userinfo_endpoint": f"{self.issuer}/userinfo",
            "jwks_uri": f"{self.issuer}/jwks",
            "response_types_supported": ["code"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
            "scopes_supported": ["openid", "email", "profile"],
            "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"],
            "code_challenge_methods_supported": ["S256"],
            "claims_supported": ["iss", "aud", "sub", "email", "email_verified", "name", "picture", "nonce"],
        }

    def jwks(self) -> dict:
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        jwk.update({"kid": KEY_ID, "use": "sig", "alg": "RS256"})
        return {"keys": [jwk]}

    def issue_code(self, txn: str, account: dict) -> tuple[PendingAuth, str] | None:
        with self.lock:
            auth = self.pending.pop(txn, None)
            if auth is None:
                return None
            code = secrets.token_urlsafe(24)
            self.codes[code] = IssuedCode(auth, account, time.time() + CODE_TTL_SECONDS)
            return auth, code

    def redeem(self, form: dict[str, str], basic: tuple[str, str] | None) -> tuple[int, dict]:
        """Validate a token request the way Google does; return (status, json body)."""
        client_id, client_secret = basic or (form.get("client_id", ""), form.get("client_secret", ""))
        if client_id != self.client_id or not secrets.compare_digest(client_secret, self.client_secret):
            return 401, {"error": "invalid_client"}
        if form.get("grant_type") != "authorization_code":
            return 400, {"error": "unsupported_grant_type"}
        with self.lock:
            issued = self.codes.get(form.get("code", ""))
            if issued is None or issued.used or issued.expires_at < time.time():
                return 400, {"error": "invalid_grant", "error_description": "code is unknown, used or expired"}
            if self.mode != "allow_replay":
                issued.used = True
        auth = issued.auth
        if auth.client_id != client_id or form.get("redirect_uri") != auth.redirect_uri:
            return 400, {"error": "invalid_grant", "error_description": "redirect_uri or client does not match"}
        if _b64url_sha256(form.get("code_verifier", "")) != auth.code_challenge:
            return 400, {"error": "invalid_grant", "error_description": "PKCE code_verifier does not match"}
        access_token = secrets.token_urlsafe(24)
        claims = self.claims(issued.account, auth)
        with self.lock:
            self.access_tokens[access_token] = claims
        body = {
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": TOKEN_TTL_SECONDS,
            "scope": auth.scope,
            "id_token": self.sign(claims),
        }
        return 200, body

    def claims(self, account: dict, auth: PendingAuth) -> dict:
        now = int(time.time())
        claims = {
            "iss": self.issuer,
            "azp": self.client_id,
            "aud": self.client_id,
            "sub": account.get("sub") or subject_for(account["email"]),
            "email": account["email"],
            "email_verified": bool(account.get("email_verified", True)),
            "name": account.get("name", account["email"].split("@")[0]),
            "picture": account.get("picture", f"{self.issuer}/avatar/{subject_for(account['email'])}.png"),
            "iat": now,
            "exp": now + TOKEN_TTL_SECONDS,
        }
        if auth.nonce is not None:
            claims["nonce"] = auth.nonce
        overrides = {
            "wrong_aud": {"aud": "someone-elses-client"},
            "wrong_iss": {"iss": "https://evil.example"},
            "expired": {"iat": now - 7200, "exp": now - 3600},
            "wrong_nonce": {"nonce": "not-the-nonce-you-sent"},
        }
        claims.update(overrides.get(self.mode, {}))
        return claims

    def sign(self, claims: dict) -> str:
        if self.mode == "alg_none":
            return jwt.encode(claims, None, algorithm="none")
        key = self.rogue_key if self.mode == "bad_signature" else self.key
        return jwt.encode(claims, key, algorithm="RS256", headers={"kid": KEY_ID})


PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Fake Google sign-in</title>
<style>body{{font-family:system-ui;max-width:28rem;margin:3rem auto;padding:0 1rem}}
button{{display:block;width:100%;margin:.4rem 0;padding:.7rem;text-align:left;font-size:1rem;cursor:pointer}}
small{{color:#666}}</style></head><body>
<h1>Choose an account</h1><p><small>Fake IdP for tests. Mode: <b>{mode}</b>. Signing in to {client}.</small></p>
<form method="post" action="/authorize/decide">
<input type="hidden" name="txn" value="{txn}">
{buttons}
<button type="submit" name="decision" value="cancel">Cancel</button>
</form>
<form method="post" action="/authorize/decide"><input type="hidden" name="txn" value="{txn}">
<h2>Another account</h2>
<label>Email <input name="email" type="email"></label>
<label>Name <input name="name"></label>
<label><input type="checkbox" name="email_verified" value="true" checked> email verified</label>
<button type="submit" name="decision" value="custom">Continue as this account</button>
</form></body></html>"""


class Handler(BaseHTTPRequestHandler):
    provider: Provider  # set on the subclass made in main()

    def log_message(self, *args) -> None:
        status = args[2] if len(args) > 2 else ""
        print(f"[fake-idp] {self.command} {self.path.split('?')[0]} -> {status}", flush=True)

    # --- responses -------------------------------------------------------------------------------------------
    def _send(self, status: int, body: bytes, content_type: str, headers: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        self._send(status, json.dumps(payload).encode(), "application/json")

    def _html(self, status: int, text: str) -> None:
        self._send(status, text.encode(), "text/html; charset=utf-8")

    def _redirect(self, url: str) -> None:
        self._send(302, b"", "text/plain", {"Location": url})

    def _form(self) -> dict[str, str]:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode() if length else ""
        if self.headers.get("Content-Type", "").startswith("application/json"):
            return json.loads(raw or "{}")
        return {key: values[0] for key, values in parse_qs(raw, keep_blank_values=True).items()}

    def _basic_auth(self) -> tuple[str, str] | None:
        header = self.headers.get("Authorization", "")
        if not header.startswith("Basic "):
            return None
        client_id, _, secret = base64.b64decode(header[6:]).decode().partition(":")
        return client_id, secret

    # --- routes ----------------------------------------------------------------------------------------------
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        p = self.provider
        if url.path == "/.well-known/openid-configuration":
            self._json(200, p.discovery())
        elif url.path == "/jwks":
            self._json(200, p.jwks())
        elif url.path == "/authorize":
            self._authorize(query)
        elif url.path == "/userinfo":
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            claims = p.access_tokens.get(token)
            if claims:
                self._json(200, claims)
            else:
                self._json(401, {"error": "invalid_token"})
        elif url.path == "/_control":
            self._json(200, {"mode": p.mode, "modes": MODES, "authorize": p.authorize_log, "token": p.token_log})
        elif url.path == "/health":
            self._json(200, {"status": "ok"})
        else:
            self._json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if path == "/token":
            self._token()
        elif path == "/authorize/decide":
            self._decide(self._form())
        elif path == "/_control":
            self._control(self._form())
        else:
            self._json(404, {"error": "not_found"})

    def _authorize(self, query: dict[str, str]) -> None:
        p = self.provider
        p.authorize_log.append(query)
        # Like Google: a bad client or redirect_uri gets an error page, never a redirect.
        if query.get("client_id") != p.client_id:
            self._html(400, "<h1>Error 401: invalid_client</h1><p>The OAuth client was not found.</p>")
            return
        redirect_uri = query.get("redirect_uri", "")
        if not redirect_uri.startswith(("http://", "https://")):
            self._html(400, "<h1>Error 400: redirect_uri_mismatch</h1>")
            return
        problem = None
        if query.get("response_type") != "code":
            problem = "unsupported_response_type"
        elif "openid" not in query.get("scope", "").split():
            problem = "invalid_scope"
        elif query.get("code_challenge_method") != "S256" or not query.get("code_challenge"):
            problem = "invalid_request"
        if problem:
            self._redirect(_with_query(redirect_uri, {"error": problem, "state": query.get("state")}))
            return
        txn = secrets.token_urlsafe(16)
        p.pending[txn] = PendingAuth(
            client_id=query["client_id"],
            redirect_uri=redirect_uri,
            state=query.get("state"),
            nonce=query.get("nonce"),
            code_challenge=query["code_challenge"],
            scope=query.get("scope", ""),
        )
        buttons = "\n".join(
            f'<button type="submit" name="account" value="{html.escape(a["email"])}">'
            f"{html.escape(a['email'])} <small>{html.escape(a['name'])}"
            f"{'' if a.get('email_verified', True) else ' (email not verified)'}</small></button>"
            for a in p.accounts
        )
        self._html(200, PAGE.format(mode=p.mode, client=html.escape(p.client_id), txn=txn, buttons=buttons))

    def _decide(self, form: dict[str, str]) -> None:
        p = self.provider
        txn = form.get("txn", "")
        auth = p.pending.get(txn)
        if auth is None:
            self._html(400, "<h1>This sign-in request expired or was already used</h1>")
            return
        if form.get("decision") == "cancel":
            p.pending.pop(txn, None)
            self._redirect(_with_query(auth.redirect_uri, {"error": "access_denied", "state": auth.state}))
            return
        if form.get("decision") == "custom":
            account = {
                "email": form.get("email", "").strip().lower(),
                "name": form.get("name") or form.get("email", ""),
                "email_verified": form.get("email_verified") == "true",
            }
        else:
            account = next((a for a in p.accounts if a["email"] == form.get("account")), None)
        if not account or not account.get("email"):
            self._html(400, "<h1>Unknown account</h1>")
            return
        issued = p.issue_code(txn, account)
        if issued is None:
            self._html(400, "<h1>This sign-in request expired or was already used</h1>")
            return
        auth, code = issued
        self._redirect(_with_query(auth.redirect_uri, {"code": code, "state": auth.state}))

    def _token(self) -> None:
        form = self._form()
        basic = self._basic_auth()
        status, body = self.provider.redeem(form, basic)
        record = {key: value for key, value in form.items() if key != "client_secret"}
        record.update(
            {
                "client_secret_sent": bool(form.get("client_secret")) or basic is not None,
                "basic_auth": basic is not None,
                "status": status,
            }
        )
        if "error" in body:
            record["error"] = body["error"]
        self.provider.token_log.append(record)
        self._json(status, body)

    def _control(self, form: dict) -> None:
        p = self.provider
        mode = form.get("mode", p.mode)
        if mode not in MODES:
            self._json(400, {"error": f"unknown mode {mode!r}", "modes": MODES})
            return
        p.mode = mode
        if form.get("reset"):
            p.authorize_log.clear()
            p.token_log.clear()
        self._json(200, {"mode": p.mode})


def _with_query(url: str, params: dict[str, str | None]) -> str:
    query = urlencode({key: value for key, value in params.items() if value is not None})
    return f"{url}{'&' if '?' in url else '?'}{query}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Fake OpenID Connect provider for e2e tests")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9100)
    parser.add_argument("--issuer", help="defaults to http://HOST:PORT")
    parser.add_argument("--client-id", default="e2e-client")
    parser.add_argument("--client-secret", default="e2e-secret")
    parser.add_argument("--accounts", help="JSON file: a list of {email, name, email_verified, sub?, picture?}")
    parser.add_argument("--mode", default="normal", choices=sorted(MODES))
    args = parser.parse_args()

    accounts = DEFAULT_ACCOUNTS
    if args.accounts:
        with open(args.accounts, encoding="utf-8") as handle:
            accounts = json.load(handle)
    provider = Provider(
        issuer=args.issuer or f"http://{args.host}:{args.port}",
        client_id=args.client_id,
        client_secret=args.client_secret,
        accounts=accounts,
        mode=args.mode,
    )
    handler = type("BoundHandler", (Handler,), {"provider": provider})
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"[fake-idp] issuer {provider.issuer}, client {provider.client_id}, mode {provider.mode}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
