"""Live web facts about the technologies in a user's resume (Tech Search page).

Technologies come from the user's latest resume (the newest audit version, or the newest Resume builder resume if that
is newer), found with the same extractors the scan engine uses: the Tech KB (find_terms) and O*NET (find_tools).

Each technology is described from two free, keyless public APIs:
  Wikipedia REST summary   one-paragraph description, page URL, thumbnail (disambiguation pages are skipped)
  Stack Exchange API       Stack Overflow question count for the tag, and the tags most often used with it

Only technology names leave the server, never resume text. Answers are cached in process memory for 24 hours (a
failure for a few minutes), because keyless Stack Exchange allows about 300 requests a day per IP. A source that
answers 429 or 503, or sends a Stack Exchange backoff, is paused for the time it asks before it is called again.
A source that fails marks only that technology's source as ok: false; the call as a whole still succeeds. A source
that answers but has nothing about the technology (no article, no tag) is ok: true with no url: nothing failed.
"""

import gzip
import json
import logging
import re
import threading
import time
import urllib.request
from collections import Counter, defaultdict
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.error import HTTPError
from urllib.parse import quote, urlencode

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.engine import onet
from app.engine.scan import find_terms
from app.engine.techkb import LEADERSHIP, TERMS, TERMS_BY_ID
from app.models import Audit, AuditVersion, Resume
from app.studio.text import render_text

log = logging.getLogger(__name__)

USER_AGENT = f"Skora/2.0 (+{settings.public_base_url}; technology insights)"
WIKIPEDIA = "Wikipedia"
STACK_OVERFLOW = "Stack Overflow"
WIKI_SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/"
STACK_API_URL = "https://api.stackexchange.com/2.3/tags/"
STACK_TAG_PAGE = "https://stackoverflow.com/questions/tagged/"

MAX_TECHNOLOGIES = 12
MAX_RELATED = 8
MAX_SUMMARY_CHARS = 700
MAX_TAG_CHARS = 35  # Stack Overflow's own tag length limit
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
TIMEOUT_SECONDS = 6
DEADLINE_SECONDS = 15  # the whole page waits at most this long; slower answers still land in the cache
FETCH_WORKERS = 6  # parallel requests across both sources, well under either site's limits
CACHE_SECONDS = 24 * 3600
FAILURE_CACHE_SECONDS = 300
DEFAULT_PAUSE_SECONDS = 300
MAX_CACHE_ENTRIES = 2000
STACK_THROTTLE_ERROR_ID = 502  # Stack Exchange's throttle_violation

# Tech KB id -> Wikipedia article in its programming sense. Terms not listed try "<name> (software)", then
# "<name> (programming language)", then "<name>": Wikipedia qualifies a title exactly when the plain one means something
# else ("Selenium" is the element, "Cypress" the tree), so the qualified titles go first.
WIKI_TITLES = {
    "python": "Python (programming language)",
    "java": "Java (programming language)",
    "kotlin": "Kotlin (programming language)",
    "csharp": "C Sharp (programming language)",
    "go": "Go (programming language)",
    "rust": "Rust (programming language)",
    "vba": "Visual Basic for Applications",
    "react": "React (software)",
    "angular": "Angular (web framework)",
    "vue": "Vue.js",
    "microfrontends": "Micro frontend",
    "wpf": "Windows Presentation Foundation",
    "spring": "Spring Framework",
    "django": "Django (web framework)",
    "flask": "Flask (web framework)",
    "wcf": "Windows Communication Foundation",
    "kafka": "Apache Kafka",
    "sqs": "Amazon Simple Queue Service",
    "biztalk": "Microsoft BizTalk Server",
    "aws": "Amazon Web Services",
    "azure": "Microsoft Azure",
    "gcp": "Google Cloud Platform",
    "serverless": "Serverless computing",
    "onprem": "On-premises software",
    "docker": "Docker (software)",
    "terraform": "Terraform (software)",
    "cloudformation": "AWS CloudFormation",
    "ansible": "Ansible (software)",
    "jenkins": "Jenkins (software)",
    "gitlabci": "GitLab",
    "azuredevops": "Azure DevOps Server",
    "sqlserver": "Microsoft SQL Server",
    "efcore": "Entity Framework",
    "dynamodb": "Amazon DynamoDB",
    "spark": "Apache Spark",
    "snowflake": "Snowflake Inc.",
    "ssis": "SQL Server Integration Services",
    "airflow": "Apache Airflow",
    "llm": "Large language model",
    "cloudarchitecture": "Cloud computing architecture",
    "systemdesign": "Systems design",
    "lowcode": "Low-code development platform",
    "monolith": "Monolithic application",
    "oauth": "OAuth",
    "sso": "Single sign-on",
    "zerotrust": "Zero trust architecture",
    "compliance": "Regulatory compliance",
    "unittesting": "Test automation",
    "e2etesting": "System testing",
    "observability": "Observability (software)",
    "sre": "Site reliability engineering",
    "spfx": "SharePoint",
    "powerplatform": "Microsoft Power Platform",
    "dynamics": "Microsoft Dynamics 365",
    "sap": "SAP ERP",
    "buildscripts": "Build automation",
    "scala": "Scala (programming language)",
    "rest": "REST",
    "ec2": "Amazon Elastic Compute Cloud",
    "s3": "Amazon S3",
    "rds": "Amazon Relational Database Service",
    "redshift": "Amazon Redshift",
    "azuresql": "Microsoft Azure SQL Database",
    "dbt": "Data build tool",
    "zephyr": "Zephyr (operating system)",
    "freshdesk": "Freshworks",
    # No article in the programming sense (Locust is the insect, DMLT a networking term): nothing is asked.
    "locust": "",
    "dmlt": "",
}

# Tech KB id -> Stack Overflow tag, where it isn't the lower-cased name. "" means no meaningful tag.
STACK_TAGS = {
    "csharp": "c#",
    "react": "reactjs",
    "vue": "vue.js",
    "nextjs": "next.js",
    "microfrontends": "micro-frontend",
    "tailwind": "tailwind-css",
    "rest": "rest",
    "nodejs": "node.js",
    "dotnet": ".net",
    "spring": "spring-boot",
    "kafka": "apache-kafka",
    "sqs": "amazon-sqs",
    "eventhubs": "azure-eventhub",
    "aws": "amazon-web-services",
    "gcp": "google-cloud-platform",
    "arm": "azure-resource-manager",
    "cloudformation": "aws-cloudformation",
    "cicd": "continuous-integration",
    "githubactions": "github-actions",
    "gitlabci": "gitlab-ci",
    "sqlserver": "sql-server",
    "oracle": "oracle-database",
    "efcore": "entity-framework-core",
    "dynamodb": "amazon-dynamodb",
    "cosmosdb": "azure-cosmosdb",
    "spark": "apache-spark",
    "snowflake": "snowflake-cloud-data-platform",
    "machinelearning": "machine-learning",
    "llm": "large-language-model",
    "eventdriven": "event-driven",
    "ddd": "domain-driven-design",
    "monolith": "monolithic",
    "oauth": "oauth-2.0",
    "sso": "single-sign-on",
    "unittesting": "unit-testing",
    "e2etesting": "e2e-testing",
    "powerplatform": "powerapps",
    "logicapps": "azure-logic-apps",
    "dynamics": "dynamics-365",
    "sap": "sap-erp",
    "selenium": "selenium-webdriver",
    "powerbi": "powerbi",
    "tableau": "tableau-api",
    "qlik": "qliksense",
    "ec2": "amazon-ec2",
    "s3": "amazon-s3",
    "rds": "amazon-rds",
    "redshift": "amazon-redshift",
    "bigquery": "google-bigquery",
    "cloudsql": "google-cloud-sql",
    "gce": "google-compute-engine",
    "azuresql": "azure-sql-database",
    "azurevm": "azure-virtual-machine",
    "jetpackcompose": "android-jetpack-compose",
    "tokio": "rust-tokio",
    "nexus": "nexus",
    "newrelic": "newrelic",
    "burpsuite": "burp",
    "owaspzap": "zap",
    "llamaindex": "llama-index",
    "metaflow": "netflix-metaflow",
    "abtesting": "ab-testing",
    "armcortex": "cortex-m",
    "ble": "bluetooth-lowenergy",
    "bmcremedy": "remedy",
    "onprem": "",
    "buildscripts": "",
    "cloudarchitecture": "",
    "systemdesign": "",
    "lowcode": "",
    "zerotrust": "",
    "compliance": "",
    "sre": "",
    # Not programming topics: a same-named Stack Overflow tag would be about something else (ppc is PowerPC).
    "ppc": "",
    "gst": "",
    "bbs": "",
    "leveyjennings": "",
    "iqc": "",
    "cpa": "",
    "acca": "",
    "dmlt": "",
    "bscmlt": "",
}

_TAG_INVALID = re.compile(r"[^a-z0-9+#.]+")


@dataclass(frozen=True)
class Technology:
    name: str
    category: str
    lines: int  # resume lines that mention it
    position: int  # first mention, for a stable order among equals
    term_id: str | None = None


@dataclass(frozen=True)
class ResumeSource:
    kind: str  # "audit" or "resume"
    title: str
    updated_at: datetime
    text: str


# --- Which resume, which technologies ---


def latest_resume(db: Session, owner_id: int) -> ResumeSource | None:
    """The newer of the user's latest audit version and latest Resume builder resume, or None if they have neither."""
    version = db.scalar(
        select(AuditVersion)
        .join(Audit)
        .where(Audit.owner_id == owner_id)
        .order_by(AuditVersion.created_at.desc(), AuditVersion.id.desc())
        .limit(1)
    )
    resume = db.scalar(
        select(Resume).where(Resume.owner_id == owner_id).order_by(Resume.updated_at.desc(), Resume.id.desc()).limit(1)
    )
    if resume is not None and (version is None or resume.updated_at >= version.created_at):
        return ResumeSource("resume", resume.title, resume.updated_at, render_text(resume.data))
    if version is not None:
        title = f"{version.audit.title} ({version.label})"
        return ResumeSource("audit", title, version.created_at, version.resume_text)
    return None


def _onet_tools(text: str) -> list[tuple[onet.Tool, str, int]]:
    try:
        return onet.find_tools(text)
    except OSError as error:  # O*NET files missing and not downloadable: Tech KB technologies still work
        log.warning("O*NET unavailable for tech insights: %s", error)
        return []


def resume_technologies(text: str) -> list[Technology]:
    """Every technology in the resume, most prominent first: most lines mentioning it, then earliest mention."""
    kb_lines: Counter[str] = Counter()
    for line in text.splitlines():
        kb_lines.update(find_terms(line).keys())
    found = [
        Technology(hit.term.name, hit.term.category, max(kb_lines[term_id], 1), hit.position, term_id)
        for term_id, hit in find_terms(text).items()
        if hit.term.category != LEADERSHIP  # soft skills, not technologies
    ]

    known = {tech.name.lower() for tech in found}
    tool_lines: dict[str, set[int]] = defaultdict(set)
    first: dict[str, tuple[onet.Tool, str, int]] = {}
    for tool, spelling, start in _onet_tools(text):
        if spelling.lower() in known or find_terms(spelling):
            continue  # the Tech KB already covers it ("GitHub" inside "GitHub Actions")
        tool_lines[tool.name].add(text.count("\n", 0, start))
        first.setdefault(tool.name, (tool, spelling, start))
    for name, (tool, spelling, start) in first.items():
        category = min(tool.specific_categories, default="Tool")
        found.append(Technology(spelling, category, len(tool_lines[name]), start))

    found.sort(key=lambda tech: (-tech.lines, tech.position))
    return found


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9+#]+", "", text.lower())


def _abbreviations(text: str) -> set[str]:
    """ "ml" for "Machine learning" (initials), "pbi" for "Power BI" (capitals)."""
    initials = "".join(word[0] for word in re.findall(r"[A-Za-z0-9]+", text))
    capitals = "".join(ch for ch in text if ch.isupper())
    return {initials.lower(), capitals.lower()} - {""}


def same_thing(spelling: str, name: str) -> bool:
    """Whether a Tech KB alias names the term itself (K8s, JS, Golang, Postgres, Amazon Web Services) rather than one
    product the term groups (PyTorch and TensorFlow under Machine learning, Grafana under Observability)."""
    s, n = _key(spelling), _key(name)
    if not s or not n:
        return False
    numeronym = re.fullmatch(r"([a-z])(\d+)([a-z])", s)  # K8s: K, 8 letters, s
    if numeronym and n[0] == numeronym[1] and n[-1] == numeronym[3] and len(n) - 2 == int(numeronym[2]):
        return True
    return s in n or n in s or s in _abbreviations(name) or n in _abbreviations(spelling)


def _lines_mentioning(text: str, name: str) -> int:
    pattern = re.compile(r"(?<![\w.+#])" + re.escape(name) + r"(?![\w+#])", re.IGNORECASE)
    return sum(1 for line in text.splitlines() if pattern.search(line))


def resolve(query: str, in_resume: list[Technology], text: str = "") -> Technology:
    """A searched name as a Technology: the Tech KB term it spells, with its resume line count. An alias that names
    one product of a broader term (PyTorch) is looked up as itself, in the term's category, and counted in the resume
    text by its own name."""
    q = query.strip()
    spelled = [t for t in TERMS if q.lower() in {s.lower() for s in t.spellings}]
    term = next((t for t in spelled if t.name.lower() == q.lower()), spelled[0] if spelled else None)
    if term and not same_thing(q, term.name):
        spelling = next(s for s in term.spellings if s.lower() == q.lower())
        mine = next((t for t in in_resume if t.name.lower() == spelling.lower()), None)
        lines = mine.lines if mine else _lines_mentioning(text, spelling)
        return Technology(spelling, term.category, lines, 0)
    name, term_id = (term.name, term.id) if term else (q, None)
    mine = next((t for t in in_resume if (term_id and t.term_id == term_id) or t.name.lower() == name.lower()), None)
    category = term.category if term else (mine.category if mine else "Other")
    return Technology(name, category, mine.lines if mine else 0, 0, term_id)


# --- Talking to the web ---


def fetch_json(url: str) -> dict:
    """GET a JSON document. The only place this module touches the network."""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json", "Accept-Encoding": "gzip"}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        body = response.read(MAX_RESPONSE_BYTES)
        if response.headers.get("Content-Encoding") == "gzip":  # Stack Exchange always compresses
            body = gzip.decompress(body)
    return json.loads(body)


_cache: dict[str, tuple[float, float, dict]] = {}  # key -> (expires, fetched, value)
_paused_until: dict[str, float] = {}
_lock = threading.Lock()


class SourcePaused(Exception):
    """The source asked us to back off; it isn't called until the pause ends."""


def clear_cache() -> None:
    with _lock:
        _cache.clear()
        _paused_until.clear()


def _pause(source: str, seconds: float) -> None:
    with _lock:
        _paused_until[source] = max(_paused_until.get(source, 0.0), time.time() + seconds)


def _check_pause(source: str) -> None:
    with _lock:
        if _paused_until.get(source, 0.0) > time.time():
            raise SourcePaused(source)


def _retry_after(error: HTTPError) -> float:
    value = error.headers.get("Retry-After") if error.headers else None
    return float(value) if value and value.isdigit() else DEFAULT_PAUSE_SECONDS


def _cached(key: str, load: Callable[[], dict]) -> dict:
    """load()'s answer, kept 24 hours; a failure ({"ok": False}) is kept a few minutes so nothing is hammered."""
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and hit[0] > now:
            return {**hit[2], "fetched_at": hit[1]}
    try:
        value, ttl = load(), CACHE_SECONDS
    except Exception as error:  # network errors, timeouts, throttling, bad JSON: only this source is marked failed
        log.info("Tech insight %s failed: %s", key, error)
        value, ttl = {"ok": False}, FAILURE_CACHE_SECONDS
    with _lock:
        if len(_cache) >= MAX_CACHE_ENTRIES:
            for stale in [k for k, entry in _cache.items() if entry[0] <= now]:
                del _cache[stale]
            if len(_cache) >= MAX_CACHE_ENTRIES:
                _cache.clear()
        _cache[key] = (now + ttl, now, value)
    return {**value, "fetched_at": now}


def _https(value: object) -> str | None:
    return value if isinstance(value, str) and value.startswith("https://") else None


def _wiki_titles(tech: Technology) -> list[str]:
    if tech.term_id in WIKI_TITLES:
        return [WIKI_TITLES[tech.term_id]] if WIKI_TITLES[tech.term_id] else []
    return [f"{tech.name} (software)", f"{tech.name} (programming language)", tech.name]


def _load_wikipedia(titles: list[str]) -> dict:
    for title in titles:
        _check_pause(WIKIPEDIA)
        try:
            page = fetch_json(WIKI_SUMMARY_URL + quote(title.replace(" ", "_"), safe=""))
        except HTTPError as error:
            if error.code == 404:
                continue
            if error.code in (429, 503):
                _pause(WIKIPEDIA, _retry_after(error))
            raise
        if page.get("type") == "disambiguation" or not page.get("extract"):
            continue
        summary = str(page["extract"]).strip()
        if len(summary) > MAX_SUMMARY_CHARS:
            summary = summary[:MAX_SUMMARY_CHARS].rsplit(" ", 1)[0] + "…"
        desktop = (page.get("content_urls") or {}).get("desktop") or {}
        return {
            "ok": True,
            "summary": summary,
            "url": _https(desktop.get("page")),
            "thumbnail": _https((page.get("thumbnail") or {}).get("source")),
        }
    return {"ok": True}  # Wikipedia answered but has no article in a programming sense: kept for a day


def wikipedia(tech: Technology) -> dict:
    titles = _wiki_titles(tech)
    if not titles:
        return {"ok": True}  # no article to ask for: nothing to show, nothing failed
    return _cached(f"wikipedia:{titles[-1].lower()}", lambda: _load_wikipedia(titles))


def stack_tag(tech: Technology) -> str:
    if tech.term_id in STACK_TAGS:
        return STACK_TAGS[tech.term_id]
    return _TAG_INVALID.sub("-", tech.name.lower()).strip("-")[:MAX_TAG_CHARS]


def _stack_get(tag: str, method: str, **params: str | int) -> dict:
    _check_pause(STACK_OVERFLOW)
    url = f"{STACK_API_URL}{quote(tag, safe='')}/{method}?{urlencode({'site': 'stackoverflow', **params})}"
    try:
        data = fetch_json(url)
    except HTTPError as error:
        body = error.read().decode("utf-8", "replace") if error.fp else ""
        if error.code in (429, 503) or f'"error_id":{STACK_THROTTLE_ERROR_ID}' in body.replace(" ", ""):
            _pause(STACK_OVERFLOW, _retry_after(error))
        raise
    if data.get("backoff"):
        _pause(STACK_OVERFLOW, float(data["backoff"]))
    return data


def _load_stack_overflow(tag: str) -> dict:
    items = _stack_get(tag, "info").get("items") or []
    # A tag synonym ("k8s", "selenium") answers with its main tag ("kubernetes", "selenium-webdriver"): use that one.
    info = next((item for item in items if item.get("name") == tag), items[0] if len(items) == 1 else None)
    if info is None or not info.get("name"):
        return {"ok": True}  # Stack Overflow answered: there is no such tag
    tag = str(info["name"])
    related = _stack_get(tag, "related", pagesize=MAX_RELATED + 2).get("items") or []
    return {
        "ok": True,
        "questions": int(info.get("count") or 0),
        "related": [r["name"] for r in related if r.get("name") and r["name"] != tag][:MAX_RELATED],
        "url": STACK_TAG_PAGE + quote(tag, safe=""),
    }


def stack_overflow(tech: Technology) -> dict:
    tag = stack_tag(tech)
    if not tag:
        return {"ok": True}  # no meaningful tag for it: nothing to ask, nothing failed
    return _cached(f"stackoverflow:{tag}", lambda: _load_stack_overflow(tag))


# --- The response ---


def resume_keys(techs: list[Technology]) -> set[str]:
    """Spellings of the resume's technologies as Stack Overflow tags, to mark related tags the user also has."""
    keys: set[str] = set()
    for tech in techs:
        keys.add(stack_tag(tech))
        term = TERMS_BY_ID.get(tech.term_id or "")
        for spelling in term.spellings if term else (tech.name,):
            keys.add(_TAG_INVALID.sub("-", spelling.lower()).strip("-"))
    keys.discard("")
    return keys


def _item(tech: Technology, wiki: dict, stack: dict, mine: set[str]) -> dict:
    related = stack.get("related", [])
    return {
        "name": tech.name,
        "category": tech.category,
        "in_resume_lines": tech.lines,
        "summary": wiki.get("summary"),
        "url": wiki.get("url"),
        "thumbnail": wiki.get("thumbnail"),
        "popularity": {"questions": stack["questions"]} if "questions" in stack else None,
        "related": related,
        "related_in_resume": [name for name in related if name in mine],
        "sources": [
            {"name": WIKIPEDIA, "url": wiki.get("url"), "ok": wiki["ok"]},
            {"name": STACK_OVERFLOW, "url": stack.get("url"), "ok": stack["ok"]},
        ],
    }


def _answer(future: Future) -> dict:
    return future.result() if future.done() and not future.cancelled() else {"ok": False}


def describe(techs: list[Technology], mine: set[str]) -> tuple[list[dict], datetime]:
    """Live facts for each technology, fetched in parallel, and when the oldest fact shown was fetched."""
    pool = ThreadPoolExecutor(max_workers=FETCH_WORKERS)
    wiki = [pool.submit(wikipedia, tech) for tech in techs]
    stack = [pool.submit(stack_overflow, tech) for tech in techs]
    wait([*wiki, *stack], timeout=DEADLINE_SECONDS)
    pool.shutdown(wait=False, cancel_futures=True)
    answers = [(_answer(w), _answer(s)) for w, s in zip(wiki, stack, strict=True)]
    times = [a["fetched_at"] for pair in answers for a in pair if a["ok"] and "fetched_at" in a]
    fetched = datetime.fromtimestamp(min(times), UTC) if times else datetime.now(UTC)
    items = [_item(tech, w, s, mine) for tech, (w, s) in zip(techs, answers, strict=True)]
    return items, fetched


def _response(source: ResumeSource | None, items: list[dict], fetched: datetime) -> dict:
    resume = {"kind": source.kind, "title": source.title, "updated_at": source.updated_at} if source else None
    return {"resume_source": resume, "technologies": items, "fetched_at": fetched}


def insights(db: Session, owner_id: int) -> dict:
    """GET /api/tech/insights: the user's resume technologies (at most MAX_TECHNOLOGIES) with live web facts."""
    source = latest_resume(db, owner_id)
    techs = resume_technologies(source.text) if source else []
    items, fetched = describe(techs[:MAX_TECHNOLOGIES], resume_keys(techs))
    return _response(source, items, fetched)


def mine(db: Session, owner_id: int) -> dict:
    """GET /api/tech/mine: the names of the technologies in the user's latest resume, most prominent first, without
    the live facts (no outbound call). Job openings searches with them when it opens."""
    source = latest_resume(db, owner_id)
    techs = resume_technologies(source.text) if source else []
    resume = {"kind": source.kind, "title": source.title, "updated_at": source.updated_at} if source else None
    return {"resume_source": resume, "technologies": [t.name for t in techs[:MAX_TECHNOLOGIES]]}


def lookup(db: Session, owner_id: int, query: str) -> dict:
    """GET /api/tech/lookup: live web facts for any one technology, marked against the user's resume."""
    source = latest_resume(db, owner_id)
    techs = resume_technologies(source.text) if source else []
    items, fetched = describe([resolve(query, techs, source.text if source else "")], resume_keys(techs))
    return _response(source, items, fetched)
