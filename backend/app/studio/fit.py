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

# skills that count as an equivalent ("partial") match for each other
EQUIVALENTS = [
    {"AWS", "Azure", "GCP"},
    {"PostgreSQL", "MySQL", "SQL Server", "Oracle"},
    {"MongoDB", "Cosmos DB", "DynamoDB"},
    {"React", "Angular", "Vue", "Next.js"},
    {"Django", "FastAPI", "Flask"},
    {"Java", "C#", "Kotlin"},
    {".NET", "ASP.NET", "Web API"},
    {"Spring Boot", "ASP.NET", "Node.js", "Django"},
    {"Kafka", "RabbitMQ", "Service Bus"},
    {"Jenkins", "GitHub Actions", "Azure DevOps", "CI/CD"},
    {"Docker", "Kubernetes"},
    {"Terraform", "Cloud Architecture"},
    {"Power BI", "Tableau", "Analytics"},
    {"JavaScript", "TypeScript"},
    {"Leadership", "Mentoring"},
    {"Solution Architecture", "System Design", "Cloud Architecture", "Enterprise Architecture"},
    {"SOA", "Microservices"},
    {"Web Services", "REST APIs", "Web API"},
    {"Java EE", "Spring Boot", ".NET"},
    {"REST APIs", "Web API", "GraphQL"},
    {"Fintech", "Banking", "Payments", "Insurance"},
    {"Serverless", "AWS", "Azure"},
]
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
    """Pre-computed view of one resume, reused for every job in a search.

    `years` / `level` / `relevant_years` can be supplied for external profiles that have no dated work history.
    """

    def __init__(
        self, data: dict, years: float | None = None, level: str | None = None, relevant_years: float | None = None
    ):
        flat = plain_data(data)
        self.text = " ".join(_flatten(flat)).lower()
        self.skills = {s for s in _RX if _RX[s].search(self.text)}
        self.level = level or infer_level(data)
        p = data.get("personal") if isinstance(data.get("personal"), dict) else {}
        titles = [plain(p.get("headline"))] + [plain(e.get("role")) for e in dicts(data.get("experience"))]
        self.title_words = _words(" ".join(titles))
        today = date.today()
        self.spans: list[tuple[date, date, str, str]] = []
        for e in dicts(data.get("experience")):
            st = _ym(e.get("start"))
            if not st:
                continue
            en = today if e.get("current") or not e.get("end") else (_ym(e.get("end")) or today)
            if en < st:
                continue
            txt = " ".join(
                [str(e.get("role") or ""), str(e.get("company") or "")]
                + [plain(b) for b in (e.get("bullets") if isinstance(e.get("bullets"), list) else [])]
            ).lower()
            self.spans.append((st, min(en, today), txt, str(e.get("role") or "")))
        computed = _union_years([(a, b) for a, b, _, _ in self.spans]) if self.spans else float(years_experience(data))
        self.years = years if years is not None else computed
        self.relevant_override = relevant_years

    def relevant_years(self, skills: list[str], title_words: set[str]) -> float:
        """Years in roles whose title or bullets mention the job's skills or title words."""
        if self.relevant_override is not None:
            return self.relevant_override
        rx = [_RX[s] for s in skills if s in _RX]
        hits = [
            (a, b) for a, b, txt, role in self.spans if any(r.search(txt) for r in rx) or (title_words & _words(role))
        ]
        return _union_years(hits) if hits else 0.0

    def equivalent(self, skill: str) -> str | None:
        for group in EQUIVALENTS:
            if skill in group:
                for other in sorted(group - {skill}):
                    if other in self.skills:
                        return other
        return None


def _flatten(v) -> list[str]:
    if isinstance(v, dict):
        return [x for val in v.values() for x in _flatten(val)]
    if isinstance(v, list):
        return [x for val in v for x in _flatten(val)]
    return [str(v)] if isinstance(v, (str, int, float)) and v != "" else []


def _label(score: int) -> str:
    return "Excellent" if score >= 80 else "Good" if score >= 65 else "Fair" if score >= 45 else "Low"


def job_fit(idx: ResumeIndex, job: dict) -> dict:
    jd = " ".join(
        [job.get("title", ""), job.get("text") or job.get("snippet", ""), " ".join(map(str, job.get("tags") or []))]
    )
    wanted = extract_skills(jd)
    matched, partial, missing = [], [], []
    for s in wanted:
        if s in idx.skills:
            matched.append(s)
        elif via := idx.equivalent(s):
            partial.append({"skill": s, "via": via})
        else:
            missing.append(s)

    cats = []
    for c in LEXICON:
        ws = [s for s in wanted if CATEGORY_OF[s] == c]
        if ws:
            cats.append(
                {
                    "name": c,
                    "total": len(ws),
                    "matched": sum(s in matched for s in ws),
                    "partial": sum(any(p["skill"] == s for p in partial) for s in ws),
                }
            )
    cats.sort(key=lambda c: -c["total"])

    jt = _words(job.get("title", ""))
    title_pct = round(len(jt & idx.title_words) / len(jt) * 100) if jt else 50
    jl = job_level(job.get("title", ""), job.get("level", ""))
    gap = abs(LEVEL_ORDER.index(jl) - LEVEL_ORDER.index(idx.level))
    level_pts = 1.0 if gap == 0 else 0.5 if gap == 1 else 0.0
    yrs = years_required(job.get("text") or job.get("snippet", ""))
    relevant = idx.relevant_years(wanted, jt)
    basis = max(relevant, idx.years * 0.5)  # relevant years count fully, the rest half
    years_pts = 1.0 if yrs is None or basis >= yrs else max(0.0, 1 - (yrs - basis) / max(yrs, 1))

    total = len(wanted)
    skill_pct = (len(matched) + 0.5 * len(partial)) / total * 100 if total else None
    if skill_pct is None or total < 3:  # too little in the posting to judge skills: lean on title / level / years
        base = title_pct * 0.6 + level_pts * 20 + years_pts * 20
        score = base if skill_pct is None else base * 0.7 + skill_pct * 0.3
    else:
        score = skill_pct * 0.55 + title_pct * 0.25 + level_pts * 10 + years_pts * 10
    score = max(5, min(99, round(score)))

    tips = []
    if missing:
        pronoun = "them" if len(missing) > 1 else "it"
        tips.append(f"Add {', '.join(missing[:3])} to your skills or bullets if you have used {pronoun}.")
    if partial:
        p = partial[0]
        tips.append(f"Spell out how your {p['via']} experience carries over to {p['skill']}.")
    if title_pct < 50 and job.get("title"):
        tips.append(f"Echo the job title “{job['title']}” in your headline or summary.")
    if yrs and relevant < yrs:
        tips.append(
            f"The posting asks for {yrs}+ years; about {relevant:g} of yours are clearly relevant. "
            "Make the related work explicit."
        )

    return {
        "score": score,
        "label": _label(score),
        "total": total,
        "matched": matched,
        "partial": partial,
        "missing": missing,
        "categories": cats,
        "title_pct": title_pct,
        "level": {"job": jl, "you": idx.level, "ok": gap == 0},
        "years": {"required": yrs, "you": idx.years, "relevant": relevant},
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
