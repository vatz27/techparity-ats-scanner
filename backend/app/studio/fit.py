"""Per-job ATS fit: how well a resume matches one job posting.

Extracts the skills a job description asks for (grouped by category), then checks each one against the resume:
matched (same skill), partial (an equivalent skill, e.g. Azure for AWS) or missing. The overall score blends
skill coverage with job-title fit, career-level fit and years of experience. Runs locally; nothing is sent out.

The employer side (Talent Match and Suggested profiles) scores with `match_scan` instead: the evidenced semantic scan,
cached per (JD, resume) text so the same person and job always show one number.
"""

import hashlib
import re
import threading
from collections import OrderedDict
from datetime import date

from app.engine.scan import PARITY, find_terms
from app.engine.techkb import DOMAIN, LEADERSHIP, TERMS_BY_ID, implied, same_family
from app.studio.catalog import infer_level, years_experience
from app.studio.readiness import dicts
from app.studio.text import plain, plain_data

# category -> {skill: regex}. Regexes run on lower-cased plain text.
LEXICON: dict[str, dict[str, str]] = {
    "Languages": {
        "Python": r"\bpython\b",
        "Java": r"\bjava\b(?!\s*script)",
        "C#": r"c#|\bc sharp\b|\bcsharp\b",
        "JavaScript": r"\bjavascript\b|\bjs\b|\becmascript\b",
        "TypeScript": r"\btypescript\b",
        "Go": r"\bgolang\b|\bgo (?:developer|engineer|language)\b",
        "Rust": r"\brust\b",
        "Kotlin": r"\bkotlin\b",
        "Swift": r"\bswift\b",
        "PHP": r"\bphp\b",
        "Ruby": r"\bruby\b",
        "Scala": r"\bscala\b",
        "C++": r"c\+\+",
        "SQL": r"\bsql\b",
        "Bash": r"\bbash\b|\bshell scripting\b",
    },
    "Backend & APIs": {
        ".NET": r"\.net\b|\bdotnet\b",
        "ASP.NET": r"\basp\.net\b",
        "Node.js": r"\bnode\.?js\b|\bnodejs\b",
        "Django": r"\bdjango\b",
        "FastAPI": r"\bfastapi\b",
        "Flask": r"\bflask\b",
        "Spring Boot": r"\bspring(?:\s*boot)?\b",
        "Express": r"\bexpress(?:\.js)?\b(?= |,|/|$)",
        "REST APIs": r"\brestful\b|\brest\s*(?:ful\s*)?apis?\b|\brest services\b",
        "GraphQL": r"\bgraphql\b",
        "gRPC": r"\bgrpc\b",
        "Web API": r"\bweb\s*apis?\b",
        "Java EE": r"\bj2ee\b|\bjava ee\b|\bjakarta ee\b",
        "Web Services": r"\bweb services?\b|\bsoap\b|\bwcf\b",
        "Microservices": r"\bmicro-?services?\b",
        "Entity Framework": r"\bentity framework\b|\bef core\b",
        "Kafka": r"\bkafka\b",
        "RabbitMQ": r"\brabbitmq\b",
        "Service Bus": r"\bservice bus\b",
    },
    "Frontend": {
        "React": r"\breact(?:\.js|js)?\b(?! native)",
        "Angular": r"\bangular\b",
        "Vue": r"\bvue(?:\.js)?\b",
        "Next.js": r"\bnext\.?js\b",
        "Redux": r"\bredux\b",
        "HTML/CSS": r"\bhtml5?\b|\bcss3?\b",
        "Tailwind": r"\btailwind\b",
        "React Native": r"\breact native\b",
        "Accessibility": r"\baccessibility\b|\bwcag\b",
    },
    "Cloud & DevOps": {
        "AWS": r"\baws\b|\bamazon web services\b",
        "Azure": r"\bazure\b",
        "GCP": r"\bgcp\b|\bgoogle cloud\b",
        "Docker": r"\bdocker\b|\bcontaineri[sz]",
        "Kubernetes": r"\bkubernetes\b|\bk8s\b|\baks\b|\beks\b|\bgke\b",
        "Terraform": r"\bterraform\b",
        "CI/CD": r"\bci\s*/\s*cd\b|\bcontinuous (?:integration|delivery|deployment)\b",
        "Jenkins": r"\bjenkins\b",
        "GitHub Actions": r"\bgithub actions\b",
        "Azure DevOps": r"\bazure devops\b",
        "Linux": r"\blinux\b",
        "Serverless": r"\bserverless\b|\blambda\b|\bazure functions\b",
        "Observability": r"\bobservability\b|\bprometheus\b|\bgrafana\b|\bdatadog\b",
    },
    "Data & AI": {
        "PostgreSQL": r"\bpostgres(?:ql)?\b",
        "MySQL": r"\bmysql\b",
        "SQL Server": r"\bsql server\b|\bmssql\b|\bt-sql\b",
        "Oracle": r"\boracle\b",
        "MongoDB": r"\bmongo(?:db)?\b",
        "Cosmos DB": r"\bcosmos\s*db\b",
        "DynamoDB": r"\bdynamodb\b",
        "Redis": r"\bredis\b",
        "Elasticsearch": r"\belasticsearch\b|\bopensearch\b",
        "Snowflake": r"\bsnowflake\b",
        "Spark": r"\bspark\b|\bdatabricks\b",
        "Power BI": r"\bpower\s*bi\b",
        "Tableau": r"\btableau\b",
        "Machine Learning": r"\bmachine learning\b|\bml\b|\bdeep learning\b",
        "Generative AI": r"\bllms?\b|\bgenerative ai\b|\bgenai\b|\bprompt engineering\b",
        "ETL": r"\betl\b|\bdata pipelines?\b",
        "Data Modeling": r"\bdata model(?:l)?ing\b|\bdata models?\b",
        "Excel": r"\bexcel\b",
        "Analytics": r"\banalytics\b|\bdata analysis\b",
    },
    "Architecture": {
        "Solution Architecture": r"\bsolutions?\s+architect",
        "System Design": r"\bsystem design\b|\bsoftware architecture\b|\barchitecture\b",
        "Distributed Systems": r"\bdistributed systems?\b",
        "SOA": r"\bsoa\b|\bservice[- ]oriented\b",
        "Enterprise Architecture": (
            r"\benterprise[- ](?:level )?(?:system )?architecture\b|\barchitecture blueprint\b|\btogaf\b"
        ),
        "Event-driven": r"\bevent[- ]driven\b",
        "Domain-Driven Design": r"\bdomain[- ]driven\b|\bddd\b",
        "Design Patterns": r"\bdesign patterns?\b|\bsolid principles\b",
        "Scalability": r"\bscalab(?:le|ility)\b|\bhigh availability\b",
        "Security": r"\bsecurity\b|\bowasp\b|\boauth\b",
        "Performance": r"\bperformance (?:tuning|optimi[sz]ation)\b",
        "Cloud Architecture": r"\bcloud architecture\b|\bcloud[- ]native\b",
    },
    "Practices": {
        "Agile": r"\bagile\b|\bscrum\b|\bkanban\b",
        "Testing": (
            r"\bunit test|\btdd\b|\btest automation\b|\bautomated tests?\b|\bjest\b|\bpytest\b|\bxunit\b|\bnunit\b"
        ),
        "Git": r"\bgit\b|\bgithub\b|\bgitlab\b",
        "Code Reviews": r"\bcode reviews?\b",
        "Jira": r"\bjira\b",
        "Documentation": r"\btechnical documentation\b",
    },
    "Experience & Role Scope": {
        "Leadership": r"\bleadership\b|\b(?:lead|leading|led) (?:a |the )?(?:\w+ )?(?:team|squad)s?\b|\bteam lead\b",
        "Mentoring": r"\bmentor(?:ing|ship)?\b|\bcoach(?:ing)?\b",
        "Stakeholder Management": r"\bstakeholders?\b",
        "Project Management": r"\bproject management\b|\bpmp\b|\bprince2\b",
        "Delivery": r"\bdelivery\b|\bend[- ]to[- ]end\b",
        "Hiring": r"\bhiring\b|\brecruit",
        "Communication": r"\bcommunication skills\b|\bexcellent communication\b",
        "Strategy": r"\bstrategy\b|\bstrategic\b|\broadmap\b",
        "Budgeting": r"\bbudget(?:ing)?\b|\bp&l\b",
        "Client Facing": r"\bclient[- ]facing\b|\bcustomer[- ]facing\b",
    },
    "Domain knowledge": {
        "Fintech": r"\bfintech\b",
        "Banking": r"\bbanking\b|\bbank\b",
        "Payments": r"\bpayments?\b",
        "Insurance": r"\binsurance\b",
        "Healthcare": r"\bhealth\s*care\b|\bhealthtech\b|\bclinical\b|\bhipaa\b",
        "E-commerce": r"\be-?commerce\b",
        "SaaS": r"\bsaas\b|\bb2b\b",
        "Retail": r"\bretail\b",
        "Logistics": r"\blogistics\b|\bsupply chain\b",
        "Telecom": r"\btelecom",
        "Compliance": r"\bcompliance\b|\bgdpr\b|\bsoc ?2\b|\biso 27001\b",
        "CRM": r"\bcrm\b|\bsalesforce\b|\bhubspot\b",
        "Sales": r"\bsales\b|\bquota\b|\bpipeline generation\b",
        "Marketing": r"\bmarketing\b|\bseo\b|\bsem\b",
        "Accounting": r"\baccounting\b|\bifrs\b|\bgaap\b",
    },
}
CATEGORY_OF = {s: c for c, d in LEXICON.items() for s in d}
_RX = {s: re.compile(rx, re.I) for d in LEXICON.values() for s, rx in d.items()}

# A job asking for this many years more than the person has, or two levels up, is out of reach whatever the skills.
YEARS_STRETCH = 3
OUT_OF_REACH = 55
# "Senior" for someone with under this many years is a stretch.
SENIOR_YEARS = 3
STRETCH = 68
_SENIOR = re.compile(r"\b(?:senior|sr|iii|iv)\b", re.I)
# A posting that names fewer skills than this can't be called an excellent match: there is little to match.
CLEAR_SKILLS = 3
UNCLEAR = 72
LEVEL_ORDER = ["Fresher", "Experienced", "Manager", "Director & Executive"]
TITLE_STOP = {
    "senior",
    "sr",
    "junior",
    "jr",
    "lead",
    "principal",
    "staff",
    "remote",
    "hybrid",
    "contract",
    "full",
    "time",
    "the",
    "and",
    "for",
    "with",
    "of",
    "in",
    "at",
    "ii",
    "iii",
    "iv",
    "i",
    "m",
    "f",
    "d",
    "w",
    "mid",
    "level",
    "entry",
    "global",
    "team",
    "new",
}


def extract_skills(text: str) -> list[str]:
    t = (text or "").lower()
    return [s for s, rx in _RX.items() if rx.search(t)]


def job_level(title: str, level_hint: str = "") -> str:
    t = f"{title} {level_hint}".lower()
    if re.search(r"\b(director|vp|vice president|head of|chief|cto|cio|ceo|cfo|svp|evp)\b", t):
        return "Director & Executive"
    if re.search(r"\b(manager|lead|principal|architect|staff)\b", t):
        return "Manager"
    if re.search(r"\b(junior|jr|intern|internship|graduate|trainee|entry|fresher|apprentice)\b", t):
        return "Fresher"
    return "Experienced"


def years_required(text: str) -> int | None:
    """Headline experience requirement: the largest 'N+ years ... experience' figure.

    "7+ years of experience, 3 as a lead" -> 7.
    """
    t = (text or "").lower()
    num = r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)"
    exp = [int(m.group(1)) for m in re.finditer(num + r"(?:'s)?\s+(?:of\s+)?(?:[\w-]+\s+){0,3}experience", t)]
    found = [y for y in (exp or [int(m.group(1)) for m in re.finditer(num, t)]) if 0 < y <= 20]
    return max(found) if found else None


def _words(s: str) -> set[str]:
    return {w for w in re.split(r"[^a-z0-9#+.]+", s.lower()) if len(w) > 1 and w not in TITLE_STOP}


def _ym(v) -> date | None:
    m = re.match(r"(\d{4})(?:-(\d{1,2}))?", str(v or ""))
    if not m:
        return None
    month = min(max(int(m.group(2) or 1), 1), 12)
    return date(int(m.group(1)), month, 1)


def _union_years(spans: list[tuple[date, date]]) -> float:
    """Total years covered by possibly-overlapping date ranges (parallel jobs are not double counted)."""
    total, cur_s, cur_e = 0, None, None
    for st, en in sorted(spans):
        if cur_e is None or st > cur_e:
            if cur_e is not None:
                total += (cur_e - cur_s).days
            cur_s, cur_e = st, en
        else:
            cur_e = max(cur_e, en)
    if cur_e is not None:
        total += (cur_e - cur_s).days
    return round(total / 365.25, 1)


class ResumeIndex:
    """Pre-computed view of one resume, reused for every job in a search."""

    def __init__(self, data: dict):
        self.terms = implied(set(find_terms("\n".join(_flatten(plain_data(data))))))
        self.level = infer_level(data)
        p = data.get("personal") if isinstance(data.get("personal"), dict) else {}
        titles = [plain(p.get("headline"))] + [plain(e.get("role")) for e in dicts(data.get("experience"))]
        self.title_words = _words(" ".join(titles))
        today = date.today()
        spans = []
        for e in dicts(data.get("experience")):
            st = _ym(e.get("start"))
            if not st:
                continue
            en = today if e.get("current") or not e.get("end") else (_ym(e.get("end")) or today)
            if en >= st:
                spans.append((st, min(en, today)))
        self.years = _union_years(spans) if spans else float(years_experience(data))


def _flatten(v) -> list[str]:
    if isinstance(v, dict):
        return [x for val in v.values() for x in _flatten(val)]
    if isinstance(v, list):
        return [x for val in v for x in _flatten(val)]
    return [str(v)] if isinstance(v, (str, int, float)) and v != "" else []


def _label(score: int) -> str:
    return "Excellent" if score >= 80 else "Good" if score >= 65 else "Fair" if score >= 45 else "Low"


def _wanted(title: str, text: str) -> dict[str, float]:
    """The skills a posting asks for, by dictionary id, with their weight: one named in the title or more than once is
    what the job is about; one named in passing counts less."""
    in_title = set(find_terms(title))
    out = {}
    for term_id, hit in find_terms(f"{title}\n{text}").items():
        if hit.term.category in (LEADERSHIP, DOMAIN):
            continue
        often = term_id in in_title or len(re.findall(re.escape(hit.spelling), text, re.I)) > 1
        out[term_id] = 2.0 if often else 1.0
    return out


def job_fit(idx: ResumeIndex, job: dict) -> dict:
    """How well one posting suits the resume. `title_sim` (0-1), when given, is how close the job's title is to the
    person's own titles in meaning; without it shared title words are used."""
    title, text = job.get("title", ""), job.get("text") or job.get("snippet", "")
    tags = " ".join(map(str, job.get("tags") or []))
    wanted = _wanted(title, f"{text}\n{tags}")
    matched, partial, missing = [], [], []
    got = 0.0
    for term_id, weight in sorted(wanted.items(), key=lambda item: -item[1]):
        name = TERMS_BY_ID[term_id].name
        near = next((h for h in idx.terms if same_family(term_id, h) or h in PARITY.get(term_id, ())), None)
        if term_id in idx.terms:
            matched.append(name)
            got += weight
        elif near:
            partial.append({"skill": name, "via": TERMS_BY_ID[near].name})
            got += weight / 2
        else:
            missing.append(name)

    jt = _words(title)
    shared = round(len(jt & idx.title_words) / len(jt) * 100) if jt else 50
    title_pct = shared if job.get("title_sim") is None else round(100 * job["title_sim"])
    jl = job_level(title, job.get("level", ""))
    gap = LEVEL_ORDER.index(jl) - LEVEL_ORDER.index(idx.level)
    level_pts = {0: 1.0, 1: 0.5}.get(abs(gap), 0.0)
    yrs = years_required(text)
    short_by = max(0.0, (yrs or 0) - idx.years)
    years_pts = max(0.0, 1 - short_by / max(yrs or 1, 1))

    total = len(wanted)
    # A posting that names few skills is judged by its title; one that names many, mostly by them.
    skill_weight = 45 * min(1.0, total / 4)
    skill_pts = got / sum(wanted.values()) if wanted else 0.0
    score = skill_pts * skill_weight + title_pct / 100 * (75 - skill_weight) + level_pts * 10 + years_pts * 15
    if total < CLEAR_SKILLS:
        score = min(score, UNCLEAR)
    if _SENIOR.search(title) and idx.years < SENIOR_YEARS:
        score = min(score, STRETCH)
    if gap >= 2 or short_by > YEARS_STRETCH:
        score = min(score, OUT_OF_REACH)
    score = max(5, min(99, round(score)))

    tips = []
    if missing:
        pronoun = "them" if len(missing) > 1 else "it"
        tips.append(f"Add {', '.join(missing[:3])} to your skills or bullets if you have used {pronoun}.")
    if partial:
        p = partial[0]
        tips.append(f"Spell out how your {p['via']} experience carries over to {p['skill']}.")
    if title_pct < 50 and title:
        tips.append(f"This role ({title}) is some way from your own titles. Lead with the work you share.")
    if yrs and short_by:
        tips.append(f"The posting asks for {yrs}+ years and your resume shows {idx.years:g}.")

    return {
        "score": score,
        "label": _label(score),
        "total": total,
        "matched": matched,
        "partial": partial,
        "missing": missing,
        "title_pct": title_pct,
        "level": {"job": jl, "you": idx.level, "ok": gap == 0},
        "years": {"required": yrs, "you": idx.years},
        "tips": tips[:3],
    }


# ---------------------------------------------------------------- employer-side scoring (one engine)

MATCH_CACHE_SIZE = 1000
_match_cache: OrderedDict[tuple[str, str], dict] = OrderedDict()
_match_lock = threading.Lock()


def _digest(text: str) -> str:
    return hashlib.sha256((text or "").encode()).hexdigest()


class EngineNotReady(RuntimeError):
    """The local semantic engine couldn't run, so the scan fell back to rules: no must-haves, no evidenced score."""


def match_scan(jd_text: str, resume_text: str) -> dict:
    """The semantic scan of one resume against one JD, as Talent Match and Suggested profiles both score it.

    Cached per (JD hash, resume hash), so re-opening Suggested profiles or re-running a match is fast. Raises
    EngineNotReady when the scan fell back to the rule engine, since a ranking from it would mislead.
    """
    from app.scanner import run_scan  # the scanner loads the local model; keep importing this module cheap

    key = (_digest(jd_text), _digest(resume_text))
    with _match_lock:
        if key in _match_cache:
            _match_cache.move_to_end(key)
            return _match_cache[key]
    metrics = run_scan(None, jd_text, resume_text, engine="semantic")
    if metrics.get("engine") != "semantic":
        raise EngineNotReady("The local scan engine isn't ready. Try again in a minute")
    with _match_lock:
        _match_cache[key] = metrics
        while len(_match_cache) > MATCH_CACHE_SIZE:
            _match_cache.popitem(last=False)
    return metrics


def clear_match_cache() -> None:
    with _match_lock:
        _match_cache.clear()
