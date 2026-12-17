"""The resume's skills list: at most MAX_SKILLS, the ones its own work backs up best, and suggestions that rest on
something the resume says."""

import re

from app.engine import onet
from app.engine.scan import PARITY, find_terms
from app.engine.techkb import BACKEND, CLOUD, FRONTEND, LANGUAGES, LEADERSHIP, TERMS_BY_ID, implied, same_family
from app.studio.catalog import match_roles
from app.studio.readiness import dicts
from app.studio.text import lines_of, plain

MAX_SKILLS = 15
MAX_SUGGESTED = 8
MAX_RELATED = 4
# A role's other skills are worth asking about only when the resume clearly is that role.
ROLE_PCT = 45
MIN_ROLE_SKILLS = 3

_SEARCHED_FIRST = {LANGUAGES, FRONTEND, BACKEND, CLOUD}

_LEAD = re.compile(
    r"^(?:(?:basic|good|working|strong|sound|hands-on)\s+)?(?:knowledge|understanding|experience|proficien\w+|familiar\w*)"
    r"\s+(?:of|in|with)\s+",
    re.I,
)
_LEVEL = re.compile(
    r"\s*(?:\((?:basics?|beginner|intermediate|advanced|expert|proficient|familiar|learning)\)|[-–:]?\s+"
    r"(?:basics|fundamentals|beginner|intermediate|advanced|expert))$",
    re.I,
)


def _known(skill: str) -> set[str]:
    """Dictionary terms the skill names; an O*NET tool counts under its own name."""
    return set(find_terms(skill)) or {f"tool:{tool.name}" for tool, _, _ in onet.find_tools(skill)}


def tidy(skills: list[str]) -> list[str]:
    """Plain names, each skill once: "RAG basics" -> "RAG"; "REST" after "REST APIs" is the same skill."""
    out: list[str] = []
    seen: set[str] = set()
    for raw in skills:
        name = _LEVEL.sub("", _LEAD.sub("", plain(raw).strip(" .•-*·"))).strip()
        terms = find_terms(name)
        # The name is one known skill and nothing more, so another spelling of it is a repeat.
        whole = [t for t, hit in terms.items() if len(hit.spelling) == len(name)]
        keys = {name.lower(), *whole[:1]}
        if len(name) < 2 and name not in ("C", "R") or keys & seen:
            continue
        seen |= keys
        out.append(name)
    return out


def _places(data: dict) -> list[tuple[str, str]]:
    """(where, text) for everything the resume says outside its skills list, the newest job first."""
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    out = [("your headline", plain(personal.get("headline"))), ("your summary", plain(data.get("summary")))]
    for e in dicts(data.get("experience")):
        where = plain(e.get("company")).strip() or plain(e.get("role")).strip() or "your experience"
        out.append((where, "\n".join([plain(e.get("role")), *lines_of(e.get("bullets"))])))
    for p in dicts(data.get("projects")):
        where = plain(p.get("name")).strip() or "your projects"
        parts = [plain(p.get("name")), plain(p.get("desc")), *lines_of(p.get("responsibilities"))]
        out.append((where, "\n".join([*parts, *lines_of(p.get("skills"))])))
    for c in dicts(data.get("certifications")):
        out.append((plain(c.get("name")).strip() or "your certifications", plain(c.get("name"))))
    out.append(("your achievements", "\n".join(lines_of(data.get("achievements")))))
    return [(where, text) for where, text in out if text.strip()]


def _named(skill: str, text: str) -> bool:
    flags = 0 if len(skill) <= 3 else re.I
    return bool(re.search(r"(?<![A-Za-z0-9])" + re.escape(skill) + r"(?![A-Za-z0-9+#])", text, flags))


def rank(data: dict) -> list[str]:
    """The list's skills, the best backed first: named in the work, known as a skill, wanted in the person's role."""
    skills = tidy(lines_of(data.get("skills")))
    places = [(text, set(find_terms(text))) for _, text in _places(data)]
    roles = match_roles(data, top=1)
    wanted = {s.lower() for r in roles for s in r["matched"]}

    def wraps_another(skill: str) -> bool:
        """ "Go unit tests" beside "Go": the shorter one says it."""
        return not any(len(h.spelling) == len(skill) for h in find_terms(skill).values()) and any(
            other != skill and _named(other, skill) for other in skills
        )

    def score(skill: str) -> float:
        wraps = wraps_another(skill)
        inner = [o for o in skills if wraps and o != skill and _named(o, skill)]
        terms = _known(skill) - {t for o in inner for t in _known(o)}  # "Go unit tests" is judged on the unit tests
        shown = sum(bool(terms & ids) or _named(skill, text) for text, ids in places)
        points = 2.0 * min(shown, 3) + (2 if terms else 0) + (1 if skill.lower() in wanted else 0)
        # A language, framework or cloud is what a recruiter searches for first.
        points += 1.5 * any(t in TERMS_BY_ID and TERMS_BY_ID[t].category in _SEARCHED_FIRST for t in terms)
        return points - (4 if wraps else 0) - (2 if not terms and len(skill.split()) > 2 else 0)

    return sorted(skills, key=score, reverse=True)  # a stable sort: equal skills keep the person's order


def limit(data: dict) -> dict:
    """The data with the best MAX_SKILLS skills, in their own order, and the rest under `moreSkills`."""
    skills = tidy(lines_of(data.get("skills")))
    best = set(rank(data)[:MAX_SKILLS])
    kept = [s for s in skills if s in best]
    return {**data, "skills": kept, "moreSkills": [s for s in skills if s not in best][:MAX_SKILLS]}


def suggest(data: dict) -> dict:
    """{found, reasons, related, role}: skills the resume shows but doesn't list, each with where it shows them, and
    apart from those a few its role is often asked for, which only the person can confirm."""
    have = [*lines_of(data.get("skills")), *lines_of(data.get("moreSkills"))]
    have_ids = set(find_terms("\n".join(have)))
    listed = {s.lower() for s in have}
    reasons: dict[str, str] = {}
    shown_ids: set[str] = set()
    for where, text in _places(data):
        for term_id, hit in find_terms(text).items():
            shown_ids.add(term_id)
            name = hit.term.name
            if term_id not in have_ids and name.lower() not in listed and hit.term.category != LEADERSHIP:
                reasons.setdefault(name, f"Named in {where}")
    for term_id in have_ids | shown_ids:
        for other in implied({term_id}) - have_ids - shown_ids:
            name = TERMS_BY_ID[other].name
            if name.lower() not in listed:
                reasons.setdefault(name, f"Part of {TERMS_BY_ID[term_id].name}")
    found = list(reasons)[:MAX_SUGGESTED]
    related, role = _related(data, have_ids | shown_ids, listed | {f.lower() for f in reasons})
    return {"found": found, "reasons": {f: reasons[f] for f in found}, "related": related, "role": role}


def _related(data: dict, held: set[str], taken: set[str]) -> tuple[list[str], str]:
    """Skills often asked for in the person's role. Not another language or framework than the ones they use, and not
    an alternative to something they have (GraphQL beside REST, MySQL beside PostgreSQL)."""
    role = next(iter(match_roles(data, top=1)), None)
    if not role or role["pct"] < ROLE_PCT or len(role["matched"]) < MIN_ROLE_SKILLS:
        return [], ""
    out = []
    for skill in role["missing"]:
        ids = set(find_terms(skill))
        if skill.lower() in taken or ids & held:
            continue
        if any(TERMS_BY_ID[i].category in (LANGUAGES, FRONTEND, BACKEND) for i in ids):
            continue
        if any(same_family(i, h) or h in PARITY.get(i, ()) for i in ids for h in held):
            continue
        out.append(skill)
    return out[:MAX_RELATED], role["title"] if out else ""
