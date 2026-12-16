"""Years that count: total vs relevant vs required years, per-skill years and last used. No model calls.

    total       union of dated job roles (overlaps merged); internships counted separately, projects and career
                breaks never
    relevant    union of job roles whose title is near the JD title or whose lines name a JD tech term (not negated);
                a years line that names a field ("2+ years as a paralegal or legal associate") also counts the roles
                whose title shares a word with it, and one asking for software work counts roles that name code
    required    the largest overall years need in the JD ("7+ years", "3-5 years" -> 3, "0-2 years" -> 0)
    per skill   a JD years line naming a term ("5+ years Java") is judged on the roles that name that term

Gaps of six months or more are listed and never subtracted. With no dated roles a stated "8+ years of experience"
is used (source "stated"), else nothing (source "none"). A resume in a language the parser can't read has source
"none" and the reason in `not_assessed`. The result is `metrics["experience"]`.
"""

import math
import re
from collections.abc import Callable
from datetime import date

from app.engine.scan import PARITY, find_terms
from app.engine.semantic.languages import unread_language
from app.engine.semantic.parse import (
    JdRequirement,
    ParsedJd,
    ParsedResume,
    Role,
    jd_terms,
    parse_jd,
    parse_resume,
    required_years,
    role_span,
    stated_years,
    stems,
)
from app.engine.techkb import BACKEND, FRONTEND, LANGUAGES, LEADERSHIP, TERMS_BY_ID, implied

TOLERANCE = 0.25
EXCEEDS_BY = 2
MIN_GAP_MONTHS = 6
# A stated total this far above the dated one is shown beside it, but the dated total is kept.
STATED_SLACK = 2
# Title words that say nothing about the field: "Senior Engineer" is not near "Senior Nurse".
_GENERIC_TITLE = stems(
    "senior junior lead staff principal head chief associate assistant intern internship trainee manager officer "
    "specialist consultant engineer engineering developer executive worker member team remote contract fulltime "
    "parttime level"
)
# Words of a years line that say nothing about the field: "5+ years of relevant experience in a similar role".
_YEARS_FILLER = stems(
    "years year experience experienced minimum least atleast relevant related similar proven preferably preferred "
    "including hands-on professional industry field domain role roles environment total overall more than plus "
    "freshers fresher apply good end-to-end full-cycle"
)
# Words of a title that only set its level: "Senior Consultant" is a Consultant.
_LEVEL_STEMS = stems("senior junior lead staff principal head chief")
# Titles whose field isn't in their words.
_TITLE_FIELDS = {"account executive": "sales", "business development": "sales"}
# Who a title reports to: "Executive Assistant to the CEO" is an Executive Assistant, not a CEO.
_REPORTS_TO = re.compile(r"\s+(?:reporting\s+)?to\s+", re.I)
NOT_ASSESSED = "Years not assessed: this resume's language isn't supported yet, so its dates can't be read reliably."
MIN_INITIALS = 3
# The name and headline are in this many lines at the top.
_HEADER_LINES = 4
_LEVEL_WORDS = {"senior", "junior", "lead", "staff", "principal", "associate", "assistant", "head", "chief", "sr", "jr"}
# Short field names in capitals ("HR", "QA", "SAP") or with a lower-case prefix ("iOS"), which stems drop.
_SHORT_FIELD = re.compile(r"(?<![\w-])(?:[A-Z]{2,3}|[a-z][A-Z]{2})(?![\w-])")
_NOT_A_FIELD = {"US", "UK", "USA", "EU", "AND", "OR", "THE", "FOR", "TO", "IT", "OK", "NA", "ID", "AN", "OF", "IN"}
# A years line asking for software work, and the term categories that show a role wrote code.
_SOFTWARE = re.compile(
    r"\b(?:software|programming|coding|(?:full|back|front)[- ]?(?:stack|end)|(?:web|app) development)\b"
    r"(?!\s+(?:company|companies|firm|house|vendor|business|industry|sector|start-?up))",
    re.I,
)
_CODE_CATEGORIES = {LANGUAGES, FRONTEND, BACKEND}


def _round(years: float) -> float:
    return round(years, 1)


def _ym(month: int, now: int) -> str:
    """'YYYY-MM' for a month index (year * 12 + month), or 'present' for this month."""
    if month >= now:
        return "present"
    return f"{(month - 1) // 12}-{(month - 1) % 12 + 1:02d}"


def _merge(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _years(spans: list[tuple[int, int]]) -> float:
    return sum(end - start for start, end in _merge(spans)) / 12


def verdict_for(need: float, have: float) -> tuple[str, float]:
    """(verdict, short_by): meets within 0.25y, exceeds by 2y+, else short by the gap rounded up to 0.5y."""
    if have >= need + EXCEEDS_BY:
        return "exceeds", 0.0
    if have >= need - TOLERANCE:
        return "meets", 0.0
    return "short", math.ceil((need - have) * 2 - 1e-9) / 2


def role_terms(role: Role, lines: list[str]) -> set[str]:
    """Tech dictionary terms the role's lines name, leaving out negated mentions ("no Kubernetes experience"), plus
    the terms they imply: a role on ASP.NET Core counts toward C# years, one on SAP FICO toward SAP years."""
    from app.engine.semantic.engine import _negated  # engine imports this module

    found: set[str] = set()
    for text in [role.title, *lines[role.line : role.end_line + 1]]:
        for term_id, hit in find_terms(text).items():
            if not _negated(text, hit.spelling):
                found.add(term_id)
    return implied(found)


def _mentioned(term_id: str, text: str) -> bool:
    """The term appears somewhere in the text, not negated."""
    from app.engine.semantic.engine import _negated

    for line in text.splitlines():
        hit = find_terms(line).get(term_id)
        if hit and not _negated(line, hit.spelling):
            return True
    return False


def _stated(text: str) -> int | None:
    return max(stated_years(text), default=None)


def _needs(jd: ParsedJd) -> list[tuple[JdRequirement, str | None, int]]:
    """(row, term id or None, years) for each JD years requirement; the term makes it a per-skill need. "0-2 years"
    is a need of 0 that any resume meets."""
    out = []
    for req in jd.requirements:
        if req.source != "line" or req.kind != "experience" or req.years is None:
            continue
        # The first term named, the longest at that spot: "React Native", not the "React" inside it. With a choice
        # ("DevOps or SRE experience") the years are the role's, not one named term's.
        hits = sorted(jd_terms(req.text).items(), key=lambda item: (item[1].position, -len(item[1].spelling)))
        terms = [t for t, hit in hits if hit.term.category != LEADERSHIP]
        choice = any(TERMS_BY_ID[t].category not in (LANGUAGES, FRONTEND, BACKEND) for t in terms[:1]) and bool(
            re.search(r"\bor\b", req.text)
        )
        out.append((req, terms[0] if terms and not choice else None, req.years))
    return out


def _field_words(text: str) -> set[str]:
    """Stems of a title's or years line's words, plus the short names of fields that stems leave out: "HR", "iOS",
    "QA", "UX", "SAP"."""
    short = {w.lower() for w in _SHORT_FIELD.findall(text) if w.upper() not in _NOT_A_FIELD}
    fields = {field for title, field in _TITLE_FIELDS.items() if title in text.lower()}
    return stems(text) | short | fields


def _initialism(title: str) -> str:
    """A title's initials, capitalised short words kept whole: "HR Business Partner" -> "HRBP", "Senior Software
    Development Engineer" -> "SDE" (level words left out)."""
    words = [
        w for w in re.findall(r"[A-Za-z]+", title) if w.lower() not in _LEVEL_WORDS and w.lower() not in ("and", "of")
    ]
    return "".join(w if _SHORT_FIELD.fullmatch(w) else w[0] for w in words).upper()


def _role_name(title: str) -> str:
    """A title without its company: "Senior Consultant, Brightpath Consulting" -> "Senior Consultant"."""
    return re.split(r"\s+[-–|]\s+|\s*[|,(]", title, maxsplit=1)[0]


def _same_title(one: str, other: str) -> bool:
    """One title is the other's initials: "HRBP" for "HR Business Partner", "SDE II" for "Software Development
    Engineer"."""
    for a, b in ((one, other), (other, one)):
        initials = _initialism(a)
        if len(initials) >= MIN_INITIALS and initials in re.findall(r"[A-Z]{2,}", b):
            return True
    return False


# Where the years were worked and what would be a bonus, not the work: "in a software company", "preferably in edtech".
_SETTING = re.compile(
    r",?\s*\b(?:preferably|ideally)\b.*|\b(?:in|at|for|within) an? [\w\s/&-]*?"
    r"(?:company|firm|organi[sz]ation|environment|start-?up|setting|business)\b",
    re.I,
)


def about_work(text: str) -> str:
    """A years line without the setting it asks for: "3+ years of product management"."""
    return _SETTING.sub("", text)


def _line_relevance(text: str, named: dict[int, set[str]]):
    """Extra relevance a years line gives a role: its title shares a field word with the line ("Legal Associate" for
    "2+ years as a paralegal or legal associate"), or the line asks for software work and the role names code."""
    text = about_work(text)
    field = _field_words(text) - _GENERIC_TITLE - _YEARS_FILLER
    software = bool(_SOFTWARE.search(text))

    def relevant(role: Role) -> bool:
        if _field_words(role.title) & field:
            return True
        return software and any(TERMS_BY_ID[t].category in _CODE_CATEGORIES for t in named[role.line])

    return relevant


def _not_assessed(needs: list[tuple[JdRequirement, str | None, int]]) -> dict:
    """The block for a resume whose years can't be read: no number at all rather than a wrong one."""
    return {
        "total_years": 0.0,
        "relevant_years": 0.0,
        "internship_years": 0.0,
        "source": "none",
        "not_assessed": NOT_ASSESSED,
        "stated_years": None,
        "required_years": max((need for _, term_id, need in needs if term_id is None), default=None),
        "verdict": None,
        "short_by": 0.0,
        "gaps": [],
        "roles": [],
        "lines": [],
    }


def experience_match(
    jd: ParsedJd,
    cv: ParsedResume,
    today: date | None = None,
    similar_work: Callable[..., bool] | None = None,
) -> dict:
    """The years block for one JD and resume; see the module docstring. `similar_work(role line, text)` adds roles whose
    work means the same as the job post or a years line, when the caller can compare meanings."""
    if unread_language(cv.text):
        return _not_assessed(_needs(jd))
    today = today or date.today()
    now = today.year * 12 + today.month
    lines = cv.text.splitlines()
    dated = [(role, span) for role in cv.roles if (span := role_span(role, today))]
    jobs = [(role, span) for role, span in dated if role.kind == "job"]
    interns = [(role, span) for role, span in dated if role.kind == "intern"]

    jd_terms = {t for t, hit in find_terms(jd.text).items() if hit.term.category != LEADERSHIP}
    jd_job = _REPORTS_TO.split(jd.title)[0]
    title_stems = _field_words(jd_job) - _GENERIC_TITLE
    # "Executive Assistant", "Consultant": nothing but generic words, so a role is near when it has all of them.
    generic_title = set() if title_stems else _field_words(jd_job) - _LEVEL_STEMS
    named = {role.line: role_terms(role, lines) for role, _ in dated}
    first_heading = min(cv.heading_lines, default=0)
    headline_terms = {t for line in lines[1 : min(first_heading, _HEADER_LINES)] for t in find_terms(line)}

    def near_jd(role: Role) -> bool:
        if not jd_terms and not title_stems:
            return True  # nothing to judge relevance by
        role_job = _field_words(_REPORTS_TO.split(role.title)[0])
        shares_skill = bool(named[role.line] & jd_terms)
        return bool(
            (shares_skill and (similar_work is None or similar_work(role.line, jd.text, True)))
            or _field_words(re.split(r"\s*[|,(]", role.title, maxsplit=1)[0]) & title_stems
            or (generic_title and generic_title <= role_job)
            or _same_title(jd.title, role.title)
            or (similar_work is not None and similar_work(role.line, jd.text))
        )

    needs = _needs(jd)
    overall_needs = [(req, need) for req, term_id, need in needs if term_id is None]
    # Roles count as relevant by the JD as a whole, plus what the largest overall years line itself names.
    governing = max(overall_needs, key=lambda item: item[1], default=None)
    by_line = {req.id: _line_relevance(req.text, named) for req, _ in overall_needs}

    line_text = {req.id: req.text for req, _ in overall_needs}

    def relevant(role: Role, req_id: str | None = governing[0].id if governing else None) -> bool:
        return near_jd(role) or (
            req_id is not None
            and (by_line[req_id](role) or (similar_work is not None and similar_work(role.line, line_text[req_id])))
        )

    total = _years([s for _, s in jobs])
    relevant_years = _years([s for r, s in jobs if relevant(r)])
    stated = _stated(cv.text)
    if jobs:
        source = "dated"
        stated_years = stated if stated is not None and stated > total + STATED_SLACK else None
    elif stated:
        source, total, relevant_years, stated_years = "stated", float(stated), float(stated), stated
    else:
        source, stated_years = "none", None

    gaps = []
    worked = _merge([s for _, s in [*jobs, *interns]])
    for (_, prev_end), (next_start, _) in zip(worked, worked[1:], strict=False):
        if next_start - prev_end >= MIN_GAP_MONTHS:
            gaps.append({"from": _ym(prev_end - 1, now), "to": _ym(next_start, now), "months": next_start - prev_end})

    out_lines = []
    overall: list[int] = []
    for req, term_id, need in needs:
        if term_id is None:
            overall.append(need)
            have = _round(relevant_years if source != "dated" else _years([s for r, s in jobs if relevant(r, req.id)]))
            verdict, short_by = verdict_for(need, have)
            out_lines.append(
                {
                    "requirement_id": req.id,
                    "label": f"{need}+ years overall",
                    "term": None,
                    "required": need,
                    "have": have,
                    "internship_years": _round(_years([s for r, s in interns if relevant(r, req.id)])),
                    "basis": "relevant",
                    "verdict": verdict,
                    "short_by": short_by,
                }
            )
            continue
        name = TERMS_BY_ID[term_id].name
        # "Senior Consultant" under the headline "SAP FI/CO Consultant": a title of only generic words takes its field
        # from the headline.
        using = [
            s
            for r, s in jobs
            if term_id in named[r.line]
            or (term_id in headline_terms and not _field_words(_role_name(r.title)) - _GENERIC_TITLE)
        ]
        parity = PARITY.get(term_id, ())
        similar = [s for r, s in jobs if named[r.line] & set(parity)]
        have = _round(_years(using))
        if source == "stated":
            # No dated roles: a stated "5 years of Java" is all there is.
            have = float(max((_stated(line) or 0 for line in lines if _mentioned(term_id, line)), default=0))
        equivalent = _round(_years(using + similar) - _years(using))
        last = max((r.end for r, _ in jobs if term_id in named[r.line]), default=None)
        verdict, short_by = verdict_for(need, have)
        out_lines.append(
            {
                "requirement_id": req.id,
                "label": f"{need}+ years {name}",
                "term": name,
                "required": need,
                "have": have,
                "basis": "skill",
                "equivalent_years": equivalent,
                "last_used": _ym(last, now) if last is not None else None,
                "listed_only": not using and have == 0 and _mentioned(term_id, cv.text),
                "verdict": verdict,
                "short_by": short_by,
            }
        )

    required = max(overall, default=None)
    verdict, short_by = verdict_for(required, _round(relevant_years)) if required is not None else (None, 0.0)
    return {
        "total_years": _round(total),
        "relevant_years": _round(relevant_years),
        "internship_years": _round(_years([s for _, s in interns])),
        "source": source,
        "stated_years": stated_years,
        "required_years": required,
        "verdict": verdict,
        "short_by": short_by,
        "gaps": gaps,
        "roles": [
            {
                "line": role.line,
                "title": role.title,
                "start": _ym(span[0], now + 1),
                "end": _ym(role.end, now),
                "kind": role.kind,
                "relevant": role.kind == "job" and relevant(role),
            }
            for role, span in dated
        ],
        "lines": out_lines,
    }


def experience_for_text(jd_text: str, resume_text: str, bullets: list[dict] | None = None) -> dict:
    """The years block for engines that don't parse the JD themselves (Claude, rules).

    Requirement ids are mapped to the engine's own bullet with the same years and term when there is one.
    """
    block = experience_match(parse_jd(jd_text), parse_resume(resume_text))
    for line in block["lines"]:
        for bullet in bullets or []:
            text = bullet.get("text", "")
            names_term = line["term"] is None or line["term"].lower() in text.lower()
            if names_term and required_years(text) == line["required"]:
                line["requirement_id"] = bullet.get("id", line["requirement_id"])
                break
    return block


def status_for(line: dict) -> str:
    """The status of the JD row a years line judges: met when it meets; partial when short but at least half
    the need is there, internships included, or the skill is shown (listed, or an equivalent used); else missing."""
    if line["verdict"] in ("meets", "exceeds"):
        return "met"
    shown = line["basis"] == "skill" and (line.get("listed_only") or line.get("equivalent_years", 0) > 0)
    have = line["have"] + line.get("internship_years", 0)
    return "partial" if have >= line["required"] / 2 or shown else "missing"


def _y(years: float) -> str:
    return f"{years:g}y"


def reason_for(line: dict, block: dict) -> str:
    """One sentence for the row: what was found, what is asked, and the verdict."""
    need = f"the job asks for {line['required']}+"
    if line["basis"] == "relevant":
        found = f"{_y(line['have'])} relevant experience found ({_y(block['total_years'])} total)"
        if line.get("internship_years"):
            found += f" plus {_y(line['internship_years'])} as an intern"
        if block["source"] == "stated":
            found = f"{_y(line['have'])} of experience stated (no dated roles)"
        elif block["source"] == "none":
            found = "No dated work experience found"
    else:
        term = line["term"]
        if line["have"]:
            last = line.get("last_used")
            found = f"{term} used about {_y(line['have'])}" + (
                f", last used {last}" if last and last != "present" else ""
            )
        elif line.get("listed_only"):
            found = f"{term} is only listed, not shown in a dated role"
        else:
            found = f"No dated role names {term}"
        if line.get("equivalent_years"):
            found += f" (plus {_y(line['equivalent_years'])} with an equivalent)"
    tail = {"meets": "Meets it.", "exceeds": "Exceeds it."}.get(line["verdict"], f"{_y(line['short_by'])} short.")
    return f"{found}; {need}. {tail}"


def experience_summary(metrics: dict) -> dict | None:
    """YearsSummary {total, relevant, required, verdict, short_by} from a scan's metrics, None without a block."""
    block = metrics.get("experience")
    if not block:
        return None
    out = {
        "total": block["total_years"],
        "relevant": block["relevant_years"],
        "required": block["required_years"],
        "verdict": block["verdict"],
        "short_by": block["short_by"],
    }
    if out["required"] is None and block.get("lines"):
        # The JD states years only per skill ("5+ years ... Java"): summarise with the line that matters most,
        # the largest shortfall first, then the largest requirement. `have` and `term` are that skill's own years
        # and name, so a chip compares like with like ("Java: 2 / 5+ yrs"), not the overall relevant years.
        line = max(block["lines"], key=lambda ln: (ln["short_by"], ln["required"]))
        out.update(
            required=line["required"],
            verdict=line["verdict"],
            short_by=line["short_by"],
            label=line["label"],
            have=line["have"],
            term=line["term"],
        )
    return out
