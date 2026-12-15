"""Live job search across free public job boards, plus deep links to the big job sites (ported from Profiletemplate).

Sources (no key needed): Himalayas, Remotive, Jobicy and Arbeitnow. Only the search terms (role, technology,
country) leave the server, never resume content. Each source's answer is cached for 15 minutes; a source that fails
or times out is reported as ok: false and the search goes on with the others.
"""

import hashlib
import json
import logging
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from urllib.parse import quote, quote_plus, urlencode

from app.studio import fit
from app.studio.text import plain

log = logging.getLogger(__name__)

USER_AGENT = "Skora/2.0 (job search)"
TIMEOUT_SECONDS = 10
CACHE_SECONDS = 900
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
_cache: dict[str, tuple[float, dict | None]] = {}
_cache_lock = threading.Lock()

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
    base["id"] = hashlib.md5((source + base["url"]).encode(), usedforsecurity=False).hexdigest()[:12]
    return base


def _himalayas(q: str, country: str) -> list[dict]:
    params = {"q": q, "page": 1}
    if country and country not in ("Anywhere", "Remote"):
        params["country"] = country
    data = _get("https://himalayas.app/jobs/api/search", params) or {}
    out = []
    for j in data.get("jobs") or []:
        if not isinstance(j, dict):
            continue
        salary = ""
        if isinstance(j.get("minSalary"), (int, float)) and isinstance(j.get("maxSalary"), (int, float)):
            salary = f"{_str(j.get('currency'))} {int(j['minSalary']):,}–{int(j['maxSalary']):,}".strip()
        out.append(
            _job(
                "Himalayas",
                title=_str(j.get("title")),
                company=_str(j.get("companyName")),
                logo=_str(j.get("companyLogo")),
                location=", ".join(_strs(j.get("locationRestrictions"), 6)) or "Worldwide",
                remote=True,
                url=_str(j.get("applicationLink")) or _str(j.get("guid")),
                posted_at=_date(j.get("pubDate")),
                salary=salary,
                tags=_strs(j.get("categories"), 6),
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


PROVIDERS = [("Himalayas", _himalayas), ("Remotive", _remotive), ("Jobicy", _jobicy), ("Arbeitnow", _arbeitnow)]


def _tokens(text: str) -> list[str]:
    return [w for w in re.split(r"[\s,/()|]+", text.lower()) if w and w not in STOP and len(w) > 1]


def _country_ok(job: dict, country: str, include_remote: bool) -> bool:
    if not country or country == "Anywhere":
        return True
    loc = job["location"].lower()
    if country == "Remote":
        return job["remote"]
    if (
        country.lower() in loc
        or (country == "United States" and re.search(r"\b(usa|us|united states|americas)\b", loc))
        or (country == "United Kingdom" and re.search(r"\b(uk|united kingdom|england|london)\b", loc))
        or (country in EUROPE and "europe" in loc)
        or (country in ("India", "Singapore", "Malaysia", "Japan", "Philippines") and "asia" in loc)
    ):
        return True
    return include_remote and job["remote"] and bool(re.search(r"worldwide|anywhere|global", loc))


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


def search(
    role: str,
    country: str = "",
    level: str = "",
    tech: str = "",
    include_remote: bool = True,
    limit: int = 60,
    profile: dict | None = None,
) -> dict:
    """{jobs, total, sources: [{name, ok, count}], links}. Each job gets a `fit` when a resume is given. `level` is
    one experience level or several, comma-separated; a job matching any of them is kept."""
    role, tech = role.strip()[:80], tech.strip()[:80]
    wanted = levels(level)
    q = role or tech
    if not q:
        raise ValueError("Enter a role or a technology to search for")
    with ThreadPoolExecutor(max_workers=len(PROVIDERS)) as pool:
        results = list(pool.map(lambda p: _run(p[0], p[1], q, country), PROVIDERS))
    sources, jobs = [], []
    for name, found in results:
        if found is None:
            sources.append({"name": name, "ok": False, "count": 0})
            continue
        sources.append({"name": name, "ok": True, "count": len(found)})
        jobs.extend(found)

    role_t, tech_t = _tokens(role), _tokens(tech)
    seen, scored = set(), []
    for j in jobs:
        if not j["url"] or not j["title"]:
            continue
        key = (j["title"].lower(), j["company"].lower())
        if key in seen:
            continue
        title, rest = j["title"].lower(), " ".join([" ".join(map(str, j["tags"])), j["snippet"]]).lower()
        score = sum(3 for t in role_t if t in title) + sum(1 for t in role_t if t in rest)
        score += sum(3 for t in tech_t if t in title) + sum(1 for t in tech_t if t in rest)
        if role_t and not any(t in title or t in rest for t in role_t) and not any(t in title for t in tech_t):
            continue
        if tech_t and not any(t in title or t in rest for t in tech_t):
            continue
        if not _country_ok(j, country, include_remote) or not _levels_ok(j, wanted):
            continue
        seen.add(key)
        j["match"] = score
        scored.append(j)
    scored.sort(key=lambda j: (j["match"], j["posted_at"] or ""), reverse=True)
    index = fit.ResumeIndex(profile) if profile else None
    out = []
    for j in scored[:limit]:
        item = {k: v for k, v in j.items() if k not in ("text", "match")}
        if index is not None:
            f = fit.job_fit(index, j)
            item["fit"] = {
                k: f[k] for k in ("score", "label", "matched", "partial", "missing", "total", "title_pct", "tips")
            }
        else:
            item["fit"] = None
        out.append(item)
    return {"jobs": out, "total": len(scored), "sources": sources, "links": search_links(role, country, tech)}
