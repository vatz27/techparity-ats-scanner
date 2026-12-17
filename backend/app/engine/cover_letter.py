"""Cover letter draft: a short, template-based letter that says only what the resume already shows.

Each claim cites a requirement the scan rated met or equivalent and quotes the resume line that proves it, as written
(only the bullet marker is dropped and the first letter may be lowercased to follow "I"). Never mentioned: a
requirement rated missing, one answered No in Skill Check-in, or a skill Truth Guard flagged as listed but not shown.
A line that names any of those, a skills-list or summary line, a line copied from the job ad and Auto-Merge's
keyword block are never quoted. Works on every engine's saved metrics: requirement rows (Claude, local semantic) or
the rule engine's matched terms. Reads saved data only, so it never scans.

Length: a letter with evidence is MIN_WORDS to MAX_WORDS (180-250) words, padded with sentences that claim nothing.
A letter with no evidence to cite is not padded: it stays short and honest, and its closing offers to talk about the
candidate's background rather than "these examples". The letter is signed with the name on the resume's first line
when that line looks like a person's name, else with the account name.
"""

import re
from dataclasses import dataclass

from app.engine.assess import keyword_pattern
from app.engine.health import jd_title
from app.engine.interview import other_technology
from app.engine.merge import MERGE_HEADING
from app.engine.semantic.parse import WORK_SECTIONS, parse_resume, resume_sections
from app.engine.verdict import requirement_label

MAX_CLAIMS = 3
MIN_WORDS, MAX_WORDS = 180, 250
MIN_LINE_WORDS, MAX_LINE_WORDS = 4, 40
MAX_TITLE_WORDS = 8
MIN_NAME_WORDS, MAX_NAME_WORDS, MAX_NAME_CHARS = 2, 4, 40
# Truth Guard flags whose line is never quoted.
BLOCKED_FLAGS = {"unsupported_claim", "jd_copy", "legacy_block"}
# Requirement kinds that name a skill or tool, the only ones the "ramping up" line talks about.
NAMED_KINDS = {"skill", "tool", "domain_knowledge"}

_BULLET = re.compile(r"^\s*(?:[-*•▪◦·‣●○■□►➢✓✔]|\d{1,2}[.)])\s*")
_TITLE_CASE = re.compile(r"^[A-Z][a-z]+$")
_IRREGULAR_PAST = {"Led", "Built", "Ran", "Drove", "Grew", "Won", "Wrote", "Made", "Set", "Cut", "Took", "Sold", "Held"}
_LEAD_INS = ("You ask for {label}: ", "On {label}: ", "For {label}: ")
# A resume's first line is a name when it is 2-4 capitalised words ("Asha Rao", "Mary-Jane O'Neil", "J. R. Smith"),
# none of them a word that starts a title or heading instead.
_NAME_WORD = re.compile(r"^(?:[A-Z]\.|[A-Z][A-Za-z'-]*)$")
_NOT_NAME_WORDS = {
    "resume",
    "résumé",
    "curriculum",
    "vitae",
    "cv",
    "profile",
    "summary",
    "contact",
    "engineer",
    "developer",
    "manager",
    "analyst",
    "designer",
}

OPENING = "I am writing to apply for the {role} role."
OPENING_EVIDENCE = " I would like to show how my recent work fits what you are looking for."
BODY_INTRO = "Several of your requirements line up with work I have already done."
NO_EVIDENCE = "My resume sets out my experience and the dates of each role."
CLOSING = (
    "I would welcome the chance to walk through these examples in more detail and to learn more about what the team "
    "needs next. Thank you for your time and consideration."
)
CLOSING_NO_EVIDENCE = (
    "I would welcome the chance to talk about my background and to learn more about what the team needs next. "
    "Thank you for your time and consideration."
)
# Added in order, only while a letter with evidence is under MIN_WORDS; none of them claims a skill.
PADDING = (
    "I have kept this letter brief; my resume has the full detail behind each point.",
    "My resume gives the dates and context for each of these examples.",
    "I am happy to share more detail on any of them, or references, on request.",
    "I am glad to learn the parts of your stack and ways of working that are new to me.",
    "I am looking for a team where I can take on real problems and keep learning from the people around me.",
)


@dataclass
class _Row:
    id: str
    label: str
    status: str  # met, equivalent, partial or missing
    importance: str
    kind: str
    line: int | None
    spellings: list[str]
    equivalent: str | None


def _rows(metrics: dict) -> list[_Row]:
    """One row per requirement, whichever engine saved the metrics."""
    bullets = metrics.get("bullets") or []
    if any("ai_status" in b for b in bullets):
        return [
            _Row(
                id=b.get("id") or f"R{i + 1}",
                label=requirement_label(b),
                status=b.get("ai_status") or "missing",
                importance=b.get("importance") or "nice",
                kind=b.get("kind") or "skill",
                line=b.get("evidence_line"),
                spellings=[s for s in (b.get("literal"), *(b.get("keywords") or [])) if s],
                equivalent=b.get("resume_equivalent") or None,
            )
            for i, b in enumerate(bullets)
        ]
    # The rule engine: every dictionary term counts as required; an implicit term was found through an equivalent.
    rows = []
    for status, key in (("met", "matched"), ("equivalent", "implicit"), ("missing", "missing")):
        for term in metrics.get(key) or []:
            rows.append(
                _Row(
                    id=term["id"],
                    label=term["name"],
                    status=status,
                    importance="must",
                    kind="tool",
                    line=None,
                    spellings=[s for s in (term.get("found_as"), term["name"]) if s],
                    equivalent=term.get("via_term") if status == "equivalent" else None,
                )
            )
    return rows


def _clean(line: str) -> str:
    return _BULLET.sub("", line).strip().rstrip(".;,")


def _quotable_lines(resume_text: str, metrics: dict) -> dict[int, str]:
    """Lines that show work being done: in an experience or projects section (anywhere but education, skills and
    summary when there are no such headings), not a heading, role title or skills line, above Auto-Merge's block and
    not flagged by Truth Guard."""
    lines = resume_text.splitlines()
    sections = resume_sections(lines)
    cv = parse_resume(resume_text)
    work = WORK_SECTIONS & set(sections) or set(sections) - {"education", "skills", "summary"}
    end = next((i for i, line in enumerate(lines) if MERGE_HEADING in line), len(lines))
    flags = (metrics.get("credibility") or {}).get("flags", [])
    blocked = {*cv.skills_lines, *cv.heading_lines, *(role.line for role in cv.roles)}
    blocked |= {f["line"] for f in flags if f["kind"] in BLOCKED_FLAGS and f["line"] is not None}
    return {
        i: _clean(line)
        for i, (line, section) in enumerate(zip(lines[:end], sections[:end], strict=True))
        if section in work and i not in blocked and MIN_LINE_WORDS <= len(_clean(line).split()) <= MAX_LINE_WORDS
    }


def _mentions(text: str, spellings: set[str]) -> bool:
    return any(keyword_pattern(s).search(text) for s in spellings if len(s.strip()) >= 2)


def _off_limits(rows: list[_Row], metrics: dict, answers: list[dict]) -> tuple[set[str], set[str]]:
    """Requirement ids the letter may not cite, and spellings a quoted line may not contain."""
    said_no = [a for a in answers if a["answer"] == "no"]
    no_ids = {a["requirement_id"] for a in said_no}
    no_labels = {a["label"].lower() for a in said_no}
    flags = [f for f in (metrics.get("credibility") or {}).get("flags", []) if f["kind"] == "unsupported_claim"]
    flagged_terms = {f["term"].lower() for f in flags if f["term"]}
    ids = no_ids | {f["requirement_id"] for f in flags if f["requirement_id"]}
    banned = [
        row
        for row in rows
        if row.status == "missing"
        or row.id in ids
        or row.label.lower() in no_labels | flagged_terms
        or any(s.lower() in flagged_terms for s in row.spellings)
    ]
    spellings = {s for row in banned for s in (row.label, *row.spellings)} | {a["label"] for a in said_no}
    return ids | {row.id for row in banned}, spellings | {f["term"] for f in flags if f["term"]}


def _evidence(row: _Row, quotable: dict[int, str], used: set[int], banned: set[str]) -> int | None:
    """The engine's evidence line if it may be quoted, else the first quotable line naming the requirement."""
    candidates = [row.line] if row.line is not None else []
    candidates += [i for i in quotable if _mentions(quotable[i], set(row.spellings))]
    return next(
        (i for i in candidates if i in quotable and i not in used and not _mentions(quotable[i], banned)),
        None,
    )


def _role(metrics: dict, title: str, jd_text: str) -> str:
    """The JD's own title when it has one (the scan's, else a short first line), else the audit's title."""
    found = jd_title((metrics.get("domain") or {}).get("role_title") or "", "")
    # A scan that took the JD's first sentence as the title ("We are looking for ...") falls through to the audit's.
    if found and len(found.split()) <= MAX_TITLE_WORDS and not found.endswith((".", ":")):
        return found
    first = next((line.strip() for line in jd_text.splitlines() if line.strip()), "")
    if first and len(first.split()) <= MAX_TITLE_WORDS and not first.endswith((".", ":")) and jd_title(first, ""):
        return jd_title(first, "")
    return jd_title(title, jd_text) or "advertised"


def _follows_i(text: str) -> str:
    """'Managed 65+ roles' -> 'I managed 65+ roles'; other lines are quoted after a colon, unchanged."""
    first = text.split()[0]
    if _TITLE_CASE.match(first) and (first.endswith("ed") or first in _IRREGULAR_PAST):
        return f"I {text[0].lower()}{text[1:]}."
    return f"{text}."


def _claim_sentence(index: int, claim: dict, equivalent: str | None) -> str:
    if claim["status"] == "equivalent" and equivalent:
        lead = f"You ask for {claim['label']}, and my closest experience is with {equivalent}: "
    else:
        lead = _LEAD_INS[index % len(_LEAD_INS)].format(label=claim["label"])
    return lead + _follows_i(claim["evidence"])


def _ramping(row: _Row) -> str:
    # A partial match is related work, not the skill itself, so the line claims only that related work.
    return f"I'm ramping up on {row.label}, building on my work with {row.equivalent}."


def _pick(rows: list[_Row], quotable: dict[int, str], off_ids: set[str], banned: set[str]):
    """Up to MAX_CLAIMS cited requirements (must-haves first, then met before equivalent) and one to be honest about."""
    # A long requirement's label is cut with "…" and can't be named in a sentence.
    allowed = [r for r in rows if r.id not in off_ids and not r.label.endswith("…")]
    ranked = sorted(
        (r for r in allowed if r.status in ("met", "equivalent")),
        key=lambda r: (r.importance != "must", r.status != "met"),
    )
    claims, used = [], set()
    for row in ranked:
        line = _evidence(row, quotable, used, banned)
        if line is None:
            continue
        used.add(line)
        claims.append((row, line))
        if len(claims) == MAX_CLAIMS:
            break
    cited = {row.id for row, _ in claims}
    # The honest line: only a partial skill whose related work is a different technology, backed by a quotable line.
    # An equivalent is already "have it", and when the related item is unclear the line is left out.
    ramp = [
        r
        for r in allowed
        if r.id not in cited
        and r.kind in NAMED_KINDS
        and r.status == "partial"
        and other_technology(r.label, r.equivalent or "")
    ]
    ramp.sort(key=lambda r: r.importance != "must")
    partial = next((r for r in ramp if _evidence(r, quotable, set(), banned) is not None), None)
    return claims, partial


def _signature(resume_text: str, account_name: str) -> str:
    """The name on the resume's first line when it looks like a person's name, else the account name."""
    first = next((_clean(line) for line in resume_text.splitlines() if line.strip()), "")
    words = first.split()
    if (
        MIN_NAME_WORDS <= len(words) <= MAX_NAME_WORDS
        and len(first) <= MAX_NAME_CHARS
        and all(_NAME_WORD.match(word) for word in words)
        and not {word.lower() for word in words} & _NOT_NAME_WORDS
    ):
        return " ".join(word.capitalize() if word.isupper() and len(word) > 2 else word for word in words)
    return account_name


def _compose(role: str, name: str, sentences: list[str], ramp: str | None, padding: int) -> str:
    opening = OPENING.format(role=role) + (OPENING_EVIDENCE if sentences else "")
    body = " ".join([BODY_INTRO, *sentences] if sentences else [NO_EVIDENCE])
    closing = " ".join([*PADDING[:padding], CLOSING if sentences else CLOSING_NO_EVIDENCE])
    paragraphs = ["Dear Hiring Manager,", opening, body, *([ramp] if ramp else []), closing]
    return "\n\n".join([*paragraphs, f"Sincerely,\n{name}"])


def cover_letter(*, resume_text: str, jd_text: str, metrics: dict, title: str, answers: list[dict], name: str) -> dict:
    """The draft and what it cites. `answers` are the audit's Check-in answers ({requirement_id, label, answer})."""
    rows = _rows(metrics)
    name = _signature(resume_text, name)
    quotable = _quotable_lines(resume_text, metrics)
    off_ids, banned = _off_limits(rows, metrics, answers)
    picked, partial = _pick(rows, quotable, off_ids, banned)
    role = _role(metrics, title, jd_text)
    claims = [
        {"requirement_id": row.id, "label": row.label, "status": row.status, "line": line, "evidence": quotable[line]}
        for row, line in picked
    ]
    equivalents = [row.equivalent for row, _ in picked]
    ramp = _ramping(partial) if partial else None

    def build(count: int, with_ramp: bool, padding: int) -> str:
        sentences = [_claim_sentence(i, c, equivalents[i]) for i, c in enumerate(claims[:count])]
        return _compose(role, name, sentences, ramp if with_ramp else None, padding)

    count, with_ramp, padding = len(claims), ramp is not None, 0
    text = build(count, with_ramp, padding)
    # Too long: drop the last claim (keeping one), then the honest line. Too short with evidence: add padding.
    while len(text.split()) > MAX_WORDS and (count > 1 or with_ramp):
        count, with_ramp = (count - 1, with_ramp) if count > 1 else (count, False)
        text = build(count, with_ramp, padding)
    while claims and len(text.split()) < MIN_WORDS and padding < len(PADDING):
        padding += 1
        text = build(count, with_ramp, padding)
    return {
        "role": role,
        "text": text,
        "word_count": len(text.split()),
        "claims": claims[:count],
        "ramping": partial.label if partial and with_ramp else None,
    }
