"""Local semantic scan: free, no API, works for any field.

For every requirement parsed from the JD:
  1. Named terms (tech dictionary, O*NET tools, acronyms, product names) are looked up literally in the resume,
     with a negation check ("no Kubernetes experience" is not a match).
  2. If absent, an equivalent is looked for: tech parity links (OpenShift ~ Kubernetes) or another tool in the same
     specific O*NET category (Cerner ~ Epic).
  3. Otherwise, and for descriptive requirements, the requirement is compared by meaning with every resume line
     using local embeddings (bge-small); the closest line is the evidence.
Domain fit maps the JD and the resume to their closest O*NET occupations. Scoring is shared with the Claude engine.
"""

import re
import time
from dataclasses import dataclass

import numpy as np

from app.engine import bridge, onet, truth
from app.engine.assess import KIND_LABEL, build_metrics, keyword_pattern
from app.engine.categories import requirement_category
from app.engine.scan import PARITY, find_terms
from app.engine.semantic.embedder import MODEL_NAME, embed
from app.engine.semantic.glossary import expand, meaning
from app.engine.semantic.parse import (
    WORK_SECTIONS,
    JdRequirement,
    ParsedJd,
    ParsedResume,
    parse_jd,
    parse_resume,
    stems,
)
from app.engine.techkb import same_family

ENGINE_VERSION = "semantic-1"
YEARS_TOLERANCE = 0.25
MAX_EVIDENCE_CHARS = 220
MAX_RECOMMENDATIONS = 6
DOMAIN_CHARS = 1500
# Weight of word overlap (0..1) added to meaning similarity for descriptive requirements.
LEXICAL_WEIGHT = 0.08


@dataclass(frozen=True)
class Thresholds:
    """Cosine similarities for bge-small-en-v1.5. Paired examples: matches 0.73-0.77, non-matches up to 0.66."""

    line_met: float = 0.75
    line_partial: float = 0.69
    term_equivalent: float = 0.80
    term_partial: float = 0.72
    relevant: float = 0.68
    domain_same: float = 0.69
    domain_adjacent: float = 0.60


T = Thresholds()

_NEGATORS = {"no", "not", "never", "without", "lack", "lacks", "lacking"}
# Words that start a new phrase, so a negator before them does not reach the term ("without downtime using Kafka").
_NEGATION_BREAKS = {"using", "on", "via", "across", "through", "for", "by", "to", "at", "into", "while"}
_NEGATION_TOKENS = 3
_CLAUSE_BREAK = re.compile(r"[,;.]|\bbut\b", re.I)
# A term that only describes the negated noun after it: "without Kubernetes downtime" still used Kubernetes.
_NEGATED_NOUN = re.compile(r"[\s-]+(?:downtime|outages?|issues|incidents|errors)\b", re.I)
# A separator between the items of a skills list.
_LIST_ITEM = re.compile(r"\s*[,;|•·]")
_YEARS_PHRASE = re.compile(
    r"\b(?:experience required|required experience|minimum|at least|\d{1,2}\s*\+?\s*(?:years?|yrs?)(?:\s+of)?|"
    r"experience|in a|in an|in)\b",
    re.I,
)


@dataclass
class Context:
    jd: ParsedJd
    cv: ParsedResume
    unit_vectors: np.ndarray
    kb_hits: dict
    tools: list[tuple[onet.Tool, str, int]]
    unit_stems: list[set[str]]
    # What _best compares by meaning (rows) and the unit each row belongs to. Embedded whole, a skills list's meaning
    # drifts with every item appended (Check-in adds the job's term there), which pushed unrelated requirements below
    # their thresholds. Its earlier runs of items are rows too, so appending to the list never lowers a requirement.
    match_vectors: np.ndarray
    match_units: list[int]
    # Units a years-of-experience requirement may cite: lines of dated roles (else anything but a skills list).
    years_units: set[int]


def _evidence(text: str) -> str:
    return text if len(text) <= MAX_EVIDENCE_CHARS else text[: MAX_EVIDENCE_CHARS - 1].rstrip() + "…"


def _unit_with(ctx: Context, spelling: str) -> str | None:
    """The first unit naming the spelling in a role or project, else the first anywhere (a skills list or summary).
    A section heading is never evidence."""
    pattern = keyword_pattern(spelling)
    headings = set(ctx.cv.heading_lines)
    units = [
        (u, s)
        for u, s, line in zip(ctx.cv.units, ctx.cv.unit_sections, ctx.cv.unit_lines, strict=True)
        if line not in headings and pattern.search(u)
    ]
    return next((u for u, s in units if s in WORK_SECTIONS), units[0][0] if units else None)


def _negated(unit: str, spelling: str) -> bool:
    """True when a negator governs the term: within 3 words before it, in the same clause ("No hands-on Kafka",
    "not yet used Kafka", "without Kafka"), but not "zero downtime on Kafka", "Kafka, not RabbitMQ",
    "not only Kafka", "not just Kafka" or "without Kafka downtime"."""
    found = keyword_pattern(spelling).search(unit)
    if not found or _NEGATED_NOUN.match(unit, found.end()):
        return False
    clause = re.sub(r"\bnot (?:only|just|merely)\b", " ", _CLAUSE_BREAK.split(unit[: found.start()])[-1], flags=re.I)
    for word in reversed(re.findall(r"[a-z][a-z'-]*", clause.lower())[-_NEGATION_TOKENS:]):
        if word in _NEGATORS or word.endswith("n't"):
            return True
        if word in _NEGATION_BREAKS:
            return False
    return False


def _best(ctx: Context, query: str, lexical: bool = False, units: set[int] | None = None) -> tuple[float, str | None]:
    """Closest resume line by meaning; with `lexical`, plus a bonus for sharing the requirement's words. With `units`,
    only those units (by index) can be the match."""
    if not ctx.match_units or (units is not None and not units & set(ctx.match_units)):
        return 0.0, None
    scores = ctx.match_vectors @ embed([expand(query)])[0]
    if units is not None:
        scores = np.where([u in units for u in ctx.match_units], scores, -np.inf)
    if lexical:
        wanted = stems(query)
        if wanted:
            overlap = np.array(
                [len(wanted & ctx.unit_stems[u]) / len(wanted) for u in ctx.match_units], dtype=np.float32
            )
            scores = scores + LEXICAL_WEIGHT * overlap
    index = int(np.argmax(scores))
    return float(scores[index]), ctx.cv.units[ctx.match_units[index]]


def _match_texts(cv: ParsedResume) -> tuple[list[str], list[int]]:
    """The texts _best embeds and the unit each belongs to: every unit but a section heading ("SKILLS" is never
    evidence), and for a skills list also each run of its first items ("C#, SQL, Git" -> "C#", "C#, SQL"), so the
    line as it was before items were appended is still there."""
    texts, owners = [], []
    headings = set(cv.heading_lines)
    for index, (unit, section, line) in enumerate(zip(cv.units, cv.unit_sections, cv.unit_lines, strict=True)):
        if line in headings:
            continue
        cuts = [m.start() for m in _LIST_ITEM.finditer(unit)] if section == "skills" else []
        for end in (c for c in cuts if c):
            texts.append(unit[:end])
            owners.append(index)
        texts.append(unit)
        owners.append(index)
    return texts, owners


def _years_units(cv: ParsedResume) -> set[int]:
    """Units on the lines of dated roles; with no dated role, every unit outside a skills list."""
    if cv.roles:
        return {
            index
            for index, line in enumerate(cv.unit_lines)
            if any(role.line <= line <= role.end_line for role in cv.roles)
        }
    return {index for index, section in enumerate(cv.unit_sections) if section != "skills"}


def _result(status: str, evidence: str | None, reason: str, equivalent: str = "", literal: str | None = None) -> dict:
    return {
        "status": status,
        "evidence": [_evidence(evidence)] if evidence and status != "missing" else [],
        # The full resume unit, mapped to its line number by semantic_scan.
        "unit": evidence if status != "missing" else None,
        "resume_equivalent": equivalent,
        "reason": reason,
        "literal": literal,
    }


def _literal(ctx: Context, req: JdRequirement, spellings: list[str]) -> dict | None:
    """Met if any spelling is in the resume and not negated; missing if the resume says it lacks it."""
    for spelling in spellings:
        unit = _unit_with(ctx, spelling)
        if unit is None:
            continue
        if _negated(unit, spelling):
            return _result("missing", None, f"The resume says it lacks {req.label}.")
        found = f' (as "{spelling}")' if spelling.lower() != req.label.lower() else ""
        return _result("met", unit, f"Named in the resume{found}.", literal=spelling)
    return None


def _semantic_term(ctx: Context, req: JdRequirement) -> dict:
    # A named tool or acronym is matched by its name or spelled-out form only, never by the rest of the JD line:
    # "ONNX" must not be credited because the resume mentions related model work.
    score, unit = _best(ctx, req.long_form or meaning(req.label) or req.label)
    if score >= T.term_equivalent:
        return {
            **_result(
                "equivalent", unit, f"Not named, but this line closely matches {req.label}.", equivalent=unit or ""
            ),
            "equivalence_source": "meaning",
        }
    if score >= T.term_partial:
        return _result("partial", unit, f"Related experience; {req.label} itself is not named.")
    return _result("missing", None, f"{req.label} not found in the resume.")


def _assess_kb(ctx: Context, req: JdRequirement) -> dict:
    found = _literal(ctx, req, req.keywords)
    if found:
        return found
    if req.siblings is not None:
        sibling = _literal(ctx, req, req.siblings)
        if sibling and sibling["status"] == "met":
            return {
                **sibling,
                "status": "equivalent",
                "resume_equivalent": sibling["literal"] or "",
                "reason": f"{sibling['literal']} is in the same family as {req.label}; name {req.label} if true.",
                "equivalence_source": "sibling",
            }
        umbrella = _literal(ctx, req, [req.umbrella or ""])
        if umbrella and umbrella["status"] == "met":
            return {
                **umbrella,
                "status": "partial",
                "resume_equivalent": req.umbrella or "",
                "reason": f"Only general {req.umbrella} is mentioned, not {req.label} specifically.",
            }
    found_parity = [other for other in PARITY.get(req.term_id or "", ()) if other in ctx.kb_hits]
    if found_parity:
        # A true equivalent (OpenShift for Kubernetes) before a same-family alternative (React for Angular), then
        # the one the resume names first.
        other = min(found_parity, key=lambda i: (same_family(req.term_id or "", i), ctx.kb_hits[i].position))
        hit = ctx.kb_hits[other]
        unit = _unit_with(ctx, hit.spelling)
        if same_family(req.term_id or "", other):
            reason = f"{hit.term.name} is in the same family as {req.label}, but not the same skill."
            return _result("partial", unit, reason, equivalent=hit.term.name)
        return {
            **_result(
                "equivalent",
                unit,
                f"{hit.term.name} is an equivalent of {req.label}; name {req.label} if true.",
                equivalent=hit.term.name,
            ),
            # How the equivalence was found, and the spelling on the line: Parity Bridge rewords only these.
            "equivalence_source": "parity",
            "equivalent_spelling": hit.spelling,
            "parity_ids": [req.term_id, other],
        }
    return _semantic_term(ctx, req)


def _assess_tool(ctx: Context, req: JdRequirement) -> dict:
    found = _literal(ctx, req, req.keywords)
    if found:
        return found
    wanted = req.tool.specific_categories if req.tool else frozenset()
    for tool, spelling, _ in ctx.tools:
        if req.tool and tool.name == req.tool.name:
            return _result(
                "met", _unit_with(ctx, spelling), f'Named in the resume (as "{spelling}").', literal=spelling
            )
        if wanted & tool.specific_categories:
            category = sorted(wanted & tool.specific_categories)[0]
            return {
                **_result(
                    "equivalent",
                    _unit_with(ctx, spelling),
                    f"{spelling} is in the same category ({category}) as {req.label}.",
                    equivalent=spelling,
                ),
                "equivalence_source": "onet_category",
                "equivalence_category": category,
                "equivalent_spelling": spelling,
            }
    return _semantic_term(ctx, req)


def _assess_acronym(ctx: Context, req: JdRequirement) -> dict:
    return _literal(ctx, req, req.keywords) or _semantic_term(ctx, req)


def _field_of(requirement: str) -> str:
    """The area a years requirement is about: "2+ years in hospital operations" -> "hospital operations"."""
    text = _YEARS_PHRASE.sub(" ", requirement)
    return re.sub(r"\s+", " ", text).strip(" :,.-") or requirement


def _years_evidence(ctx: Context, req: JdRequirement) -> tuple[bool, str | None]:
    """Whether the dated roles are in the requirement's area, and the role line that shows it. Years are shown by
    dated roles, so only their lines can be the evidence, never a skills list: a role line naming a technology the
    requirement names ("3+ years ... in Java" and "Built REST APIs in Java"), else the closest by meaning to the
    field alone ("2 years of experience" wording would otherwise match any resume)."""
    named = [spelling for hit in find_terms(req.text).values() for spelling in hit.term.spellings]
    named += [found for _, found, _ in onet.find_tools(req.text)]
    patterns = [keyword_pattern(spelling) for spelling in named]
    for index in sorted(ctx.years_units):
        if any(p.search(ctx.cv.units[index]) for p in patterns):
            return True, ctx.cv.units[index]
    score, unit = _best(ctx, _field_of(req.text), units=ctx.years_units)
    return score >= T.relevant, unit


def _assess_line(ctx: Context, req: JdRequirement) -> dict:
    score, unit = _best(ctx, req.text, lexical=True)
    if req.kind == "experience" and req.years:
        years_ok = ctx.cv.years >= req.years - YEARS_TOLERANCE
        relevant, unit = _years_evidence(ctx, req)
        reason = f"About {ctx.cv.years:.1f} years found; the job asks for {req.years}+."
        if years_ok and relevant:
            return _result("met", unit, reason)
        if years_ok or relevant:
            return _result("partial", unit, reason + (" Experience is in a different area." if years_ok else ""))
        return _result("missing", None, reason)
    if req.kind == "education":
        if not ctx.cv.degree_units:
            return _result("missing", None, "No degree found in the resume.")
        degree_score = float((embed(ctx.cv.degree_units) @ embed([req.text])[0]).max())
        degree = ctx.cv.degree_units[0]
        if degree_score >= T.relevant:
            return _result("met", degree, "Degree in a matching field.")
        return _result("partial", degree, "A degree is present, but in a different field.")
    if score >= T.line_met:
        return _result("met", unit, "This resume line matches the requirement.")
    if score >= T.line_partial:
        return _result("partial", unit, "Related, but the resume doesn't show it fully.")
    return _result("missing", None, "Not found in the resume.")


ASSESSORS = {"kb": _assess_kb, "tool": _assess_tool, "acronym": _assess_acronym, "line": _assess_line}


def _headline(ctx: Context) -> str:
    """The resume's role line: the first short line after the name, else the first dated role."""
    for unit in ctx.cv.units[1:4]:
        if len(unit.split()) <= 8 and not any(ch.isdigit() for ch in unit):
            return unit
    return next((u for u in ctx.cv.units if any(ch.isdigit() for ch in u)), "the resume")


def _domain(ctx: Context) -> dict:
    """Whole-document similarity: cross-field pairs scored <= 0.58, adjacent 0.63, same field >= 0.69 in our cases."""
    similarity = float(embed([ctx.jd.text[:DOMAIN_CHARS]])[0] @ embed([ctx.cv.text[:DOMAIN_CHARS]])[0])
    if similarity >= T.domain_same:
        fit = "same"
    elif similarity >= T.domain_adjacent:
        fit = "adjacent"
    else:
        fit = "different"
    headline = _headline(ctx)
    reason = {
        "same": f"The resume ({headline}) is in the same field as the job.",
        "adjacent": f"The resume ({headline}) is in a related field; some experience transfers.",
        "different": f"The resume ({headline}) is in a different field from the job.",
    }[fit]
    return {
        "role_title": ctx.jd.title,
        "jd_domain": ctx.jd.title,
        "jd_seniority": "",
        "resume_domain": headline,
        "fit": fit,
        "reason": f"{reason} Similarity {similarity:.2f}.",
    }


def _requirements(count: int, kind: str = "") -> str:
    return f"{count} {kind}requirement{'s' if count != 1 else ''}"


def _recommendations(rows: list[dict], domain: dict, ctx: Context) -> list[dict]:
    recs = []
    if domain["fit"] != "same":
        recs.append(
            {
                "kind": "domain",
                "title": f"{domain['fit'].capitalize()} field",
                "detail": f"{domain['reason']} Expect a lower match unless you highlight transferable work.",
            }
        )
    equivalents = [r for r in rows if r["status"] == "equivalent"]
    if equivalents:
        pairs = "; ".join(f"{r['label']} (you have {r['resume_equivalent'][:40]})" for r in equivalents[:5])
        recs.append(
            {
                "kind": "terminology",
                "title": f"Name {_requirements(len(equivalents))} explicitly",
                "detail": f"Keyword filters look for the job's exact words. Where true, add: {pairs}.",
            }
        )
    missing = [r["label"] for r in rows if r["status"] == "missing" and r["importance"] == "must"]
    if missing:
        recs.append(
            {
                "kind": "missing",
                "title": f"{_requirements(len(missing), 'must-have ')} not found",
                "detail": "If you have done these, add them with a concrete example: " + ", ".join(missing[:8]) + ".",
            }
        )
    years = [r for r in rows if r["kind"] == "experience" and r["status"] != "met"]
    if years:
        recs.append({"kind": "seniority", "title": "Experience level", "detail": years[0]["reason"]})
    if not re.search(
        r"\d+\s?%|\$\s?\d|\b\d{2,}[,\d]*\+?\s+(users|customers|employees|records|roles|services|patients)",
        ctx.cv.text,
        re.I,
    ):
        recs.append(
            {
                "kind": "impact",
                "title": "Add numbers",
                "detail": "No measurable results found. Add scale, volume or improvement figures to your bullets.",
            }
        )
    return recs[:MAX_RECOMMENDATIONS]


def semantic_scan(jd_text: str, resume_text: str) -> dict:
    started = time.perf_counter()
    jd = parse_jd(jd_text)
    cv = parse_resume(resume_text)
    match_texts, match_units = _match_texts(cv)
    ctx = Context(
        jd=jd,
        cv=cv,
        unit_vectors=embed([expand(u) for u in cv.units]) if cv.units else np.zeros((0, 384), dtype=np.float32),
        kb_hits=find_terms(resume_text),
        tools=onet.find_tools(resume_text),
        unit_stems=[stems(u) for u in cv.units],
        match_vectors=embed([expand(t) for t in match_texts]) if match_texts else np.zeros((0, 384), dtype=np.float32),
        match_units=match_units,
        years_units=_years_units(cv),
    )
    unit_line = dict(zip(cv.units, cv.unit_lines, strict=True))
    rows = []
    for req in jd.requirements:
        result = ASSESSORS[req.source](ctx, req)
        unit = result.pop("unit")
        rows.append(
            {
                "id": req.id,
                "text": req.text,
                "label": req.label,
                "kind": req.kind,
                "category": requirement_category(req, KIND_LABEL[req.kind]),
                "importance": req.importance,
                "keywords": req.keywords,
                # Only named terms can be added by Auto-Merge; descriptive duties would just be keyword stuffing.
                "mergeable": req.source != "line",
                **result,
                "evidence_line": unit_line.get(unit) if unit else None,
            }
        )
    domain = _domain(ctx)
    # Descriptive requirement lines were embedded by _assess_line, so these vectors come from the cache.
    line_reqs = [r for r in jd.requirements if r.source == "line"]
    jd_vectors = dict(zip([r.id for r in line_reqs], embed([expand(r.text) for r in line_reqs]), strict=True))
    credibility = truth.credibility(rows, cv, ctx.unit_vectors, jd_vectors)
    return build_metrics(
        rows,
        engine="semantic",
        engine_version=ENGINE_VERSION,
        model=MODEL_NAME,
        domain=domain,
        recommendations=_recommendations(rows, domain, ctx),
        resume_text=resume_text,
        started=started,
        evidence_cap=truth.evidence_cap(credibility),
        extra={
            "usage": [],
            "credibility": credibility,
            "resume_map": truth.resume_map(cv),
            "bridges": bridge.bridges(rows, resume_text.splitlines()),
        },
    )
