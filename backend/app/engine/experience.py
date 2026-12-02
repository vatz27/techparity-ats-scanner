"""Years that count: total vs relevant vs required years, per-skill years and last used. No model calls.

    total       union of dated job roles (overlaps merged); internships counted separately, projects never
    relevant    union of job roles whose title is near the JD title or whose lines name a JD tech term (not negated)
    required    the largest overall years need in the JD ("7+ years", "3-5 years" -> 3, "at least 4 years")
    per skill   a JD years line naming a term ("5+ years Java") is judged on the roles that name that term

Gaps of six months or more are listed and never subtracted. With no dated roles a stated "8+ years of experience"
is used (source "stated"), else nothing (source "none"). The result is `metrics["experience"]`.
"""

import math
import re
from datetime import date

from app.engine.scan import PARITY, find_terms
from app.engine.semantic.parse import (
    _STATED_YEARS,
    JdRequirement,
    ParsedJd,
    ParsedResume,
    Role,
    parse_jd,
    parse_resume,
    stems,
)
from app.engine.techkb import LEADERSHIP, TERMS_BY_ID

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


def _span(role: Role) -> tuple[int, int] | None:
    if role.start is None or role.end is None or role.end <= role.start:
        return None
    return role.start, role.end


def verdict_for(need: float, have: float) -> tuple[str, float]:
    """(verdict, short_by): meets within 0.25y, exceeds by 2y+, else short by the gap rounded up to 0.5y."""
    if have >= need + EXCEEDS_BY:
        return "exceeds", 0.0
    if have >= need - TOLERANCE:
        return "meets", 0.0
    return "short", math.ceil((need - have) * 2 - 1e-9) / 2


def role_terms(role: Role, lines: list[str]) -> set[str]:
    """Tech dictionary terms the role's lines name, leaving out negated mentions ("no Kubernetes experience")."""
    from app.engine.semantic.engine import _negated  # engine imports this module

    found: set[str] = set()
    for text in [role.title, *lines[role.line : role.end_line + 1]]:
        for term_id, hit in find_terms(text).items():
            if not _negated(text, hit.spelling):
                found.add(term_id)
    return found


def _mentioned(term_id: str, text: str) -> bool:
    """The term appears somewhere in the text, not negated."""
    from app.engine.semantic.engine import _negated

    for line in text.splitlines():
        hit = find_terms(line).get(term_id)
        if hit and not _negated(line, hit.spelling):
            return True
    return False


def _stated(text: str) -> int | None:
    return max((int(n) for n in _STATED_YEARS.findall(text)), default=None)


def _needs(jd: ParsedJd) -> list[tuple[JdRequirement, str | None, int]]:
    """(row, term id or None, years) for each JD years requirement; the term makes it a per-skill need."""
    out = []
    for req in jd.requirements:
        if req.source != "line" or req.kind != "experience" or not req.years:
            continue
        terms = [t for t, hit in find_terms(req.text).items() if hit.term.category != LEADERSHIP]
        out.append((req, terms[0] if terms else None, req.years))
    return out


def experience_match(jd: ParsedJd, cv: ParsedResume, today: date | None = None) -> dict:
    """The years block for one JD and resume; see the module docstring."""
    today = today or date.today()
    now = today.year * 12 + today.month
    lines = cv.text.splitlines()
    dated = [(role, span) for role in cv.roles if (span := _span(role))]
    jobs = [(role, span) for role, span in dated if role.kind == "job"]
    interns = [(role, span) for role, span in dated if role.kind == "intern"]

    jd_terms = {t for t, hit in find_terms(jd.text).items() if hit.term.category != LEADERSHIP}
    title_stems = stems(jd.title) - _GENERIC_TITLE
    named = {role.line: role_terms(role, lines) for role, _ in dated}

    def relevant(role: Role) -> bool:
        if not jd_terms and not title_stems:
            return True  # nothing to judge relevance by
        return bool(named[role.line] & jd_terms or stems(role.title) & title_stems)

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
            gaps.append({"from": _ym(prev_end, now), "to": _ym(next_start, now), "months": next_start - prev_end})

    out_lines = []
    overall: list[int] = []
    for req, term_id, need in _needs(jd):
        if term_id is None:
            overall.append(need)
            have = _round(relevant_years)
            verdict, short_by = verdict_for(need, have)
            out_lines.append(
                {
                    "requirement_id": req.id,
                    "label": f"{need}+ years overall",
                    "term": None,
                    "required": need,
                    "have": have,
                    "basis": "relevant",
                    "verdict": verdict,
                    "short_by": short_by,
                }
            )
            continue
        name = TERMS_BY_ID[term_id].name
        using = [s for r, s in jobs if term_id in named[r.line]]
        parity = PARITY.get(term_id, ())
        similar = [s for r, s in jobs if named[r.line] & set(parity)]
        have = _round(_years(using))
        if source == "stated":
            # No dated roles: a stated "5 years of Java" is all there is.
            have = float(max((_stated(line) or 0 for line in lines if _mentioned(term_id, line)), default=0))
        equivalent = _round(_years(using + similar) - _years(using))
        last = max((s[1] for s in using), default=None)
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
    verdict, short_by = verdict_for(required, _round(relevant_years)) if required else (None, 0.0)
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
                "end": _ym(span[1], now),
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
            years = re.search(rf"\b{line['required']}\s*\+?\s*(?:-|–|to|years?|yrs?)", text, re.I)
            if years and (line["term"] is None or line["term"].lower() in text.lower()):
                line["requirement_id"] = bullet.get("id", line["requirement_id"])
                break
    return block


def status_for(line: dict) -> str:
    """The status of the JD row a years line judges: met when it meets; partial when short but at least half
    the need is there or the skill is shown (listed, or an equivalent used); otherwise missing."""
    if line["verdict"] in ("meets", "exceeds"):
        return "met"
    shown = line["basis"] == "skill" and (line.get("listed_only") or line.get("equivalent_years", 0) > 0)
    return "partial" if line["have"] >= line["required"] / 2 or shown else "missing"


def _y(years: float) -> str:
    return f"{years:g}y"


def reason_for(line: dict, block: dict) -> str:
    """One sentence for the row: what was found, what is asked, and the verdict."""
    need = f"the job asks for {line['required']}+"
    if line["basis"] == "relevant":
        found = f"{_y(line['have'])} relevant experience found ({_y(block['total_years'])} total)"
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
