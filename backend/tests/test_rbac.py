"""Role-based access across the whole API, worked out from the routes themselves so a new route can't skip it.

Every /api route is classified by the guard in its dependency tree (admin, employer, job seeker, signed in, or
public), checked against the policy for its prefix, then called as each kind of account: signed out, a job seeker,
an employer-only account, an employer who is also a job seeker, and an admin."""

import re

import pytest
from fastapi.routing import APIRoute

from app import security
from app.main import app
from tests.conftest import headers_for
from tests.test_sides import new_user

ADMIN, SEEKER, EMPLOYER, BOTH = "admin", "seeker", "employer", "both"
GUARDS = {
    security.require_admin: "admin",
    security.require_recruiter: "employer",
    security.require_employer: "employer",
    security.require_job_seeker: "seeker",
    security.current_user: "signed_in",
}
# The strongest guard wins: an admin route also depends on current_user.
STRENGTH = ["admin", "employer", "seeker", "signed_in"]

# What each prefix must require. A route outside every prefix here must be in PUBLIC or SIGNED_IN.
POLICY = {
    "/api/admin/": "admin",
    "/api/hiring/": "employer",
    "/api/talent/": "employer",
    "/api/audits": "seeker",
    "/api/resumes": "seeker",
    "/api/openings": "seeker",
    "/api/triage/": "seeker",
    "/api/jobs/": "seeker",
}
PUBLIC = {
    "/api/health",
    "/api/auth/plans",
    "/api/auth/logout",
    "/api/auth/providers",
    "/api/auth/dev/login",
    "/api/auth/{provider_id}/login",
    "/api/auth/{provider_id}/callback",
    "/api/help/ask",
    "/api/help/topics",
}
# Both sides use these: the account itself and the shared tools.
SIGNED_IN = {
    "/api/auth/me",
    "/api/auth/me/employer-request",
    "/api/tech/insights",
    "/api/tech/lookup",
    "/api/tech/mine",
    "/api/files/text",
}
# Who may pass each guard.
ALLOWED = {
    "admin": {ADMIN},
    "employer": {EMPLOYER, BOTH, ADMIN},
    "seeker": {SEEKER, BOTH, ADMIN},
    "signed_in": {SEEKER, EMPLOYER, BOTH, ADMIN},
}


def _calls(dependant) -> set:
    found = {dependant.call}
    for sub in dependant.dependencies:
        found |= _calls(sub)
    return found


def guard_of(route) -> str:
    calls = _calls(route.dependant)
    kinds = {GUARDS[c] for c in calls if c in GUARDS}
    return next((k for k in STRENGTH if k in kinds), "public")


def _api_routes():
    """Every route with its full path, including those of included routers (FastAPI keeps those nested)."""
    for route in app.routes:
        if isinstance(route, APIRoute):
            yield route
        elif hasattr(route, "effective_route_contexts"):
            yield from route.effective_route_contexts()


API_ROUTES = sorted(
    (route.path, method, guard_of(route))
    for route in _api_routes()
    if route.path.startswith("/api/")
    for method in route.methods
)


def test_the_route_walk_sees_every_documented_route():
    documented = {(path, method.upper()) for path, ops in app.openapi()["paths"].items() for method in ops}
    assert documented <= {(path, method) for path, method, _ in API_ROUTES}


def expected_guard(path: str) -> str:
    for prefix, guard in POLICY.items():
        if path.startswith(prefix):
            return guard
    if path in SIGNED_IN:
        return "signed_in"
    assert path in PUBLIC, f"{path} is in no RBAC policy: add it to POLICY, SIGNED_IN or PUBLIC in tests/test_rbac.py"
    return "public"


@pytest.mark.parametrize(("path", "method", "guard"), API_ROUTES, ids=[f"{m} {p}" for p, m, _ in API_ROUTES])
def test_every_route_has_the_guard_its_policy_requires(path, method, guard):
    assert guard == expected_guard(path), f"{method} {path} is guarded as {guard}"


@pytest.fixture
def accounts(client, admin_headers) -> dict[str, dict]:
    """Headers for each kind of account."""
    for email, sides in (
        ("emp@example.com", {"is_job_seeker": False, "is_recruiter": True}),
        ("both@example.com", {"is_job_seeker": True, "is_recruiter": True}),
    ):
        assert new_user(client, admin_headers, email=email, **sides).status_code == 201
    return {
        ADMIN: admin_headers,
        SEEKER: headers_for("sarah@cyber.io"),
        EMPLOYER: headers_for("emp@example.com"),
        BOTH: headers_for("both@example.com"),
    }


def concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "999999", path)


GUARDED = [(p, m, g) for p, m, g in API_ROUTES if g != "public"]


def test_every_guarded_route_answers_each_account_as_its_guard_says(client, accounts):
    problems = []
    for path, method, guard in GUARDED:
        url = concrete(path)
        anonymous = client.request(method, url, json={})
        if anonymous.status_code != 401:
            problems.append(f"{method} {path} signed out: {anonymous.status_code}, want 401")
        for kind, headers in accounts.items():
            status = client.request(method, url, json={}, headers=headers).status_code
            allowed = kind in ALLOWED[guard]
            if allowed and status in (401, 403):
                problems.append(f"{method} {path} as {kind}: {status}, should be let through")
            if not allowed and status != 403:
                problems.append(f"{method} {path} as {kind}: {status}, want 403")
    assert not problems, "\n".join(problems)
