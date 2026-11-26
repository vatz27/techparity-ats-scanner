"""Load test for Apply-or-Skip Triage against a running API. Not part of CI.

Each simulated user triages --jds job descriptions against one resume, two at a time like the web app, and all users
run at once. Prints the total time per user and the p95 time per job description. Point it at a throwaway server with
the limits raised, e.g.

    DATABASE_URL=sqlite:////tmp/load.db REGISTRATIONS_PER_HOUR=1000 DAILY_TRIAGE_QUOTA=100000 \
        .venv/bin/uvicorn app.main:app --port 8011 --workers 2
    .venv/bin/python -m evals.load --url http://127.0.0.1:8011 --users 10 --jds 20
"""

import argparse
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

from evals.cases import ACCOUNTANT_JD, CLINICAL_JD, DATA_ANALYST_JD, DEVOPS_JD, MARKETING_JD, SDE_JD, SDE_RESUME

JDS = [SDE_JD, DEVOPS_JD, DATA_ANALYST_JD, CLINICAL_JD, MARKETING_JD, ACCOUNTANT_JD]
PASSWORD = "load-test-password"


def _token(client: httpx.Client, email: str) -> str:
    response = client.post("/api/auth/register", json={"name": "Load Test", "email": email, "password": PASSWORD})
    response.raise_for_status()
    return response.json()["token"]


def _user(url: str, index: int, jds: int, run: str) -> tuple[float, list[float]]:
    with httpx.Client(base_url=url, timeout=120) as client:
        headers = {"Authorization": f"Bearer {_token(client, f'load-{run}-{index}@example.com')}"}

        def one(n: int) -> float:
            started = time.perf_counter()
            body = {"resume_text": SDE_RESUME, "jd_text": JDS[n % len(JDS)], "title": f"Job {n + 1}"}
            client.post("/api/triage/scan", json=body, headers=headers).raise_for_status()
            return time.perf_counter() - started

        started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=2) as pool:
            times = list(pool.map(one, range(jds)))
        return time.perf_counter() - started, times


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://127.0.0.1:8011")
    parser.add_argument("--users", type=int, default=10)
    parser.add_argument("--jds", type=int, default=20)
    args = parser.parse_args()
    run = str(int(time.time()))
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        results = list(pool.map(lambda i: _user(args.url, i, args.jds, run), range(args.users)))
    per_jd = sorted(t for _, ts in results for t in ts)
    p95 = statistics.quantiles(per_jd, n=20)[-1] if len(per_jd) > 1 else per_jd[0]
    print(f"{args.users} users x {args.jds} JDs, 2 at a time per user")
    print(f"per batch: slowest {max(total for total, _ in results):.1f} s")
    print(f"per JD:    median {statistics.median(per_jd):.2f} s, p95 {p95:.2f} s")


if __name__ == "__main__":
    main()
