"""The OpenID Connect client: discovery, signing keys, PKCE, the code exchange and ID token checks.

HTTP goes through urllib (as app/engine/onet.py does), so there is no extra HTTP dependency. Discovery documents
and key sets are cached in process memory for an hour; an ID token signed with a key we don't have refetches the
key set once, which is how a provider's key rotation reaches us.
"""

import base64
import hashlib
import hmac
import json
import logging
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

import jwt

from app.sso.providers import Provider

log = logging.getLogger(__name__)

HTTP_TIMEOUT_SECONDS = 10
CACHE_TTL_SECONDS = 3600
# Allowed clock difference between us and the provider when checking exp and iat.
CLOCK_LEEWAY_SECONDS = 60
SIGNING_ALGORITHMS = ["RS256"]
# PKCE code verifier: 64 random bytes give 86 URL-safe characters, inside RFC 7636's 43 to 128.
CODE_VERIFIER_BYTES = 64
# Longest provider error text kept for the log.
ERROR_TEXT_MAX = 200


class OIDCError(Exception):
    """Sign-in with the provider failed. The message is for the log: it never holds a code or a token."""


@dataclass(frozen=True)
class Discovery:
    issuer: str
    authorization_endpoint: str
    token_endpoint: str
    jwks_uri: str


def _read_json(request: urllib.request.Request) -> dict:
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
        body = json.loads(response.read())
    if not isinstance(body, dict):
        raise ValueError("response is not a JSON object")
    return body


def _http_error_text(exc: urllib.error.HTTPError) -> str:
    """The provider's OAuth error code and description only, never the rest of the body."""
    try:
        body = json.loads(exc.read())
    except (OSError, ValueError):
        return ""
    if not isinstance(body, dict):
        return ""
    return f"{body.get('error', '')} {body.get('error_description', '')}".strip()[:ERROR_TEXT_MAX]


def fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        return _read_json(request)
    except urllib.error.HTTPError as exc:
        raise OIDCError(f"GET {url} returned {exc.code} {_http_error_text(exc)}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise OIDCError(f"GET {url} failed: {exc}") from None


def post_form(url: str, data: dict[str, str]) -> dict:
    request = urllib.request.Request(
        url,
        data=urllib.parse.urlencode(data).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        method="POST",
    )
    try:
        return _read_json(request)
    except urllib.error.HTTPError as exc:
        raise OIDCError(f"POST {url} returned {exc.code} {_http_error_text(exc)}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise OIDCError(f"POST {url} failed: {exc}") from None


@dataclass
class _Entry:
    value: object
    expires: float


_cache: dict[str, _Entry] = {}
_cache_lock = threading.Lock()


def _cached[T](key: str, load: Callable[[], T], refresh: bool = False) -> T:
    now = time.monotonic()
    with _cache_lock:
        entry = _cache.get(key)
    if entry is not None and not refresh and entry.expires > now:
        return cast(T, entry.value)
    value = load()  # outside the lock: a slow provider must not block other providers' sign-ins
    with _cache_lock:
        _cache[key] = _Entry(value, now + CACHE_TTL_SECONDS)
    return value


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _parse_discovery(doc: dict) -> Discovery:
    fields = ("issuer", "authorization_endpoint", "token_endpoint", "jwks_uri")
    values = {name: doc.get(name) for name in fields}
    missing = [name for name, value in values.items() if not isinstance(value, str) or not value]
    if missing:
        raise OIDCError(f"discovery document is missing {', '.join(missing)}")
    return Discovery(**values)


def discover(provider: Provider) -> Discovery:
    url = provider.discovery_url
    return _cached(f"discovery:{url}", lambda: _parse_discovery(fetch_json(url)))


def _load_key_set(jwks_uri: str) -> jwt.PyJWKSet:
    try:
        return jwt.PyJWKSet.from_dict(fetch_json(jwks_uri))
    except jwt.PyJWTError as exc:
        raise OIDCError(f"unusable key set at {jwks_uri}: {exc}") from None


def _find_key(key_set: jwt.PyJWKSet, kid: str | None) -> jwt.PyJWK | None:
    if kid is None:
        return key_set.keys[0] if len(key_set.keys) == 1 else None
    return next((key for key in key_set.keys if key.key_id == kid), None)


def _signing_key(jwks_uri: str, kid: str | None) -> jwt.PyJWK:
    for refresh in (False, True):
        key_set = _cached(f"jwks:{jwks_uri}", lambda: _load_key_set(jwks_uri), refresh=refresh)
        key = _find_key(key_set, kid)
        if key is not None:
            return key
    raise OIDCError(f"no signing key {kid!r} at {jwks_uri}")


def new_code_verifier() -> str:
    return secrets.token_urlsafe(CODE_VERIFIER_BYTES)


def code_challenge(code_verifier: str) -> str:
    """PKCE S256: base64url(SHA-256(verifier)) without padding."""
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def authorization_url(provider: Provider, discovery: Discovery, *, state: str, nonce: str, code_verifier: str) -> str:
    params = {
        "response_type": "code",
        "client_id": provider.client_id,
        "redirect_uri": provider.redirect_uri,
        "scope": provider.scopes,
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge(code_verifier),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    endpoint = discovery.authorization_endpoint
    separator = "&" if "?" in endpoint else "?"
    return f"{endpoint}{separator}{urllib.parse.urlencode(params)}"


def exchange_code(provider: Provider, discovery: Discovery, *, code: str, code_verifier: str) -> str:
    """Trades the authorization code for tokens and returns the raw ID token."""
    tokens = post_form(
        discovery.token_endpoint,
        {
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": code_verifier,
            "redirect_uri": provider.redirect_uri,
            "client_id": provider.client_id,
            "client_secret": provider.client_secret,
        },
    )
    id_token = tokens.get("id_token")
    if not isinstance(id_token, str) or not id_token:
        raise OIDCError("token response has no id_token")
    return id_token


def verify_id_token(provider: Provider, discovery: Discovery, id_token: str, *, nonce: str) -> dict:
    """The ID token's claims once its signature, issuer, audience, times and nonce all check out."""
    try:
        header = jwt.get_unverified_header(id_token)
    except jwt.PyJWTError as exc:
        raise OIDCError(f"malformed ID token: {exc}") from None
    if header.get("alg") not in SIGNING_ALGORITHMS:
        raise OIDCError(f"ID token algorithm {header.get('alg')!r} is not accepted")
    key = _signing_key(discovery.jwks_uri, header.get("kid"))
    try:
        claims = jwt.decode(
            id_token,
            key.key,
            algorithms=SIGNING_ALGORITHMS,
            audience=provider.client_id,
            issuer=[discovery.issuer, *provider.alternate_issuers],
            leeway=CLOCK_LEEWAY_SECONDS,
            options={"require": ["iss", "aud", "exp", "iat", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise OIDCError(f"ID token rejected: {exc}") from None
    if not hmac.compare_digest(str(claims.get("nonce", "")).encode(), nonce.encode()):
        raise OIDCError("ID token nonce does not match this sign-in")
    audience = claims["aud"]
    # With several audiences, the token must have been issued to us (OIDC Core 3.1.3.7).
    if isinstance(audience, list) and len(audience) > 1 and claims.get("azp") != provider.client_id:
        raise OIDCError("ID token was issued to another client")
    return claims
