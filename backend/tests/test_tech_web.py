"""Live technology insights (/api/tech/insights, /api/tech/lookup). urllib is faked: no test touches the network."""

import gzip
import io
import json
import re
import urllib.request
from datetime import UTC, datetime, timedelta
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit

import pytest

from app import limits
from app.db import SessionLocal
from app.engine import tech_web
from app.models import Audit, AuditVersion, Resume, User
from tests.conftest import headers_for
from tests.test_resumes import DATA

SECRET = "Zanzibar Quantum Ledger"  # resume words that must never leave the server

WIKI_PAGES = {
    "Python (programming language)": "Python is a high-level, general-purpose programming language.",
    "React (software)": "React is a free and open-source front-end JavaScript library.",
    "Kubernetes": "Kubernetes is an open-source container orchestration system.",
    "C Sharp (programming language)": "C# is a general-purpose high-level programming language.",
    "Apache Kafka": "Apache Kafka is a distributed event store and stream-processing platform.",
    "PostgreSQL": "PostgreSQL is a free and open-source relational database management system.",
    "Jira (software)": "Jira is a software product developed by Atlassian for issue tracking.",
    "PyTorch": "PyTorch is a machine learning library.",
    "Selenium": "Selenium is a chemical element.",
    "Selenium (software)": "Selenium is a suite of tools for automating web browsers.",
    "Zig (programming language)": "Zig is a general-purpose programming language.",
}
DISAMBIGUATION = {"Jira", "Looker", "Looker (software)"}
TAGS = {
    "python": (2_200_000, ["django", "pandas", "reactjs"]),
    "reactjs": (470_000, ["javascript", "python", "redux"]),
    "kubernetes": (57_000, ["docker", "python", "kubectl"]),
    "c#": (1_600_000, [".net", "wpf"]),
    "apache-kafka": (33_000, ["java", "kubernetes"]),
    "postgresql": (178_000, ["sql", "python"]),
    "jira": (5_800, ["jira-rest-api"]),
    "pytorch": (25_000, ["python", "tensorflow"]),
    "selenium-webdriver": (57_000, ["java", "python"]),
    "zig": (1_000, ["c"]),
}
SYNONYMS = {"ziglang": "zig"}  # Stack Overflow answers a synonym with its main tag

RESUME = f"""Tess Tester
Platform engineer, {SECRET} programme

EXPERIENCE
- Built Python services on Kubernetes for the {SECRET}
- Python data pipelines feeding PostgreSQL
- React dashboards on top of Python APIs
- Tracked delivery in Jira, mentoring two engineers

SKILLS
React, Kubernetes
"""


def headers(retry_after: str | None = None) -> Message:
    message = Message()
    if retry_after:
        message["Retry-After"] = retry_after
    return message


class FakeResponse(io.BytesIO):
    def __init__(self, payload: dict, gzipped: bool = False) -> None:
        raw = json.dumps(payload).encode()
        super().__init__(gzip.compress(raw) if gzipped else raw)
        self.headers = {"Content-Encoding": "gzip"} if gzipped else {}


class FakeWeb:
    """Answers like Wikipedia and Stack Exchange; records every request so tests can inspect what left the server."""

    def __init__(self) -> None:
        self.urls: list[str] = []
        self.agents: list[str] = []
        self.failing: set[str] = set()  # "wikipedia", "stackexchange", or one title or tag that times out
        self.throttled = False

    def __call__(self, request: urllib.request.Request, timeout: float) -> FakeResponse:
        assert timeout == tech_web.TIMEOUT_SECONDS
        url = request.full_url
        self.urls.append(url)
        self.agents.append(request.get_header("User-agent") or "")
        parts = urlsplit(url)
        if parts.hostname == "en.wikipedia.org":
            return self.wikipedia(url, unquote(parts.path.rsplit("/", 1)[1]).replace("_", " "))
        if parts.hostname == "api.stackexchange.com":
            _, tag, method = parts.path.rsplit("/", 2)
            return self.stack(url, unquote(tag), method)
        raise AssertionError(f"unexpected host {url}")

    def wikipedia(self, url: str, title: str) -> FakeResponse:
        if "wikipedia" in self.failing or title in self.failing:
            raise URLError("timed out")
        if title in DISAMBIGUATION:
            return FakeResponse({"type": "disambiguation", "title": title, "extract": f"{title} may refer to:"})
        if title not in WIKI_PAGES:
            raise HTTPError(url, 404, "Not Found", headers(), None)
        slug = title.replace(" ", "_")
        return FakeResponse(
            {
                "type": "standard",
                "title": title,
                "extract": WIKI_PAGES[title],
                "content_urls": {"desktop": {"page": f"https://en.wikipedia.org/wiki/{slug}"}},
                "thumbnail": {"source": f"https://upload.wikimedia.org/{slug}.png"},
            }
        )

    def stack(self, url: str, tag: str, method: str) -> FakeResponse:
        if self.throttled:
            raise HTTPError(url, 429, "Too Many Requests", headers("60"), None)
        if "stackexchange" in self.failing or tag in self.failing:
            raise TimeoutError("timed out")
        tag = SYNONYMS.get(tag, tag)
        if tag not in TAGS:
            return FakeResponse({"items": []}, gzipped=True)
        count, related = TAGS[tag]
        if method == "info":
            return FakeResponse({"items": [{"name": tag, "count": count}]}, gzipped=True)
        return FakeResponse({"items": [{"name": tag, "count": count}] + [{"name": r} for r in related]}, gzipped=True)

    def stack_urls(self) -> list[str]:
        return [u for u in self.urls if "stackexchange" in u]


@pytest.fixture
def web(monkeypatch):
    tech_web.clear_cache()
    limits.tech_insights.reset()
    limits.tech_lookups.reset()
    fake = FakeWeb()
    monkeypatch.setattr(urllib.request, "urlopen", fake)
    yield fake
    tech_web.clear_cache()


def new_user(email: str = "tess@example.com") -> dict:
    with SessionLocal() as db:
        user = User(name="Tess Tester", email=email)
        db.add(user)
        db.commit()
        return headers_for(user)


def user_id(email: str = "tess@example.com") -> int:
    with SessionLocal() as db:
        return db.query(User).filter_by(email=email).one().id


def add_audit(text: str, at: datetime, title: str = "Platform role", email: str = "tess@example.com") -> None:
    with SessionLocal() as db:
        audit = Audit(owner_id=user_id(email), title=title)
        audit.versions.append(
            AuditVersion(index=0, note="Scan", jd_text="JD", resume_text=text, metrics={}, created_at=at)
        )
        db.add(audit)
        db.commit()


def add_resume(data: dict, at: datetime, title: str = "Builder resume", email: str = "tess@example.com") -> None:
    with SessionLocal() as db:
        db.add(Resume(owner_id=user_id(email), title=title, data=data, created_at=at, updated_at=at))
        db.commit()


def insights(client, auth: dict) -> dict:
    response = client.get("/api/tech/insights", headers=auth)
    assert response.status_code == 200, response.text
    return response.json()


def by_name(out: dict) -> dict[str, dict]:
    return {t["name"]: t for t in out["technologies"]}


NOW = datetime.now(UTC)


class TestAccess:
    def test_sign_in_required(self, client, web):
        assert client.get("/api/tech/insights").status_code == 401
        assert client.get("/api/tech/lookup", params={"q": "React"}).status_code == 401
        assert web.urls == []

    def test_each_route_has_its_own_daily_quota(self, client, web, monkeypatch):
        auth = new_user()
        monkeypatch.setattr(limits, "TECH_INSIGHTS_DAILY_QUOTA", 2)
        monkeypatch.setattr(limits, "TECH_LOOKUPS_DAILY_QUOTA", 1)
        assert client.get("/api/tech/insights", headers=auth).status_code == 200
        assert client.get("/api/tech/insights", headers=auth).status_code == 200
        limited = client.get("/api/tech/insights", headers=auth)
        assert limited.status_code == 429 and "Retry-After" in limited.headers
        assert client.get("/api/tech/lookup", params={"q": "React"}, headers=auth).status_code == 200
        assert client.get("/api/tech/lookup", params={"q": "React"}, headers=auth).status_code == 429


class TestInsights:
    def test_no_resume_means_no_technologies_and_no_web_calls(self, client, web):
        out = insights(client, new_user())
        assert out["resume_source"] is None and out["technologies"] == []
        assert out["fetched_at"]
        assert web.urls == []

    def test_technologies_from_the_latest_audit_most_prominent_first(self, client, web):
        auth = new_user()
        add_audit(RESUME, NOW)
        out = insights(client, auth)
        assert out["resume_source"]["kind"] == "audit"
        assert out["resume_source"]["title"] == "Platform role (v1.0)"
        names = [t["name"] for t in out["technologies"]]
        assert names[:3] == ["Python", "Kubernetes", "React"]  # 3 lines, then 2 and 2 by first mention
        assert {"PostgreSQL", "Jira"} <= set(names)
        assert "Mentoring" not in names  # leadership terms are not technologies
        techs = by_name(out)
        assert techs["Python"]["in_resume_lines"] == 3
        assert techs["Jira"]["category"] != "Other"  # an O*NET tool keeps its O*NET category

    def test_item_carries_live_facts_and_marks_related_technologies_the_user_has(self, client, web):
        auth = new_user()
        add_audit(RESUME, NOW)
        react = by_name(insights(client, auth))["React"]
        assert react["summary"].startswith("React is a free")
        assert react["url"] == "https://en.wikipedia.org/wiki/React_(software)"
        assert react["thumbnail"].startswith("https://upload.wikimedia.org/")
        assert react["popularity"] == {"questions": 470_000}
        assert react["related"] == ["javascript", "python", "redux"]  # the tag itself is dropped
        assert react["related_in_resume"] == ["python"]
        assert react["sources"] == [
            {"name": "Wikipedia", "url": "https://en.wikipedia.org/wiki/React_(software)", "ok": True},
            {"name": "Stack Overflow", "url": "https://stackoverflow.com/questions/tagged/reactjs", "ok": True},
        ]
        assert all(agent.startswith("Skora/") for agent in web.agents)

    def test_a_newer_builder_resume_wins_over_an_older_audit(self, client, web):
        auth = new_user()
        add_audit("Python and Kubernetes", NOW - timedelta(days=2))
        data = {**DATA, "skills": ["C#", "Kafka"], "experience": [], "summary": "Backend engineer."}
        add_resume(data, NOW)
        out = insights(client, auth)
        assert out["resume_source"]["kind"] == "resume" and out["resume_source"]["title"] == "Builder resume"
        assert {"C#", "Kafka"} <= set(by_name(out)) and "Kubernetes" not in by_name(out)

    def test_a_newer_audit_wins_over_an_older_builder_resume(self, client, web):
        auth = new_user()
        add_resume({**DATA, "skills": ["C#"]}, NOW - timedelta(days=2))
        add_audit("Kubernetes only", NOW)
        out = insights(client, auth)
        assert out["resume_source"]["kind"] == "audit"
        assert list(by_name(out)) == ["Kubernetes"]

    def test_capped_at_twelve(self, client, web):
        auth = new_user()
        many = "Python, Java, Kotlin, C#, Rust, C++, JavaScript, TypeScript, React, Angular, Vue, Django, Flask, Kafka"
        add_audit(many, NOW)
        assert len(insights(client, auth)["technologies"]) == tech_web.MAX_TECHNOLOGIES == 12

    def test_answers_are_cached_per_technology(self, client, web):
        auth = new_user()
        add_audit(RESUME, NOW)
        first = insights(client, auth)
        calls = len(web.urls)
        assert calls > 0
        second = insights(client, auth)
        assert len(web.urls) == calls  # nothing fetched again within 24 hours
        assert second["technologies"] == first["technologies"]
        assert second["fetched_at"] == first["fetched_at"]  # the age of the oldest fact shown
        tech_web.clear_cache()
        insights(client, auth)
        assert len(web.urls) == 2 * calls

    def test_a_failing_source_marks_only_that_source(self, client, web):
        auth = new_user()
        add_audit(RESUME, NOW)
        web.failing = {"stackexchange", "Kubernetes"}
        techs = by_name(insights(client, auth))
        python, kube = techs["Python"], techs["Kubernetes"]
        assert python["summary"] and python["popularity"] is None and python["related"] == []
        assert [s["ok"] for s in python["sources"]] == [True, False]
        assert kube["summary"] is None and [s["ok"] for s in kube["sources"]] == [False, False]

    def test_a_failure_is_kept_a_few_minutes_and_an_answer_a_day(self, client, web):
        auth = new_user()
        add_audit("Kubernetes", NOW)
        web.failing = {"Kubernetes"}
        insights(client, auth)
        expires, fetched, _ = tech_web._cache["wikipedia:kubernetes"]
        assert expires - fetched == tech_web.FAILURE_CACHE_SECONDS
        expires, fetched, _ = tech_web._cache["stackoverflow:kubernetes"]
        assert expires - fetched == tech_web.CACHE_SECONDS
        web.failing = set()
        assert by_name(insights(client, auth))["Kubernetes"]["summary"] is None  # still in the short failure cache
        tech_web._cache["wikipedia:kubernetes"] = (0.0, fetched, {"ok": False})  # the few minutes have passed
        assert by_name(insights(client, auth))["Kubernetes"]["summary"]

    def test_every_source_down_is_still_a_200(self, client, web):
        auth = new_user()
        add_audit(RESUME, NOW)
        web.failing = {"stackexchange", "wikipedia"}
        out = insights(client, auth)
        assert out["technologies"] and all(not s["ok"] for t in out["technologies"] for s in t["sources"])

    def test_disambiguation_pages_are_skipped(self, client, web):
        auth = new_user()
        add_audit("Tracked work in Jira, dashboards in Looker", NOW)
        techs = by_name(insights(client, auth))
        assert techs["Jira"]["summary"].startswith("Jira is a software product")
        assert techs["Jira"]["url"] == "https://en.wikipedia.org/wiki/Jira_(software)"
        # Wikipedia answered, it just has no article for it: no summary, no link, and not reported as a failure.
        assert techs["Looker"]["summary"] is None
        assert techs["Looker"]["sources"][0] == {"name": "Wikipedia", "url": None, "ok": True}
        assert not any("may refer to" in (t["summary"] or "") for t in techs.values())

    def test_throttling_pauses_stack_exchange(self, client, web):
        auth = new_user()
        add_audit(RESUME, NOW)
        web.throttled = True
        insights(client, auth)
        assert len(web.stack_urls()) <= tech_web.FETCH_WORKERS  # in-flight calls only; the rest wait out the pause
        tech_web._cache.clear()  # forget the failures but keep the pause
        before = len(web.stack_urls())
        insights(client, auth)
        assert len(web.stack_urls()) == before

    def test_only_technology_names_leave_the_server(self, client, web):
        auth = new_user()
        add_audit(RESUME, NOW)
        out = insights(client, auth)
        allowed_titles, allowed_tags = set(), set()
        for name in by_name(out):
            tech = tech_web.resolve(name, [])
            allowed_titles.update(tech_web._wiki_titles(tech))
            allowed_tags.add(tech_web.stack_tag(tech))
        assert web.urls
        for url in web.urls:
            parts = urlsplit(url)
            assert "zanzibar" not in url.lower() and "tess" not in url.lower()
            if parts.hostname == "en.wikipedia.org":
                assert unquote(parts.path.rsplit("/", 1)[1]).replace("_", " ") in allowed_titles
                assert parts.query == ""
            else:
                assert unquote(parts.path.split("/")[3]) in allowed_tags
                assert set(dict(p.split("=") for p in parts.query.split("&"))) <= {"site", "pagesize"}


class TestLookup:
    def test_looks_up_any_technology_by_alias_and_marks_the_users_own(self, client, web):
        auth = new_user()
        add_audit(RESUME, NOW)
        response = client.get("/api/tech/lookup", params={"q": "k8s"}, headers=auth)
        assert response.status_code == 200, response.text
        out = response.json()
        assert out["resume_source"]["kind"] == "audit"
        [kube] = out["technologies"]
        assert kube["name"] == "Kubernetes" and kube["category"] == "DevOps & IaC"
        assert kube["in_resume_lines"] == 2
        assert kube["summary"].startswith("Kubernetes is")
        assert kube["related_in_resume"] == ["python"]

    def test_unknown_technology_is_looked_up_by_its_own_name(self, client, web):
        out = client.get("/api/tech/lookup", params={"q": "Jira"}, headers=new_user()).json()
        [jira] = out["technologies"]
        assert jira["name"] == "Jira" and jira["in_resume_lines"] == 0 and out["resume_source"] is None
        assert jira["summary"].startswith("Jira is") and jira["popularity"] == {"questions": 5_800}

    def test_a_product_grouped_under_a_broader_term_is_looked_up_as_itself(self, client, web):
        auth = new_user()
        add_audit("Trained models in PyTorch\nServed PyTorch models on Kubernetes\nPython", NOW)
        [torch] = client.get("/api/tech/lookup", params={"q": "pytorch"}, headers=auth).json()["technologies"]
        assert torch["name"] == "PyTorch" and torch["category"] == "Data"  # not "Machine learning"
        assert torch["summary"] == "PyTorch is a machine learning library."
        assert torch["popularity"] == {"questions": 25_000}
        assert torch["in_resume_lines"] == 2

    def test_a_qualified_wikipedia_title_wins_over_the_plain_one(self, client, web):
        [selenium] = client.get("/api/tech/lookup", params={"q": "Selenium"}, headers=new_user()).json()["technologies"]
        assert selenium["summary"].startswith("Selenium is a suite of tools")  # not the chemical element
        assert selenium["popularity"] == {"questions": 57_000}

    def test_a_stack_overflow_tag_synonym_uses_its_main_tag(self, client, web):
        [zig] = client.get("/api/tech/lookup", params={"q": "Ziglang"}, headers=new_user()).json()["technologies"]
        assert zig["popularity"] == {"questions": 1_000} and zig["related"] == ["c"]
        assert zig["sources"][1] == {
            "name": "Stack Overflow",
            "url": "https://stackoverflow.com/questions/tagged/zig",
            "ok": True,
        }

    def test_nothing_found_is_not_a_failure(self, client, web):
        auth = new_user()
        out = client.get("/api/tech/lookup", params={"q": "Quuxly"}, headers=auth).json()
        [quux] = out["technologies"]
        assert quux["summary"] is None and quux["popularity"] is None
        assert quux["sources"] == [
            {"name": "Wikipedia", "url": None, "ok": True},
            {"name": "Stack Overflow", "url": None, "ok": True},
        ]
        [sre] = client.get("/api/tech/lookup", params={"q": "SRE"}, headers=auth).json()["technologies"]
        assert sre["sources"][1] == {"name": "Stack Overflow", "url": None, "ok": True}  # no tag to ask for

    def test_blank_or_long_query_is_rejected(self, client, web):
        auth = new_user()
        assert client.get("/api/tech/lookup", params={"q": "   "}, headers=auth).status_code == 422
        assert client.get("/api/tech/lookup", params={"q": "x" * 61}, headers=auth).status_code == 422
        assert client.get("/api/tech/lookup", headers=auth).status_code == 422
        assert web.urls == []


class TestMine:
    def test_names_from_the_latest_resume_without_web_calls_or_quota(self, client, web, monkeypatch):
        auth = new_user()
        monkeypatch.setattr(limits, "TECH_INSIGHTS_DAILY_QUOTA", 0)
        empty = client.get("/api/tech/mine", headers=auth).json()
        assert empty == {"resume_source": None, "technologies": []}
        add_audit(RESUME, NOW)
        out = client.get("/api/tech/mine", headers=auth).json()
        assert out["resume_source"]["title"] == "Platform role (v1.0)"
        assert out["technologies"][:3] == ["Python", "Kubernetes", "React"]
        assert web.urls == []

    def test_sign_in_required(self, client, web):
        assert client.get("/api/tech/mine").status_code == 401


@pytest.mark.parametrize(
    ("spelling", "name", "same"),
    [
        ("K8s", "Kubernetes", True),
        ("JS", "JavaScript", True),
        ("Golang", "Go", True),
        ("ML", "Machine learning", True),
        ("Amazon Web Services", "AWS", True),
        ("PBI", "Power BI", True),
        ("Apache Kafka", "Kafka", True),
        ("PyTorch", "Machine learning", False),
        ("Grafana", "Observability", False),
        ("EC2", "AWS", False),
        ("Express.js", "Node.js", False),
    ],
)
def test_an_alias_is_the_same_thing_or_a_grouped_product(spelling, name, same):
    assert tech_web.same_thing(spelling, name) is same


class TestDeployCsp:
    # Wikipedia serves the thumbnails tech_web passes on from Wikimedia's image hosts. Browsers only show them if
    # the deploy Content-Security-Policy's img-src allows those hosts; otherwise each Tech Search card logs a CSP error.
    THUMBNAIL_HOSTS = ["upload.wikimedia.org", "thumb.wikimedia.org"]

    @staticmethod
    def img_sources() -> list[str]:
        caddyfile = (Path(__file__).resolve().parents[2] / "deploy" / "Caddyfile").read_text()
        policy = re.search(r'Content-Security-Policy "([^"]+)"', caddyfile).group(1)
        return next(d.split()[1:] for d in policy.split(";") if d.split()[:1] == ["img-src"])

    @staticmethod
    def allows(source: str, host: str) -> bool:
        if not source.startswith("https://"):
            return False
        pattern = source.removeprefix("https://")
        return host == pattern or (pattern.startswith("*.") and host.endswith(pattern[1:]))

    def test_img_src_allows_wikipedia_thumbnail_hosts(self):
        sources = self.img_sources()
        for host in self.THUMBNAIL_HOSTS:
            assert any(self.allows(s, host) for s in sources), f"img-src {sources} blocks {host}"
