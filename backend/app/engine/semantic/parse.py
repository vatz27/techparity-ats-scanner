"""Turn a job description into atomic requirements and a resume into evidence units, with no model calls."""

import re
from dataclasses import dataclass, field
from datetime import date
from itertools import takewhile

from app.engine import onet
from app.engine.scan import find_terms
from app.engine.semantic.dates import COUNT, YEAR_WORD, count_value, find_ranges, fold, month_first, without_ranges
from app.engine.semantic.languages import STUDY, heading_section, names_a_title
from app.engine.techkb import ARCHITECTURE, LANGUAGES, LEADERSHIP

MAX_REQUIREMENTS = 40
LONG_LINE_CHARS = 150
MIN_RESIDUAL_WORDS = 3
MAX_HEADING_WORDS = 6
# A first line longer than this is a sentence or a list, not a job title.
TITLE_MAX_WORDS = 10

_BULLET = re.compile(r"^\s*(?:[-*•▪◦·‣>▹►▸➤➢✓✔■□●○◆◇❖]|\d+[.)])\s*")
# Template decoration around a heading: "// Experience", "— EXPERIENCE —", "## Skills", "| Education |".
_HEADING_DECORATION = re.compile(r"^[\W_]+|[^\w:]+$")
_SENTENCE_END = re.compile(r"(?<=[.;])\s+")
# "5+ years", "3-5 years" (group 1 is the lower bound of a range), "five (5) years", "ten or more years", "5-years",
# "mindestens 3 Jahre", "3 años". Matched on folded text (lower case, no accents).
_YEARS = re.compile(
    rf"(?:({COUNT})\s{{0,3}}\+?\s{{0,3}}(?:-|–|—|(?:to|or|bis|oder|al?|ate|ou|tot|of|o)\b)\s{{0,3}})?"
    rf"({COUNT})\s{{0,3}}(?:\(\s?\d{{1,2}}\s?\)\s{{0,3}})?"
    r"(?:\+|plus\b|or more\b|(?:oder|und) mehr\b|ou plus\b|o mas\b|ou mais\b|of meer\b|o piu\b)?"
    rf"\s{{0,3}}-?\s{{0,3}}({YEAR_WORD})\b"
)
# Years that are not time worked: "4-year degree", "2 year contract", "18 years of age", "in the last three years".
_YEAR_NOUN = re.compile(
    r"[-\s]{1,3}(?:(?:fixed|college|university|bachelor'?s?|undergraduate)[-\s]{1,3}){0,2}"
    r"(?:degree|diploma|college|university|contract|term|warranty|plan|roadmap|programme|program|course|rotation|"
    r"commitment|bond|visa|bachelor'?s?)\b"
)
_AGE_OR_AGO = re.compile(r"'?\s{1,3}(?:old|ago|of age|alt|degree)\b")
_WINDOW = re.compile(
    r"\b(?:next|last|past|first|coming|aged?|nachsten|letzten|derni(?:er|ere)s|prochaines|ultimos|proximos|ultimi|"
    r"prossimi|laatste|komende)\s{1,3}$"
)
_ACRONYM = re.compile(r"(?<![A-Za-z0-9])([A-Z][A-Z0-9]{1,6}(?:-[A-Z0-9]{1,4})?)(?![A-Za-z0-9])")
_LONG_FORM = re.compile(r"([A-Z][A-Za-z]+(?:[ -][A-Za-z][a-z]+){1,5})\s*\(([A-Z][A-Z0-9-]{1,8})\)")
# US and UK short forms: "BS Computer Science", "BSN", "MEng". "MS" is also Microsoft ("MS Excel", "MS SQL").
_SHORT_DEGREE = (
    r"(?-i:BS(?=,?\s+(?:in\s+)?[A-Z][a-z])|MS(?=,?\s+(?:in\s+)?(?!(?:Excel|Office|Word|Access|Teams|Project|Dynamics|Azure|"
    r"Power|Outlook|Visio|Windows|Share|Exchange|Intune|Visual|Suite|Server)\w*)[A-Z][a-z])|BSN|MSN|B\.S\.|M\.S\.|"
    r"[BM]Eng|BFA|BTech|PGDM|Ausbildung|vocational training)"
)
# "B.E." needs its dots or capitals: "must be based in Mumbai" is not a degree.
_DEGREE = re.compile(
    rf"\b(?:{_SHORT_DEGREE}|"
    r"b\.\s?e\b\.?|(?-i:BE)|b\.?\s?tech|b\.?\s?sc\.?|bachelor'?s?|m\.?\s?sc\.?|master(?:'?s| of| in)|m\.?\s?tech|"
    r"mba|ph\.?\s?d|associate'?s? degree|diploma|degree|(?-i:[BM]\.\s?A\.)|"
    r"(?-i:[BM]A(?=,?\s+(?:in\s+|\(Hons\)\s*)?[A-Z][a-z]))|b\.?\s?com|m\.?\s?com|bba|bca|mca|"
    r"llb|(?-i:LL\.\s?M)|mbbs|b\.?\s?pharm|pharm\.?\s?d|b\.\s?ed|m\.\s?ed|b\.?\s?arch|b\.?\s?des)(?!\w)",
    re.I,
)
# A JD asking for "any graduate" or "graduation" asks for a degree; on a resume "Graduate Trainee" is a job title.
_GRADUATE = re.compile(r"\b(?:post-?|under)?graduat(?:e|ion)\b(?!\s+(?:trainee|engineer|program|scheme))", re.I)
# A degree named as what the job works with ("guide B.Tech projects", "teach MBA students"), not what it asks for.
_DEGREE_OBJECT = re.compile(
    r"\s*(?:students?|projects?|courses?|classes|programmes?|programs?|curricul\w*|labs?|batch(?:es)?|syllabus|"
    r"subjects?|theses|thesis|dissertations?|admissions?)\b",
    re.I,
)
_CERT = re.compile(r"\b(certif\w*|licen[cs]\w*)\b", re.I)
_SOFT = re.compile(
    r"\b(communicat\w*|attention to detail|empath\w*|teamwork|collaborat\w*|interpersonal|problem[- ]solving|"
    r"coordination skills|fast[- ]paced|self[- ]starter|ownership|adaptab\w*)\b",
    re.I,
)
_STOPWORDS = set(
    re.findall(
        r"\S+",
        "a an the and or of in on for to with by as at from into using use such like including within across between "
        "is are be your you our we will can must should strong working knowledge experience ability skills "
        "proficiency plus etc design build write support manage own run deploy develop create services service "
        "systems system tools tool platform platforms production work",
    )
)
_STOP_ACRONYMS = {"US", "UK", "USA", "EU", "AND", "OR", "THE", "FOR", "TO", "IT", "OK", "NA", "ID", "HR", "MS"} | {
    *("IST", "GMT", "UTC", "PST", "EST", "CST", "CET", "SGT", "GST+4", "AM", "PM"),
    *("LPA", "CTC", "INR", "SGD", "USD", "AED", "EUR", "GBP", "EOE", "EEO", "PTO", "WFH", "WFO", "FAQ", "CV"),
}
# Product-style names with an inner capital: OpenCV, PyTorch, BambooHR, iOS.
_CAMEL = re.compile(r"(?<![A-Za-z0-9])((?:[A-Z][a-z]+|[a-z]+)[A-Z][A-Za-z0-9]*)(?![A-Za-z0-9])")

# Words that make a longer O*NET name generic rather than another product: "Spring Framework", "Jenkins CI".
_GENERIC_PRODUCT_WORDS = {
    "software",
    "framework",
    "architecture",
    "ci",
    "api",
    "apis",
    "services",
    "service",
    "platform",
    "suite",
    "system",
    "systems",
    "tools",
    "language",
}
_VERSION = re.compile(rf"\s?v?(\d+(?:\.\d+)*\+?)(?![\d.]|\s*\+?\s*-?\s*(?:{YEAR_WORD}\b|%|x\b|k\b|m\b))", re.I)
_MS_PRODUCT = re.compile(r"(?<![/\w])MS\s+([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)")
# List structure on a JD line: clauses, words that start a list after a head ("Python with pandas"), and separators.
_CLAUSE = re.compile(r"[;:()\[\]]|\.\s|\s[-–—]\s")
_LIST_INTRO = re.compile(r"\s+(?:with|using|including|such as|like|e\.g\.?|esp\.?|especially)\s+", re.I)
_LIST_SEPARATOR = re.compile(r",|\s&\s|\s/\s|(?<=[A-Za-z0-9]{2})/(?=[A-Za-z0-9]{2})|\s+(?:and|or)\s+", re.I)
MAX_NAME_WORDS = 3
# A lower-case name ("pandas") is read from a list of at least this many items, all others known names.
MIN_LIST_FOR_LOWER = 3
# Longer lower-case words in such a list are techniques ("quantisation"), not tool names ("pandas", "dbt").
MAX_LOWER_NAME_CHARS = 8
MIN_CLAUSE_WORDS = 3
_BONUS = re.compile(r"\b(?:is|are|would be|will be) (?:an? )?(?:plus|advantage|bonus|preferred|desirable)\b", re.I)
_RELAXATION = re.compile(r"\b(?:may|can|are welcome to|are encouraged to) apply\b|\bwelcome to apply\b", re.I)
# An abbreviated credential ("B.Pharm", "Pharm.D", "M.Sc"), not a tool name.
_CREDENTIAL = re.compile(r"[A-Z][a-z]*\.\s?[A-Z]")
_NICE = re.compile(r"nice to have|preferred|bonus|good to have|desirable|\bplus\b|optional|advantageous", re.I)
_SKIP = re.compile(
    r"about (?:the|us|this)|who we are|benefits|perks|what we offer|why (?:join|us)|position purpose|"
    r"role charter|our (?:company|team|mission|culture|values|story)|equal opportunity|how to apply|compensation|"
    r"salary|location|department|employment type|job title|reports to|"
    r"^(?:eeo|equal employment opportunity|diversity(?:,? equity)?,? (?:&|and) inclusion)(?: statement| policy)?:?$",
    re.I,
)
# A paragraph that sells the job ("We offer 30 days of holiday", "Perks: flexible hours"), under whatever heading.
_OFFER = re.compile(
    r"^(?:we offer|we provide|in return|you(?:'ll| will) (?:get|receive)|(?:our |the )?(?:benefits|perks)\b)", re.I
)
# Equal-opportunity boilerplate is never a requirement, with or without a heading above it.
_BOILERPLATE = re.compile(
    r"equal (?:employment )?opportunity employer|\b(?:do|does|will) not discriminate|"
    r"(?:without regard to|regardless of|on the basis of)\s+(?:\w+\s+){0,2}"
    r"(?:race|religion|colou?r|creed|gender|sex|national origin|disability)\b",
    re.I,
)
_ASKED = re.compile(r"requirement|qualification|skills|competenc|must", re.I)
_MUST = re.compile(
    r"requirement|qualification|responsibilit|duties|what you(?:'ll| will) do|must|skills|competenc|"
    r"you (?:have|bring)|key|experience required|role",
    re.I,
)
# Sections that describe the work rather than ask for something. Beside a list of requirements they weigh less.
_DUTY = re.compile(
    r"responsibilit|dut(?:y|ies)\b|accountabilit|your tasks|day[- ]to[- ]day|the job\b|"
    r"what you(?:'ll| will) (?:do|be doing|work on|own|build)|(?:your|the|about the) role\b|"
    r"you will\b(?! (?:have|bring|need))",
    re.I,
)
# A job post has a list of requirements of its own from this many lines; with fewer, its duties are what it asks for.
MIN_OWN_REQUIREMENTS = 3
# A first line with these reads as requirement text, not a job title: years, experience, a "Label:" or a list.
_REQUIREMENT_CUE = re.compile(r"\b(?:years?|yrs?|experience)\b|[:;]|,.*,", re.I)
# A section word before a colon ("Requirements: 5+ years of Python") names the section, not a requirement.
_SECTION_LABEL = re.compile(
    r"(?:(?:key|core|technical|required|preferred|minimum|basic|desired|essential|additional)\s+)?"
    r"(?:requirements?|responsibilit(?:y|ies)|qualifications?|skills?(?: required)?|must[- ]haves?|"
    r"nice[- ]to[- ]haves?|good[- ]to[- ]haves?|duties|preferred|bonus(?: points)?)",
    re.I,
)
_META = re.compile(r"^(job title|department|employment type|location|reports to|salary|position field)\b", re.I)

# Stated years count only in an experience phrase ("5+ years of experience", "3 years in/as/building", "Sales
# executive, 3 years."), never "kids aged 12 years" or "12 years old".
_STATED_YEARS = re.compile(
    rf"(?<!aged )(?<!age )({COUNT})\s{{0,3}}\+?\s{{0,3}}{YEAR_WORD}\b'?(?:\s{{1,3}}"
    r"(?:of\s{1,3}(?!age\b)|in\b|as\b|experience\b|exp\b|(?!during\b)[a-z]{1,20}ing\b|[a-z]{0,20}erfahrung\b|"
    r"d['’]experience\b|de\s{1,3}experiencia\b|(?:werk)?ervaring\b|di\s{1,3}esperienza\b)|"
    r"(?=\s{0,3}(?:[.;,(]|$)))",
    re.M,
)
# Years that are the data a task worked on, not time worked: "Spread 3 years of financials", "Analysed 5 years of
# sales data". A verb right before the number marks them; "worked", "served" or "required" don't.
_DATA_VERB = re.compile(
    r"(?:\b(?!(?:work|serv|stay|employ|engag|remain|function|contract|freelanc|requir|preferr?|desir|need|expect|"
    r"demonstrat|combin|relat|accumulat|establish|verifi|document|experienc|specialis|specializ)ed\b)[a-z]+ed|\b(?:spread|analy[sz]e|"
    r"review|model|forecast|audit|reconcile|compare|compile|process|clean|migrate|digiti[sz]e|archive|scan|read|pull|"
    r"extract|load|backfill|collect|gather|track|summari[sz]e|aggregate|map|chart|plot|built|pulled))\s+$",
    re.I,
)
# A bare "N years" counts only right after a comma or "for"/"over" ("Social media executive, 3 years").
_BARE_YEARS_LEAD = re.compile(r"(?:,|\b(?:for|over|nearly|almost|about|around))\s*$", re.I)
_BARE_YEARS_END = re.compile(rf"{YEAR_WORD}'?$")


def stated_years(text: str) -> list[int]:
    """Years of experience stated in the text: experience phrases only, not data spans or ages."""
    found = []
    text = fold(text)
    for m in _STATED_YEARS.finditer(text):
        before = text[max(0, m.start() - 40) : m.start()]
        bare = bool(_BARE_YEARS_END.search(m[0]))
        if _DATA_VERB.search(before) or (bare and not _BARE_YEARS_LEAD.search(before)):
            continue
        found.append(count_value(m[1]))
    return found


# Resume section headings ("EXPERIENCE", "Work History:", "Education & Certifications", Auto-Merge's
# "ATS-ALIGNED SKILLS"): a heading word alone or after a qualifier; the group name is the section.
_SECTION_HEADING = re.compile(
    r"^(?:(?:professional|work|technical|key|core|relevant|career|selected|personal|academic|additional|ats-aligned|"
    r"research|internship|volunteer|industry|teaching|leadership|freelance|consulting|clinical|it|programming|"
    r"software|engineering|computer|open source|other)\s+){0,2}(?:(?P<summary>summary|profile|objective|about me)|"
    r"(?P<experience>experience|employment(?: history)?|work history|career history)|(?P<projects>projects?)|"
    r"(?P<skills>skills|competencies|technologies|tech stack)|(?P<education>education|academics?|qualifications)|"
    r"(?P<other>certifications?|awards|achievements|languages|interests|hobbies|volunteering|publications|references))"
    r"(?:\s*(?:&|and|/|,)\s*[a-z]+){0,2}\s*:?$",
    re.I,
)
WORK_SECTIONS = {"experience", "projects"}
SECTIONS = {*WORK_SECTIONS, "summary", "skills", "education", "other"}
# Left over around a role title once its dates are cut out: spaces, tabs (DOCX tab stops) and separators.
_TITLE_TRIM = " \t\r\n\v\f,|()[]-–—·:"
# A role title or heading that marks an internship rather than a job.
INTERN = re.compile(
    r"\b(?:intern(?:ship)?s?|trainee|apprentice(?:ship)?|co-?op|placement|praktik\w{1,6}|stagiaire|becari[oa]|"
    r"practicante|est[aá]gi(?:[aá]ri[oa]|o)|stagiair|tirocin\w{1,6})\b|インターン|实习|متدرب",
    re.I,
)
# A dated entry that is time away from work, not a job: never counted, so it shows as a gap.
CAREER_BREAK = re.compile(
    r"\b(?:career (?:break|gap|pause)|sabbatical|(?:parental|maternity|paternity|medical|family) leave|"
    r"gap year|break from work|time off|caregiv\w*|full-time (?:parent|carer|caregiver)|stay-at-home|elternzeit|"
    r"cong[eé] (?:parental|sabbatique|maternit[eé])|excedencia|licen[cç]a (?:maternidade|paternidade)|aspettativa)\b",
    re.I,
)


def _years_asked(text: str) -> re.Match[str] | None:
    """The first years phrase on a JD line that is time worked, not data worked on ("spread 3 years of financials"),
    a length ("2-year contract"), an age or a window ("in the last five years")."""
    text = fold(text)
    for m in _YEARS.finditer(text):
        before = text[max(0, m.start() - 40) : m.start()]
        singular = m[3] in ("year", "yr")
        if not (
            _DATA_VERB.search(before)
            or _WINDOW.search(before)
            or _AGE_OR_AGO.match(text, m.end())
            or (singular and _YEAR_NOUN.match(text, m.end()))
        ):
            return m
    return None


def required_years(text: str) -> int | None:
    """The years a JD line asks for: "5+ years" -> 5, "3-5 years" -> 3 (the lower bound), "0-2 years" -> 0, else
    None."""
    found = _years_asked(text)
    return count_value(found.group(1) or found.group(2)) if found else None


@dataclass
class JdRequirement:
    id: str
    text: str
    label: str
    kind: str
    importance: str
    keywords: list[str]
    # What kind of check to run: "kb" (tech dictionary term), "tool" (O*NET tool), "acronym", "line"
    source: str
    term_id: str | None = None
    tool: onet.Tool | None = None
    long_form: str | None = None
    years: int | None = None
    # A version the JD names with the term: "3" in "Python 3", "17" in "Java 17".
    version: str | None = None
    # Set when the JD names one specific alias of a dictionary term (HIPAA under "Compliance"):
    # sibling aliases count as equivalent and the umbrella name only as partial.
    siblings: list[str] | None = None
    umbrella: str | None = None
    # Every JD line that asks for this, `text` being the one that is most about it.
    asked_in: list[str] = field(default_factory=list)


@dataclass
class ParsedJd:
    text: str
    title: str
    profile: str
    requirements: list[JdRequirement] = field(default_factory=list)


# Abbreviations that mean exactly the same thing as the dictionary name.
_ABBREVIATIONS = {
    "k8s": "kubernetes",
    "js": "javascript",
    "ts": "typescript",
    "ml": "machine learning",
    "gcp": "google cloud",
    "aws": "amazon web services",
    "restful": "rest apis",
}


def is_synonym(alias: str, name: str) -> bool:
    """True for spellings of the same thing (ReactJS/React, Golang/Go, K8s/Kubernetes, Google Cloud/GCP), not sub-types
    (HIPAA). Either side may be the abbreviation."""
    a, n = (re.sub(r"[^a-z0-9]", "", _ABBREVIATIONS.get(s.lower(), s).lower()) for s in (alias, name))
    return a in n or n in a


def stems(text: str) -> set[str]:
    """Crude stems of the meaningful words, for word-overlap scoring."""
    return {w.lower()[:5] for w in _content_words(text)}


def _clean(line: str) -> str:
    return _BULLET.sub("", line).strip()


def _is_header(raw: str, line: str) -> bool:
    if _BULLET.match(raw) or len(line.split()) > 8:
        return False
    return line.endswith(":") or bool(_NICE.search(line) or _SKIP.search(line) or _MUST.search(line))


def _heads_a_list(raw: str, below: str) -> bool:
    """A short line with no full stop, right above a bulleted list."""
    return (
        not _BULLET.match(raw)
        and bool(_BULLET.match(below))
        and len(raw.split()) <= MAX_HEADING_WORDS
        and not raw.rstrip().endswith((".", ";", ","))
        and not _years_asked(raw)
    )


def _section(line: str, current: str) -> str:
    if _NICE.search(line):
        return "nice"
    if _SKIP.search(line):
        return "skip"
    if _DUTY.search(line) and not _ASKED.search(line):
        return "duty"
    if _MUST.search(line):
        return "must"
    return current


def _kb_kind(category: str) -> str:
    if category == LEADERSHIP:
        return "soft_skill"
    if category in (LANGUAGES, ARCHITECTURE):
        return "skill"
    return "tool"


def _asks_degree(line: str) -> bool:
    """A JD line asks for a degree when it names one that isn't the object of the work ("guide B.Tech projects")."""
    mentions = [*_DEGREE.finditer(line), *_GRADUATE.finditer(line)]
    return any(not _DEGREE_OBJECT.match(line, m.end()) for m in mentions)


def _line_kind(line: str) -> str:
    if _years_asked(line):
        return "experience"
    if _asks_degree(line):
        return "education"
    if _CERT.search(line):
        return "certification"
    if _SOFT.search(line):
        return "soft_skill"
    return "domain_knowledge"


def _label(line: str) -> str:
    head = line.split(":", 1)[0].strip()
    if ":" in line and len(head.split()) <= 6:
        return head
    words = line.split()
    return " ".join(words[:6]) + ("…" if len(words) > 6 else "")


def _content_words(text: str) -> list[str]:
    return [w for w in re.findall(r"[A-Za-z][A-Za-z'-]+", text) if len(w) > 3 and w.lower() not in _STOPWORDS]


def _is_title(line: str) -> bool:
    return len(line.split()) <= TITLE_MAX_WORDS and not _REQUIREMENT_CUE.search(line)


def _clauses(line: str) -> list[str]:
    """A semicolon joins separate asks ("Must be based in Mumbai; travel up to 40%") when each side is a phrase."""
    clauses = [c.strip() for c in line.split(";")]
    if len(clauses) > 1 and all(len(c.split()) >= MIN_CLAUSE_WORDS for c in clauses):
        return clauses
    return [line]


def _parts(line: str, importance: str) -> list[tuple[str, str]]:
    """Requirement parts of a line: sentences of a long line, else its semicolon clauses. A clause that only relaxes
    the line ("freshers may apply") is dropped; one marked as a bonus ("Hindi is an advantage") is a nice-to-have."""
    parts = _SENTENCE_END.split(line) if len(line) > LONG_LINE_CHARS else _clauses(line)
    return [
        (part.strip(), "nice" if len(parts) > 1 and _BONUS.search(part) else importance)
        for part in parts
        if part.strip() and not _BOILERPLATE.search(part) and not (len(parts) > 1 and _RELAXATION.search(part))
    ]


def _requirement_lines(jd_text: str) -> tuple[str, list[str], list[tuple[str, str]]]:
    """Title, intro lines, and (line, importance) for every requirement line. A first line that reads as a sentence
    or a list (a one-paragraph JD) is the title and requirement text too; a JD with no requirement lines at all
    uses its intro lines as must-haves."""
    raw_lines = [line for line in jd_text.splitlines() if line.strip()]
    title = _clean(raw_lines[0]) if raw_lines else ""
    intro: list[str] = []
    out: list[tuple[str, str]] = []
    section = "intro"
    body = raw_lines[1:] if _is_title(title) else raw_lines
    for raw, below in zip(body, [*body[1:], ""], strict=False):
        line = _clean(raw)
        offer = not _BULLET.match(raw) and len(line.split()) > MAX_HEADING_WORDS and _OFFER.match(line)
        if _META.match(line) or offer:
            continue
        if _heads_a_list(raw, below) and not _SECTION_LABEL.fullmatch(line.rstrip(": ")):
            # "Your profile", "What you'll bring": whatever it is called, a short line over bullets names the section.
            section = _section(line, "must")
            continue
        head, colon, rest = line.partition(":")
        if colon and not _BULLET.match(raw) and _SECTION_LABEL.fullmatch(head.strip()):
            section = _section(head, "must")
            line = rest.strip()
            if not line:
                continue
        elif _is_header(raw, line) and not _years_asked(line):
            # "Nice to have: Docker" is a heading and its first requirement.
            head, _, line = line.partition(":")
            section = _section(head, "must")
            line = line.strip()
            if not line:
                continue
        if section == "skip":
            continue
        if section == "intro" and not _BULLET.match(raw) and not _years_asked(line):
            intro.append(line)
            continue
        out.extend(_parts(line, section if section in ("nice", "duty") else "must"))
    if sum(importance == "must" for _, importance in out) < MIN_OWN_REQUIREMENTS:
        out = [(line, "must" if importance == "duty" else importance) for line, importance in out]
    if not out:
        out = [part for line in intro for part in _parts(line, "must")]
    return title, intro, out


def _mentions(spelling: str, line: str) -> list[tuple[int, int]]:
    pattern = rf"(?<![A-Za-z0-9+#]){re.escape(spelling)}(?![A-Za-z0-9+#])"
    return [m.span() for m in re.finditer(pattern, line, re.I)] if spelling.strip() else []


def _without_sub_terms(named: list[JdRequirement], line: str) -> list[JdRequirement]:
    """Drops a named requirement whose every mention on the line is part of a longer requirement's name on the same
    line: "API" in "REST API design" (REST APIs), "SQL" in "SQL Server". One the line also names alone stays."""
    spans = [[span for keyword in req.keywords for span in _mentions(keyword, line)] for req in named]

    def inside(index: int, start: int, end: int) -> bool:
        return any(
            other != index and lo <= start and end <= hi and hi - lo > end - start
            for other, found in enumerate(spans)
            for lo, hi in found
        )

    kept = []
    for index, req in enumerate(named):
        own = _mentions(req.label, line)
        if not own or not all(inside(index, start, end) for start, end in own):
            kept.append(req)
    return kept


def jd_terms(line: str) -> dict:
    """Tech dictionary hits on a JD line, leaving out one that is only the start of a longer product name: "React" in
    "React Native", "SAP" in "SAP Ariba" (but not "Jenkins" in "Jenkins CI" or "Spring" in "Spring Framework")."""
    longer = [(start, start + len(found), found) for _, found, start in onet.find_tools(line)]
    out = {}
    for term_id, hit in find_terms(line).items():
        end = hit.position + len(hit.spelling)
        extended = any(
            lo <= hit.position and end < hi and _names_a_product(found[end - lo :]) for lo, hi, found in longer
        )
        if not extended:
            out[term_id] = hit
    return out


def _names_a_product(extension: str) -> bool:
    """The words a longer name adds are a product's own name (capitalised, not a generic word like "Framework")."""
    words = extension.split()
    return bool(words) and all(w[0].isupper() and w.lower() not in _GENERIC_PRODUCT_WORDS for w in words)


def _version(line: str, end: int) -> str | None:
    """A version written right after a named term: "Python 3", "Java 17", "Angular 15+", not "Java 5+ years"."""
    found = _VERSION.match(line, end)
    return found[1] if found else None


def _kb_requirements(line: str, importance: str) -> list[JdRequirement]:
    named = []
    for term_id, hit in jd_terms(line).items():
        term = hit.term
        kind = _kb_kind(term.category)
        # If the line also names the term itself ("Infrastructure as code with Terraform"), use the name.
        names_term = bool(re.search(rf"(?<![A-Za-z0-9]){re.escape(term.name)}(?![A-Za-z0-9])", line, re.I))
        version = _version(line, hit.position + len(hit.spelling))
        if hit.via_alias and not names_term and not is_synonym(hit.spelling, term.name):
            siblings = [s for s in term.aliases if s.lower() != hit.spelling.lower()]
            req = JdRequirement(
                "",
                line,
                hit.spelling,
                kind,
                importance,
                [hit.spelling],
                "kb",
                term_id=term_id,
                siblings=siblings,
                umbrella=term.name,
            )
        else:
            req = JdRequirement("", line, term.name, kind, importance, list(term.spellings), "kb", term_id=term_id)
        if version:
            req.label, req.version = f"{req.label} {version}", version
        named.append(req)
    return named


def _ms_products(line: str, importance: str) -> list[JdRequirement]:
    """ "MS Excel", "MS Office": Microsoft products under their short vendor name, which O*NET spells out."""
    named = []
    for m in _MS_PRODUCT.finditer(line):
        hits = onet.find_tools(f"Microsoft {m[1]}")
        if hits and hits[0][2] == 0:
            tool, found, _ = hits[0]
            named.append(JdRequirement("", line, m[0], "tool", importance, [m[0], found], "tool", tool=tool))
    return named


def _list_items(line: str) -> list[list[tuple[str, bool]]]:
    """Each list on the line, as its items with whether the item can be a name (not the head before "with")."""
    lists = []
    for clause in _CLAUSE.split(line):
        pieces = _LIST_INTRO.split(clause)
        for index, piece in enumerate(pieces):
            items = [item.strip(" .") for item in _LIST_SEPARATOR.split(piece) if item.strip(" .")]
            head = index == 0 and len(pieces) > 1 and len(items) == 1
            if index and lists:
                lists[-1].extend((item, True) for item in items)  # "Python with pandas, NumPy": one list
            else:
                lists.append([(item, not head) for item in items])
    return lists


def _is_name(item: str) -> bool:
    words = item.split()
    return (
        0 < len(words) <= MAX_NAME_WORDS
        and any(ch.isalpha() for ch in item)
        and all((w[0].isupper() or any(ch.isdigit() for ch in w)) and w.lower() not in _STOPWORDS for w in words)
    )


def _known(item: str, covered: list[str]) -> bool:
    """The item names something already found on the line, or a dictionary term or tool of its own."""
    lowered = item.lower()
    return any(c.lower() in lowered or lowered in c.lower() for c in covered) or bool(
        find_terms(item) or onet.find_tools(item)
    )


def _name_prefix(item: str) -> str:
    """The capitalised name leading an item ("Grafana" in "Grafana monitoring"), or the item itself."""
    words = item.split()
    lead = len(list(takewhile(lambda w: w[0].isupper(), words)))
    rest = words[lead:]
    return " ".join(words[:lead]) if lead and rest and all(w.islower() for w in rest) else item


def _vendor_tool(vendor: str, item: str) -> tuple[onet.Tool, str, int] | None:
    """The O*NET tool named by a vendor and an item ("Adobe" + "Photoshop"), only when that is the whole name."""
    hits = onet.find_tools(f"{vendor} {item}")
    return hits[0] if hits and hits[0][2] == 0 and len(hits[0][1]) == len(vendor) + 1 + len(item) else None


def _list_names(line: str, importance: str, covered: list[str]) -> list[JdRequirement]:
    """Names in a list beside named skills that no dictionary knows: "Storybook" in "Storybook, CSS and Figma",
    "Tokio" in "Rust with Tokio", "pandas" in "Python, SQL, pandas and scikit-learn" (a lower-case name only in a
    list of three or more where every other item is a known one). A name sharing a vendor with a known item is
    looked up under that vendor ("Photoshop" after "Adobe Illustrator")."""
    named = []
    for items in _list_items(line):
        known = [item for item, _ in items if _known(item, covered)]
        if not known:
            continue
        vendors = {item.split()[0] for item in known if len(item.split()) > 1}
        for position, (whole, can_name) in enumerate(items):
            item = whole if _is_name(whole) or position == 0 else _name_prefix(whole)
            # A sentence starts with a capital, so a line's first item is a name only as one word in a list
            # ("Storybook, CSS"), not a verb joined to the next ("Monitor and triage alerts").
            sentence_start = line.startswith(item) and (
                len(item.split()) > 1 or not re.match(rf"{re.escape(item)}\s*,|\S+\s+(?:and|or)\s+[A-Z]", line)
            )
            if not can_name or sentence_start or whole in known or _SOFT.search(item) or _CREDENTIAL.match(item):
                continue
            lower_ok = (
                item.isalpha()
                and item.islower()
                and len(item) <= MAX_LOWER_NAME_CHARS
                and item not in _STOPWORDS
                and len(items) >= MIN_LIST_FOR_LOWER
                and len(known) == len(items) - 1
            )
            if not (_is_name(item) or lower_ok):
                continue
            keywords = [item]
            tool = next((hit for v in sorted(vendors) if (hit := _vendor_tool(v, item))), None)
            if tool:
                keywords.append(tool[1])
            source = "tool" if tool else "acronym"
            named.append(
                JdRequirement("", line, item, "tool", importance, keywords, source, tool=tool[0] if tool else None)
            )
    return named


def _named_requirements(
    line: str, importance: str, long_forms: dict[str, str]
) -> tuple[list[JdRequirement], list[str]]:
    """Tech dictionary terms, O*NET tools, acronyms and listed names on one JD line, and the spellings they cover."""
    if _line_kind(line) == "education":
        return [], []  # "MSc in machine learning or computer vision" asks for the degree, not for each field in it
    named = _kb_requirements(line, importance)
    hits = jd_terms(line).values()
    spans = [(hit.position, hit.position + len(hit.spelling)) for hit in hits]
    covered = [hit.spelling for hit in hits]
    for req in _ms_products(line, importance):
        named.append(req)
        covered.append(req.label)
    for tool, found, start in onet.find_tools(line):
        if any(lo <= start < hi for lo, hi in spans) or any(found in c for c in covered):
            continue  # already covered by the tech dictionary ("GitHub" inside "GitHub Actions")
        named.append(JdRequirement("", line, found, "tool", importance, [found], "tool", tool=tool))
        covered.append(found)
    for acronym in [*_ACRONYM.findall(line), *_CAMEL.findall(line)]:
        if acronym in _STOP_ACRONYMS or any(acronym in c for c in covered):
            continue
        long_form = long_forms.get(acronym)
        keywords = [acronym, long_form] if long_form else [acronym]
        kind = "certification" if _CERT.search(line) else "domain_knowledge"
        named.append(JdRequirement("", line, acronym, kind, importance, keywords, "acronym", long_form=long_form))
        covered.append(acronym)
    listed = _list_names(line, importance, covered)
    return named + listed, covered + [req.label for req in listed]


# What a contact line's links are called: never the person's headline.
LINK_WORD = re.compile(
    r"(?:my )?(?:portfolio|linkedin|github|gitlab|website|leetcode|behance|dribbble|medium|blog)", re.I
)
_IMPORTANCE_RANK = {"nice": 0, "duty": 1, "must": 2}


def parse_jd(jd_text: str) -> ParsedJd:
    title, intro, lines = _requirement_lines(jd_text)
    # dict.fromkeys: a first line that is both the title and intro text is in the profile once.
    parsed = ParsedJd(text=jd_text, title=title, profile=" ".join(dict.fromkeys([title, *intro[:3]])))
    seen: dict[str, JdRequirement] = {}
    long_forms = {acr: long for long, acr in _LONG_FORM.findall(jd_text)}

    def add(req: JdRequirement) -> None:
        key = req.label.lower()
        if key in seen:
            first = seen[key]
            first.asked_in.append(req.text)
            # "Good knowledge of TypeScript" says more about it than "Build REST APIs in Node.js and TypeScript".
            rank, held = _IMPORTANCE_RANK[req.importance], _IMPORTANCE_RANK[first.importance]
            if rank > held or (rank == held and len(req.text) < len(first.text)):
                first.text, first.version = req.text, req.version or first.version
            if rank > held:
                first.importance = req.importance
            return
        req.asked_in = [req.text]
        seen[key] = req
        parsed.requirements.append(req)

    for line, importance in lines:
        named, covered = _named_requirements(line, importance, long_forms)
        for req in _without_sub_terms(named, line):
            add(req)
        residual = line
        for spelling in sorted(covered, key=len, reverse=True):  # "SQL Server" before the "SQL" inside it
            residual = residual.replace(spelling, " ")
        years = _years_asked(line)
        # A certificate in a named product ("SAP SuccessFactors certification") is its own row, not the product's.
        product_cert = _CERT.search(line) and any(req.source in ("kb", "tool") for req in named)
        if years or product_cert or not covered or len(_content_words(residual)) >= MIN_RESIDUAL_WORDS:
            kind = _line_kind(line)
            add(
                JdRequirement(
                    "", line, _label(line), kind, importance, [], "line", years=required_years(line) if years else None
                )
            )

    parsed.requirements = parsed.requirements[:MAX_REQUIREMENTS]
    for index, req in enumerate(parsed.requirements, start=1):
        req.id = f"R{index}"
    return parsed


@dataclass
class Role:
    """A dated job or project: from its dated line (`line`) to the last line before the next role or heading."""

    line: int
    title: str
    end_line: int
    # First and last month (year * 12 + month) of the role's dates, the end clamped to today; kind is job, intern,
    # project or break.
    start: int | None = None
    end: int | None = None
    kind: str = "job"


@dataclass
class ParsedResume:
    text: str
    units: list[str]
    # Index in resume_text.splitlines() of the line each unit came from, so a match can point at its line.
    unit_lines: list[int]
    profile: str
    years: float
    degree_units: list[str]
    # Section of each unit (summary, experience, projects, skills, education or other), from the headings above it.
    unit_sections: list[str] = field(default_factory=list)
    roles: list[Role] = field(default_factory=list)
    # Jobs the experience section names without dates. They count for skills and titles, never for years.
    undated: list[Role] = field(default_factory=list)
    # Lines under a skills heading (headings themselves excluded).
    skills_lines: list[int] = field(default_factory=list)
    heading_lines: list[int] = field(default_factory=list)


def _heading(raw: str) -> str | None:
    """The section a raw resume line starts, if it is a heading and nothing else: not a bullet, starting with a
    capital ("Work experience"; scripts without capitals pass)."""
    line = _HEADING_DECORATION.sub("", raw.strip())
    first = next((c for c in line if c.isalpha()), "a")
    # Japanese headings are often marked with a square: "■学歴".
    if first.islower() or (first.isupper() and _BULLET.match(raw)):
        return None
    if found := _SECTION_HEADING.match(line):
        return found.lastgroup
    section = heading_section(line)
    return section if section in SECTIONS or section is None else "other"


def resume_sections(lines: list[str]) -> list[str]:
    """The section of each raw line, set by the last heading above it; "other" before the first heading."""
    sections, current = [], "other"
    for line in lines:
        current = _heading(line) or current
        sections.append(current)
    return sections


def _work_sections(sections: list[str]) -> set[str]:
    """Where dated roles live: experience and project sections when the resume has them, else anywhere but education."""
    return WORK_SECTIONS if WORK_SECTIONS & set(sections) else set(sections) - {"education"}


@dataclass
class _DatedLine:
    """A resume line with dates: its first and last month and the line without them."""

    start: int
    end: int
    title: str
    bullet: bool
    # The dates are most of the line, or stand at one end of it.
    mostly_dates: bool
    at_edge: bool


def _dated_line(raw: str, today: date, us_order: bool) -> _DatedLine | None:
    line = _clean(raw)
    ranges = find_ranges(line, today, us_order)
    if not ranges:
        return None
    title = without_ranges(line, ranges).strip(_TITLE_TRIM)
    title += ")" * (title.count("(") - title.count(")"))  # "SDE-1 (Software Development Engineer)" keeps its bracket
    first, last = ranges[0].span[0], ranges[-1].span[1]
    return _DatedLine(
        min(r.start for r in ranges),
        max(r.end for r in ranges),
        title,
        bool(_BULLET.match(raw)),
        sum(r.span[1] - r.span[0] for r in ranges) * 2 > len(line),
        not line[:first].strip(_TITLE_TRIM) or not line[last:].strip(_TITLE_TRIM) or not title,
    )


def _bulleted_role(dated: _DatedLine) -> bool:
    """A bullet that is a role's own line ("• Marketing Manager, Careem | Jan 2020 - Present"): its dates at one end
    and the rest a title, every longer word capitalised."""
    words = re.findall(r"[^\W\d_]{4,}", dated.title)
    short = len(dated.title.split()) <= TITLE_MAX_WORDS
    return dated.at_edge and short and bool(words) and not any(w[0].islower() for w in words)


def _role_lines(lines: list[str], sections: list[str], today: date) -> dict[int, _DatedLine]:
    """The lines whose dates are a role's: in a work section, not a course of study's ("BSc 2010 - 2014" with no
    headings), and on a bullet only when they are most of it ("- Cut 2021-22 costs by 30%" is not a role) or when
    the whole experience section writes its roles as bullets."""
    counted = _work_sections(sections)
    us_order = month_first("\n".join(lines))
    dated = {
        index: found
        for index, (raw, section) in enumerate(zip(lines, sections, strict=True))
        if section in counted
        and (found := _dated_line(raw, today, us_order))
        and (section in WORK_SECTIONS or not (_DEGREE.search(raw) or STUDY.search(fold(raw))))
    }
    plain = {sections[index] for index, found in dated.items() if not found.bullet or found.mostly_dates}
    return {
        index: found
        for index, found in dated.items()
        if not found.bullet
        or found.mostly_dates
        or (sections[index] == "experience" and "experience" not in plain and _bulleted_role(found))
    }


def role_span(role: Role, today: date) -> tuple[int, int] | None:
    """The role's months as (first, the one after its last): "Jan 2019 - Dec 2019" is 12 months, and the next role can
    start where this one ends. This month isn't over, so it counts only for a role that began in it."""
    if role.start is None or role.end is None or role.end < role.start:
        return None
    return role.start, max(min(role.end + 1, today.year * 12 + today.month), role.start + 1)


def _experience_years(lines: list[str], roles: list[Role], today: date) -> float:
    """Years covered by dated roles, overlaps merged and career breaks left out; a stated "N years of experience" only
    when nothing is dated."""
    total, covered = 0, 0
    for start, end in sorted(span for role in roles if role.kind != "break" and (span := role_span(role, today))):
        total += max(0, end - max(start, covered))
        covered = max(covered, end)
    if total:
        return total / 12
    return float(max(stated_years("\n".join(lines)), default=0))


def _role_kind(title: str, heading: str, section: str) -> str:
    if CAREER_BREAK.search(title):
        return "break"
    if section == "projects":
        return "project"
    return "intern" if INTERN.search(f"{title} {heading}") else "job"


def _title_above(lines: list[str], index: int) -> str:
    """The title of a role whose own line holds only dates: the line above, after the one above that when that one
    names the job and the nearer one only the company ("Marketing Manager" / "Careem" / "Jan 2020 - Present")."""
    above = _clean(lines[index])
    if index == 0 or names_a_title(above):
        return above
    higher = lines[index - 1].strip()
    stacked = (
        higher
        and higher[0].isupper()
        and not higher.endswith((".", ",", ";", ":"))
        and len(higher.split()) <= TITLE_MAX_WORDS
        and not _BULLET.match(higher)
        and not _heading(higher)
        and names_a_title(higher)
    )
    return f"{higher}, {above}" if stacked else above


def _roles(lines: list[str], sections: list[str], today: date) -> list[Role]:
    """A dated line in a work section starts a role, which runs until the next dated line or heading.

    A line holding only dates ("Jan 2020 - Present") takes its title from above, and those lines then belong to it.
    Its kind is "project" under a projects heading, "intern" when its title or heading says so, else "job".
    """
    dated = _role_lines(lines, sections, today)
    roles: list[Role] = []
    in_role = False
    heading = ""
    seen: list[int] = []  # non-empty lines so far
    for index, (raw, section) in enumerate(zip(lines, sections, strict=True)):
        line = _clean(raw)
        if not line:
            continue
        if _heading(raw):
            in_role = False
            heading = line
        elif found := dated.get(index):
            title = found.title
            if not title and seen and not _heading(lines[seen[-1]]):
                title = _title_above(lines, seen[-1])
                if in_role and roles[-1].end_line == seen[-1] != roles[-1].line:
                    roles[-1].end_line = seen[-2]
            title = title or line
            roles.append(Role(index, title, index, found.start, found.end, _role_kind(title, heading, section)))
            in_role = True
        elif in_role:
            roles[-1].end_line = index
        seen.append(index)
    return [r for i, r in enumerate(roles) if not _company_over_roles(r, roles[i + 1 :], lines)]


def _company_over_roles(role: Role, below: list[Role], lines: list[str]) -> bool:
    """A company's own dated line above the roles held there ("Acme, Jan 2026 - Present" over an SDE-1 and an
    internship): the roles say what was done and when, so the company line is not one more job."""
    if not below or role.end_line != role.line or names_a_title(role.title):
        return False
    if any(line.strip() for line in lines[role.line + 1 : below[0].line]):
        return False
    inside = [r for r in below if r.start >= role.start and r.end <= role.end]
    return inside[:1] == below[:1] and min(r.start for r in inside) == role.start


def _undated_jobs(lines: list[str], sections: list[str], roles: list[Role]) -> list[Role]:
    """Jobs written without dates: a short line over bullets in the experience section, outside every dated role."""
    dated = {i for r in roles for i in range(r.line, r.end_line + 1)}
    out: list[Role] = []
    filled = [i for i, line in enumerate(lines) if line.strip()]
    for index, below in zip(filled, [*filled[1:], len(lines)], strict=False):
        if sections[index] != "experience" or index in dated or _heading(lines[index]):
            continue
        if below < len(lines) and not _BULLET.match(lines[index]) and _BULLET.match(lines[below]):
            out.append(Role(index, _clean(lines[index]), index, kind="undated"))
        elif out:
            out[-1].end_line = index
    return out


def _avatar_line(lines: list[str]) -> int | None:
    """The index of an avatar's initials above the name ("EM" over "Elena Marchetti"), which is not resume text."""
    filled = [index for index, line in enumerate(lines) if line.strip()][:2]
    if len(filled) < 2:
        return None
    initials = lines[filled[0]].strip()
    name = "".join(word[0] for word in re.findall(r"[A-Za-z][A-Za-z'.-]*", lines[filled[1]]))
    return filled[0] if initials.isupper() and initials.isalpha() and initials == name.upper() else None


def parse_resume(resume_text: str, today: date | None = None) -> ParsedResume:
    today = today or date.today()
    first_line: dict[str, int] = {}  # unit -> line it first appears on; a repeated line keeps its first position
    avatar = _avatar_line(resume_text.splitlines())
    for index, raw in enumerate(resume_text.splitlines()):
        line = _clean(raw)
        if not line or index == avatar:
            continue
        parts = _SENTENCE_END.split(line) if len(line) > LONG_LINE_CHARS else [line]
        for part in parts:
            if len(part.strip()) > 2:
                first_line.setdefault(part.strip(), index)
    units = list(first_line)
    dated = [u for u in units if find_ranges(u, today)]
    profile = " ".join([*units[:3], *dated[:4]])
    degree_units = [u for u in units if _DEGREE.search(u)]
    lines = resume_text.splitlines()
    sections = resume_sections(lines)
    headings = [index for index, line in enumerate(lines) if _heading(line)]
    roles = _roles(lines, sections, today)
    return ParsedResume(
        resume_text,
        units,
        list(first_line.values()),
        profile,
        _experience_years(lines, roles, today),
        degree_units,
        unit_sections=[sections[index] for index in first_line.values()],
        roles=roles,
        undated=_undated_jobs(lines, sections, roles),
        skills_lines=[
            index
            for index, (line, section) in enumerate(zip(lines, sections, strict=True))
            if section == "skills" and line.strip() and index not in headings
        ],
        heading_lines=headings,
    )
