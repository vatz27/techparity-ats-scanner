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
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from functools import partial

import numpy as np

from app.engine import bridge, onet, truth
from app.engine.assess import KIND_LABEL, build_metrics, keyword_pattern
from app.engine.categories import requirement_category
from app.engine.experience import about_work, experience_match, reason_for, role_terms, status_for
from app.engine.scan import PARITY, find_terms
from app.engine.semantic.dates import find_ranges
from app.engine.semantic.embedder import MODEL_NAME, embed
from app.engine.semantic.glossary import expand, meaning
from app.engine.semantic.parse import (
    _BULLET,
    LINK_WORD,
    WORK_SECTIONS,
    JdRequirement,
    ParsedJd,
    ParsedResume,
    is_synonym,
    parse_jd,
    parse_resume,
)
from app.engine.techkb import same_family

ENGINE_VERSION = "semantic-1"
MAX_EVIDENCE_CHARS = 220
MAX_RECOMMENDATIONS = 6
DOMAIN_CHARS = 1500
# Weight of word overlap (0..1) added to meaning similarity for descriptive requirements.
LEXICAL_WEIGHT = 0.12


@dataclass(frozen=True)
class Thresholds:
    """Cosine similarities for bge-small-en-v1.5. Paired examples: matches 0.73-0.77, non-matches up to 0.66."""

    line_met: float = 0.75
    line_partial: float = 0.69
    term_equivalent: float = 0.80
    term_partial: float = 0.72
    relevant: float = 0.68
    # One role's title and bullets against the whole job post or one years line.
    relevant_work: float = 0.76
    # How close a role's title is to the job's title or to what a years line names, to count its years; and, for a
    # role that shares a named skill with the job, how close at least.
    role_title: float = 0.69
    role_related: float = 0.645
    # Share of must-haves shown (met or equivalent) at which the resume is in the job's field or next to it.
    field_by_musts: float = 0.6
    domain_same: float = 0.69
    domain_adjacent: float = 0.60
    # Same field on the text alone; between domain_same and this, the title or the must-haves have to agree.
    domain_sure: float = 0.72
    # Job titles this close are at least related fields; below title_other they are different jobs.
    title_related: float = 0.68
    title_other: float = 0.61
    # Share of the must-haves shown (a partial counts half) that keeps a resume in a field despite its titles.
    shown_same: float = 0.5
    shown_adjacent: float = 0.35
    shown_some: float = 0.15
    shown_any: float = 0.02
    # Job title vs the resume's own role names: same-role pairs 0.83-1.0 ("IT Support Specialist" / "IT Support
    # Analyst"), neighbouring roles up to 0.79 ("Software Development Engineer" / "Software Engineer Intern").
    title_same: float = 0.81


T = Thresholds()

_NEGATORS = {"no", "not", "never", "without", "lack", "lacks", "lacking"}
# Words that start a new phrase, so a negator before them does not reach the term ("without downtime using Kafka").
_NEGATION_BREAKS = {"using", "on", "via", "across", "through", "for", "by", "to", "at", "into", "while"}
_NEGATION_TOKENS = 3
# A stated lack of experience reaches further than 3 words: "No production experience with Go", "never had hands-on
# exposure to Kafka".
_NO_EXPERIENCE = re.compile(
    r"\b(?:no|not|never|lack(?:s|ing)?(?:\s+of)?|without)\s+(?:[\w-]+\s+){0,3}?"
    r"(?:experience|exposure|knowledge|background|expertise|familiarity)\s+(?:with|in|of|on|to|using)\s+"
    r"(?:the\s+)?$",
    re.I,
)
_CLAUSE_BREAK = re.compile(r"[,;.]|\bbut\b", re.I)
# A term that only describes the negated noun after it: "without Kubernetes downtime" still used Kubernetes.
_NEGATED_NOUN = re.compile(r"[\s-]+(?:downtime|outages?|issues|incidents|errors)\b", re.I)
# Wanting or starting to learn a term is not having it: "- Learning Kafka", "currently learning Kafka", "planning to
# learn Kafka", "want to learn more about Kafka" (but "Machine learning with Kafka" is not this).
_ASPIRATION = re.compile(
    r"(?:^[^A-Za-z]*|\b(?:currently|now|still|actively|presently|am|i'm|started|starting|began)\s+)learning"
    r"(?:\s+(?:more\s+)?(?:about|the basics of))?\s*$|"
    r"\b(?:plan|plans|planning|want|wants|wanting|hope|hoping|aim|aiming|intend|intending|eager|keen|looking)\s+"
    r"to\s+(?:learn|study|explore|pick up)(?:\s+(?:more\s+)?(?:about|the basics of))?\s*$|"
    r"\binterested in learning(?:\s+(?:more\s+)?about)?\s*$",
    re.I,
)
# Only basic or academic exposure, in brackets right after the term ("Kafka (basic, coursework)") or later in its
# clause ("Kafka basics through coursework"): partial, not met.
_LIGHT_BRACKET = re.compile(r"\b(?:basics?|beginner|elementary|introductory|coursework|academic|learning)\b", re.I)
_LIGHT_CLAUSE = re.compile(r"\b(?:basics|coursework)\b", re.I)
# The word right before a term: "basic SQL queries", "introductory Java".
_LIGHT_BEFORE = re.compile(r"\b(?:basic|beginner|elementary|introductory|entry-level|some)\s+$", re.I)
# Tried, not used: a course, a hackathon or something never released shows a start, not the skill a job asks for.
_LIGHT_USE = re.compile(
    r"\b(?:hackathon|online course|tutorials?|to-?do app|not (?:yet )?(?:published|released|in production|deployed))\b",
    re.I,
)
_BRACKET = re.compile(r"\s*\(([^)]*)\)")
# Only familiarity, said earlier in the term's sentence: "Familiar with Terraform", "exposure to Kafka, Flink".
_HEDGE = re.compile(
    r"\b(?:familiar(?:ity)?\s+with|exposure\s+to|aware(?:ness)?\s+of|introduc(?:ed|tion)\s+to|"
    r"basic\s+(?:knowledge|understanding|familiarity)\s+(?:of|with)|basics\s+of|"
    r"some\s+(?:knowledge|exposure|familiarity)\s+(?:of|to|with))\b",
    re.I,
)
_SENTENCE_BREAK = re.compile(r"[;.!?:](?:\s|$)|\bbut\b", re.I)
# A credential not (or no longer) held: pending, in progress, expired, applied for, an exam still to sit. Checked
# only for certification and education rows, where these words describe the credential.
_PENDING = re.compile(
    r"\b(?:expired|lapsed|pending|in[\s-]progress|ongoing|awaiting|awaited|scheduled|submitted|appearing|"
    r"applied(?!\s+(?!for\b)[A-Za-z])|"
    r"pursuing|candidate|expected|not\s+yet|final[\s-]year|under\s+review)\b",
    re.I,
)
_PENDING_BEFORE = re.compile(
    r"\b(?:preparing\s+for|pursuing|appearing\s+(?:for|in)|studying\s+for|enrolled\s+(?:in|for)|registered\s+for|"
    r"working\s+towards?|candidate\s+for)\b",
    re.I,
)
_CREDENTIAL_KINDS = {"certification", "education"}
# Professional certificates known by their initials, so "CFA Level 2 cleared" is a credential row too.
_CERT_NAME = re.compile(
    r"^(?:CFA|CPA|ACCA|CMA|CIA|CISA|CISM|CISSP|CRISC|CEH|OSCP|FRM|PMP|CAPM|PRINCE2|CSM|PSM|CPC|CCS|CCNA|CCNP|CKA|CKAD|CKS"
    r"|ITIL|SHRM-CP|SHRM-SCP|CIPD|ACLS|BLS|PALS|NEBOSH|IOSH|CSCP|CPIM|TOGAF|ISTQB|CTET|RHCE|RHCSA)$"
)
# Degree levels, lowest first.
_DEGREE_LEVELS = [
    re.compile(p, re.I)
    for p in (
        r"\b(?:diploma|polytechnic|associate degree|higher national)\b",
        r"\b(?:bachelor\w*|undergraduate|graduate|b\.?\s?(?:tech|e|sc|com|a|s|eng|pharm|arch|ed|des)|bca|bba|llb|mbbs"
        r"|btech|bsc|bsn|bcom|beng|bpharm)\b",
        r"\b(?:master\w*|post-?graduate|m\.?\s?(?:tech|e|sc|com|a|s|eng|pharm|arch|ed|des)|mca|mba|llm|pgdm|mtech"
        r"|msc|msn|mcom|meng|pharm\.?\s?d)\b",
        r"\b(?:ph\.?\s?d|doctorate|doctoral|d\.?phil)\b",
    )
]
# Languages people speak. A job asking for one is judged on that language, not on the customers or places it names.
_SPOKEN = re.compile(
    r"\b(english|mandarin|chinese|cantonese|malay|bahasa|tamil|hindi|telugu|kannada|malayalam|marathi|bengali|gujarati"
    r"|punjabi|urdu|arabic|french|german|spanish|portuguese|italian|dutch|japanese|korean|thai|vietnamese|tagalog"
    r"|russian|polish|turkish|swedish|danish|norwegian|finnish)\b",
    re.I,
)
_SPEAKS = re.compile(r"\b(?:fluen\w*|bilingual|speak\w*|spoken|native|languages?|proficien\w*|conversational)\b", re.I)
_SPEAKS_LEVEL = re.compile(r"\b(?:[abc][12]|n[1-5]|business level|working level|written)\b", re.I)
# "Arabic is an advantage", "Hindi or Tamil preferred": the line is about the language.
_JUST_A_LANGUAGE = re.compile(
    rf"\s*(?:{_SPOKEN.pattern}|or|and|is|an?|[,/]|\s)+(?:advantage|plus|preferred|required|desirable|bonus|asset)\b",
    re.I,
)
_BASIC_LANGUAGE = re.compile(r"\b(?:basic|beginner|elementary|a1|a2|learning)\b", re.I)
# Hours and travel the person says they can't do, against a job that asks for them.
_AVAILABILITY = re.compile(r"\b(?:shifts?|weekends?|overtime|travel|relocat\w*|on-?call|nights?)\b", re.I)
_UNAVAILABLE = re.compile(
    r"\bonly\b|\b(?:cannot|can't|unable|unavailable|not (?:able|available|willing|open))\b"
    r"|\bno (?:night|weekend|travel)",
    re.I,
)
# Taking part in work someone else owns.
_HELPED = re.compile(
    r"^\W*(?:assisted|helped|supported|shadowed|observed|participated in|exposure to"
    r"|worked (?:with|alongside) (?:the|a|our) [\w -]{2,30}team\b)",
    re.I,
)
_HELPING_JOB = re.compile(r"\b(?:assist|support|help|participat|coordinat|collaborat|work with|liais)\w*", re.I)
# "Lead audit engagements" asks for leading; "Own" and "Manage" are used too loosely to judge by.
_LEADING_JOB = re.compile(r"^\W*(?:lead|head|direct|supervise|oversee)\b", re.I)
_LED = re.compile(
    r"\b(?:led|lead|leads|leading|head(?:ed|s)?|direct(?:ed|s)?|supervis\w+|overs(?:ee|aw|ees|eeing)|manag\w+|own(?:ed|s)?"
    r"|chaired|ran|drove|mentor\w*|in charge|responsible for)\b",
    re.I,
)
# Share of the requirement's own words on one line, and how many, for a close match to count in full.
_LISTED_ITEMS = 4
_FULL_SHARE = 0.5
_FULL_SHARED = 2
_TITLE_SHARE = 0.5
# Words that show a line is about a credential, not only the skill it covers.
_CERT_WORD = re.compile(r"\b(?:certif\w*|licen[cs]\w*|accredit\w*|credential|qualified|registered|member)\b", re.I)
# The term as the name of someone else's team ("APIs from the Java team's services"): not the candidate's own use.
_OTHER_TEAM_BEFORE = re.compile(r"\b(?:the|other|another|their|partner|client|sister)\s+$", re.I)
_OTHER_TEAM_AFTER = re.compile(r"\s+(?:teams?(?:'s|’s)?|group|squad|department)\b", re.I)
# A major version right after a term ("Java 17", "Python v3.11"), not a count ("Java 5+ years", "Excel 10%").
_VERSION = r"(?:\s+v?|\s*v)(\d{1,2})(?!\d)(?:\.\d+)*(?!\s*\+?\s*(?:years?|yrs?|months?|mos?)\b|\s*%|\d)"
# Credential levels, lowest first, one ladder per scheme: a lower level than the job asks for is partial.
_ROMAN_LEVEL = r"(?:level|lvl|l)\s*[-.]?\s*(?:{})(?![iv\d])"
_LEVELS = [
    [re.compile(rf"\b(?:{p})\b", re.I) for p in ladder]
    for ladder in (
        ("foundation(?:al)?|fundamentals|practitioner", "associate", "professional|expert"),
        (_ROMAN_LEVEL.format("1|i"), _ROMAN_LEVEL.format("2|ii"), _ROMAN_LEVEL.format("3|iii")),
        (r"yellow\s+belt", r"(?<!master\s)green\s+belt", r"(?<!master\s)black\s+belt", r"master\s+black\s+belt"),
    )
]
# Requirement lines: a name-only line ("Celery") is looked up by name; a match on a line this short (a title)
# is not full evidence for a longer requirement.
_SHORT_LINE_WORDS = 3
_SHORT_EVIDENCE_WORDS = 2
# Without section headings, the header is taken to be this many lines.
_HEADER_LINES = 3
# What follows these words is optional: "field sales, preferably in building materials or FMCG".
_OPTIONAL_TAIL = re.compile(r"\b(?:preferably|ideally|preferred|desirable|is an advantage|a plus|nice to have)\b", re.I)
_NAME_TOKEN = re.compile(r"[()]|[A-Za-z0-9][\w.+#&'-]*[\w+#]|[A-Za-z]")
# An acronym this long also counts as present when its words are spelled out in the resume.
_MIN_SPELLED_ACRONYM = 3
# Lines with this many and this share of capitalised words (after the first) are title case, so capitals don't mark
# names there.
_TITLE_CASE_MIN = 3
_TITLE_CASE_SHARE = 0.75
_CERT_NAME_CASE = re.compile(r"\bCertif(?:ied|icate|ication)\b")
# Capitalised words that are not names of things a resume must repeat.
_NOT_NAMES = {
    "i",
    "a",
    "an",
    "the",
    "and",
    "or",
    "of",
    "in",
    "on",
    "for",
    "to",
    "with",
    "must",
    "should",
    "plus",
} | set(
    [
        "it",
        "indian",
        "singaporean",
        "american",
        "british",
        "european",
        "german",
        "french",
        "emirati",
        "asian",
        "apac",
        "emea",
        "india",
        "english",
        "b.tech",
        "m.tech",
        "b.e",
        "m.e",
        "b.sc",
        "m.sc",
        "bachelor",
        "bachelor's",
        "master",
        "master's",
        "phd",
        "ph.d",
        "monday",
        "friday",
        "saturday",
        "sunday",
        "b2b",
        "b2c",
        "d2c",
        "saas",
    ]
)
# The wording around what a years line names: "At least 4 years of professional experience in X" -> "X".
_YEARS_WORDING = re.compile(
    r"\b(?:\d+\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*\d+\s*\+?\s*)?)?(?:years?|yrs?)\b'?|\d+\s*\+|"
    r"\b(?:at least|minimum|experienced?|professional|relevant|proven|hands-on|commercial|solid)\b|"
    r"\byou (?:have|should have)\b",
    re.I,
)
# A standard the work follows ("GD&T per ASME Y14.5", "as per UGC norms") is detail, like a bracket.
_PER_STANDARD = re.compile(r"\b(?:as per|per|according to|in line with|compliant with)\b.*?(?=\band\b|[,;]|$)", re.I)
# Wording that offers alternatives, so one named thing is enough.
_EXAMPLES = re.compile(r"\b(?:such as|e\.g\.?|like|including|for example)\b", re.I)
_ALT_NAME = r"(?:[A-Z][\w.+#&-]*(?: [A-Z][\w.+#&-]*){0,2}|[a-z][\w.+#&-]*)"
_ALTERNATIVES = re.compile(r"\bor\b|\bsuch as\b|\be\.g\.|\blike\b|\bsimilar\b|\bequivalent\b|\bany\b|/", re.I)
# A negated phrase in the resume ("no direct reports", "never wrote modules"); "with no customer impact" is a result.
_DENIAL = re.compile(r"(?<!\bwith )\b(?:no|never|not)\s+(?!only\b|just\b|merely\b)((?:[\w-]+\s*){1,4})", re.I)
_DENIAL_MIN_SHARED = 2
# "8+ engineers", "300+ employees" (not "5+ years"); a count on a resume line, not a year, percentage or version.
_AT_LEAST = re.compile(r"(?<![\w.])(\d[\d,]*)\s*\+(?!\s*(?:years?|yrs?|months?)\b)", re.I)
_COUNT = re.compile(r"(?<![\w.,])(?!(?:19|20)\d\d\b)(\d[\d,]*)(?![\w.%]|,\d)")
# Words of a degree requirement that say nothing about the field.
# A degree in any field: "Any graduate", "Graduate in any discipline".
_ANY_FIELD = re.compile(r"\bany\s+(?:graduate|degree|bachelor'?s?|discipline|stream|field)\b", re.I)
_NOT_A_FIELD = (
    "degree bachelor bachelors master masters graduate postgraduate diploma university college institute field "
    "related relevant equivalent discipline science sciences engineering technology studies preferred recognised "
    "recognized accredited minimum qualification qualified mandatory required"
)
# Where a role title's detail starts: "Store Manager, UrbanThreads", "Procurement Specialist - Indirect Spend",
# "Lab Technician | Kochi", "Payroll Executive (Singapore)".
_ROLE_DETAIL = re.compile(r"\s+[-–|]\s+|\s*[|,(]")
_HEADLINE_WORDS = 8
_MIN_MUSTS = 4
# Word overlap: tokens, suffixes dropped before stemming, and words too generic to show a match.
_WORD = re.compile(r"[a-z0-9][a-z0-9+#/'-]*[a-z0-9+#]|[a-z0-9]")
_SUFFIX = re.compile(r"(?:ing|ings|ed|es|s|ers?|ions?|ments?|al|ally|ly|ity)$")
_MIN_STEMMED = 4
_MIN_WORD = 2
_STEM_CHARS = 5
_FILLER = frozenset(
    re.findall(
        r"\S+",
        "the and for with from into using use such like including within across between are your you our will can "
        "must should strong working knowledge experience experienced ability able skills skill proficiency proficient "
        "plus etc good excellent proven consistent record track comfortable willing willingness hands-on solid deep "
        "sound basic familiarity understanding years year required preferred minimum least more than other related "
        "relevant "
        "background exposure demonstrated any all who that this have has had",
    )
)
# A separator between the clauses of a bullet.
_CLAUSE = re.compile(r";\s+")
# A separator between the items of a skills list.
_LIST_ITEM = re.compile(r"\s*[,;|•·]")


@dataclass
class Context:
    jd: ParsedJd
    cv: ParsedResume
    unit_vectors: np.ndarray
    kb_hits: dict
    tools: list[tuple[onet.Tool, str, int]]
    unit_words: list[set[str]]
    # What _best compares by meaning (rows) and the unit each row belongs to. Embedded whole, a skills list's meaning
    # drifts with every item appended (Check-in adds the job's term there), which pushed unrelated requirements below
    # their thresholds. Its earlier runs of items are rows too, so appending to the list never lowers a requirement.
    match_vectors: np.ndarray
    match_units: list[int]
    # metrics["experience"]; its lines decide the years rows.
    experience: dict = field(default_factory=dict)


def short_evidence(text: str) -> str:
    return text if len(text) <= MAX_EVIDENCE_CHARS else text[: MAX_EVIDENCE_CHARS - 1].rstrip() + "…"


def _units_with(ctx: Context, spelling: str) -> list[str]:
    """The units naming the spelling, those in a role or project first, then the rest (a skills list or summary).
    A section heading is never evidence."""
    pattern = keyword_pattern(spelling)
    headings = set(ctx.cv.heading_lines)
    units = [
        (u, s)
        for u, s, line in zip(ctx.cv.units, ctx.cv.unit_sections, ctx.cv.unit_lines, strict=True)
        if line not in headings and pattern.search(u)
    ]
    return [u for u, s in units if s in WORK_SECTIONS] + [u for u, s in units if s not in WORK_SECTIONS]


def _unit_with(ctx: Context, spelling: str) -> str | None:
    """The first unit naming the spelling in a role or project, else the first anywhere."""
    return next(iter(_units_with(ctx, spelling)), None)


def _negation(unit: str, spelling: str) -> str | None:
    """Why the unit's mention of the term does not show the candidate having it, or None when it does:
    "lack"        a negator governs the term: within 3 words before it, in the same clause ("No hands-on Kafka",
                  "not yet used Kafka"), but not "zero downtime on Kafka", "Kafka, not RabbitMQ", "not only Kafka",
                  "not just Kafka" or "without Kafka downtime";
    "without"     "Provisioned servers without Terraform": done without it, not a statement about the candidate;
    "aspiration"  "currently learning Kafka", "planning to learn Kafka";
    "other team"  the term names someone else's team ("APIs from the Java team's services")."""
    found = keyword_pattern(spelling).search(unit)
    if not found or _NEGATED_NOUN.match(unit, found.end()):
        return None
    before = unit[: found.start()]
    if _OTHER_TEAM_BEFORE.search(before) and _OTHER_TEAM_AFTER.match(unit, found.end()):
        return "other team"
    clause = re.sub(r"\bnot (?:only|just|merely)\b", " ", _CLAUSE_BREAK.split(before)[-1], flags=re.I)
    if _ASPIRATION.search(clause):
        return "aspiration"
    if _NO_EXPERIENCE.search(clause):
        return "lack"
    for word in reversed(re.findall(r"[a-z][a-z'-]*", clause.lower())[-_NEGATION_TOKENS:]):
        if word in _NEGATORS or word.endswith("n't"):
            return "without" if word == "without" else "lack"
        if word in _NEGATION_BREAKS:
            return None
    return None


def _negated(unit: str, spelling: str) -> bool:
    """True when the unit's mention of the term does not show the candidate having it (see _negation)."""
    return _negation(unit, spelling) is not None


def _stem(word: str) -> str:
    """A crude stem that agrees across inflections: "testing", "tests", "tested" -> "test"; "rotational" -> "rotat"."""
    stem = _SUFFIX.sub("", word) if len(word) > _MIN_STEMMED else word
    return stem[:_STEM_CHARS]


def words(text: str) -> set[str]:
    """The words that carry a line's meaning, for word overlap: stems of content words, plus short codes with a digit
    or slash kept whole ("8D", "A/B", "24x7", "GSTR-1"), which plain stems drop. Filler ("experience", "strong",
    "comfortable with") is left out so the words that matter weigh more."""
    out = set()
    for token in _WORD.findall(text.lower()):
        if re.search(r"\d|/", token) and re.search(r"[a-z]", token):
            out.add(token)
        elif token.isalpha() and len(token) > _MIN_WORD and token not in _FILLER:
            out.add(_stem(token))
    return out


def _work_matcher(jd: ParsedJd, cv: ParsedResume):
    """Whether a dated role is work like the job's (or like one years line), by the meaning of its title and bullets:
    "Process Excellence Engineer" for "6+ years in manufacturing operations or quality". A role that only shares a
    named skill with the job still needs a related title: a teacher who uses Excel has no years in sales."""
    lines = cv.text.splitlines()
    blocks = {r.line: f"{r.title}. " + " ".join(lines[r.line + 1 : r.end_line + 1]) for r in cv.roles}
    vectors = dict(zip(blocks, embed([b[:DOMAIN_CHARS] for b in blocks.values()]), strict=True)) if blocks else {}

    names = {r.line: _role_name(r.title) for r in cv.roles}
    titles = dict(zip(names, embed([expand(n or "role") for n in names.values()]), strict=True)) if names else {}
    job = embed([expand(_role_name(jd.title) or "role")])[0]

    def similar(line: int, text: str, shares_skill: bool = False) -> bool:
        if line not in vectors or not names[line]:
            return shares_skill
        asked = embed([expand(_YEARS_WORDING.sub(" ", about_work(text[:DOMAIN_CHARS])).strip() or jd.title)])[0]
        title = max(float(titles[line] @ job), float(titles[line] @ asked) if text != jd.text else 0.0)
        if title >= (T.role_related if shares_skill else T.role_title):
            return True
        return not shares_skill and float(vectors[line] @ asked) >= T.relevant_work

    return similar


def _best(ctx: Context, query: str, lexical: bool = False, units: set[int] | None = None) -> tuple[float, str | None]:
    """Closest resume line by meaning; with `lexical`, plus a bonus for sharing the requirement's words. With `units`,
    only those units (by index) can be the match."""
    if not ctx.match_units or (units is not None and not units & set(ctx.match_units)):
        return 0.0, None
    scores = ctx.match_vectors @ embed([expand(query)])[0]
    if units is not None:
        scores = np.where([u in units for u in ctx.match_units], scores, -np.inf)
    if lexical:
        wanted = words(query)
        if wanted:
            overlap = np.array(
                [len(wanted & ctx.unit_words[u]) / len(wanted) for u in ctx.match_units], dtype=np.float32
            )
            scores = scores + LEXICAL_WEIGHT * overlap
    index = int(np.argmax(scores))
    return float(scores[index]), ctx.cv.units[ctx.match_units[index]]


# (requirement text, how many) -> the closest resume lines, best first, each with its line number in the resume.
Nearest = Callable[[str, int], list[tuple[str, int]]]


def _nearest(ctx: Context, text: str, count: int) -> list[tuple[str, int]]:
    if not len(ctx.match_vectors):
        return []
    order = np.argsort(-(ctx.match_vectors @ embed([expand(text)])[0]), kind="stable")
    units = list(dict.fromkeys(ctx.match_units[i] for i in order))[:count]
    return [(ctx.cv.units[unit], ctx.cv.unit_lines[unit]) for unit in units]


def _match_texts(cv: ParsedResume) -> tuple[list[str], list[int]]:
    """The texts _best embeds and the unit each belongs to: every unit but a section heading ("SKILLS" is never
    evidence), for a skills list also each run of its first items ("C#, SQL, Git" -> "C#", "C#, SQL"), so the
    line as it was before items were appended is still there, and for other units each clause."""
    texts, owners = [], []
    headings = set(cv.heading_lines)
    for index, (unit, section, line) in enumerate(zip(cv.units, cv.unit_sections, cv.unit_lines, strict=True)):
        if line in headings:
            continue
        cuts = [m.start() for m in _LIST_ITEM.finditer(unit)] if section == "skills" else []
        for end in (c for c in cuts if c):
            texts.append(unit[:end])
            owners.append(index)
        # Each clause of a bullet that does two things ("Closed Rs 4 crore of ARR; 112% of annual quota"), so one
        # requirement is not compared with the other half too.
        clauses = [c.strip() for c in _CLAUSE.split(unit)] if section != "skills" else []
        for clause in (c for c in clauses if len(clauses) > 1 and c):
            texts.append(clause)
            owners.append(index)
        texts.append(unit)
        owners.append(index)
    return texts, owners


def _result(status: str, evidence: str | None, reason: str, equivalent: str = "", literal: str | None = None) -> dict:
    return {
        "status": status,
        "evidence": [short_evidence(evidence)] if evidence and status != "missing" else [],
        # The full resume unit, mapped to its line number by semantic_scan.
        "unit": evidence if status != "missing" else None,
        "resume_equivalent": equivalent,
        "reason": reason,
        "literal": literal,
    }


def _versions(text: str, spelling: str) -> list[int]:
    """Major versions written right after the term: "Java 8" -> [8], "Python 3.11" -> [3]."""
    pattern = keyword_pattern(spelling)
    return [int(m.group(1)) for m in re.finditer(pattern.pattern + _VERSION, text, pattern.flags)]


def _older_version(req: JdRequirement, unit: str, spelling: str) -> bool:
    """The job names a version of the term ("Java 17") and the unit only names lower ones ("Java 8", "Java 11")."""
    major = re.match(r"\d+", req.version or "")
    wanted = int(major.group()) if major else None
    if wanted is None:
        wanted = next((v[0] for s in [req.label, *req.keywords] if (v := _versions(req.text, s))), None)
    held = _versions(unit, spelling)
    return wanted is not None and bool(held) and max(held) < wanted


def _lower_level(wanted: str, held: str) -> bool:
    """The held credential is a lower level of the same scheme than the job asks for: Associate for Professional,
    Level I for Level II, Green Belt for Black Belt."""
    for ladder in _LEVELS:
        want = [i for i, level in enumerate(ladder) if level.search(wanted)]
        have = [i for i, level in enumerate(ladder) if level.search(held)]
        if want and have and max(have) < min(want):
            return True
    return False


def _pending(before: str, after: str) -> bool:
    """The credential around the term is not held yet or any more: "ACLS (expired 2023)", "PMP in progress",
    "Preparing for the CFA Level II exam"."""
    return bool(_PENDING.search(after) or _PENDING_BEFORE.search(_CLAUSE_BREAK.split(before)[-1]))


def _in_work(ctx: Context, unit: str) -> bool:
    """The unit is a bullet or line in a role or project (not a certifications, skills or summary line)."""
    return any(u == unit and s in WORK_SECTIONS for u, s in zip(ctx.cv.units, ctx.cv.unit_sections, strict=True))


_RATED_BASIC = "only as basic or coursework"
# "Basic knowledge of SQL" is met by basic SQL.
_ASKS_BASIC = re.compile(r"\b(?:basics?|beginner|elementary|introductory|exposure to|awareness of)\b", re.I)


def _rates_it_basic(unit: str, spelling: str) -> bool:
    """The level is the skill's own ("AWS (basic)", "RAG basics"), not a later item's on the same line."""
    found = keyword_pattern(spelling).search(unit)
    rest = unit[found.end() :] if found else ""
    bracket = _BRACKET.match(rest)
    return bool(_LIGHT_BRACKET.search(bracket[1]) if bracket else re.match(r"\s+basics\b", rest, re.I))


def _in_skills(ctx: Context, unit: str) -> bool:
    return any(u == unit and s == "skills" for u, s in zip(ctx.cv.units, ctx.cv.unit_sections, strict=True))


def _qualified(ctx: Context, req: JdRequirement, unit: str, spelling: str) -> str | None:
    """Why a mention that is not negated is still only partial evidence, or None when it is full evidence."""
    found = keyword_pattern(spelling).search(unit)
    if not found:
        return None
    if req.kind == "certification" and _in_work(ctx, unit) and not _CERT_WORD.search(unit):
        # "SAP SuccessFactors certification" against "Configured SuccessFactors for 2,000 users": the skill, not the
        # certificate.
        return "but as a skill used at work, not as a certificate held"
    before, rest = unit[: found.start()], unit[found.end() :]
    bracket = _BRACKET.match(rest)
    after = bracket.group(1) if bracket else _CLAUSE_BREAK.split(rest)[0]
    light = _LIGHT_BRACKET.search(after) if bracket else _LIGHT_CLAUSE.search(after)
    if light and not _ASKS_BASIC.search(req.text):
        return _RATED_BASIC
    if _LIGHT_BEFORE.search(before) or (_LIGHT_USE.search(unit) and not _BASIC_LANGUAGE.search(req.text)):
        return "only as basic use or a first try"
    if _HEDGE.search(_SENTENCE_BREAK.split(before)[-1]):
        return "only as familiarity"
    credential = req.kind in _CREDENTIAL_KINDS or bool(_CERT_NAME.match(req.label))
    if credential and bracket:
        after += " " + _CLAUSE_BREAK.split(rest[bracket.end() :])[0]  # "CPC (AAPC) - exam scheduled for Jan 2027"
    if credential and _pending(before, after):
        return "but as pending, in progress or expired"
    segment = next(s for s in re.split(r"[;|]", unit[found.start() :]) if s.strip())
    if credential and _lower_level(req.text, segment):
        return "but at a lower level than the job asks for"
    if _older_version(req, unit, spelling):
        return "but only in an older version than the job asks for"
    return None


def _literal(ctx: Context, req: JdRequirement, spellings: list[str]) -> dict | None:
    """Met if any mention of a spelling is plain evidence (one negated line doesn't hide another that names it), unless
    the resume also says it lacks the term ("No production Go; a small Go CLI"): then partial. Partial if every mention
    is qualified (basic, familiarity, pending, a lower level or version); missing if every mention says it lacks it."""
    negated, lacks, met, qualified, rated = False, False, None, None, None
    for spelling in spellings:
        for unit in _units_with(ctx, spelling):
            negation = _negation(unit, spelling)
            if negation:
                negated = True
                lacks = lacks or negation in ("lack", "aspiration")
                continue
            why = _qualified(ctx, req, unit, spelling)
            if why:
                qualified = qualified or (unit, spelling, why)
                if why == _RATED_BASIC and _in_skills(ctx, unit) and _rates_it_basic(unit, spelling):
                    rated = (unit, spelling)
            elif met is None:
                met = (unit, spelling)
    if met and rated and not lacks:
        reason = f"{req.label} is used in the resume, but its skills list rates it basic."
        return _result("partial", met[0], reason, literal=met[1])
    if met and not lacks:
        found = f' (as "{met[1]}")' if met[1].lower() != req.label.lower() else ""
        return _result("met", met[0], f"Named in the resume{found}.", literal=met[1])
    if met:
        reason = f"{req.label} is named, but the resume also says it lacks {req.label} experience."
        return _result("partial", met[0], reason, literal=met[1])
    if qualified:
        unit, spelling, why = qualified
        return _result("partial", unit, f"{req.label} is named, {why}.", literal=spelling)
    if negated:
        return _result("missing", None, f"The resume says it lacks {req.label}.")
    return None


def _semantic_term(ctx: Context, req: JdRequirement) -> dict:
    # A named tool or acronym is matched by its name or spelled-out form only, never by the rest of the JD line:
    # "ONNX" must not be credited because the resume mentions related model work.
    score, unit = _best_shown(ctx, req, req.long_form or meaning(req.label) or req.label)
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
    spellings = req.keywords
    own = ctx.kb_hits.get(req.term_id or "")
    if req.siblings is None and own and own.spelling not in spellings:
        # The spelling the Tech KB found in the resume ("node js", "CI-CD", "GitHub  Actions"): the same term.
        spellings = [*spellings, own.spelling]
    found = _literal(ctx, req, spellings)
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
            # Another spelling of the same tool: the same negation and qualifier checks as the job's own spelling.
            return _literal(ctx, req, [spelling]) or _result(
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


def _role_unit(ctx: Context, line: int | None) -> str | None:
    """The resume unit on a line, for pointing a years row at the role that earns it."""
    if line is None:
        return None
    return next((u for u, i in zip(ctx.cv.units, ctx.cv.unit_lines, strict=True) if i == line), None)


def _years_evidence(ctx: Context, years: dict) -> str | None:
    """The latest role behind a years line: a role naming the skill, else the latest relevant job."""
    roles = [r for r in ctx.cv.roles if r.kind == "job" and r.end is not None]
    if years["basis"] == "skill":
        term_ids = set(find_terms(years["term"]))
        lines = ctx.cv.text.splitlines()
        roles = [r for r in roles if term_ids & role_terms(r, lines)]
    else:
        relevant = {r["line"] for r in ctx.experience.get("roles", []) if r["relevant"]}
        roles = [r for r in roles if r.line in relevant]
    latest = max(roles, key=lambda r: r.end or 0, default=None)
    return _role_unit(ctx, latest.line) if latest else None


def _names(text: str) -> tuple[list[str], list[str]]:
    """The named things a requirement line asks for: runs of words with a capital ("Troubleshoot Siemens PLC and VFD
    drives" -> "Siemens PLC", "VFD"), as (required, in brackets). A run that opens the line keeps its first word only
    when that word is part of the name ("Registered Nurse"), which _in_resume allows for. Brackets usually hold
    examples or detail ("Service mesh (Istio or Linkerd)", "based in Bengaluru (Whitefield)"). A title-case line
    names nothing."""
    text = _PER_STANDARD.sub("", _OPTIONAL_TAIL.split(text, maxsplit=1)[0])
    long_words = [w for w in re.findall(r"[A-Za-z][\w'-]*", text)[1:] if len(w) > 3]
    capitalised = sum(w[0].isupper() for w in long_words)
    # A certificate's own name is in title case too ("AWS Certified DevOps Engineer"), and it is what is asked for.
    if (
        not _CERT_NAME_CASE.search(text)
        and capitalised >= _TITLE_CASE_MIN
        and capitalised / len(long_words) >= _TITLE_CASE_SHARE
    ):
        return [], []
    runs: list[tuple[list[str], int, int]] = []  # (words, bracket depth, index of the first word)
    depth, end = 0, -1
    for index, token in enumerate(_NAME_TOKEN.finditer(text)):
        word = token.group()
        if word in "()":
            depth += 1 if word == "(" else -1
        elif any(ch.isupper() for ch in word) and word.lower() not in _NOT_NAMES:
            if runs and runs[-1][1] == depth and not text[end : token.start()].strip():
                runs[-1][0].append(word)
            else:
                runs.append(([word], depth, index))
            end = token.end()
    named = [(" ".join(run), depth) for run, depth, first in runs if first or len(run) > 1 or not run[0][1:].islower()]
    return [n for n, d in named if not d], [n for n, d in named if d]


def _in_resume(ctx: Context, name: str, loose: bool = False) -> bool:
    """The name, its initials ("Registered Nurse" ~ "RN"), each of its words, or all but a first word that may only
    open the sentence ("Run RFQs" ~ "RFQs") is in the resume; an acronym also counts when spelled out ("BBS" ~ "bar
    bending schedules")."""
    text = ctx.cv.text
    words = name.split()
    if keyword_pattern(name).search(text) or all(keyword_pattern(w).search(text) for w in words):
        return True
    # The same Tech KB term under another spelling ("PostgreSQL" ~ "Postgres"; an equivalent such as Vitest for
    # Jest is not the name), or the same O*NET tool.
    for term_id, hit in find_terms(name).items():
        held = ctx.kb_hits.get(term_id)
        # The whole name is the term's spelling, and the resume's spelling is the same thing, not a sub-type or an
        # umbrella ("Jest" and "unit tests" share a term but are not the same name).
        if held and hit.spelling.lower() == name.lower() and (loose or is_synonym(held.spelling, name)):
            return True
    if {tool.name for tool, _, _ in onet.find_tools(name)} & {tool.name for tool, _, _ in ctx.tools}:
        return True
    if len(words) > 1:
        initials = "".join(w[0] for w in words).upper()
        if re.search(rf"(?<![A-Za-z0-9]){initials}(?![A-Za-z0-9])", text):
            return True
        return all(keyword_pattern(w).search(text) for w in words[1:])
    acronym = name[:-1] if name.endswith("s") else name
    if len(acronym) >= _MIN_SPELLED_ACRONYM and acronym.isalpha() and acronym.isupper():
        spelled = r"[\s-]+".join(rf"{letter}\w*" for letter in acronym.lower())
        return bool(re.search(rf"\b{spelled}\b", text, re.I))
    return False


def _named_gap(ctx: Context, req: JdRequirement, loose: bool = False) -> str | None:
    """ "none" when the requirement names things and the resume names none of them, "some" when it leaves out one
    the requirement needs (no "or", "such as" or "e.g." offering alternatives), else None. With `loose`, a
    name shares its Tech KB term with the resume's wording ("PPC" ~ "Google Ads"), enough for a years qualifier."""
    required, bracketed = _names(req.text)
    if not any(_in_resume(ctx, n, loose) for n in required + bracketed):
        return "none" if required + bracketed else None
    if any(not _in_resume(ctx, n, loose) for n in required) and not _ALTERNATIVES.search(req.text):
        return "some"
    return None


def _denied(ctx: Context, req: JdRequirement) -> bool:
    """The resume says it lacks what the requirement describes: "(no direct reports)" against "3+ years managing
    engineers (direct reports)". At least two of the negated phrase's words are the requirement's."""
    wanted = words(req.text)
    for unit in ctx.cv.units:
        for phrase in _DENIAL.findall(unit):
            if len(words(phrase) & wanted) >= _DENIAL_MIN_SHARED:
                return True
    return False


def _credential_gap(req: JdRequirement, unit: str) -> str | None:
    """For a certification or degree row: the evidence part closest to the requirement says it is not held (yet or
    any more), or holds a lower level."""
    if req.kind not in _CREDENTIAL_KINDS:
        return None
    wanted = words(req.text)
    part = max(re.split(r"[;|]", unit), key=lambda p: len(words(p) & wanted))
    if _PENDING.search(part) or _PENDING_BEFORE.search(part):
        return "the resume shows it as pending, in progress or expired"
    if _lower_level(req.text, part):
        return "the resume shows a lower level than the job asks for"
    return None


_LOCATED = re.compile(
    r"\b(?:based|locat\w*|resid\w*|live|living|permit|citizen\w*|national\w*|relocat\w*|commut\w*|onsite)\b", re.I
)


def _in_header(ctx: Context, unit: str) -> bool:
    """The unit is above the resume's first section heading: the name, headline and contact lines, not a bullet."""
    first_heading = min(ctx.cv.heading_lines, default=_HEADER_LINES)
    lines = ctx.cv.text.splitlines()
    return any(
        u == unit and line < first_heading and not _BULLET.match(lines[line])
        for u, line in zip(ctx.cv.units, ctx.cv.unit_lines, strict=True)
    )


def _only_a_title(ctx: Context, req: JdRequirement, unit: str) -> bool:
    """The evidence is just a job title, headline or contact line ("Cloud Engineer" for "Chaos engineering"), which
    shows nothing unless it repeats the requirement's own words ("Chennai" for "Based in Chennai")."""
    titles = {r.title for r in ctx.cv.roles} | {
        u for u, i in zip(ctx.cv.units, ctx.cv.unit_lines, strict=True) if i in {r.line for r in ctx.cv.roles}
    }
    if unit not in titles and not (_in_header(ctx, unit) and len(unit.split()) <= _HEADLINE_WORDS):
        return False
    names = sum(_names(req.text), [])
    # A place in the header answers "Based in Singapore", not "Knowledge of Singapore employment law".
    if any(keyword_pattern(name).search(unit) for name in names) and (unit in titles or _LOCATED.search(req.text)):
        return False
    wanted = words(req.text)
    return bool(wanted) and len(wanted & words(unit)) / len(wanted) < _TITLE_SHARE


def _best_shown(ctx: Context, req: JdRequirement, query: str, lexical: bool = False) -> tuple[float, str | None]:
    """The closest resume line that shows something: when only a job title is closest, the best line of real content."""
    score, unit = _best(ctx, query, lexical)
    if unit is None or score < T.line_partial or not _only_a_title(ctx, req, unit):
        return score, unit
    shown = {i for i, u in enumerate(ctx.cv.units) if not _only_a_title(ctx, req, u)}
    return _best(ctx, query, lexical, shown)


def _same_words(name: str, unit: str) -> bool:
    """The certificate line itself has every word of the name, or its initials."""
    parts = name.split()
    initials = "".join(w[0] for w in parts).upper()
    return all(keyword_pattern(w).search(unit) for w in parts) or bool(
        len(parts) > 1 and re.search(rf"\b{re.escape(initials)}\b", unit)
    )


def _repeats(req: JdRequirement, unit: str) -> bool:
    """The line has most of the requirement's own words: near enough in meaning, this is the same work."""
    wanted = words(req.text)
    shared = wanted & words(unit)
    return len(shared) >= _FULL_SHARED and len(shared) / len(wanted) >= _FULL_SHARE


def _downgrade(result: dict, reason: str) -> dict:
    """One step down (met/equivalent -> partial, partial -> missing), keeping the evidence of a partial."""
    status = "missing" if result["status"] == "partial" else "partial"
    return _result(status, result["unit"], reason)


def _checked(ctx: Context, req: JdRequirement, result: dict) -> dict:
    """A meaning match on a requirement line, checked against what the line literally asks for."""
    if result["status"] == "missing":
        return result
    # A degree's field is judged by _assess_degree; its capitals ("Degree in Nursing") are not product names.
    gap = _named_gap(ctx, req) if req.kind != "education" else None
    if gap == "none" and not (result["status"] == "partial" and _EXAMPLES.search(req.text)):
        return _downgrade(result, "Related, but nothing the requirement names is in the resume.")
    if result["status"] == "partial":
        return result
    unit = result["unit"] or ""
    if gap == "some":
        return _downgrade(result, "Related, but the resume doesn't name everything the requirement does.")
    if _in_header(ctx, unit) and len(unit.split()) <= _SHORT_EVIDENCE_WORDS < len(req.text.split()):
        return _downgrade(result, "Only a short line (a title or heading) relates to this requirement.")
    held = [_same_words(n, unit) for n in sum(_names(req.text), [])] if req.kind == "certification" else []
    required = len(_names(req.text)[0])
    if held and not (any(held) if _ALTERNATIVES.search(req.text) else all(held[:required])):
        return _downgrade(result, "Related, but the certificate held is not the one the job names.")
    credential = _credential_gap(req, unit)
    if credential:
        return _downgrade(result, f"Related, but {credential}.")
    if _denied(ctx, req):
        return _downgrade(result, "Related, but the resume says it lacks part of this requirement.")
    if _covers_few(req.text, unit):
        return _downgrade(result, "Related, but the resume shows only part of what the requirement lists.")
    if _HELPED.search(unit) and not _HELPING_JOB.search(req.text):
        return _downgrade(result, "Related, but the resume shows helping with this, not doing it.")
    if _LEADING_JOB.search(req.text) and not _LED.search(unit):
        return _downgrade(result, "Related, but the resume doesn't show leading it.")
    if _smaller_scale(req.text, unit):
        return _downgrade(result, "Related, but on a smaller scale than the job asks for.")
    return result


def _covers_few(wanted: str, unit: str) -> bool:
    """The job lists three or more things ("Prepare bills of lading, packing lists, commercial invoices and customs
    declarations") and the line shows fewer than half of them."""
    if _ALTERNATIVES.search(wanted):
        return False
    items = [words(i) for i in re.split(r",|\band\b", wanted)]
    items = [i for i in items if i]
    shown = words(unit)
    return len(items) >= _LISTED_ITEMS and sum(bool(i & shown) for i in items) < len(items) / 2


def _smaller_scale(wanted: str, unit: str) -> bool:
    """The job asks for at least N of something ("a team of 8+ engineers", "300+ employees") and every count on the
    evidence line is smaller ("a squad of 5"). Years are the years block's job."""
    need = _AT_LEAST.search(wanted)
    counts = [float(n.replace(",", "")) for n in _COUNT.findall(unit)]
    return bool(need and counts) and max(counts) < float(need.group(1).replace(",", ""))


def _degree_level(text: str, pick) -> int:
    """The level of the degree a text names (0 diploma to 3 doctorate), the lowest or highest by `pick`; -1 for none."""
    return pick((i for i, level in enumerate(_DEGREE_LEVELS) if level.search(text)), default=-1)


def _awarded(unit: str) -> str:
    """A degree line without the degrees not awarded yet: "Ph.D. (thesis submitted); M.Tech Thermal" -> "M.Tech"."""
    parts = re.split(r"[;|]", unit)
    return ";".join(p for p in parts if not (_PENDING.search(p) or _PENDING_BEFORE.search(p)))


def _assess_spoken(ctx: Context, req: JdRequirement) -> dict | None:
    """A line asking for spoken languages ("Fluent in English and Mandarin"), judged by the languages themselves."""
    asked = list(dict.fromkeys(m.lower() for m in _SPOKEN.findall(req.text)))
    speaks = _SPEAKS.search(req.text) or _SPEAKS_LEVEL.search(req.text) or _JUST_A_LANGUAGE.match(req.text)
    if not asked or not speaks:
        return None
    if req.kind not in ("soft_skill", "domain_knowledge"):
        return None
    shown: dict[str, str] = {}
    basic = set()
    for unit in ctx.cv.units:
        for piece in _LIST_ITEM.split(unit):
            for m in _SPOKEN.finditer(piece):
                name = m.group(1).lower()
                if _negation(piece, m.group(1)):
                    continue
                shown.setdefault(name, unit)
                if _BASIC_LANGUAGE.search(piece):
                    basic.add(name)
    others = [a for a in asked if a != "english"]
    if not others and "english" not in shown:
        return None  # an English resume that doesn't list English: judged by meaning, as before
    if {"mandarin", "chinese"} & shown.keys():
        shown.setdefault("mandarin", shown.get("chinese", ""))
        shown.setdefault("chinese", shown["mandarin"])
    have = [a for a in (others or asked) if a in shown]
    wanted = others or asked
    names = ", ".join(a.title() for a in wanted if a not in have)
    either = bool(re.search(r"\bor\b|/", req.text))
    if not have or (len(have) < len(wanted) and not either):
        if have:
            return _result("partial", shown[have[0]], f"The resume doesn't show {names}.")
        return _result("missing", None, f"The resume doesn't show {names}.")
    if set(have) <= basic and not _BASIC_LANGUAGE.search(req.text):
        return _result("partial", shown[have[0]], f"{have[0].title()} is listed at a basic level only.")
    return _result("met", shown[have[0]], "The language is listed in the resume.")


def _refused(ctx: Context, req: JdRequirement) -> dict | None:
    """The job asks for shifts, weekends or travel and the resume says the person can't ("Day shift only")."""
    topics = {m.lower().rstrip("s") for m in _AVAILABILITY.findall(req.text)}
    if not topics or req.kind == "experience":
        return None
    for unit in ctx.cv.units:
        held = {m.lower().rstrip("s") for m in _AVAILABILITY.findall(unit)}
        if topics & held and _UNAVAILABLE.search(unit) and not find_ranges(unit, date.today()):
            return _result("missing", None, f'The resume says otherwise: "{short_evidence(unit)}".')
    return None


def _assess_degree(ctx: Context, req: JdRequirement) -> dict:
    if not ctx.cv.degree_units:
        return _result("missing", None, "No degree found in the resume.")
    # A lecturer's "taught B.E. students" is work, not a degree held.
    held_units = [u for u in ctx.cv.degree_units if not _in_work(ctx, u)] or ctx.cv.degree_units
    scores = embed(held_units) @ embed([req.text])[0]
    degree = held_units[int(np.argmax(scores))]
    asked, held = _degree_level(req.text, min), max((_degree_level(_awarded(u), max) for u in held_units), default=-1)
    lower = asked >= 0 and 0 <= held < asked
    # The field named in both ("Statistics" in "Degree in Statistics or related field" and "M.Sc. Statistics").
    fields = words(expand(_OPTIONAL_TAIL.split(req.text)[0])) - words(_NOT_A_FIELD)
    same_field = next((u for u in held_units if fields & words(expand(u))), None)
    if lower:
        if same_field or float(scores.max()) >= T.relevant:
            return _result("partial", same_field or degree, "A degree in the field, but at a lower level than asked.")
        return _result("missing", None, "The resume's degree is at a lower level and in a different field.")
    if _ANY_FIELD.search(req.text) or not fields:
        return _result("met", degree, "A degree is present, and any field is accepted.")
    if float(scores.max()) >= T.relevant or same_field:
        return _result("met", same_field or degree, "Degree in a matching field.")
    return _result("partial", degree, "A degree is present, but in a different field.")


def _assess_line(ctx: Context, req: JdRequirement) -> dict:
    if req.kind == "experience" and req.years is not None:
        # Judged by the years block alone: total, relevant and per-skill years from dated roles.
        years = next((y for y in ctx.experience.get("lines", []) if y["requirement_id"] == req.id), None)
        if years:
            result = _result(status_for(years), _years_evidence(ctx, years), reason_for(years, ctx.experience))
            if result["status"] != "met":
                return result
            if _named_gap(ctx, req, loose=True) == "none":
                # "2+ years of Singapore payroll", "2+ years for a B2B brand": the years, but not shown in that.
                return _downgrade(result, "The years are there, but not in what the requirement names.")
            if _denied(ctx, req):
                return _downgrade(result, "The years are there, but the resume says it lacks part of this requirement.")
            return result
        if not_assessed := ctx.experience.get("not_assessed"):
            return _result("partial", None, not_assessed)
        if req.years == 0:
            return _result("met", None, "The job asks for no minimum experience (0 years and up).")
    special = _assess_spoken(ctx, req) or _refused(ctx, req)
    if special:
        return special
    if len(req.text.split()) <= _SHORT_LINE_WORDS:
        # A requirement that is only a name ("Celery") is found by name, with the usual negation checks.
        found = _literal(ctx, req, [req.text.strip(" .")])
        if found:
            return found
    if req.kind == "education":
        return _checked(ctx, req, _assess_degree(ctx, req))
    score, unit = _best_shown(ctx, req, req.text, lexical=True)
    if score >= T.line_met:
        result = _result("met", unit, "This resume line matches the requirement.")
    elif score >= T.line_partial and _repeats(req, unit or ""):
        result = _result("met", unit, "This resume line covers the requirement in its own words.")
    elif score >= T.line_partial:
        result = _result("partial", unit, "Related, but the resume doesn't show it fully.")
    else:
        result = _result("missing", None, "Not found in the resume.")
    return _checked(ctx, req, result)


ASSESSORS = {"kb": _assess_kb, "tool": _assess_tool, "acronym": _assess_acronym, "line": _assess_line}


def _headline(ctx: Context) -> str | None:
    """The role the resume's header names, without the contact details beside it ("AI Engineer | a@b.com | Pune")."""
    headings = set(ctx.cv.heading_lines)
    first_heading = min(headings, default=_HEADER_LINES + 1)
    for unit, line in list(zip(ctx.cv.units, ctx.cv.unit_lines, strict=True))[1:4]:
        if line >= first_heading or line in headings:
            break
        for piece in re.split(r"\s*[|•]\s*", unit):
            if (
                piece
                and not LINK_WORD.fullmatch(piece)
                and len(piece.split()) <= _HEADLINE_WORDS * 2
                and not re.search(r"\d|@|https?:|www\.|\.com", piece)
            ):
                return re.split(r"\s+·\s+", piece)[0]
    return None


def _resume_field(ctx: Context) -> str:
    """What the resume's field is called in the report: its headline, else the latest job's title."""
    latest = next((_role_name(r.title) for r in [*ctx.cv.roles, *ctx.cv.undated] if r.title), None)
    return _headline(ctx) or latest or "the resume"


_MIN_CHOICE = 4
_MAX_EXAMPLE_WORDS = 3
_BRACKET_TEXT = re.compile(r"\(([^)]*)\)")
_SUCH_AS = re.compile(r"\b(?:such as|e\.g\.?|like)\s+([^.;()]+)", re.I)
_OR_SIMILAR = re.compile(r"\bor (?:an? )?(?:similar|comparable|equivalent) ([^.;,()]+)", re.I)


def _other_choices(text: str, spellings: list[str]) -> list[str]:
    """What the job accepts instead of a named tool: "Ahrefs or SEMrush" -> ["SEMrush"], "Java, Kotlin or Go"."""
    run = rf"{_ALT_NAME}(?:\s*[,/]\s*{_ALT_NAME})*\s*,?\s*(?:\bor\b|/)\s*{_ALT_NAME}"
    for m in re.finditer(run, text):
        names = [n.strip() for n in re.split(r"\s*(?:,|/|\bor\b)\s*", m.group(0)) if n.strip()]
        mine = [n for n in names if any(keyword_pattern(s).search(n) for s in spellings)]
        if mine:
            return [n for n in names if n not in mine and (any(ch.isupper() for ch in n) or len(n) >= _MIN_CHOICE)]
    return []


def _examples(text: str) -> list[str]:
    """What the job gives as examples: "HRIS (Oracle HCM, Zoho People or similar)", "such as Talenox or PayrollHero"."""
    lists = _BRACKET_TEXT.findall(text) + [m for m in _SUCH_AS.findall(text)]
    if not _ALTERNATIVES.search(text):
        return []
    names = [n.strip(" .") for part in lists for n in re.split(r",|/|\bor\b|\band\b", part)]
    return [n for n in names if any(ch.isupper() for ch in n) and len(n.split()) <= _MAX_EXAMPLE_WORDS]


_STRONG_ASK = re.compile(r"\b(?:strong|deep|expert\w*|advanced|extensive|in-depth|excellent|very good)\b", re.I)


def _shown_in_use(ctx: Context, spellings: list[str]) -> bool:
    """The skill is named somewhere other than a list of skills."""
    listed = set(ctx.cv.skills_lines)
    patterns = [keyword_pattern(s) for s in dict.fromkeys(spellings) if s]
    return any(
        line not in listed and not _SKILLS_LABEL.match(unit) and any(p.search(unit) for p in patterns)
        for unit, line in zip(ctx.cv.units, ctx.cv.unit_lines, strict=True)
    )


_SKILLS_LABEL = re.compile(
    r"\W*(?:(?:technical|key|core)\s+)?(?:skills?|tools?|tech(?:nologies| stack)?)\b[^:]{0,20}:", re.I
)


def _accept_choices(ctx: Context, req: JdRequirement, result: dict) -> dict:
    """What the resume lacks when the job offers a choice and the resume has the other one: that is what it asks. A
    tool of the kind named after "or similar" ("HubSpot or a similar marketing automation platform") is close to it."""
    if result["status"] == "met":
        strong = _STRONG_ASK.search(req.text) and req.source != "line"
        if strong and result["unit"] and not _shown_in_use(ctx, [result["literal"] or req.label, *req.keywords]):
            return {
                **result,
                "status": "partial",
                "reason": "Only listed as a skill; the job asks for strong experience.",
            }
        return result
    if req.kind in ("experience", *_CREDENTIAL_KINDS):
        return result
    own = {req.label.lower(), *(k.lower() for k in req.keywords)}
    choices = [] if req.source == "line" else _other_choices(req.text, [req.label, *req.keywords])
    choices = [c for c in [*choices, *_examples(req.text)] if c.lower() not in own]
    found = _literal(ctx, req, choices) if choices else None
    if found and found["status"] == "met":
        name = found["literal"] or choices[0]
        return {**found, "reason": f"The job accepts {name}, and the resume shows it.", "equivalence_source": "choice"}
    similar = _OR_SIMILAR.search(req.text)
    for term_id in find_terms(similar.group(1)) if similar and result["status"] != "equivalent" else ():
        if term_id in ctx.kb_hits:
            name = ctx.kb_hits[term_id].spelling
            return {
                **_result(
                    "equivalent",
                    _unit_with(ctx, name),
                    f"The job accepts something similar, and the resume shows {name}.",
                ),
                "resume_equivalent": name,
                "equivalence_source": "choice",
            }
    return result


def choice_counts(requirements: list[JdRequirement]) -> dict[str, int]:
    """How many named requirements share each one's choice: 2 for Go and for Python in "Go or Python", 1 for most."""
    lines: dict[str, list[JdRequirement]] = {}
    for req in requirements:
        if req.source != "line":
            lines.setdefault(req.text, []).append(req)

    def shares(one: JdRequirement, other: JdRequirement) -> bool:
        names = {one.label, *one.keywords}
        offered = _other_choices(one.text, [other.label, *other.keywords]) + _listed_examples(one.text, other)
        return one.id == other.id or any(keyword_pattern(n).search(o) for n in names for o in offered)

    return {
        req.id: 1 if req.source == "line" else sum(shares(req, other) for other in lines[req.text])
        for req in requirements
    }


def _listed_examples(text: str, req: JdRequirement) -> list[str]:
    """The job's other examples when this requirement is one of them."""
    examples = _examples(text)
    mine = [e for e in examples if any(keyword_pattern(n).search(e) for n in (req.label, *req.keywords))]
    return [e for e in examples if e not in mine] if mine else []


def _role_name(title: str) -> str:
    """A role title without company, place or detail: "Store Manager, UrbanThreads" -> "Store Manager"."""
    return _ROLE_DETAIL.split(title, maxsplit=1)[0].strip()


def _title_similarity(ctx: Context) -> float:
    """How close the job title is to the resume's own role names: its headline and its two latest jobs."""
    job = _role_name(ctx.jd.title)
    head = _headline(ctx)
    jobs = [r.title for r in [*ctx.cv.roles, *ctx.cv.undated] if r.kind in ("job", "undated")][:2]
    names = [n for n in (_role_name(t) for t in [head, *jobs] if t) if n]
    if not job or not names:
        return 0.0
    vectors = embed([expand(job), *(expand(n) for n in names)])
    return float((vectors[1:] @ vectors[0]).max())


def _domain(ctx: Context, rows: list[dict]) -> dict:
    """Whole-document similarity: cross-field pairs scored <= 0.58, adjacent 0.63, same field >= 0.69 in our cases.
    The same role under another title ("IT Support Analyst" for "IT Support Specialist") moves it up one band: a
    long JD and a short resume can read as only adjacent although the job is the one the person does."""
    similarity = float(embed([ctx.jd.text[:DOMAIN_CHARS]])[0] @ embed([ctx.cv.text[:DOMAIN_CHARS]])[0])
    bands = ["different", "adjacent", "same"]
    band = 2 if similarity >= T.domain_same else 1 if similarity >= T.domain_adjacent else 0
    title = _title_similarity(ctx)
    if band < len(bands) - 1 and title >= T.title_same:
        band += 1
    musts = [row for row in rows if row["importance"] != "nice"]  # the duties show the field as much
    shown = sum(row["status"] in ("met", "equivalent") for row in musts)
    share = (shown + sum(row["status"] == "partial" for row in musts) / 2) / max(len(musts), 1)
    if band == 1 and len(musts) >= _MIN_MUSTS and shown >= T.field_by_musts * len(musts):
        band = 2  # someone who shows most of what the job needs is in its field, whatever the wording
    elif band == 2 and similarity < T.domain_sure and 0 < title < T.role_related and share < T.shown_same:
        band = 1  # the texts read alike (the same town, tools or school subject), the jobs don't
    unlike = (title < T.title_other and share < T.shown_adjacent) or (title < T.title_related and share < T.shown_some)
    if band == 1 and title > 0 and unlike:
        band = 0
    if band == 0 and title >= T.title_related and share > T.shown_any:
        band = 1
    fit = bands[band]
    headline = _resume_field(ctx)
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
        "reason": f"{reason} Similarity {similarity:.2f}, job title {title:.2f}.",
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


def semantic_scan(
    jd_text: str,
    resume_text: str,
    today: date | None = None,
    second_look: Callable[[str, list[dict], Nearest], dict] | None = None,
) -> dict:
    """`second_look(role title, rows, nearest)` may correct rows in place before anything is scored from them."""
    started = time.perf_counter()
    jd = parse_jd(jd_text)
    cv = parse_resume(resume_text, today)
    match_texts, match_units = _match_texts(cv)
    ctx = Context(
        jd=jd,
        cv=cv,
        unit_vectors=embed([expand(u) for u in cv.units]) if cv.units else np.zeros((0, 384), dtype=np.float32),
        kb_hits=find_terms(resume_text),
        tools=onet.find_tools(resume_text),
        unit_words=[words(u) for u in cv.units],
        match_vectors=embed([expand(t) for t in match_texts]) if match_texts else np.zeros((0, 384), dtype=np.float32),
        match_units=match_units,
        experience=experience_match(jd, cv, today, _work_matcher(jd, cv)),
    )
    unit_line = dict(zip(cv.units, cv.unit_lines, strict=True))
    choices = choice_counts(jd.requirements)
    rows = []
    for req in jd.requirements:
        result = _accept_choices(ctx, req, ASSESSORS[req.source](ctx, req))
        unit = result.pop("unit")
        rows.append(
            {
                "id": req.id,
                "text": req.text,
                "label": req.label,
                "kind": req.kind,
                "category": requirement_category(req, KIND_LABEL[req.kind]),
                "importance": req.importance,
                "choices": choices[req.id],
                "years": req.years,
                "keywords": req.keywords,
                # Only named terms can be added by Auto-Merge; descriptive duties would just be keyword stuffing.
                "mergeable": req.source != "line",
                **result,
                "evidence_line": unit_line.get(unit) if unit else None,
            }
        )
    looked = second_look(jd.title, rows, partial(_nearest, ctx)) if second_look else None
    domain = _domain(ctx, rows)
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
            "usage": looked["usage"] if looked else [],
            **({"second_look": {k: v for k, v in looked.items() if k != "usage"}} if looked else {}),
            "experience": ctx.experience,
            "credibility": credibility,
            "resume_map": truth.resume_map(cv),
            "bridges": bridge.bridges(rows, resume_text.splitlines()),
        },
    )
