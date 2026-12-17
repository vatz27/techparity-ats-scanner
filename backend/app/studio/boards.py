"""Live openings from companies' own career pages (Greenhouse and Lever publish them as open JSON, no key needed).

A board's list is read without the job descriptions, so every open job of every company here fits in a few MB; the
description of a job worth showing is fetched on its own. Lists are refreshed in the background once they are an hour
old. Nothing about the person searching is sent: the same lists are read for everyone.
"""

import html
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

log = logging.getLogger(__name__)

GREENHOUSE = "https://boards-api.greenhouse.io/v1/boards/{}/jobs"
LEVER = "https://api.lever.co/v0/postings/{}"
# Companies that hire in the countries people here search: board id -> name. The jobs themselves are always live.
GREENHOUSE_BOARDS = {
    "stripe": "Stripe",
    "databricks": "Databricks",
    "mongodb": "MongoDB",
    "okta": "Okta",
    "zscaler": "Zscaler",
    "gitlab": "GitLab",
    "elastic": "Elastic",
    "rubrik": "Rubrik",
    "cloudflare": "Cloudflare",
    "datadog": "Datadog",
    "twilio": "Twilio",
    "coinbase": "Coinbase",
    "airbnb": "Airbnb",
    "figma": "Figma",
    "anthropic": "Anthropic",
    "agoda": "Agoda",
    "adyen": "Adyen",
    "celonis": "Celonis",
    "fivetran": "Fivetran",
    "hellofresh": "HelloFresh",
    "deliveroo": "Deliveroo",
    "monzo": "Monzo",
    "n26": "N26",
    "contentful": "Contentful",
    "trustpilot": "Trustpilot",
    "intercom": "Intercom",
    "tide": "Tide",
    "wise": "Wise",
    "careem": "Careem",
    "roblox": "Roblox",
    "toast": "Toast",
    "samsara": "Samsara",
    "reddit": "Reddit",
    "pinterest": "Pinterest",
    "robinhood": "Robinhood",
    "asana": "Asana",
    "smartsheet": "Smartsheet",
    "newrelic": "New Relic",
    "commvault": "Commvault",
    "sumologic": "Sumo Logic",
    "payoneer": "Payoneer",
    "qualtrics": "Qualtrics",
    "workato": "Workato",
    "inmobi": "InMobi",
    "glance": "Glance",
    "groww": "Groww",
    "razorpaysoftwareprivatelimited": "Razorpay",
    "druva": "Druva",
    "hackerrank": "HackerRank",
    "highradius": "HighRadius",
    "sigmoid": "Sigmoid",
    "netradyne": "Netradyne",
    "cloudsek": "CloudSEK",
    "observeai": "Observe.AI",
    "turing": "Turing",
}
LEVER_BOARDS = {
    "paytm": "Paytm",
    "meesho": "Meesho",
    "zeta": "Zeta",
    "cred": "CRED",
    "mindtickle": "Mindtickle",
    "jumpcloud": "JumpCloud",
    "fampay": "FamPay",
    "ninjavan": "Ninja Van",
}

TTL_SECONDS = 3600
FIRST_LOAD_SECONDS = 15
# Few at a time: each list is parsed in memory, and the server has 512 MB.
WORKERS = 6
MAX_DETAILS = 600
MAX_DETAIL_CHARS = 8000

Fetch = Callable[..., object]


class Boards:
    """Every company's open jobs, kept in memory. The first caller waits a moment for the first load and gets what has
    arrived; after that a stale list is served while a fresh one loads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._rows: dict[str, list[dict]] = {}
        self._loaded_at = 0.0
        self._loading: threading.Thread | None = None
        self._details: OrderedDict[str, str] = OrderedDict()

    def clear(self) -> None:
        thread = self._loading
        if thread:
            thread.join(FIRST_LOAD_SECONDS)
        with self._lock:
            self._rows, self._loaded_at, self._loading = {}, 0.0, None
            self._details.clear()

    def jobs(self, fetch: Fetch) -> list[dict]:
        with self._lock:
            stale = time.time() - self._loaded_at > TTL_SECONDS
            if stale and (self._loading is None or not self._loading.is_alive()):
                self._loading = threading.Thread(target=self._load, args=(fetch,), daemon=True)
                self._loading.start()
            loading, empty = self._loading, not self._rows
        if empty and loading:
            loading.join(FIRST_LOAD_SECONDS)
        with self._lock:
            return [row for rows in self._rows.values() for row in rows]

    def _load(self, fetch: Fetch) -> None:
        def one(kind: str, board: str, company: str) -> bool:
            try:
                rows = _greenhouse(fetch, board, company) if kind == "greenhouse" else _lever(fetch, board, company)
            except Exception as exc:  # one company's page being down never hides the others
                log.info("Company board %s failed: %s", board, exc)
                return False
            with self._lock:
                self._rows[board] = rows
            return True

        todo = [("greenhouse", b, c) for b, c in GREENHOUSE_BOARDS.items()]
        todo += [("lever", b, c) for b, c in LEVER_BOARDS.items()]
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            answered = list(pool.map(lambda t: one(*t), todo))
        with self._lock:
            # When nothing answered (no network), try again on the next search instead of in an hour.
            self._loaded_at = time.time() if any(answered) else 0.0

    def detail(self, fetch: Fetch, job: dict) -> str:
        """The job's full description as HTML, or "" when its page doesn't answer."""
        key = job["detail"]
        with self._lock:
            if key in self._details:
                self._details.move_to_end(key)
                return self._details[key]
        try:
            data = fetch(key)
        except Exception as exc:
            log.info("Job description failed: %s", exc)
            return ""
        text = _description(data if isinstance(data, dict) else {})[:MAX_DETAIL_CHARS]
        with self._lock:
            self._details[key] = text
            while len(self._details) > MAX_DETAILS:
                self._details.popitem(last=False)
        return text


def _description(data: dict) -> str:
    if "content" in data:  # Greenhouse sends its HTML escaped
        return html.unescape(str(data.get("content") or ""))
    lists = [x for x in data.get("lists") or [] if isinstance(x, dict)]
    parts = [data.get("descriptionPlain"), *(f"{x.get('text')}: {x.get('content')}" for x in lists)]
    return "\n".join(str(p) for p in [*parts, data.get("additionalPlain")] if p)


def _greenhouse(fetch: Fetch, board: str, company: str) -> list[dict]:
    data = fetch(GREENHOUSE.format(board))
    jobs = data.get("jobs") if isinstance(data, dict) else None
    return [
        {
            "title": j.get("title"),
            "company": company,
            "location": (j.get("location") or {}).get("name") or "",
            "url": j.get("absolute_url"),
            "posted_at": j.get("first_published") or j.get("updated_at"),
            "detail": f"{GREENHOUSE.format(board)}/{j.get('id')}",
        }
        for j in jobs or []
        if isinstance(j, dict) and j.get("title")
    ]


def _lever(fetch: Fetch, board: str, company: str) -> list[dict]:
    data = fetch(LEVER.format(board), {"mode": "json"})
    out = []
    for j in data if isinstance(data, list) else []:
        if not isinstance(j, dict) or not j.get("text"):
            continue
        where = j.get("categories") if isinstance(j.get("categories"), dict) else {}
        created = j.get("createdAt")
        country = COUNTRY_CODES.get(str(j.get("country") or ""), "")
        location = str(where.get("location") or "")
        out.append(
            {
                "title": j["text"],
                "company": company,
                "location": location
                if not country or country.lower() in location.lower()
                else f"{location}, {country}",
                "remote": j.get("workplaceType") == "remote",
                "url": j.get("hostedUrl"),
                "posted_at": created // 1000 if isinstance(created, int) else None,
                "detail": f"{LEVER.format(board)}/{j.get('id')}",
            }
        )
    return out


COUNTRY_CODES = {
    "IN": "India",
    "SG": "Singapore",
    "US": "United States",
    "GB": "United Kingdom",
    "AE": "United Arab Emirates",
    "AU": "Australia",
    "CA": "Canada",
    "DE": "Germany",
    "MY": "Malaysia",
    "NL": "Netherlands",
    "IE": "Ireland",
    "FR": "France",
    "SA": "Saudi Arabia",
    "QA": "Qatar",
    "NZ": "New Zealand",
    "JP": "Japan",
    "PH": "Philippines",
    "CH": "Switzerland",
}
