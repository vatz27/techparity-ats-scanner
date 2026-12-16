"""Live job search across free public job boards and companies' own career pages, plus deep links to the big job sites.

Sources (no key needed): Himalayas, Remotive, Jobicy, Arbeitnow, Remote OK and the career pages in boards.py. Adzuna,
which covers every kind of job in most countries, joins in when ADZUNA_APP_ID and ADZUNA_APP_KEY are set. Only the
search terms (role, technology, country) leave the server, never resume content. Each source's answer is cached for 15
minutes; a source that fails or times out is reported as ok: false and the search goes on with the others.

With a resume and no role typed, the search is for the person: their own titles and the roles their skills point to,
every result scored against the resume and the best fits first.
"""

import hashlib
import json
import logging
import re
import threading
import time
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from urllib.parse import quote, quote_plus, urlencode

from app.config import settings
from app.engine.scan import find_terms
from app.engine.semantic.embedder import embed
from app.engine.techkb import BACKEND, FRONTEND, LANGUAGES, TERMS_BY_ID
from app.studio import fit
from app.studio.boards import Boards
from app.studio.catalog import match_roles
from app.studio.readiness import dicts
from app.studio.text import plain

log = logging.getLogger(__name__)

USER_AGENT = "Skora/2.0 (job search)"
TIMEOUT_SECONDS = 10
CACHE_SECONDS = 900
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
_cache: dict[str, tuple[float, dict | None]] = {}
_cache_lock = threading.Lock()
_boards = Boards()

HIMALAYAS_PAGES = 2
MAX_QUERIES = 3
MAX_QUERY_WORDS = 4
# Titles compared by meaning, and career-page descriptions read, in one search.
MAX_TITLES = 250
MAX_DETAILS = 40
DETAIL_WORKERS = 8
RESULTS = 100
# Title similarity (bge-small) of two jobs: unrelated ones sit near the low end, the same job near the high end.
TITLE_LOW, TITLE_HIGH = 0.58, 0.90
# Below this share of that range the two jobs have little in common.
TITLE_FLOOR = 0.2
# The lowest fit worth showing someone who asked for jobs that suit them.
MIN_FIT = 40

COUNTRIES = {  # display name -> Indeed host
    "India": "in.indeed.com",
    "Singapore": "sg.indeed.com",
    "United States": "www.indeed.com",
    "United Kingdom": "uk.indeed.com",
    "United Arab Emirates": "ae.indeed.com",
    "Australia": "au.indeed.com",
    "Canada": "ca.indeed.com",
    "Germany": "de.indeed.com",
    "Malaysia": "malaysia.indeed.com",
    "Netherlands": "nl.indeed.com",
    "Ireland": "ie.indeed.com",
    "France": "fr.indeed.com",
    "Saudi Arabia": "sa.indeed.com",
    "Qatar": "qa.indeed.com",
    "New Zealand": "nz.indeed.com",
    "Japan": "jp.indeed.com",
    "Philippines": "ph.indeed.com",
    "Switzerland": "ch.indeed.com",
}
# A posting often names only the city, or a short form of the country.
PLACES = {
    "India": r"india|bengaluru|bangalore|hyderabad|chennai|mumbai|pune|delhi|gurgaon|gurugram|noida|kolkata|ahmedabad"
    r"|coimbatore|kochi|jaipur|indore|tamil ?nadu|karnataka|maharashtra|telangana",
    "Singapore": r"singapore",
    "United States": r"usa|us|u\.s\.|united states|americas|new york|san francisco|seattle|austin|boston|chicago|denver"
    r"|los angeles|atlanta|dallas|washington|california|texas"
    r"|[a-z .]+, (?:ca|ny|tx|wa|ma|il|co|ga|fl|nc|va|pa|az|or|dc)",
    "United Kingdom": r"uk|united kingdom|england|scotland|wales|london|manchester|edinburgh|bristol|leeds|birmingham",
    "United Arab Emirates": r"uae|united arab emirates|dubai|abu dhabi|sharjah",
    "Australia": r"australia|sydney|melbourne|brisbane|perth|canberra",
    "Canada": r"canada|toronto|vancouver|montreal|ottawa|calgary|waterloo",
    "Germany": r"germany|deutschland|berlin|munich|münchen|hamburg|frankfurt|cologne|köln|stuttgart|düsseldorf",
    "Malaysia": r"malaysia|kuala lumpur|penang|selangor",
    "Netherlands": r"netherlands|amsterdam|rotterdam|utrecht|eindhoven|the hague",
    "Ireland": r"ireland|dublin|cork|galway",
    "France": r"france|paris|lyon|toulouse|nantes",
    "Saudi Arabia": r"saudi(?: arabia)?|ksa|riyadh|jeddah|dammam",
    "Qatar": r"qatar|doha",
    "New Zealand": r"new zealand|auckland|wellington|christchurch",
    "Japan": r"japan|tokyo|osaka",
    "Philippines": r"philippines|manila|cebu|makati|taguig",
    "Switzerland": r"switzerland|zurich|zürich|geneva|basel|lausanne",
}
_PLACE_RX = {c: re.compile(rf"(?<![a-z])(?:{rx})(?![a-z])") for c, rx in PLACES.items()}
_ANYWHERE = re.compile(r"worldwide|anywhere|global")
_REMOTE = re.compile(r"\bremote\b", re.I)
ADZUNA_CODES = {
    "India": "in",
    "Singapore": "sg",
    "United States": "us",
    "United Kingdom": "gb",
    "Australia": "au",
    "Canada": "ca",
    "Germany": "de",
    "Netherlands": "nl",
    "France": "fr",
    "New Zealand": "nz",
    "Switzerland": "ch",
}
EUROPE = {"Germany", "Netherlands", "Ireland", "France", "Switzerland", "United Kingdom"}
LEVEL_WORDS = {
    "Fresher": r"\b(intern|internship|junior|jr\.?|graduate|entry|trainee|associate|fresher|apprentice)\b",
    "Experienced": r"\b(senior|sr\.?|mid|ii|iii|engineer|developer|specialist|analyst|consultant)\b",
    "Manager": r"\b(lead|manager|principal|staff|head|architect|supervisor)\b",
    "Director & Executive": r"\b(director|vp|vice president|head of|chief|cto|cfo|coo|cio|cmo|president|executive)\b",
}
SENIORITY_MAP = {
    "Fresher": {"entry-level", "entry level", "junior", "intern", "internship"},
    "Experienced": {"mid-level", "mid level", "senior", "experienced"},
    "Manager": {"manager", "lead", "principal", "staff"},
    "Director & Executive": {"director", "executive", "vp", "c-level"},
}
STOP = {
    "and",
    "or",
    "the",
    "of",
    "for",
    "with",
    "a",
    "an",
    "in",
    "to",
    "&",
    "/",
    "-",
    "senior",
    "junior",
    "lead",
    "sr",
    "jr",
}


def fetch_json(url: str, params: dict | None = None) -> dict | None:
    """GET a JSON document. The only place this module touches the network (tests replace it)."""
    full = url + ("?" + urlencode(params) if params else "")
    request = urllib.request.Request(full, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read(MAX_RESPONSE_BYTES))


def _get(url: str, params: dict | None = None) -> dict | None:
    key = url + "?" + str(sorted((params or {}).items()))
    now = time.time()
    with _cache_lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < CACHE_SECONDS:
            return hit[1]
    data = fetch_json(url, params)
    with _cache_lock:
        if len(_cache) > 300:
            _cache.clear()
        _cache[key] = (now, data)
    return data


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()
    _boards.clear()


def _date(value) -> str | None:
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)) or str(value).isdigit():
            return datetime.fromtimestamp(int(value), UTC).isoformat()
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).isoformat()
    except (ValueError, OSError, OverflowError):
        return None


def _snippet(markup: str, n: int = 260) -> str:
    text = re.sub(r"\s+", " ", plain(markup or ""))
    return text[:n].rsplit(" ", 1)[0] + "…" if len(text) > n else text


def _str(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _strs(value, n: int) -> list[str]:
    return [str(x) for x in value if isinstance(x, (str, int, float))][:n] if isinstance(value, list) else []


def _job(source: str, **kw) -> dict:
    base = {
        "source": source,
        "title": "",
        "company": "",
        "location": "",
        "remote": False,
        "url": "",
        "posted_at": None,
        "salary": "",
        "tags": [],
        "level": "",
        "snippet": "",
        "logo": "",
    }
    desc = kw.pop("desc", None)
    base.update({k: v for k, v in kw.items() if v is not None})
    for key in ("title", "company", "location", "url", "salary", "level", "logo"):
        base[key] = plain(base[key]) if isinstance(base[key], str) else ""
    # Only http(s) links are returned, so a hostile feed can't plant a javascript: URL.
    if not re.match(r"^https?://", base["url"], re.I):
        base["url"] = ""
    if not re.match(r"^https?://", base["logo"], re.I):
        base["logo"] = ""
    if isinstance(desc, str) and desc:
        base["snippet"] = _snippet(desc)
        base["text"] = re.sub(r"\s+", " ", plain(desc))[:8000]  # full text, for fit scoring only (not returned)
    # Every place the posting names, for the country filter; `location` is the short form shown.
    base["places"] = kw.get("places") or base["location"]
    base["id"] = hashlib.md5((source + base["url"]).encode(), usedforsecurity=False).hexdigest()[:12]
    return base


def _himalayas(q: str, country: str) -> list[dict]:
    params = {"q": q}
    if country and country not in ("Anywhere", "Remote"):
        params["country"] = country
    found: list = []
    for page in range(1, HIMALAYAS_PAGES + 1):  # 20 to a page
        data = _get("https://himalayas.app/jobs/api/search", {**params, "page": page}) or {}
        found += data.get("jobs") or []
        if len(found) >= data.get("totalCount", 0):
            break
    out = []
    for j in found:
        if not isinstance(j, dict):
            continue
        places = _strs(j.get("locationRestrictions"), 300)
        salary = ""
        if isinstance(j.get("minSalary"), (int, float)) and isinstance(j.get("maxSalary"), (int, float)):
            salary = f"{_str(j.get('currency'))} {int(j['minSalary']):,}–{int(j['maxSalary']):,}".strip()
        out.append(
            _job(
                "Himalayas",
                title=_str(j.get("title")),
                company=_str(j.get("companyName")),
                logo=_str(j.get("companyLogo")),
                location=", ".join(places[:3]) + (f" +{len(places) - 3}" if len(places) > 3 else "") or "Worldwide",
                places=", ".join(places) or "Worldwide",
                remote=True,
                url=_str(j.get("applicationLink")) or _str(j.get("guid")),
                posted_at=_date(j.get("pubDate")),
                salary=salary,
                tags=[t.replace("-", " ") for t in _strs(j.get("categories"), 6)],
                level=", ".join(_strs(j.get("seniority"), 4)),
                desc=j.get("description") or j.get("excerpt"),
            )
        )
    return out


def _remotive(q: str, country: str) -> list[dict]:
    data = _get("https://remotive.com/api/remote-jobs", {"search": q, "limit": 60}) or {}
    return [
        _job(
            "Remotive",
            title=_str(j.get("title")),
            company=_str(j.get("company_name")),
            logo=_str(j.get("company_logo")),
            location=_str(j.get("candidate_required_location")) or "Worldwide",
            remote=True,
            url=_str(j.get("url")),
            posted_at=_date(j.get("publication_date")),
            salary=_str(j.get("salary")),
            tags=_strs(j.get("tags"), 6),
            desc=j.get("description"),
        )
        for j in data.get("jobs") or []
        if isinstance(j, dict)
    ]


def _jobicy(q: str, country: str) -> list[dict]:
    tag = (q.split() or [""])[0]
    data = _get("https://jobicy.com/api/v2/remote-jobs", {"count": 50, "tag": tag}) or {}
    return [
        _job(
            "Jobicy",
            title=_str(j.get("jobTitle")),
            company=_str(j.get("companyName")),
            logo=_str(j.get("companyLogo")),
            location=_str(j.get("jobGeo")) or "Worldwide",
            remote=True,
            url=_str(j.get("url")),
            posted_at=_date(j.get("pubDate")),
            tags=_strs(j.get("jobIndustry"), 4),
            level=_str(j.get("jobLevel")),
            desc=j.get("jobDescription") or j.get("jobExcerpt"),
        )
        for j in data.get("jobs") or []
        if isinstance(j, dict)
    ]


def _arbeitnow(q: str, country: str) -> list[dict]:
    if country not in ("", "Anywhere", "Remote", *EUROPE):
        return []
    data = _get("https://www.arbeitnow.com/api/job-board-api") or {}
    return [
        _job(
            "Arbeitnow",
            title=_str(j.get("title")),
            company=_str(j.get("company_name")),
            location=_str(j.get("location")) or "Germany",
            remote=bool(j.get("remote")),
            url=_str(j.get("url")),
            posted_at=_date(j.get("created_at")),
            tags=_strs(j.get("tags"), 6),
            desc=j.get("description"),
        )
        for j in data.get("data") or []
        if isinstance(j, dict)
    ]


def _remoteok(q: str, country: str) -> list[dict]:
    """The newest jobs of every kind; its terms ask for a followed link back to the posting on Remote OK."""
    data = _get("https://remoteok.com/api")
    return [
        _job(
            "Remote OK",
            title=_str(j.get("position")),
            company=_str(j.get("company")),
            location=_str(j.get("location")) or "Worldwide",
            remote=True,
            url=_str(j.get("url")),
            posted_at=_date(j.get("date")),
            salary=f"USD {int(j['salary_min']):,}–{int(j['salary_max']):,}" if j.get("salary_max") else "",
            tags=_strs(j.get("tags"), 6),
            desc=j.get("description"),
        )
        for j in (data if isinstance(data, list) else [])
        if isinstance(j, dict) and j.get("position")
    ]


def _adzuna(q: str, country: str) -> list[dict]:
    code = ADZUNA_CODES.get(country)
    if not code:
        return []
    keys = {"app_id": settings.adzuna_app_id, "app_key": settings.adzuna_app_key}
    params = {**keys, "results_per_page": 50, "what": q, "content-type": "application/json"}
    data = _get(f"https://api.adzuna.com/v1/api/jobs/{code}/search/1", params) or {}

    def name(value) -> str:
        return _str(value.get("display_name")) if isinstance(value, dict) else ""

    return [
        _job(
            "Adzuna",
            title=_str(j.get("title")),
            company=name(j.get("company")),
            location=name(j.get("location")) or country,
            places=f"{name(j.get('location'))}, {country}",
            url=_str(j.get("redirect_url")),
            posted_at=_date(j.get("created")),
            desc=j.get("description"),
        )
        for j in data.get("results") or []
        if isinstance(j, dict)
    ]


def _career_pages(q: str, country: str) -> list[dict]:
    out = []
    for row in _boards.jobs(fetch_json):
        job = _job(
            "Company site",
            title=_str(row["title"]),
            company=row["company"],
            location=_str(row["location"]),
            remote=bool(row.get("remote") or _REMOTE.search(row["location"])),
            url=_str(row["url"]),
            posted_at=_date(row["posted_at"]),
        )
        out.append({**job, "detail": row["detail"]})
    return out


# (name, function, whether the source searches by role; the others return everything they have once)
PROVIDERS = [
    ("Himalayas", _himalayas, True),
    ("Remotive", _remotive, True),
    ("Jobicy", _jobicy, True),
    ("Arbeitnow", _arbeitnow, False),
    ("Remote OK", _remoteok, False),
    ("Company sites", _career_pages, False),
]


def providers() -> list[tuple]:
    if settings.adzuna_app_id and settings.adzuna_app_key:
        return [("Adzuna", _adzuna, True), *PROVIDERS]
    return PROVIDERS


def _tokens(text: str) -> list[str]:
    return [w for w in re.split(r"[\s,/()|-]+", text.lower()) if w and w not in STOP and len(w) > 1]


def _country_ok(job: dict, country: str, include_remote: bool) -> bool:
    if not country or country == "Anywhere":
        return True
    loc = job["places"].lower()
    if country == "Remote":
        return job["remote"]
    named = _PLACE_RX.get(country)
    if (named.search(loc) if named else country.lower() in loc) or (country in EUROPE and "europe" in loc):
        return True
    if country in ("India", "Singapore", "Malaysia", "Japan", "Philippines") and re.search(r"\b(?:asia|apac)\b", loc):
        return True
    return include_remote and job["remote"] and bool(_ANYWHERE.search(loc))


def _level_ok(job: dict, level: str) -> bool:
    if not level or level == "Any" or level not in LEVEL_WORDS:
        return True
    lv = job["level"].lower()
    if lv and any(x in lv for x in SENIORITY_MAP.get(level, set())):
        return True
    title = job["title"].lower()
    hit = re.search(LEVEL_WORDS[level], title)
    if level == "Experienced":  # plain titles count as experienced unless they say lead / director / junior
        return not re.search(LEVEL_WORDS["Director & Executive"] + "|" + LEVEL_WORDS["Fresher"], title) and (
            bool(hit) or not lv
        )
    return bool(hit)


def levels(value: str) -> list[str]:
    """The known experience levels in a comma-separated list ("Fresher,Experienced"); unknown names are dropped."""
    return [part.strip() for part in value.split(",") if part.strip() in LEVEL_WORDS]


def _levels_ok(job: dict, wanted: list[str]) -> bool:
    """No level chosen means every level; otherwise the job fits at least one of the chosen ones."""
    return not wanted or any(_level_ok(job, level) for level in wanted)


def search_links(role: str, country: str, tech: str) -> list[dict]:
    q = " ".join(x for x in [role, tech] if x).strip()
    loc = "" if country in ("", "Anywhere", "Remote") else country
    indeed_host = COUNTRIES.get(country, "www.indeed.com")
    slug = re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")
    links = [
        {
            "name": "LinkedIn Jobs",
            "url": f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(q)}"
            + f"&location={quote_plus(loc or 'Worldwide')}"
            + ("&f_WT=2" if country == "Remote" else ""),
        },
        {
            "name": "Indeed",
            "url": f"https://{indeed_host}/jobs?q={quote_plus(q)}&l={quote_plus(loc)}"
            + ("&remotejob=1" if country == "Remote" else ""),
        },
        {
            "name": "Glassdoor",
            "url": f"https://www.glassdoor.com/Job/jobs.htm?sc.keyword={quote_plus(q)}&locKeyword={quote_plus(loc)}",
        },
        {
            "name": "Google Jobs",
            "url": f"https://www.google.com/search?q={quote_plus(q + ' jobs' + (' in ' + loc if loc else ''))}"
            + "&ibp=htl;jobs",
        },
    ]
    if country in ("India", "", "Anywhere"):
        links.append({"name": "Naukri", "url": f"https://www.naukri.com/{quote(slug)}-jobs"})
    if country in ("Singapore", "Malaysia"):
        host = "sg" if country == "Singapore" else "my"
        links.append({"name": "JobStreet", "url": f"https://www.jobstreet.com.{host}/{quote(slug)}-jobs"})
    if country in ("United Arab Emirates", "Saudi Arabia", "Qatar"):
        links.append({"name": "Bayt", "url": f"https://www.bayt.com/en/international/jobs/{quote(slug)}-jobs/"})
    return links


def _run(name: str, fn, q: str, country: str) -> tuple[str, list[dict] | None]:
    try:
        return name, fn(q, country)
    except Exception as exc:  # network errors, timeouts, bad JSON: the search goes on without this source
        log.info("Job source %s failed: %s", name, exc)
        return name, None


_TITLE_LEVEL = re.compile(
    r"\b(?:senior|sr|junior|jr|lead|principal|staff|associate|trainee|intern|i{1,3}|iv|v)\b\.?|\([^)]*\)", re.I
)


def _plain_title(title: str) -> str:
    """The job in a title, as a search term: "Senior Software Engineer II @ Acme | Remote" -> "Software Engineer"."""
    first = re.split(r"\s+(?:at|@|with)\s+|\s*[|,•·]\s*|\s+[-–—]\s+", plain(title).strip())[0]
    # "SDE-1 (Software Development Engineer)" is searched by what it stands for.
    spelled = re.fullmatch(r"[A-Z]{2,5}[- ]?\d?\s*\(([A-Z][^)]+ [^)]+)\)", first)
    if spelled:
        first = spelled[1]
    return " ".join(_TITLE_LEVEL.sub(" ", first).split()[:MAX_QUERY_WORDS])


def own_titles(data: dict) -> list[str]:
    """What to search for this person: their headline, their latest job and the role their skills fit best."""
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    jobs = [plain(e.get("role")) for e in dicts(data.get("experience"))[:1]]
    best = [r["title"] for r in match_roles(data, top=1) if len(r["matched"]) >= len(r["missing"])]
    names = [_plain_title(t) for t in [plain(personal.get("headline")), *jobs, *best]]
    return list({n.lower(): n for n in reversed(names) if n}.values())[::-1][:MAX_QUERIES]


def _title_sims(titles: list[str], own: list[str]) -> dict[str, float]:
    """How close each job title is to the person's own titles, 0 to 1. Without the model, by shared words."""
    if not titles or not own:
        return {}
    plain_titles = {t: _plain_title(t) or t for t in titles}
    try:
        vectors = embed([*own, *plain_titles.values()])
        raw = (vectors[len(own) :] @ vectors[: len(own)].T).max(axis=1)
        return {
            t: min(1.0, max(0.0, (float(v) - TITLE_LOW) / (TITLE_HIGH - TITLE_LOW)))
            for t, v in zip(titles, raw, strict=True)
        }
    except Exception as exc:  # the model isn't downloaded yet: titles are compared by their words instead
        log.info("Titles compared by words: %s", exc)
        mine = [set(_tokens(o)) for o in own]
        return {t: max(len(set(_tokens(p)) & m) / max(len(m), 1) for m in mine) for t, p in plain_titles.items()}


_SOFTWARE_TITLE = re.compile(
    r"\b(?:software|developer|programmer|sde|swe|full[- ]?stack|back[- ]?end|front[- ]?end|web|technical staff)\b", re.I
)
_CODE = {LANGUAGES, FRONTEND, BACKEND}
_MIN_CODE_TERMS = 3
# Words many different jobs share, so alone they don't make two titles related.
_COMMON_TITLE = {"engineer", "developer", "manager", "specialist", "executive", "officer", "analyst", "consultant"}


def _could_suit(index: fit.ResumeIndex, own: list[str]) -> Callable[[dict], bool]:
    """A quick test on a job's title, before the slower comparison by meaning: it shares a telling word with the
    person's titles, names a skill they have, or is software work and they write code."""
    words = {w for o in own for w in _tokens(o)} - _COMMON_TITLE
    codes = sum(TERMS_BY_ID[t].category in _CODE for t in index.terms) >= _MIN_CODE_TERMS

    def suits(job: dict) -> bool:
        title = job["title"]
        if words & set(_tokens(title)) or (codes and _SOFTWARE_TITLE.search(title)):
            return True
        return bool(set(find_terms(title)) & index.terms)

    return suits


def _freshness(posted_at: str | None) -> int:
    """A small push for new postings, whose applications are still read, and a small drop for old ones."""
    if not posted_at:
        return 0
    when = datetime.fromisoformat(posted_at)
    days = (datetime.now(UTC) - (when if when.tzinfo else when.replace(tzinfo=UTC))).days
    return 3 if days <= 3 else 1 if days <= 14 else -3 if days > 60 else 0


def _read_details(jobs: list[dict]) -> None:
    """Adds the description to career-page jobs, which come without one."""
    waiting = [j for j in jobs if j.get("detail") and not j.get("text")][:MAX_DETAILS]
    with ThreadPoolExecutor(max_workers=DETAIL_WORKERS) as pool:
        for job, markup in zip(waiting, pool.map(lambda j: _boards.detail(fetch_json, j), waiting), strict=True):
            text = re.sub(r"\s+", " ", plain(markup))
            job["text"], job["snippet"] = text, _snippet(text)


def _by_keywords(jobs: list[dict], role: str, tech: str) -> list[dict]:
    """Jobs naming the words the person typed, the most and the newest first."""
    role_t, tech_t = _tokens(role), _tokens(tech)
    scored = []
    for j in jobs:
        title, rest = j["title"].lower(), " ".join([" ".join(map(str, j["tags"])), j["snippet"]]).lower()
        score = sum(3 for t in role_t if t in title) + sum(1 for t in role_t if t in rest)
        score += sum(3 for t in tech_t if t in title) + sum(1 for t in tech_t if t in rest)
        if role_t and not any(t in title or t in rest for t in role_t) and not any(t in title for t in tech_t):
            continue
        if tech_t and not any(t in title or t in rest for t in tech_t):
            continue
        scored.append((score, j["posted_at"] or "", j))
    scored.sort(key=lambda row: row[:2], reverse=True)
    return [j for _, _, j in scored]


def _fetch(queries: list[str], country: str) -> tuple[list[dict], list[dict]]:
    """Every source's jobs for the queries, and how each source did."""
    calls = [(name, fn, q) for name, fn, searches in providers() for q in (queries if searches else queries[:1])]
    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        results = list(pool.map(lambda c: _run(c[0], c[1], c[2], country), calls))
    jobs, sources = [], {}
    for name, found in results:
        source = sources.setdefault(name, {"name": name, "ok": False, "count": 0})
        if found is not None:
            source["ok"] = True
            source["count"] += len(found)
            jobs.extend(found)
    return jobs, list(sources.values())


# The same job posted several times differs only in these words or in punctuation.
_WHERE_WORDS = re.compile(r"\b(?:remote|global|worldwide|contract|full[- ]time|hybrid|onsite)\b|[^\w\s+#./&]", re.I)


def _open_to(jobs: list[dict], country: str, wanted: list[str], include_remote: bool) -> list[dict]:
    """Jobs with a link, in the country and at the levels asked for, each once."""
    seen, out = set(), []
    for j in jobs:
        key = (" ".join(sorted(set(_tokens(_WHERE_WORDS.sub(" ", j["title"]))))), j["company"].lower())
        if not j["url"] or not j["title"] or key in seen:
            continue
        if _country_ok(j, country, include_remote) and _levels_ok(j, wanted):
            seen.add(key)
            out.append(j)
    return out


def search(
    role: str,
    country: str = "",
    level: str = "",
    tech: str = "",
    include_remote: bool = True,
    limit: int = RESULTS,
    profile: dict | None = None,
) -> dict:
    """{jobs, total, sources: [{name, ok, count}], links, searched}. Each job gets a `fit` when a resume is given, and
    the best fits come first. With a resume and nothing typed, the person's own titles are searched and only jobs that
    suit them are kept. `level` is one experience level or several, comma-separated; a job matching any is kept."""
    role, tech = role.strip()[:80], tech.strip()[:80]
    own = own_titles(profile) if profile else []
    typed = role or tech
    queries = [typed] if typed else own
    if not queries:
        raise ValueError("Enter a role or a technology to search for")
    found, sources = _fetch(queries, country)
    open_jobs = _open_to(found, country, levels(level), include_remote)
    links = search_links(role or queries[0], country, tech)
    if not profile:
        jobs = _by_keywords(open_jobs, role, tech)
        out = [{**_public(j), "fit": None} for j in jobs[:limit]]
        return {"jobs": out, "total": len(jobs), "sources": sources, "links": links, "searched": queries}

    index = fit.ResumeIndex(profile)
    suits = _could_suit(index, own)
    jobs = _by_keywords(open_jobs, role, tech) if typed else [j for j in open_jobs if suits(j)]
    sims = _title_sims(list(dict.fromkeys(j["title"] for j in jobs))[:MAX_TITLES], own)
    for j in jobs:
        j["title_sim"] = sims.get(j["title"])
    if not typed:
        jobs = [j for j in jobs if (j["title_sim"] or 0) >= TITLE_FLOOR]
    _read_details(sorted(jobs, key=lambda j: j["title_sim"] or 0, reverse=True))
    scored = [(fit.job_fit(index, j), j) for j in jobs]
    if not typed:
        scored = [(f, j) for f, j in scored if f["score"] >= MIN_FIT]
    scored.sort(
        key=lambda row: (row[0]["score"] + _freshness(row[1]["posted_at"]), row[1]["posted_at"] or ""), reverse=True
    )
    out = [{**_public(j), "fit": {k: f[k] for k in FIT_KEYS}} for f, j in scored[:limit]]
    return {"jobs": out, "total": len(scored), "sources": sources, "links": links, "searched": queries}


FIT_KEYS = ("score", "label", "matched", "partial", "missing", "total", "title_pct", "tips")


def _public(job: dict) -> dict:
    return {k: v for k, v in job.items() if k not in ("text", "places", "detail", "title_sim")}
