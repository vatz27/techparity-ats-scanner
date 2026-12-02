"""Turn a job description into atomic requirements and a resume into evidence units, with no model calls."""

import re
from dataclasses import dataclass, field
from datetime import date

from app.engine import onet
from app.engine.scan import find_terms
from app.engine.techkb import ARCHITECTURE, LANGUAGES, LEADERSHIP

MAX_REQUIREMENTS = 40
LONG_LINE_CHARS = 220
MIN_RESIDUAL_WORDS = 3
# A first line longer than this is a sentence or a list, not a job title.
TITLE_MAX_WORDS = 10

_BULLET = re.compile(r"^\s*(?:[-*•▪◦·‣>]|\d+[.)])\s*")
_SENTENCE_END = re.compile(r"(?<=[.;])\s+")
# "5+ years", "3-5 years" (group 1 is the lower bound of a range), "minimum 4 yrs".
_YEARS = re.compile(r"(?:(\d{1,2})\s*(?:-|–|—|to)\s*)?(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b", re.I)
_ACRONYM = re.compile(r"(?<![A-Za-z0-9])([A-Z][A-Z0-9]{1,6}(?:-[A-Z0-9]{1,4})?)(?![A-Za-z0-9])")
_LONG_FORM = re.compile(r"([A-Z][A-Za-z]+(?:[ -][A-Za-z][a-z]+){1,5})\s*\(([A-Z][A-Z0-9-]{1,8})\)")
_DEGREE = re.compile(
    r"\b(?:b\.?\s?e\.?|b\.?\s?tech|b\.?\s?sc\.?|bachelor'?s?|m\.?\s?sc\.?|master(?:'?s| of| in)|m\.?\s?tech|"
    r"mba|ph\.?\s?d|associate'?s? degree|diploma|degree)\b",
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
_STOP_ACRONYMS = {"US", "UK", "USA", "EU", "AND", "OR", "THE", "FOR", "TO", "IT", "OK", "NA", "ID", "HR", "MS"}
# Product-style names with an inner capital: OpenCV, PyTorch, BambooHR, iOS.
_CAMEL = re.compile(r"(?<![A-Za-z0-9])((?:[A-Z][a-z]+|[a-z]+)[A-Z][A-Za-z0-9]*)(?![A-Za-z0-9])")

_NICE = re.compile(r"nice to have|preferred|bonus|good to have|desirable|\bplus\b|optional|advantageous", re.I)
_SKIP = re.compile(
    r"about (?:the|us|you|this)|who we are|benefits|perks|what we offer|why (?:join|us)|position purpose|"
    r"role charter|our (?:company|team|mission)|equal opportunity|how to apply|compensation|salary|"
    r"location|department|employment type|job title|reports to",
    re.I,
)
_MUST = re.compile(
    r"requirement|qualification|responsibilit|duties|what you(?:'ll| will) do|must|skills|competenc|"
    r"you (?:have|bring)|key|experience required|role",
    re.I,
)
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

MONTHS = {
    m: i
    for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)
}
# A year with an optional month: "Jan 2020", "03/2019", "2018/04". Groups: n (month name), m/r (month number), y.
_DATE = (
    r"(?:(?P<n{p}>jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+|(?P<m{p}>0?[1-9]|1[0-2])\s*[/.]\s*)?"
    r"(?P<y{p}>(?:19|20)\d\d)(?:\s*/\s*(?P<r{p}>0?[1-9]|1[0-2])(?!\d))?"
)
_TO = r"\s*(?:-|–|—|(?:to|until|till)\b)\s*"
_RANGE = re.compile(
    r"(?<![\w/.])"
    + _DATE.format(p=1)
    + _TO
    + r"(?:"
    + _DATE.format(p=2)
    + r"|(?P<yy>\d\d)|(?P<now>present|current|now|date|today))(?![\d/])",
    re.I,
)
# An open-ended start: "since 2019", "from Jan 2020" (but not "from Jan 2020 to Mar 2022").
_SINCE = re.compile(r"\b(?:since|from)\s+" + _DATE.format(p=1) + r"(?![\d/]|" + _TO + r")", re.I)
# Stated years count only in an experience phrase ("5+ years of experience", "3 years in/as/building"),
# never "kids aged 12 years" or "12 years old".
_STATED_YEARS = re.compile(
    r"(?<!aged )(?<!age )(?<![\d.])(\d{1,2})\s*\+?\s*(?:years?|yrs?)'?\s+"
    r"(?:of\s+(?!age\b)|in\b|as\b|experience\b|exp\b|(?!during\b)[a-z]+ing\b)",
    re.I,
)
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
# A role title or heading that marks an internship rather than a job.
INTERN = re.compile(r"\b(?:intern(?:ship)?s?|trainee|apprentice(?:ship)?|co-?op|placement)\b", re.I)


def required_years(text: str) -> int | None:
    """The years a JD line asks for: "5+ years" -> 5, "3-5 years" -> 3 (the lower bound), else None."""
    found = _YEARS.search(text)
    return int(found.group(1) or found.group(2)) if found else None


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
    # Set when the JD names one specific alias of a dictionary term (HIPAA under "Compliance"):
    # sibling aliases count as equivalent and the umbrella name only as partial.
    siblings: list[str] | None = None
    umbrella: str | None = None


@dataclass
class ParsedJd:
    text: str
    title: str
    profile: str
    requirements: list[JdRequirement] = field(default_factory=list)


# Abbreviations that mean exactly the same thing as the dictionary name.
_ABBREVIATIONS = {"k8s": "kubernetes", "js": "javascript", "ts": "typescript", "ml": "machine learning"}


def is_synonym(alias: str, name: str) -> bool:
    """True for spellings of the same thing (ReactJS/React, Golang/Go, K8s/Kubernetes), not sub-types (HIPAA)."""
    a, n = (re.sub(r"[^a-z0-9]", "", s.lower()) for s in (alias, name))
    return a in n or n in a or _ABBREVIATIONS.get(alias.lower()) == name.lower()


def stems(text: str) -> set[str]:
    """Crude stems of the meaningful words, for word-overlap scoring."""
    return {w.lower()[:5] for w in _content_words(text)}


def _clean(line: str) -> str:
    return _BULLET.sub("", line).strip()


def _is_header(raw: str, line: str) -> bool:
    if _BULLET.match(raw) or len(line.split()) > 8:
        return False
    return line.endswith(":") or bool(_NICE.search(line) or _SKIP.search(line) or _MUST.search(line))


def _section(line: str, current: str) -> str:
    if _NICE.search(line):
        return "nice"
    if _SKIP.search(line):
        return "skip"
    if _MUST.search(line):
        return "must"
    return current


def _kb_kind(category: str) -> str:
    if category == LEADERSHIP:
        return "soft_skill"
    if category in (LANGUAGES, ARCHITECTURE):
        return "skill"
    return "tool"


def _line_kind(line: str) -> str:
    if _YEARS.search(line):
        return "experience"
    if _DEGREE.search(line):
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


def _parts(line: str, importance: str) -> list[tuple[str, str]]:
    parts = _SENTENCE_END.split(line) if len(line) > LONG_LINE_CHARS else [line]
    return [(part.strip(), importance) for part in parts if part.strip()]


def _requirement_lines(jd_text: str) -> tuple[str, list[str], list[tuple[str, str]]]:
    """Title, intro lines, and (line, importance) for every requirement line. A first line that reads as a sentence
    or a list (a one-paragraph JD) is the title and requirement text too; a JD with no requirement lines at all
    uses its intro lines as must-haves."""
    raw_lines = [line for line in jd_text.splitlines() if line.strip()]
    title = _clean(raw_lines[0]) if raw_lines else ""
    intro: list[str] = []
    out: list[tuple[str, str]] = []
    section = "intro"
    for raw in raw_lines[1:] if _is_title(title) else raw_lines:
        line = _clean(raw)
        if _META.match(line):
            continue
        head, colon, rest = line.partition(":")
        if colon and not _BULLET.match(raw) and _SECTION_LABEL.fullmatch(head.strip()):
            section = _section(head, "must")
            line = rest.strip()
            if not line:
                continue
        elif _is_header(raw, line) and not _YEARS.search(line):
            # "Nice to have: Docker" is a heading and its first requirement.
            head, _, line = line.partition(":")
            section = _section(head, "must")
            line = line.strip()
            if not line:
                continue
        if section == "skip":
            continue
        if section == "intro" and not _BULLET.match(raw) and not _YEARS.search(line):
            intro.append(line)
            continue
        out.extend(_parts(line, "nice" if section == "nice" else "must"))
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


def parse_jd(jd_text: str) -> ParsedJd:
    title, intro, lines = _requirement_lines(jd_text)
    # dict.fromkeys: a first line that is both the title and intro text is in the profile once.
    parsed = ParsedJd(text=jd_text, title=title, profile=" ".join(dict.fromkeys([title, *intro[:3]])))
    seen: dict[str, JdRequirement] = {}
    long_forms = {acr: long for long, acr in _LONG_FORM.findall(jd_text)}

    def add(req: JdRequirement) -> None:
        key = req.label.lower()
        if key in seen:
            if req.importance == "must":
                seen[key].importance = "must"
            return
        seen[key] = req
        parsed.requirements.append(req)

    for line, importance in lines:
        named: list[JdRequirement] = []
        covered: list[str] = []
        spans: list[tuple[int, int]] = []
        for term_id, hit in find_terms(line).items():
            spans.append((hit.position, hit.position + len(hit.spelling)))
            term = hit.term
            kind = _kb_kind(term.category)
            # If the line also names the term itself ("Infrastructure as code with Terraform"), use the name.
            names_term = bool(re.search(rf"(?<![A-Za-z0-9]){re.escape(term.name)}(?![A-Za-z0-9])", line, re.I))
            if hit.via_alias and not names_term and not is_synonym(hit.spelling, term.name):
                siblings = [s for s in term.aliases if s.lower() != hit.spelling.lower()]
                named.append(
                    JdRequirement(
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
                )
            else:
                named.append(
                    JdRequirement("", line, term.name, kind, importance, list(term.spellings), "kb", term_id=term_id)
                )
            covered.append(hit.spelling)
        for tool, found, start in onet.find_tools(line):
            if any(lo <= start < hi for lo, hi in spans):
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

        for req in _without_sub_terms(named, line):
            add(req)
        residual = line
        for spelling in sorted(covered, key=len, reverse=True):  # "SQL Server" before the "SQL" inside it
            residual = residual.replace(spelling, " ")
        years = _YEARS.search(line)
        if years or not covered or len(_content_words(residual)) >= MIN_RESIDUAL_WORDS:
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
    # Months (year * 12 + month) of the role's dates, the end clamped to today; kind is job, intern or project.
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
    # Lines under a skills heading (headings themselves excluded).
    skills_lines: list[int] = field(default_factory=list)
    heading_lines: list[int] = field(default_factory=list)


def _month(m: re.Match[str], p: int, default: int) -> int:
    if m[f"n{p}"]:
        return MONTHS[m[f"n{p}"][:3].lower()]
    number = m[f"m{p}"] or m[f"r{p}"]
    return int(number) if number else default


def _date_spans(line: str, today: date) -> list[tuple[int, int]]:
    """(start, end) in months for each date range in the line; "2019 - present" and "since 2019" end today."""
    now = today.year * 12 + today.month
    spans = []
    for m in _RANGE.finditer(line):
        start_year = int(m["y1"])
        if m["now"]:
            end = now
        elif m["yy"]:  # "2019-24"
            end = (start_year - start_year % 100 + int(m["yy"])) * 12 + 12
        else:
            end = int(m["y2"]) * 12 + _month(m, 2, 12)
        spans.append((start_year * 12 + _month(m, 1, 1), end))
    spans.extend((int(m["y1"]) * 12 + _month(m, 1, 1), now) for m in _SINCE.finditer(line))
    return [(start, end) for start, end in spans if end > start]


def _heading(raw: str) -> str | None:
    """The section a raw resume line starts, if it is a heading: not a bullet, in capitals or Title Case."""
    found = None if _BULLET.match(raw) else _SECTION_HEADING.match(raw.strip())
    if not found or not all(w[0].isupper() for w in re.findall(r"[A-Za-z]+", raw) if w != "and"):
        return None
    return found.lastgroup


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


def _dated(line: str) -> bool:
    return bool(_RANGE.search(line) or _SINCE.search(line))


def _role_dates(raw: str, section: str, counted: set[str]) -> bool:
    """True when the line's dates are a role's: in a work section, not a degree's ("BSc 2010 - 2014" with no
    headings), and on a bullet only when they are most of it ("- Cut 2021-22 costs by 30%" is not a role)."""
    line = _clean(raw)
    if section not in counted or not _dated(line) or (section not in WORK_SECTIONS and _DEGREE.search(line)):
        return False
    dates = sum(len(m[0]) for m in [*_RANGE.finditer(line), *_SINCE.finditer(line)])
    return not _BULLET.match(raw) or dates * 2 > len(line)


def _experience_years(lines: list[str], sections: list[str], today: date) -> float:
    """Years covered by dated roles, overlaps merged; a stated "N years of experience" only when nothing is dated.

    Ranges count only under experience or project headings when the resume has them, and never under education.
    """
    counted = _work_sections(sections)
    spans = sorted(
        span
        for line, section in zip(lines, sections, strict=True)
        if _role_dates(line, section, counted)
        for span in _date_spans(_clean(line), today)
    )
    total, current_start, current_end = 0, None, None
    for start, end in spans:
        if current_end is None or start > current_end:
            if current_end is not None:
                total += current_end - current_start
            current_start, current_end = start, end
        else:
            current_end = max(current_end, end)
    if current_end is not None:
        total += current_end - current_start
    if total:
        return total / 12
    return float(max((int(n) for n in _STATED_YEARS.findall("\n".join(lines))), default=0))


def _roles(lines: list[str], sections: list[str], today: date | None = None) -> list[Role]:
    """A dated line in a work section starts a role, which runs until the next dated line or heading.

    A line holding only dates ("Jan 2020 - Present") takes its title from the line above, which then belongs to it.
    Its kind is "project" under a projects heading, "intern" when its title or heading says so, else "job".
    """
    today = today or date.today()
    now = today.year * 12 + today.month
    counted = _work_sections(sections)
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
        elif _role_dates(raw, section, counted):
            title = _SINCE.sub(" ", _RANGE.sub(" ", line)).strip(" ,|()[]-–—·:")
            if not title and seen and not _heading(lines[seen[-1]]):
                title = _clean(lines[seen[-1]])
                if in_role and roles[-1].end_line == seen[-1] != roles[-1].line:
                    roles[-1].end_line = seen[-2]
            spans = _date_spans(line, today)
            title = title or line
            kind = "project" if section == "projects" else "intern" if INTERN.search(f"{title} {heading}") else "job"
            start = min((s for s, _ in spans), default=None)
            end = min(now, max(e for _, e in spans)) if spans else None
            roles.append(Role(index, title, index, start, end, kind))
            in_role = True
        elif in_role:
            roles[-1].end_line = index
        seen.append(index)
    return roles


def parse_resume(resume_text: str, today: date | None = None) -> ParsedResume:
    first_line: dict[str, int] = {}  # unit -> line it first appears on; a repeated line keeps its first position
    for index, raw in enumerate(resume_text.splitlines()):
        line = _clean(raw)
        if not line:
            continue
        parts = _SENTENCE_END.split(line) if len(line) > LONG_LINE_CHARS else [line]
        for part in parts:
            if len(part.strip()) > 2:
                first_line.setdefault(part.strip(), index)
    units = list(first_line)
    dated = [u for u in units if _dated(u)]
    profile = " ".join([*units[:3], *dated[:4]])
    degree_units = [u for u in units if _DEGREE.search(u)]
    lines = resume_text.splitlines()
    sections = resume_sections(lines)
    headings = [index for index, line in enumerate(lines) if _heading(line)]
    return ParsedResume(
        resume_text,
        units,
        list(first_line.values()),
        profile,
        _experience_years(lines, sections, today or date.today()),
        degree_units,
        unit_sections=[sections[index] for index in first_line.values()],
        roles=_roles(lines, sections, today),
        skills_lines=[
            index
            for index, (line, section) in enumerate(zip(lines, sections, strict=True))
            if section == "skills" and line.strip() and index not in headings
        ],
        heading_lines=headings,
    )
