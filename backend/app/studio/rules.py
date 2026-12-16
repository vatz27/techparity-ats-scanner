"""Rule-based resume writing help, used whenever Claude is not configured or unavailable (ported from Profiletemplate).

It never invents facts or numbers: anything only the person knows becomes a [placeholder] they fill in.
"""

import copy
import re

from app.engine.scan import find_terms
from app.engine.semantic.dates import find_ranges, month_first
from app.engine.semantic.languages import heading_section, is_english, names_a_title
from app.engine.techkb import TERMS
from app.studio.catalog import SKILL_DICT, infer_level, match_roles, years_experience
from app.studio.readiness import LABEL_LINE, PLACEHOLDER, achievement_lines, dicts, is_strong, typo_fix
from app.studio.text import lines_of, plain

VERB_SWAPS = [
    (r"^worked on\s+", "Engineered "),
    (r"^responsible for\s+(a\s+|the\s+)?", "Led "),
    (r"^helped (with|to)?\s*", "Drove "),
    (r"^made\s+", "Built "),
    (r"^did\s+", "Delivered "),
    (r"^handled\s+", "Managed "),
    (r"^was part of\s+", "Contributed to "),
    (r"^involved in\s+", "Spearheaded "),
    (r"^worked with\s+", "Partnered with "),
    (r"^in charge of\s+", "Owned "),
    (r"^tasked with\s+", "Delivered "),
    (r"^participated in\s+", "Contributed to "),
    (r"^assisted (in|with)?\s*", "Supported "),
]
WORD = re.compile(r"\b[A-Za-z']+\b")
# One-word product and technology names (Kubernetes, Jenkins, AWS). A line that starts with one keeps its capital when a
# verb is added in front ("Automated Jenkins pipelines", not "Automated jenkins pipelines").
PROPER_WORDS = {
    name.lower()
    for name in [*SKILL_DICT, *(t.name for t in TERMS), *(a for t in TERMS for a in t.aliases)]
    if " " not in name
}


def lower_first(text: str) -> str:
    """Lower-case the first letter for a mid-sentence position, unless the first word is a name or an acronym."""
    first = text.split()[0] if text.split() else ""
    word = first.strip(".,;:()")
    if word.lower() in PROPER_WORDS or any(c.isupper() for c in word[1:]):
        return text
    return text[0].lower() + text[1:]


# Past-tense verbs that don't end in "-ed". A line that already starts with one keeps it instead of gaining a second
# verb in front ("Delivered ran containers ...").
IRREGULAR_PAST = {
    "ran",
    "built",
    "led",
    "wrote",
    "drove",
    "won",
    "grew",
    "cut",
    "set",
    "kept",
    "took",
    "gave",
    "brought",
    "sold",
    "taught",
    "oversaw",
    "spoke",
    "began",
    "rebuilt",
    "rewrote",
    "held",
    "met",
    "found",
    "made",
    "spun",
    "shot",
    "drew",
    "chose",
    "fought",
    "sent",
    "spent",
    "split",
    "struck",
    "upheld",
    "withdrew",
    "undertook",
    "overcame",
}
GERUNDS = {
    "developing": "Developed",
    "designing": "Designed",
    "building": "Built",
    "leading": "Led",
    "managing": "Managed",
    "creating": "Created",
    "implementing": "Implemented",
    "maintaining": "Maintained",
    "supporting": "Supported",
    "testing": "Tested",
    "writing": "Wrote",
    "handling": "Managed",
    "coordinating": "Coordinated",
    "migrating": "Migrated",
    "integrating": "Integrated",
    "deploying": "Deployed",
    "automating": "Automated",
    "analyzing": "Analyzed",
    "analysing": "Analysed",
    "configuring": "Configured",
    "delivering": "Delivered",
    "providing": "Provided",
    "architecting": "Architected",
    "administering": "Administered",
    "replacing": "Replaced",
    "modernising": "Modernised",
    "modernizing": "Modernized",
    "upgrading": "Upgraded",
    "planning": "Planned",
    "troubleshooting": "Troubleshot",
    "monitoring": "Monitored",
    "debugging": "Debugged",
    "optimizing": "Optimized",
    "optimising": "Optimised",
    "resolving": "Resolved",
    "performing": "Performed",
    "conducting": "Conducted",
    "documenting": "Documented",
    "reviewing": "Reviewed",
    "mentoring": "Mentored",
    "training": "Trained",
    "running": "Ran",
    "ensuring": "Ensured",
    "collaborating": "Collaborated",
    "setting": "Set",
    "doing": "Performed",
}
PRESENT = {
    "develop": "Developed",
    "design": "Designed",
    "build": "Built",
    "lead": "Led",
    "manage": "Managed",
    "create": "Created",
    "implement": "Implemented",
    "maintain": "Maintained",
    "support": "Supported",
    "test": "Tested",
    "write": "Wrote",
    "coordinate": "Coordinated",
    "migrate": "Migrated",
    "integrate": "Integrated",
    "deploy": "Deployed",
    "automate": "Automated",
    "analyze": "Analyzed",
    "analyse": "Analysed",
    "configure": "Configured",
    "deliver": "Delivered",
    "provide": "Provided",
    "architect": "Architected",
    "administer": "Administered",
    "replace": "Replaced",
    "modernise": "Modernised",
    "modernize": "Modernized",
    "upgrade": "Upgraded",
    "plan": "Planned",
    "own": "Owned",
    "drive": "Drove",
    "mentor": "Mentored",
    "optimise": "Optimised",
    "optimize": "Optimized",
    "streamline": "Streamlined",
}
PRESENT_AND = {
    "deliver": "delivered",
    "develop": "developed",
    "design": "designed",
    "build": "built",
    "implement": "implemented",
    "maintain": "maintained",
    "support": "supported",
    "deploy": "deployed",
    "integrate": "integrated",
    "test": "tested",
    "manage": "managed",
    "lead": "led",
    "migrate": "migrated",
    "automate": "automated",
    "own": "owned",
}
FILLERS = [
    (r"\bvarious\s+", ""),
    (r"\bsuccessfully\s+", ""),
    (r"\bin order to\b", "to"),
    (r"\butili[sz]ed\b", "used"),
    (r"\butili[sz]ing\b", "using"),
    (r"\ba lot of\b", "many"),
    (r"\s*\betc\.?$", ""),
    (r"\s{2,}", " "),
]
OUTCOME_RE = re.compile(
    r",\s*(improving|reducing|resulting|enabling|increasing|cutting|saving|raising|giving|strengthening|"
    r"growing|keeping)\b|\bto (improve|reduce|enable|increase)\b|\[",
    re.I,
)
TAILS = [
    (r"migrat|moderni|upgrad|refactor|re-?architect", "improving performance by [X%]"),
    (r"automat|pipeline|ci/?cd|devops|deploy", "cutting release time by [X%]"),
    (r"secur|complian|audit|\baccess|\brisk", "closing [N] audit findings"),
    (r"dashboard|report|analytic|insight|\bbi\b", "used by [N] stakeholders"),
    (r"\bteam|mentor|engineers|developers|code review|coach", "for a team of [N]"),
    (r"customer|client|\buser|patient|student", "serving [N] users"),
    (r"\bapi|integrat|service|interface|workflow", "handling [N] requests a day"),
    (r"sales|revenue|\bdeal|account", "growing revenue by [X%]"),
    (r"\bcost|budget|vendor|procure", "saving [amount]"),
]
PREFIXES = [
    (r"\bteam|engineers|developers|members|staff", "Led"),
    (r"dashboard|report", "Built"),
    (r"pipeline|ci/?cd|automation|script", "Automated"),
    (r"\btest|\bqa\b|quality", "Tested"),
    (r"\bapi|service|application|system|platform|\bapp\b|module|portal|feature", "Developed"),
    (r"migration|upgrade", "Drove"),
    (r"design|\bui\b|\bux\b|wireframe", "Designed"),
]
_NO_FIX_KEYS = {"email", "website", "linkedin", "github"}


def fix_typos(text: str) -> str:
    return WORD.sub(lambda m: typo_fix(m.group(0)) or m.group(0), text)


def fix_data(obj):
    """Spelling fixes everywhere except links and email."""
    if isinstance(obj, str):
        return fix_typos(obj)
    if isinstance(obj, list):
        return [fix_data(x) for x in obj]
    if isinstance(obj, dict):
        return {k: (v if k in _NO_FIX_KEYS else fix_data(v)) for k, v in obj.items()}
    return obj


def is_heading(text: str) -> bool:
    """Lines such as 'Client: Standard Chartered | Singapore' are kept as written."""
    text = text.strip()
    words = text.split()
    if not words:
        return False
    if (
        " | " in text
        or text.endswith(":")
        or re.match(r"^(client|project|domain|environment|tech(nologies| stack)?|team size|tools)\s*:", text, re.I)
    ):
        return True
    first = words[0].lower()
    return (
        len(words) <= 6
        and not re.search(r"\d", text)
        and not is_strong(text)
        and not words[0][:1].islower()
        and not first.endswith(("ed", "ing"))
        and first not in PRESENT
        and not any(re.match(p, text, re.I) for p, _ in VERB_SWAPS)
    )


def improve_bullet(bullet: str) -> str:
    """Fixes spelling, removes filler, leads with a strong past-tense verb and, when there is no number, adds an
    outcome with a [placeholder] for the figure (never an invented one). The verbs and endings are English, so a
    bullet in another language stays as written."""
    if not is_english(plain(bullet)):
        return plain(bullet).strip()
    t = tech_case(fix_typos(plain(bullet).strip())).rstrip(".;").strip()
    # Labels under a role ("Client: Acme", "Environment: AWS") stay as written; readiness doesn't count them either.
    if not t or LABEL_LINE.search(t):
        return t
    for pattern, rep in FILLERS:
        t = re.sub(pattern, rep, t, flags=re.I).strip()
    swapped = False
    for pattern, rep in VERB_SWAPS:
        if re.match(pattern, t, re.I):
            t = re.sub(pattern, rep, t, count=1, flags=re.I)
            swapped = True
            break
    words = t.split()
    first = words[0].lower() if words else ""
    if not swapped and first in GERUNDS:
        t = GERUNDS[first] + t[len(first) :]
        # "Troubleshooting incidents and doing root cause analysis": the second verb follows the first.
        t = re.sub(
            r"\band (\w+ing)\b",
            lambda m: "and " + GERUNDS[m.group(1).lower()].lower() if m.group(1).lower() in GERUNDS else m.group(0),
            t,
            count=1,
            flags=re.I,
        )
    elif not swapped and first in PRESENT:
        t = PRESENT[first] + t[len(first) :]
        t = re.sub(
            r"\band (" + "|".join(PRESENT_AND) + r")\b",
            lambda m: "and " + PRESENT_AND[m.group(1).lower()],
            t,
            count=1,
            flags=re.I,
        )
    elif not swapped and first.endswith("ed"):
        t = t[0].upper() + t[1:]
    if not t:
        return t
    opener = t.split()[0].lower() if t.split() else ""
    already_a_verb = opener in IRREGULAR_PAST or opener.endswith("ed")
    if not is_strong(t) and not already_a_verb and not re.match(r"^(Partnered|Supported|Contributed)\b", t):
        verb = next((v for p, v in PREFIXES if re.search(p, t, re.I)), "Delivered")
        t = f"{verb} {lower_first(t)}"
    t = re.sub(r"^Led (team|group)\b", r"Led a \1", t)
    t = t[0].upper() + t[1:]
    if not re.search(r"\d", t) and not PLACEHOLDER.search(t) and len(t.split()) < 40:
        if OUTCOME_RE.search(t):
            # The outcome is there ("…, improving reliability") without its size: ask for the figure.
            t += " by [X%]"
        else:
            t += ", " + next((v for p, v in TAILS if re.search(p, t, re.I)), "improving [metric] by [X%]")
    return t


SUMMARY_MIN, SUMMARY_MAX = 35, 110
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\[])")


def _and_list(items: list[str]) -> str:
    items = [i for i in items if i]
    return ", ".join(items[:-1]) + (" and " if len(items) > 1 else "") + items[-1] if items else ""


# Technologies typed all in lower case, as their makers write them. Only names that aren't also everyday words.
_TECH_NAMES = (
    "Jenkins",
    "Kubernetes",
    "Docker",
    "Terraform",
    "Ansible",
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "AWS",
    "Azure",
    "GCP",
    "SQL",
    "MySQL",
    "PostgreSQL",
    "MongoDB",
    "Redis",
    "Kafka",
    "RabbitMQ",
    "GitHub",
    "GitLab",
    "Linux",
    "Angular",
    "Django",
    "Laravel",
    "GraphQL",
    "Grafana",
    "Prometheus",
    "Elasticsearch",
    "Hadoop",
    "Tableau",
    "Jira",
    "Selenium",
    "Postman",
    "Figma",
    "HTML",
    "CSS",
    "API",
    "APIs",
    "JSON",
    "XML",
    "UI",
    "UX",
    "CI",
    "CD",
    "SAP",
    "ETL",
)
_TECH_CASE = {n.lower(): n for n in _TECH_NAMES}
_LOWER_WORD = re.compile(r"(?<![\w@./-])[a-z]{2,14}(?![\w@-]|\.\w)")


def tech_case(text: str) -> str:
    """ "using jenkins and aws" -> "using Jenkins and AWS"."""
    return _LOWER_WORD.sub(lambda m: _TECH_CASE.get(m.group(0), m.group(0)), text)


def _polish(text: str) -> str:
    t = tech_case(fix_typos(plain(text).strip()))
    for pattern, rep in FILLERS:
        t = re.sub(pattern, rep, t, flags=re.I)
    return re.sub(r"\s{2,}", " ", t).strip()


def _condense(text: str, limit: int = 95) -> str:
    """A long summary cut to whole sentences that fit `limit` words, in the person's own words."""
    out: list[str] = []
    for sentence in dict.fromkeys(_SENTENCE.split(_polish(text))):
        if out and len(" ".join([*out, sentence]).split()) > limit:
            break
        out.append(sentence)
    joined = " ".join(out)
    if len(joined.split()) > limit:  # one very long sentence: cut at a word and close it
        joined = " ".join(joined.split()[:limit]).rstrip(",;:") + "."
    return joined


def _written_summary(data: dict) -> str:
    """One professional paragraph from the resume's own facts; unknown figures become [placeholders]."""
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    exp = dicts(data.get("experience"))
    level = infer_level(data)
    first_role = plain(exp[0].get("role")).strip() if exp else ""
    headline = re.split(r"\s+(?:at|@)\s+|\s+\|\s+", plain(personal.get("headline")).strip())[0]
    title = headline or first_role or "Professional"
    skills = lines_of(data.get("skills"))[:5]
    skills_text = _and_list(skills) or "[core skills]"
    companies = list(dict.fromkeys(c for c in (plain(e.get("company")).strip() for e in exp) if c))[:2]
    if level == "Fresher":
        edu = dicts(data.get("education"))
        degree = plain(edu[0].get("degree")).strip() if edu else ""
        school = plain(edu[0].get("school")).strip() if edu else ""
        projects = [n for n in (plain(x.get("name")).strip() for x in dicts(data.get("projects"))) if n][:2]
        parts = [
            f"{title} with a {degree or '[degree]'}{f' from {school}' if school else ''} and hands-on experience "
            f"in {skills_text}."
        ]
        if projects:
            parts.append(f"Built projects such as {_and_list(projects)}, taking them from idea to a working result.")
        parts.append(
            "A quick learner with strong fundamentals and clear communication, eager to contribute to a "
            "collaborative team from day one."
        )
        return " ".join(parts)
    yrs = years_experience(data)
    field = _FIELD.search(plain(data.get("summary")))
    parts = [
        f"{title} with {f'{yrs}+' if yrs else '[N]'} years of experience"
        + (f" in {field.group(1).lower()}" if field else "")
        + (f" {'across' if len(companies) > 1 else 'at'} {_and_list(companies)}" if companies else "")
        + f", specialising in {skills_text}."
    ]
    wins = _best_work(exp)
    parts += wins
    current = next((x for x in dicts(data.get("projects")) if x.get("current") and plain(x.get("name")).strip()), None)
    if current:
        client = plain(current.get("org")).strip()
        parts.append(f"Currently working on {plain(current['name']).strip()}{f' for {client}' if client else ''}.")
    edu = next((e for e in dicts(data.get("education")) if plain(e.get("degree")).strip()), None)
    if edu and len(" ".join(parts).split()) < SUMMARY_MIN:
        school = plain(edu.get("school")).strip()
        parts.append(f"Qualified with {plain(edu['degree']).strip()}{f' from {school}' if school else ''}.")
    more = lines_of(data.get("skills"))[5:8]
    if more and len(" ".join(parts).split()) < SUMMARY_MIN:
        parts.insert(1, f"Also experienced with {_and_list(more)}.")
    if not wins or len(" ".join(parts).split()) < SUMMARY_MIN:
        parts.append("Key result: [your strongest achievement, with a number].")
    return " ".join(parts)


_FIELD = re.compile(
    r"\b(?:in|within|across|for) (?:the )?(banking(?: and (?:financial services|insurance))?|financial services"
    r"|payments|insurance|healthcare|retail|e-?commerce|telecom|logistics|manufacturing|education|fintech|automotive|energy"
    r"|travel|real estate|media)\b",
    re.I,
)


def _best_work(exp: list[dict]) -> list[str]:
    """The one or two strongest achievements, as sentences: a percentage or money outcome first, then a count."""
    lines = [b for e in exp for b in achievement_lines(e)]
    money = re.compile(r"%|₹|\$|\b(crore|lakh|million|cost|revenue|saving)", re.I)
    ranked = sorted((b for b in lines if re.search(r"\d", b)), key=lambda b: not money.search(b))
    polished = (improve_bullet(b).rstrip(".") for b in ranked)
    short = [b for b in dict.fromkeys(polished) if len(b.split()) <= 30 and not PLACEHOLDER.search(b)]
    if len(short) > 1 and len(f"{short[0]} {short[1]}".split()) <= 30 and " and " not in short[0]:
        return [f"{short[0]} and {lower_first(short[1])}."]
    return [f"{b}." for b in short[:2]]


def improve_summary(data: dict) -> str:
    """A summary of 35–110 words: one that already fits is the person's own words, tidied; a long one is condensed;
    a short or missing one is written from the resume's facts. It writes English only, so a resume in another
    language keeps its own.
    """
    current = plain(data.get("summary")).strip()
    if not is_english(_resume_prose(data)):
        return current
    if SUMMARY_MIN <= len(current.split()) <= SUMMARY_MAX:
        return _polish(current)
    if len(current.split()) > SUMMARY_MAX:
        condensed = _condense(current)
        if len(condensed.split()) >= SUMMARY_MIN:
            return condensed
    return _written_summary(data)


def _resume_prose(data: dict) -> str:
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    parts = [plain(personal.get("headline")), plain(data.get("summary"))]
    for e in dicts(data.get("experience")):
        parts += [plain(e.get("role")), *lines_of(e.get("bullets"))]
    for x in dicts(data.get("projects")):
        parts += [plain(x.get("name")), plain(x.get("desc")), *lines_of(x.get("responsibilities"))]
        parts += lines_of(x.get("skills"))
    parts += [plain(c.get("name")) for c in dicts(data.get("certifications"))]
    parts += lines_of(data.get("achievements"))
    return "\n".join(p for p in parts if p)


def mentioned_skills(data: dict) -> list[str]:
    """Technologies the resume names in its bullets, projects and certifications but doesn't list as skills."""
    have = lines_of(data.get("skills"))
    have_ids = set(find_terms("\n".join(have)))
    have_lower = {s.lower() for s in have}
    found = [hit.term.name for term_id, hit in find_terms(_resume_prose(data)).items() if term_id not in have_ids]
    return [n for n in dict.fromkeys(found) if n.lower() not in have_lower]


MIN_ROLE_SKILLS = 3


def suggest_skills(data: dict) -> list[str]:
    """Skills the resume already shows but doesn't list first, then skills common to the roles it clearly matches: three
    or more skills in common, and a second role only when it fits nearly as well (a Java developer isn't asked for
    C#)."""
    have_lower = {s.lower() for s in lines_of(data.get("skills"))}
    out: list[str] = []

    def add(name: str) -> None:
        if name.lower() not in have_lower and name.lower() not in {o.lower() for o in out}:
            out.append(name)

    for name in mentioned_skills(data):
        add(name)
    roles = match_roles(data, top=2)
    for role in roles:
        if len(role["matched"]) >= MIN_ROLE_SKILLS and role["pct"] >= 0.8 * roles[0]["pct"]:
            for skill in role["missing"]:
                add(skill)
    return out[:12]


def fix_all(data: dict) -> dict:
    """Spelling fixes everywhere, then every experience bullet improved."""
    fixed = fix_data(copy.deepcopy(data))
    for e in dicts(fixed.get("experience")):
        e["bullets"] = [improve_bullet(b) for b in lines_of(e.get("bullets"))]
    return fixed


def cover_letter(data: dict, company: str, role: str) -> str:
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    co = company or "[Company]"
    roles = match_roles(data, 1)
    role = role or (roles[0]["title"] if roles else "[Role]")
    yrs = years_experience(data)
    wins = [b for e in dicts(data.get("experience")) for b in lines_of(e.get("bullets")) if re.search(r"\d", b)][:3]
    skills = ", ".join(lines_of(data.get("skills"))[:3]) or "[key skills]"
    headline = plain(personal.get("headline")).strip() or "professional"
    body = [
        "Dear Hiring Manager,",
        "",
        f"I'm excited to apply for the {role} position at {co}. As a {headline}"
        + (f" with {yrs}+ years of experience" if yrs else "")
        + f" in {skills}, I focus on work that shows measurable results:",
        "",
        *[f"• {improve_bullet(w)}" for w in wins],
        *([] if wins else ["• [Your strongest achievement, with a number]"]),
        "",
        f"I would welcome the chance to bring the same ownership and impact to {co}. "
        "Thank you for your time and consideration.",
        "",
        "Sincerely,",
        plain(personal.get("name")).strip() or "[Your name]",
        " · ".join(x for x in (plain(personal.get("email")).strip(), plain(personal.get("phone")).strip()) if x),
    ]
    return "\n".join(body).rstrip()


# ---------------------------------------------------------------- resume text -> structured data
SECTION_RE = {
    "summary": r"((professional|career|profile|executive|experience)\s+)?summary|((professional|career)\s+)?profile"
    r"|about( me)?|(career\s+)?objective|summary of qualifications",
    "experience": r"((work|professional|employment|career|industry|relevant)\s+)?experience( details)?"
    r"|employment( history| details)?|work history|career history|internships?",
    "education": r"education(al)?( details| background| qualifications?)?|academics?"
    r"|(academic|educational) (qualifications?|background|details|profile)|qualifications?|scholastic profile",
    "skills": r"((technical|key|core|top|it|professional|software)\s+)?skills( set| summary)?|skill ?set"
    r"|(core )?competencies|technologies|tech stack|technical (expertise|proficiency|summary)|areas of expertise"
    r"|tools( (and|&) technologies)?",
    "projects": r"((key|academic|personal|major|notable|selected|professional|client|other|side|college|mini|live"
    r"|significant|current|present|ongoing|recent|latest|previous|past)\s+)?"
    r"projects?( details| undertaken| handled| experience| summary| profile| work)?",
    "certifications": r"certifications?( (and|&) (trainings?|courses))?|licenses?( (and|&) certifications?)?|courses"
    r"|trainings?( (and|&) certifications?)?",
    "languages": r"languages( known)?",
    "achievements": r"achievements|awards( (and|&) (achievements|recognitions?))?|honou?rs( (and|&) awards)?"
    r"|accomplishments|recognitions?",
    # Read for contact details only, so they don't run into the section above them.
    "other": r"personal (details|information|profile|data)|declaration|hobbies|interests|strengths|references"
    r"|(extra|co)[- ]?curricular( activities)?|contact( details| information| info)?",
}


# "AI PROJECTS", "Internship Experience": any short qualifier before a section's name.
_QUALIFIED = re.compile(r"(?:[\w./+-]+ ){1,3}(?P<name>projects|experience|skills|certifications)")


def _qualified_section(line: str) -> str | None:
    """The section of a heading like "AI PROJECTS", in a line written as one: no bullet, all words capitalised."""
    line = line.strip()
    m = _QUALIFIED.fullmatch(line.lower().rstrip(": "))
    if not m or _LIST_MARK.match(line) or not all(w[0].isupper() or w[0].isdigit() for w in line.split()):
        return None
    return None if names_a_title(line) else m["name"]


def _joined_sections(line: str) -> list[str]:
    """The sections a shared heading opens: "ACHIEVEMENTS & LANGUAGES" -> ["achievements", "languages"]."""
    if len(line) > 60 or _LIST_MARK.match(line.strip()):
        return []
    parts = [re.sub(r"^\W+|\W+$", "", x).lower() for x in re.split(r"\s*(?:&|/|,|\+|\band\b)\s*", line, flags=re.I)]
    keys = [next((k for k, pat in SECTION_RE.items() if re.fullmatch(pat, x)), "") for x in parts]
    return keys if len(keys) > 1 and all(keys) else []


_LANGUAGE = re.compile(
    r"\b(?:english|hindi|tamil|telugu|kannada|malayalam|marathi|bengali|gujarati|punjabi|urdu|odia|sanskrit|arabic|french"
    r"|german|spanish|portuguese|italian|dutch|russian|polish|turkish|japanese|chinese|mandarin|cantonese|korean|malay"
    r"|indonesian|bahasa|thai|vietnamese|tagalog|filipino|swedish|danish|norwegian|finnish|greek|hebrew|persian|farsi"
    r"|swahili|sinhala|nepali|ukrainian|czech|romanian|hungarian)\b",
    re.I,
)


def _section_for(line: str, keys: list[str]) -> str:
    """Which of a shared heading's sections a line under it belongs to."""
    items = [x for x in re.split(r"[,;|•·]", _LIST_MARK.sub("", line)) if x.strip()]
    if "languages" in keys and items and all(_LANGUAGE.search(x) and len(x.split()) <= 5 for x in items):
        return "languages"
    if "certifications" in keys and re.search(r"\bcertifi", line, re.I):
        return "certifications"
    return next((k for k in keys if k != "languages"), keys[0])


def _section_of(line: str) -> str | None:
    """The section a heading line opens ("WORK EXPERIENCE", "// Projects", "— SKILLS —", "Key Projects:",
    "Berufserfahrung"), or None."""
    s = re.sub(r"^\W+|\W+$", "", line.strip().lower())
    s = re.sub(r"(?<=\b\w) (?=\w\b)", "", s)  # letter-spaced "E X P E R I E N C E"
    s = re.sub(r"\s+", " ", s)
    return next((k for k, pat in SECTION_RE.items() if re.fullmatch(pat, s)), None) or (
        None if _LIST_MARK.match(line.strip()) else heading_section(line) or _qualified_section(line)
    )


def _ym(year: int, month: int | None) -> str:
    return f"{year}-{month:02d}" if month else str(year)


def find_range(line: str, us_order: bool = False) -> tuple[str, str, bool, tuple[int, int]] | None:
    """A job date range in a line: (start, end, is_current, span). An open start ("seit 2021") counts only when it
    opens the line or follows a separator: "Based in Pune since 2004" is not a job's dates."""
    for found in find_ranges(line, us_order=us_order):
        if found.since and line[: found.span[0]].strip() and not re.search(r"[|,(·–—-]\s*$", line[: found.span[0]]):
            continue
        end = "" if found.current else _ym(found.end_year, found.end_month)
        return _ym(found.start_year, found.start_month), end, found.current, found.span
    return None


PHONE_RE = re.compile(r"\+?\d[\d\s\-()]{8,}\d")
_YEAR = re.compile(r"(?:19|20)\d{2}")


def find_phone(text: str) -> str:
    """The first phone-number-like run that isn't a date range ("2016 - 2020"): one with at most half its digits in
    4-digit years."""
    for m in PHONE_RE.finditer(text):
        groups = re.findall(r"\d+", m.group(0))
        years = sum(len(g) for g in groups if _YEAR.fullmatch(g))
        if 2 * years < sum(len(g) for g in groups):
            return m.group(0).strip()
    return ""


_LIST_MARK = re.compile(r"^[•\-*▪●◦·▹►➢✓✔❖◆■□]\s*")
# Words that make a heading part a company or a place. Job title words (names_a_title) win over company words
# ("Systems Engineer"), unless the part ends in a legal suffix ("Engineers India Limited").
_LEGAL_SUFFIX = r"ltd|limited|pvt|private limited|inc|llc|llp|corp|corporation|gmbh|plc|pte|co"
_COMPANY_WORD = re.compile(
    rf"\b({_LEGAL_SUFFIX}|company|technologies|technology|solutions|services|systems|consultancy|consulting|labs?"
    r"|software|infotech|infosystems|bank|group|global|international|industries|enterprises|ventures|networks"
    r"|digital|analytics|university|college|institute|hospital|foundation|studios?|partners|associates|holdings"
    r"|capital|media|logistics|pharmaceuticals|motors|telecom|healthcare)\b\.?",
    re.I,
)
_PLACE = re.compile(
    r"bangalore|bengaluru|chennai|hyderabad|pune|mumbai|delhi|noida|gurgaon|gurugram|kolkata|ahmedabad|kochi|cochin|"
    r"coimbatore|trivandrum|thiruvananthapuram|mysore|mysuru|jaipur|chandigarh|indore|bhubaneswar|nagpur|vizag|"
    r"visakhapatnam|madurai|trichy|tiruchirappalli|lucknow|mangalore|mangaluru|vadodara|surat|thane|hosur|salem|"
    r"puducherry|pondicherry|vijayawada|warangal|bhopal|patna|ranchi|guwahati|goa|remote|hybrid|onsite|india|usa|uk|uae|singapore|dubai|"
    r"canada|australia|germany|netherlands|ireland|london|toronto|sydney|karnataka|kerala|telangana|maharashtra|"
    r"gujarat|rajasthan|haryana|punjab|odisha|bihar|new delhi|navi mumbai|tamil nadu|andhra pradesh|west bengal|"
    r"uttar pradesh|madhya pradesh|united states|united kingdom|new york|san francisco",
    re.I,
)
# "Portland, OR", "São Paulo, SP".
_US_PLACE = re.compile(
    r"(?<!\w)[A-ZÀ-ÖØ-Þ][^\W\d_]{1,30}\.?(?: [A-ZÀ-ÖØ-Þ][^\W\d_]{1,30}\.?){0,4},\s{0,3}[A-Z]{2}(?!\w)"
)
_NOT_A_STATE = re.compile(r",\s*(?:AI|ML|UI|UX|QA|BI|HR)$")  # "LLM Apps, AI"
_NOTE = re.compile(r"\s*\([^()]*\)\s*$")  # "Puducherry, India (open to relocate)"
_PIN = re.compile(r"[\s,\-–]*\b\d{5,6}\b\s*$")


def _is_place(text: str) -> bool:
    """A place on its own: "Chennai", "Bengaluru, India", "Portland, OR", "Remote"."""
    text = _PIN.sub("", text).strip(" ,.")
    if _US_PLACE.fullmatch(text) and not _NOT_A_STATE.search(text):
        return True
    parts = [p.strip().lower() for p in text.split(",")]
    return bool(text) and all(_PLACE.fullmatch(p) for p in parts)


def _looks_like_location(text: str) -> bool:
    """A contact-line place, more lenient than _is_place: "Hosur, Tamil Nadu" (one part known, the rest short names)."""
    text = _PIN.sub("", text).strip(" ,.")
    if not text or len(text) > 50 or re.search(r"\d|@|https?:|www\.|\.com|linkedin|github", text, re.I):
        return False
    if _is_place(text):
        return True
    parts = [p.strip() for p in text.split(",")]
    return (
        len(parts) > 1
        and any(_PLACE.fullmatch(p) for p in parts)
        and all(p and len(p.split()) <= 3 and p[0].isupper() for p in parts)
        and not names_a_title(text)
    )


# Words that open a bullet rather than a heading, though they end in "-ed".
_NOT_VERBS = {"united", "advanced", "embedded"}


def _verb_start(line: str) -> bool:
    first = (line.split() or [""])[0].lower().strip(".,:;()")
    if first in _NOT_VERBS:
        return False
    if (len(first) > 3 and first.endswith("ed")) or first in IRREGULAR_PAST:
        return True
    # "Test Engineer", "Lead Developer": a present-tense word opening a job title is not a bullet's verb.
    return (first in GERUNDS or first in PRESENT) and not names_a_title(line)


def _header_like(line: str) -> bool:
    """A short heading line: not a bullet, not a sentence or its carry-over, not a "Label: value" line."""
    if not line or _LIST_MARK.match(line) or line[0].islower() or line.endswith((".", ",", ";", ":")):
        return False
    return len(line.split()) <= 12 and len(line) <= 100 and not _verb_start(line) and _label(line) is None


def _entity_like(line: str) -> bool:
    """A heading line that names a title, a company or a place, so it can sit above another heading line."""
    return any(
        names_a_title(p) or _COMPANY_WORD.search(p) or _is_place(p) or (p.isupper() and len(p) > 1)
        for p in _parts(line)
    )


_SPLIT = re.compile(r"\s+(?:at|@)\s+|\s*[|·•]\s*|\s+[–—-]\s+|\t|\s{3,}", re.I)


def _unbracket(text: str) -> str:
    """Text without brackets around all of it or left half open; "SDE-1 (Software Engineer)" keeps its own."""
    text = text.strip(" ,:;")
    if text.count("(") != text.count(")") or text.count("[") != text.count("]"):
        return re.sub(r"\s{2,}", " ", re.sub(r"[()\[\]]", " ", text)).strip(" ,:;")
    while re.fullmatch(r"\([^()]*\)|\[[^\[\]]*\]", text):
        text = text[1:-1].strip(" ,:;")
    return text


def _place_out(m: re.Match) -> str:
    return f" | {m[1]}" if _is_place(m[1]) else m[0]


def _parts(text: str) -> list[str]:
    """A heading split into its pieces: "Software Engineer, Paytm, Noida" -> ["Software Engineer", "Paytm", "Noida"].
    A place keeps its commas ("Bengaluru, India") and a legal suffix stays on its company ("Acme, Inc.")."""
    out: list[str] = []
    for seg in _SPLIT.split(re.sub(r"\(([^()]+)\)", _place_out, text)):  # "Acme (Chennai)"
        seg = _unbracket(seg)
        if not seg:
            continue
        if _is_place(seg):
            out.append(seg)
            continue
        for piece in re.split(r"[,、،](?![^()]*\))", seg):
            piece = _unbracket(piece)
            if not piece:
                continue
            if out and re.fullmatch(rf"(?:{_LEGAL_SUFFIX})\.?", piece, re.I):
                out[-1] += ", " + piece
            else:
                out.append(piece)
    return out


def _head_fields(texts: list[str]) -> dict:
    """Role, company and location from a role's heading lines, in any order: "Company | Role", "Role at Company",
    "COMPANY" over "Role", "Role, Company, City". With no title or company words the order is "Role, Company"."""
    parts = [p for t in texts for p in _parts(t)]
    places = [p for p in parts if _is_place(p)]
    rest = [p for p in parts if not _is_place(p)]
    legal = re.compile(rf"\b(?:{_LEGAL_SUFFIX})\b\.?\s*$", re.I)
    role_i = next((i for i, p in enumerate(rest) if names_a_title(p) and not legal.search(p)), None)
    comp_i = next(
        (i for i, p in enumerate(rest) if i != role_i and (_COMPANY_WORD.search(p) or (p.isupper() and len(p) > 1))),
        None,
    )
    if role_i is None and comp_i is None:
        role_i, comp_i = (0, 1) if rest else (None, None)
    elif role_i is None:
        role_i = next((i for i in range(len(rest)) if i != comp_i), None)
    elif comp_i is None:
        comp_i = next((i for i in range(len(rest)) if i != role_i), None)
    role = rest[role_i] if role_i is not None and role_i < len(rest) else ""
    company = [rest[comp_i]] if comp_i is not None and comp_i < len(rest) else []
    company += [p for i, p in enumerate(rest) if i not in (role_i, comp_i)]
    return {"role": role, "company": ", ".join(company), "location": ", ".join(places)}


def _is_date_line(line: str) -> bool:
    """A line holding only a date range: "2016 - 2020", "(Jan 2019 – Present)"."""
    found = None if _LIST_MARK.match(line) else find_range(line)
    if not found:
        return False
    a, b = found[3]
    return not re.sub(r"[\s()\[\]|,:–-]", "", line[:a] + line[b:])


def _new_role(role: str, company: str = "", start: str = "", end: str = "", current: bool = False) -> dict:
    return {
        "role": role,
        "company": company,
        "location": "",
        "start": start,
        "end": end,
        "current": current,
        "bullets": [],
    }


def _new_project(name: str = "") -> dict:
    return {
        "name": name,
        "org": "",
        "link": "",
        "role": "",
        "start": "",
        "end": "",
        "current": False,
        "desc": "",
        "responsibilities": [],
        "skills": [],
    }


# "Label: value" lines in project and job blocks, by the field they fill.
_LABELS = {
    "name": r"((current|present|ongoing|recent|latest|previous) )?project( name| title)?|title",
    "org": r"(end )?client( name)?|customer|organi[sz]ation|company( name)?|employer",
    "role": r"role|designation|position",
    "dates": r"duration|period|dates?|tenure|timeline",
    "skills": r"technolog(y|ies)( used)?|environment|tech( stack)?|tools( used)?|skills( used)?|platforms?|software"
    r"|frameworks?",
    "desc": r"(project )?(description|summary|overview|details)|about|objective",
    "note": r"domain|team size|location|place|city",
    "link": r"link|url|github|demo|website",
    "duties": r"(roles? (and|&) )?responsibilities|(key )?contributions?",
}
_LABEL_RE = {
    kind: re.compile(rf"^(?P<label>{pat})(?:\s*#?\s*\d+)?(?:\s*:\s*|\s+[-–]\s+)(?P<value>.*)$", re.I)
    for kind, pat in _LABELS.items()
}


def _label(line: str) -> tuple[str, str, str] | None:
    """(kind, label, value) of a "Client: Acme" / "Project #1: Billing" / "Roles & Responsibilities:" line."""
    text = _LIST_MARK.sub("", line).strip()
    for kind, rx in _LABEL_RE.items():
        if m := rx.match(text):
            return kind, m["label"].lower(), m["value"].strip()
    if re.fullmatch(_LABELS["duties"], text, re.I):
        return "duties", text.lower(), ""
    return None


def _dates_into(entry: dict, text: str, us_order: bool = False) -> bool:
    found = find_range(text, us_order)
    if found and not entry["start"]:
        entry.update({"start": found[0], "end": found[1], "current": found[2]})
    return bool(found)


def _add_desc(p: dict, text: str) -> None:
    p["desc"] = (p["desc"] + " " + text).strip()


_SKILL_NAMES = {s.lower() for s in SKILL_DICT}


def _org_like(text: str) -> bool:
    """A client or organisation name: "Walmart Labs", "Acme Corp", "HDFC Bank", not "real-time chat"."""
    words = text.split()
    if not words or len(words) > 6 or text.lower() in _SKILL_NAMES:
        return False
    small = {"&", "of", "and", "the", "for", "de"}
    return bool(_COMPANY_WORD.search(text)) or all(w[0].isupper() or w in small for w in words)


def _field_into(p: dict, kind: str, label: str, value: str) -> None:
    """One labelled value into a project. Extra " | " pieces after the value are read on their own."""
    value, *more = [s.strip() for s in re.split(r"\s+\|\s+", value)] or [""]
    if kind == "name":
        p["name"] = p["name"] or value[:80]
    elif kind in ("org", "role", "link"):
        p[kind] = p[kind] or value
    elif kind == "dates":
        _dates_into(p, value)
    elif kind == "skills":
        p["skills"] += [s.strip().rstrip(".") for s in re.split(r"[,;]", value) if s.strip(" .")]
    elif kind == "desc":
        _add_desc(p, value)
    elif kind == "duties":
        if value:
            p["responsibilities"].append(value)
    elif value:  # domain, team size: kept as written
        _add_desc(p, f"{label.capitalize()}: {value}")
    for seg in more:
        _piece_into(p, seg)


def _piece_into(p: dict, seg: str) -> None:
    """An unlabelled piece of a project heading: its dates, link, role, technologies, organisation or a description."""
    seg = seg.strip(" ()[],")
    if not seg:
        return
    if lab := _label(seg):
        _field_into(p, *lab)
    elif _dates_into(p, seg):
        return
    elif " " not in seg and re.search(r"https?://|www\.|\w\.(com|io|dev|app|org|net|in|ai)\b", seg, re.I):
        p["link"] = p["link"] or seg
    elif not p["role"] and len(seg.split()) <= 5 and names_a_title(seg) and not _COMPANY_WORD.search(seg):
        p["role"] = seg
    elif ("," in seg and all(len(x.split()) <= 3 for x in seg.split(","))) or seg.lower() in _SKILL_NAMES:
        p["skills"] += [s.strip() for s in seg.split(",") if s.strip()]
    elif not p["org"] and _org_like(seg):
        p["org"] = seg
    else:
        _add_desc(p, seg)


def _title_into(p: dict, text: str) -> None:
    """A project heading: "Billing Portal", "Billing Portal | Client: Acme", "Billing Portal — Acme Corp (2020 - 2021)",
    "Billing Portal: a web app for invoices"."""
    if found := find_range(text):
        _dates_into(p, text)
        a, b = found[3]
        text = re.sub(r"\(\s*\)|\[\s*\]", "", text[:a] + text[b:]).strip(" ,|–-")
    for m in re.finditer(r"\(([^()]{3,80})\)", text):  # "Billing Portal (Client: Acme)"
        if lab := _label(m.group(1)):
            _field_into(p, *lab)
            text = text.replace(m.group(0), " ").strip(" ,|–-")
    head, *more = [s for s in re.split(r"\s+[|•·]\s+|\s+[–—-]\s+", text) if s.strip(" ,")] or [""]
    if (m := re.match(r"^([^:]{2,60}?):\s+(.+)$", head)) and len(m.group(1).split()) <= 6:
        head = m.group(1)
        _add_desc(p, m.group(2))
    p["name"] = p["name"] or re.sub(r"^\d{1,2}[.)]\s+", "", head.strip())[:80]  # "1. Billing Portal"
    for seg in more:
        _piece_into(p, seg)


def _has_body(p: dict) -> bool:
    return bool(p["desc"] or p["responsibilities"] or p["skills"] or p["start"])


def _title_like(line: str) -> bool:
    return _header_like(_range_text(line)) or bool(
        re.match(r"^[^:]{2,50}:\s", line) and len(line.split(":")[0].split()) <= 6
    )


def _ends_project(cur: dict, duties: bool, rest: list[str]) -> bool:
    """Whether a heading-like line starts the next project: the current one has a body (and no "Responsibilities:"
    list is open), or the line is followed by a "Client:" / "Technologies:" label, as a project title is."""
    nxt = _label(rest[0]) if rest else None
    opens = nxt is not None and nxt[0] != "name"
    written = bool(cur["desc"] or cur["responsibilities"])  # not just the title line's own pieces
    return (opens and (_has_body(cur) or bool(cur["org"]))) or (written and not duties)


# "SmartGuru (Python, Flutter): AI learning app for school students", a whole project in one list item.
_PROJECT_LINE = re.compile(
    r"^(?P<name>[^\W_][^:()]{1,80}?)\s*(?:\((?P<note>[^()]{2,120})\))?\s*:\s+(?P<text>\S.{19,})$"
)


def _project_line(raw: str) -> re.Match | None:
    line = _LIST_MARK.sub("", raw).strip()
    m = _PROJECT_LINE.match(line)
    return m if m and len(m["name"].split()) <= 8 and not _label(line) and not _verb_start(line) else None


def _one_line_project(m: re.Match) -> dict:
    p = _new_project(m["name"].strip())
    note = m["note"] or ""
    if note and not _dates_into(p, note):
        if any(_named_in(s, note) for s in SKILL_DICT):
            p["skills"] = [s.strip() for s in re.split(r",|\band\b" if "," in note else r"$", note) if s.strip()]
        else:
            p["name"] += f" ({note})"
    text = m["text"].strip()
    _add_desc(p, text[0].upper() + text[1:] if text.split()[0].islower() else text)
    return p


def _parse_projects(lines: list[str], titles: bool = True) -> list[dict]:
    """Projects from their lines: "Project: X" / "Client: Y" / "Duration:" / "Technologies:" labels, bullets as
    responsibilities, and (with titles) a short heading line after a project's body as the next project."""
    projects: list[dict] = []
    duties = False
    # A section that opens with a one-line project lists them all that way, all with bullets or all without.
    one_line = bool(titles and lines and _project_line(lines[0]))
    for i, raw in enumerate(lines):
        marked = bool(_LIST_MARK.match(raw))
        line = _LIST_MARK.sub("", raw).strip()
        if not line:
            continue
        if one_line and marked == bool(_LIST_MARK.match(lines[0])) and (m := _project_line(raw)):
            projects.append(_one_line_project(m))
            duties = False
            continue
        cur = projects[-1] if projects else None
        if lab := _label(line):
            kind, label, value = lab
            if (
                cur is None
                or (kind == "name" and (cur["name"] or cur["responsibilities"]))
                or (kind == "org" and cur["org"])
            ):
                cur = _new_project()
                projects.append(cur)
                duties = False
            if kind == "name":
                _title_into(cur, value)
            else:
                duties = duties or kind == "duties"
                _field_into(cur, kind, label, value)
        elif cur is not None and _is_date_line(line):
            _dates_into(cur, line)
        elif cur is not None and cur["name"] and not _has_body(cur) and not marked and find_range(line):
            # "Freshworks | Apr 2024 - Present" under the project's title
            _dates_into(cur, line)
            for seg in re.split(r"\s+[|•·–—-]\s+", _range_text(line)):
                _piece_into(cur, seg)
        elif (
            not marked
            and titles
            and (cur is None or (_title_like(line) and _ends_project(cur, duties, lines[i + 1 :])))
        ):
            cur = _new_project()
            projects.append(cur)
            duties = False
            _title_into(cur, line)
        elif not marked and cur is not None and not cur["name"] and not _has_body(cur) and _title_like(line):
            _title_into(cur, line)
        else:
            if cur is None:
                cur = _new_project()
                projects.append(cur)
            if line[0].islower() and not marked and cur["responsibilities"]:  # a wrapped line
                cur["responsibilities"][-1] += " " + line
            elif line[0].islower() and not marked and cur["desc"]:
                _add_desc(cur, line)
            elif marked or duties or _verb_start(line) or cur["responsibilities"]:
                cur["responsibilities"].append(line)
            else:
                _add_desc(cur, line)
    return projects


def _names_employer(lines: list[str], j: int, opens: bool) -> bool:
    """A short capitalised line opening a role's heading ("Paytm" over "Senior Engineer"): the first line (opens), or
    the one after the previous role's text, so a line of that role's own heading is never taken."""
    words = lines[j].split()
    above = "" if opens else lines[j - 1]
    opens = opens or bool(_LIST_MARK.match(above)) or above.endswith(".") or len(above.split()) > 6 or _is_place(above)
    return opens and len(words) <= 5 and all(w[0].isupper() or w[0].isdigit() or w in ("&", "of", "and") for w in words)


# "Working as Test Engineer in Zoho from Aug 2020 to till date", "Worked with TCS as Developer from 2016 to 2020".
_JOB_OPEN = r"^(?:(?:i\s+)?(?:am|was|have been)\s+)?(?:currently\s+|presently\s+)?(?:working|worked|employed|served)\s+"
_JOB_SENTENCES = [
    re.compile(_JOB_OPEN + r"as\s+(?:an?\s+|the\s+)?(?P<role>.{3,60}?)\s+(?:at|with)\s+(?P<company>.{2,80})$", re.I),
    re.compile(_JOB_OPEN + r"as\s+(?:an?\s+|the\s+)?(?P<role>.{3,60}?)\s+(?:in|for)\s+(?P<company>.{2,80})$", re.I),
    re.compile(_JOB_OPEN + r"(?:at|with|in|for)\s+(?P<company>.{2,80}?)\s+as\s+(?:an?\s+)?(?P<role>.{3,60})$", re.I),
]


def _job_line(line: str) -> str:
    """A job written as a sentence, as the heading line it stands for: "Test Engineer at Zoho (Aug 2020 to till
    date)". Any other line is returned as it is."""
    text = _LIST_MARK.sub("", line)
    found = find_range(text)
    if not found:
        return line
    a, b = found[3]
    rest = re.sub(r"\s*\(?\b(?:from|since|during|between)?\s*$", "", text[:a], flags=re.I).strip(" ,.(")
    for rx in _JOB_SENTENCES:
        if (m := rx.match(rest)) and not text[b:].strip(" ).,;"):
            return f"{m['role']} at {m['company']} ({text[a:b].strip()})"
    return line


# How long a job lasted, printed beside its dates: "(3 years 2 months)", "· 2 yrs 9 mos".
_LENGTH = re.compile(
    r"[(·\s]*\b\d{1,2}\+?\s*(?:years?|yrs?|months?|mos?)(?:\s+\d{1,2}\s*(?:months?|mos?))?\b[)\s]*$", re.I
)


def _range_text(line: str) -> str:
    """A dated heading line without its dates: "Developer at Acme (2019 - Present)" -> "Developer at Acme"."""
    found = find_range(line)
    if not found:
        return line
    a, b = found[3]
    rest = re.sub(r"\(\s*\)|\[\s*\]", " ", line[:a] + " " + _LENGTH.sub("", line[b:]))
    if rest.count("(") != rest.count(")") or rest.count("[") != rest.count("]"):
        rest = re.sub(r"[()\[\]]", " ", rest)
    return rest.strip(" |,–-:·")


def _company_spans(
    lines: list[str], anchors: list[int], heads: dict[int, list[int]], us_order: bool
) -> dict[int, dict]:
    """Roles listed under one company line with its own dates ("Globex | 2026 - Present" over "SDE-1 | Jul 2026 -
    Present" and "Intern | Jan 2026 - Jun 2026"): each role's company fields, and {} for the company line itself."""
    found: dict[int, dict] = {}
    for n, a in enumerate(anchors[:-1]):
        company = _range_text(lines[a])
        if a in found or heads[a] or not company or names_a_title(company) or heads[anchors[n + 1]]:
            continue
        if anchors[n + 1] - a > 1 and not (anchors[n + 1] - a == 2 and _is_place(lines[a + 1])):
            continue
        outer = find_range(lines[a], us_order)
        inner: list[int] = []
        for b in anchors[n + 1 :]:
            dates, text = find_range(lines[b], us_order), _range_text(lines[b])
            fields = _head_fields([text])
            within = dates[0][:4] >= outer[0][:4] and (outer[2] or (dates[1] or "9999")[:4] <= outer[1][:4])
            if heads[b] or not names_a_title(text) or fields["company"] or not within:
                break
            inner.append(b)
        if inner:
            parts = _parts(company)
            places = [p for p in parts + ([lines[a + 1]] if anchors[n + 1] - a == 2 else []) if _is_place(p)]
            fields = {"company": ", ".join(p for p in parts if not _is_place(p)), "location": ", ".join(places)}
            found.update({a: {}, **dict.fromkeys(inner, fields)})
            if anchors[n + 1] - a == 2:
                heads[a].append(a + 1)
    return found


def _parse_experience(lines: list[str], us_order: bool = False) -> tuple[list[dict], list[dict]]:
    """Roles and the projects listed under them. A role is anchored on its date range; its title, company and place
    come from that line and the heading lines just above it (or the one just below), in any order. "Project #1:" and
    "Client:" blocks under a role become projects."""
    lines = [_job_line(x) for x in lines if not _LENGTH.fullmatch(x)]
    labels = [_label(x) for x in lines]
    anchors = [
        i
        for i, x in enumerate(lines)
        if labels[i] is None
        and not _LIST_MARK.match(x)
        and find_range(x)
        and len(_range_text(x).split()) <= 12
        and not _verb_start(x)
    ]
    heads: dict[int, list[int]] = {}
    claimed: set[int] = set()
    last = -1
    complete = True  # whether the role above already has its company, so the line after its dates is the next one's
    for a in anchors:
        text = _range_text(lines[a])
        fields = _head_fields([text]) if text else {"role": "", "company": ""}
        back: list[int] = []
        j = a - 1
        while j > last and not (fields["role"] and fields["company"]) and _header_like(lines[j]):
            # Two heading lines at most, not counting a place on its own line ("Engineer" / "Wipro" / "Pune" / dates).
            if sum(not _is_place(lines[k]) for k in back) >= 2:
                break
            # The line right above a dates-only line is its heading; any other must name a title, company or place.
            if (
                (text or back)
                and not _entity_like(lines[j])
                and not (fields["role"] and _names_employer(lines, j, j == 0 or (j - 1 == last and complete)))
            ):
                break
            back.insert(0, j)
            fields = _head_fields([lines[k] for k in back] + [text])
            j -= 1
        heads[a] = back
        claimed.update(back)
        last = a
        complete = bool(fields["role"] and fields["company"])
    grouped = _company_spans(lines, anchors, heads, us_order)
    claimed.update(k for a in grouped for k in heads[a])
    for a in anchors:
        if a in grouped:
            continue
        fields = _head_fields([lines[k] for k in heads[a]] + [_range_text(lines[a])])
        nxt = a + 1
        if (
            (fields["role"] or fields["company"])
            and not (fields["role"] and fields["company"])
            and nxt < len(lines)
            and nxt not in claimed
            and nxt not in anchors
            and _header_like(lines[nxt])
            and (_entity_like(lines[nxt]) or len(lines[nxt].split()) <= 5)
        ):
            heads[a].append(nxt)
            claimed.add(nxt)
            nxt += 1
        # The job's place on its own line under the dates.
        if (
            (fields["role"] or fields["company"])
            and not fields.get("location")
            and nxt < len(lines)
            and nxt not in claimed
            and nxt not in anchors
            and _is_place(lines[nxt])
        ):
            heads[a].append(nxt)
            claimed.add(nxt)

    roles: list[dict] = []
    projects: list[dict] = []
    block: list[str] | None = None
    anchor_set = set(anchors)

    def flush() -> None:
        nonlocal block
        if block:
            projects.extend(_parse_projects(block, titles=False))
        block = None

    for i, ln in enumerate(lines):
        if i in claimed:
            continue
        lab = labels[i]
        if i in anchor_set:
            texts = [lines[k] for k in heads[i] if k < i] + [_range_text(ln)] + [lines[k] for k in heads[i] if k > i]
            fields = _head_fields([t for t in texts if t])
            start, end, cur, _ = find_range(ln, us_order) or ("", "", False, (0, 0))
            if i in grouped:
                if not grouped[i]:
                    continue
                fields = {**fields, **{k: v for k, v in grouped[i].items() if v}}
            if not (fields["role"] or fields["company"]):
                if block is not None:  # a project's dates
                    block.append(ln)
                    continue
                if roles and not roles[-1]["start"]:
                    roles[-1].update({"start": start, "end": end, "current": cur})
                    continue
            flush()
            role = _new_role(fields["role"], fields["company"], start, end, cur)
            role["location"] = fields["location"]
            roles.append(role)
        elif lab and (lab[0] == "name" and "project" in lab[1] or (lab[0] == "org" and block is None)):
            if lab[0] == "org" and lab[1].startswith(("company", "employer")):
                if not roles or roles[-1]["company"]:
                    roles.append(_new_role(""))
                roles[-1]["company"] = lab[2]
                continue
            flush()
            block = [ln]
        elif block is not None:
            block.append(ln)
        elif lab and lab[0] in ("role", "name", "dates", "note", "duties"):
            # "Designation: Engineer" / "Duration: 2019 - Present" under a "Company: X" line; a bare
            # "Responsibilities:" is only a label.
            if lab[0] in ("role", "name"):
                if not roles or roles[-1]["role"]:
                    roles.append(_new_role(""))
                roles[-1]["role"] = lab[2]
            elif lab[0] == "dates" and roles:
                _dates_into(roles[-1], lab[2], us_order)
            elif lab[1] in ("location", "place", "city") and roles:
                roles[-1]["location"] = roles[-1]["location"] or lab[2]
            elif lab[2] and roles:
                roles[-1]["bullets"].append(lab[2] if lab[0] == "duties" else _LIST_MARK.sub("", ln))
        elif roles and roles[-1]["bullets"] and ln[0].islower():  # a wrapped line
            roles[-1]["bullets"][-1] += " " + ln
        elif roles:
            roles[-1]["bullets"].append(_LIST_MARK.sub("", ln))
        else:
            roles.append(_new_role(ln))
    flush()
    _share_company(roles)
    return roles, projects


def _months(ym: str) -> int:
    year, _, month = ym.partition("-")
    return int(year) * 12 + int(month or 1)


def _share_company(roles: list[dict]) -> None:
    """A promotion prints the company once, above the newest title: an older role with a title only, which ended as the
    role above it began, was at the same company."""
    for above, role in zip(roles, roles[1:], strict=False):
        if role["company"] or not above["company"] or not names_a_title(role["role"]):
            continue
        if role["end"] and above["start"] and 0 <= _months(above["start"]) - _months(role["end"]) <= 1:
            role["company"] = above["company"]
            role["location"] = role["location"] or above["location"]


_DEGREE = re.compile(
    r"\b(?:b\.?\s?tech|m\.?\s?tech|b\.?\s?e|m\.?\s?e|b\.?\s?sc|m\.?\s?sc|b\.?\s?com|m\.?\s?com|b\.?\s?a|m\.?\s?a|b\.?\s?s"
    r"|m\.?\s?s|bca|mca|bba|mba|pgdm|ph\.?\s?d|bachelor\w*|master\w*|diploma|doctorate|associate degree|hsc|sslc|cbse"
    r"|higher secondary|high school diploma|secondary school certificate|class (?:x|xii|10|12)|(?:10|12)th|a[- ]levels?"
    r"|gcses?)(?![\w])",
    re.I,
)
_SCHOOL = re.compile(
    r"\b(?:university|college|institute|school of|academy|polytechnic|vidyalaya|vidyapeeth|iit|iim|nit|iiit|bits"
    r"|matriculation|public school|higher secondary school|high school|universit\w+|hochschule)\b",
    re.I,
)
_SCORE = re.compile(
    r"[\s,(|–-]*(?:\b(?:with|scored|secured|aggregate|grade|score|percentage|marks)\s*(?:of|[:–-])?\s*)?"
    r"(?P<score>\b[cs]?gpa\s*(?:of|[:–-])?\s*\d{1,2}(?:\.\d{1,2})?(?:\s*/\s*\d{1,2}(?:\.0)?)?"
    r"|\b\d{1,2}(?:\.\d{1,2})?(?:\s*/\s*\d{1,2}(?:\.0)?)?\s*[cs]?gpa\b|\b\d{2}(?:\.\d{1,2})?\s*(?:%|percent\b))[)\s]*",
    re.I,
)
_PASSED = re.compile(r"\s*\b(?:year of passing|passed out|graduated|batch)\b\s*(?:in|[:–-])?\s*$", re.I)
_EDU_YEARS = re.compile(r"\(?(?:19|20)\d{2}\)?(?:年(?:\d{1,2}月)?)?\s*(?:-|–|to)?\s*")


_STUDY = re.compile(
    r"\b(?:sciences?|engineering|business|commerce|arts|management|mathematics|maths|statistics|physics|chemistry|biology"
    r"|economics|finance|accounting|marketing|law|design|electronics|electrical|mechanical|civil|computers?|information"
    r"|communications?|technology|systems|data|cse|ece|eee|mech|it)\b",
    re.I,
)


def _parse_education(lines: list[str], us_order: bool = False) -> list[dict]:
    """Courses from their lines, on one line ("B.E. CSE, Anna University, 2016, 8.1 CGPA") or stacked (degree, school,
    years, score each on their own line), with the degree or the school first."""
    out: list[dict] = []
    for raw in lines:
        ln = _LIST_MARK.sub("", raw).strip()
        score = ""
        if m := _SCORE.search(ln):
            score = re.sub(r"^([cs]?gpa)\s*(?:of|[:–-])\s*", r"\1 ", m["score"].strip(), flags=re.I)
            ln = (ln[: m.start()] + " , " + ln[m.end() :]).strip(" ,|–-")
        years = re.findall(r"(?:19|20)\d{2}", ln)
        start, end = (years[0] if len(years) > 1 else ""), (years[-1] if years else "")
        found = find_range(ln, us_order)
        if found:
            start, end = found[0], found[1]
            ln = ln[: found[3][0]] + ln[found[3][1] :]
        clean = re.sub(r"\(\s*\)|(?:\s*,){2,}", ",", _EDU_YEARS.sub("", ln)).strip(" ,|–-()")
        clean = _PASSED.sub("", clean)
        clean = re.sub(r"[\s,·]+(?:in|with)?\s*$", "", clean)
        parts = [p.strip(" ,") for p in re.split(r"\s*(?:,|\||–| - | at | from )\s*", clean, maxsplit=1)]
        degree, school = parts[0], (parts[1] if len(parts) > 1 else "")
        if _SCHOOL.search(clean) and not _DEGREE.search(clean):  # "University of Texas at Austin | Austin, TX"
            degree, school = "", re.sub(r"\s*\|\s*", ", ", clean)
        while (
            school and _DEGREE.search(degree) and not _SCHOOL.search(degree)
        ):  # "B.Tech, Computer Science, Anna University"
            field, _, rest = (x.strip() for x in school.partition(","))
            if not _STUDY.search(field) or _SCHOOL.search(field) or field.isupper() and len(field) > 4:
                break
            degree, school = f"{degree}, {field}", rest
        if out and out[-1]["school"] and not out[-1]["degree"] and _DEGREE.search(degree) and not _SCHOOL.search(clean):
            degree, school = clean, ""  # under its school: "Bachelor of Technology - BTech, Computer Science"
        if _SCHOOL.search(degree) and not _DEGREE.search(degree) and (not school or _DEGREE.search(school)):
            degree, school = school, degree
        last = out[-1] if out else None
        stacked = last is not None and (
            not clean  # only dates or a score
            or (not (degree and last["degree"]) and not (school and last["school"]) and not (end and last["end"]))
            or (not last["school"] and not end and not _DEGREE.search(clean))
        )
        if stacked:
            if clean and degree and last["degree"]:
                degree, school = "", clean
            updates = {"degree": degree, "school": school, "start": start, "end": end, "score": score}
            last.update({k: v for k, v in updates.items() if v and not last[k]})
        elif last is None or years or _DEGREE.search(clean):
            out.append({"degree": degree, "school": school, "start": start, "end": end, "score": score})
        elif score and not last["score"]:
            last["score"] = score
    return out


# A group's name in a skills list: "Languages: Java, Python", "Cloud & DevOps - AWS".
_SKILL_GROUP = re.compile(r"^[A-Za-z][A-Za-z &/+.\-]{1,40}?(?:\s*:\s*|\s+[–-]\s+(?=[^,]+,))(?=\S)")


_SKILL_LEVEL = re.compile(r"basics?|beginner|intermediate|advanced|expert|proficient|familiar|working knowledge", re.I)


# A label column's name run into its values, as plain PDF text prints it: "Languages Go, Python".
_SKILL_COLUMN = re.compile(
    r"^(?:(?:programming )?languages|back-?end|front-?end(?: (?:&|and) mobile)?|ai ?/ ?(?:llm|ml)|databases?|frameworks"
    r"|(?:testing|cloud|devops|developer) (?:&|and) (?:tools|devops|testing|cloud)|(?:developer )?tools|libraries)\s+"
    r"(?!(?:development|engineering|design|testing|frameworks|management|architecture|apis?)\b)(?=[A-Za-z][^,]*,)",
    re.I,
)


def _listed_skills(lines: list[str]) -> list[str]:
    rows: list[str] = []
    for ln in lines:
        if rows and ln[0].islower() and len(rows[-1]) > 60:  # a wrapped line
            rows[-1] += " " + ln
        else:
            rows.append(ln)
    lines = rows
    if sum(bool(_SKILL_COLUMN.match(ln)) for ln in lines) > 1:
        lines = [_SKILL_COLUMN.sub("", ln) for ln in lines]
    text = " , ".join(_SKILL_GROUP.sub("", _LIST_MARK.sub("", ln)) for ln in lines)
    items = [s.strip(" •-*·") for s in re.split(r"[,;|•·\n()]", text)]
    out: list[str] = []
    for item in items:
        pair = [s.strip() for s in item.split("/")]
        out += pair if len(pair) > 1 and all(s.lower() in _SKILL_NAMES for s in pair) else [item]
    return [s for s in out if 1 < len(s) <= 40 and not _SKILL_LEVEL.fullmatch(s)]


def _named_in(skill: str, text: str) -> bool:
    """Whether resume text names a skill. One letter ("R", "C") is too often an initial, and a short name is also a
    word ("Go"), so those need the skills list or their own capitals."""
    if len(skill) == 1:
        return False
    flags = 0 if len(skill) <= 3 else re.I
    return bool(re.search(r"(?<![A-Za-z])" + re.escape(skill) + r"(?![A-Za-z])", text, flags))


PERSONAL_KEYS = ("name", "headline", "email", "phone", "location", "website", "linkedin", "github")


def blank_data() -> dict:
    return {
        "domain": "Technology",
        "level": "",
        "personal": dict.fromkeys(PERSONAL_KEYS, ""),
        "summary": "",
        "experience": [],
        "education": [],
        "skills": [],
        "projects": [],
        "certifications": [],
        "languages": [],
        "achievements": [],
    }


_LOCATION_LABEL = re.compile(
    r"\b(?:current\s+)?(?:location|address|city|residence|based in|lives in)\s*[:\-–]\s*(.+)", re.I
)


def _location_from_label(value: str) -> str:
    """ "Location: Bengaluru, India" -> "Bengaluru, India"; a full postal address keeps its last two places."""
    value = re.split(r"\s+[|•·]\s+", value)[0]
    value = _PIN.sub("", value).strip(" ,.;")
    parts = [p.strip() for p in value.split(",") if p.strip()]
    return ", ".join(parts[-2:] if len(parts) > 3 else parts)[:80]


def _find_location(header: list[str], extra: list[str], skip: set[str]) -> str:
    """The person's place: a "Location:"/"Address:" line, else a place among the header's contact pieces."""
    for ln in header + extra:
        if m := _LOCATION_LABEL.search(ln):
            return _location_from_label(m.group(1))
    for ln in header:
        for seg in re.split(r"\s*[|•·]\s*|\s{2,}", ln):
            seg = _PIN.sub("", _NOTE.sub("", seg).strip(" ,;")).strip(" ,;")
            if seg and seg not in skip and _looks_like_location(seg):
                return seg
    for ln in header:
        if (m := _US_PLACE.search(ln)) and m.group(0) not in skip and not _NOT_A_STATE.search(m.group(0)):
            return m.group(0)
    return ""


def links_into(personal: dict, links: list[str]) -> None:
    """A LinkedIn or GitHub profile linked behind a file's text fills that contact field when it is still empty."""
    for url in links:
        if m := re.search(r"linkedin\.com/((?:in|pub)/[\w\-%]+)", url, re.I):
            personal["linkedin"] = personal.get("linkedin") or "linkedin.com/" + m.group(1)
        elif m := re.search(r"github\.com/[\w\-]+", url, re.I):
            personal["github"] = personal.get("github") or m.group(0)


# "LinkedIn: suresh-babu-99", or a bare "in/suresh-babu-99".
_LINKEDIN_HANDLE = re.compile(
    r"linked\s?in\s*(?:id|profile|url)?\s*[:\-–]\s*([\w\-%]{3,60})\s*$|(?:^|[\s|•·])in/([\w\-%]{3,60})\s*(?:$|[|•·])",
    re.I | re.M,
)


def _compact(text: str) -> str:
    return re.sub(r"[^a-z]", "", text.lower())


def _name_line(lines: list[str], personal: dict) -> int | None:
    """Where the name stands in a file that opens with its contact rail, as LinkedIn's "Save to PDF" does: the short
    line matching the LinkedIn address or the email."""
    known = [_compact(personal["linkedin"].rsplit("/", 1)[-1]), _compact(personal["email"].split("@")[0])]
    for i, ln in enumerate(lines):
        words = ln.split()
        if 1 <= len(words) <= 5 and not re.search(r"[\d@/:]", ln) and not _section_of(ln):
            first, whole = _compact(words[0]), _compact(ln)
            if len(whole) >= 4 and any(whole in k or (len(words) > 1 and len(first) > 3 and k == first) for k in known):
                return i
    return None


def parse_resume_text(text: str) -> dict:
    """Best-effort structure from resume text: contact details, sections by heading, roles by date ranges."""
    d = blank_data()
    lines = [ln.strip() for ln in text.replace("\r", "").split("\n")]
    lines = [ln for ln in lines if ln and not re.fullmatch(r"page \d+ of \d+", ln, re.I)]
    if not lines:
        return d
    p = d["personal"]
    if m := re.search(r"[\w.+-]{1,64}@[\w-]{1,253}\.[\w.]+", text):
        p["email"] = m.group(0)
    p["phone"] = find_phone(text)
    # A URL wrapped onto the next line ("linkedin.com/in/maya-lindqvist-examp" / "le") is joined back.
    wrapped = r"(?-i:\n((?=[a-z\d\-%]*[a-z])[a-z\d\-%]{1,20})(?: \(LinkedIn\))?$)?"
    if m := re.search(r"linkedin\.com/((?:in|pub)/[\w\-%]+)" + wrapped, text.replace("\r", ""), re.I | re.M):
        p["linkedin"] = ("linkedin.com/" + m.group(1) + (m.group(2) or "")).rstrip("-")
    elif m := _LINKEDIN_HANDLE.search(text):
        p["linkedin"] = "linkedin.com/in/" + (m.group(1) or m.group(2))
    if m := re.search(r"(?:https?://)?(?:www\.)?github\.com/[\w\-]+", text, re.I):
        p["github"] = re.sub(r"^https?://(www\.)?", "", m.group(0))
    rail: list[str] = []
    if _section_of(lines[0]) and (at := _name_line(lines, p)) is not None:
        rail, lines = lines[:at], lines[at:]
    exported = bool(rail) and "(LinkedIn)" in text
    first = re.split(r"\s+[|•·]\s+", lines[0])[0].strip()
    if len(first) <= 60 and "@" not in first and not re.search(r"\d{3}", first):
        p["name"] = first.title() if first.isupper() else first
    first_heading = next((i for i, ln in enumerate(lines) if i and _section_of(ln)), len(lines))
    header = lines[:first_heading][:10]
    # A contact block printed in a side rail lands mid-text: its neighbours count as header lines too.
    for i, ln in enumerate(lines):
        if i >= len(header) and ((p["email"] and p["email"] in ln) or (p["phone"] and p["phone"] in ln)):
            header += [x for x in lines[max(i - 2, 0) : i + 4] if x not in header]
    for ln in lines[:5]:
        segments = [s.strip() for s in re.split(r"\s*[|•·]\s*", ln)]
        if ln == lines[0]:
            segments = segments[1:]
        elif _section_of(ln):
            break
        elif re.match(r"^[A-Za-z ]{2,20}:\s", ln):
            continue  # "Location: Pune", "Email: ..."
        wordy = [
            s
            for s in segments
            if s
            and len(s) <= 80
            and "@" not in s
            and not re.search(r"\d{4}|https?:|www\.|linkedin|github", s, re.I)
            and not _looks_like_location(_NOTE.sub("", s))
        ]
        candidate = wordy[0] if wordy else ""
        if len(wordy) == len(segments) > 1 and ln != lines[0] and len(ln) <= 100:
            candidate = ln  # nothing but the headline: "AI Engineer · LLM Apps, Go & React"
        if candidate:
            p["headline"] = candidate
            break

    sections: dict[str, list[str]] = {}
    current = None
    # A line of its own ends the rail, so the name and headline below it don't join the rail's last list.
    shared: list[str] = []
    for ln in [*rail, "References", *lines[1:]] if rail else lines[1:]:
        if joined := _joined_sections(ln):
            shared, current = joined, joined[0]
            continue
        key = _section_of(ln)
        if key == "skills" and current in ("projects", "experience") and _label(ln):
            key = None  # "Technologies:" inside a project is its label, not the skills heading
        if key:
            current, shared = key, []
            sections.setdefault(key, [])
        elif current:
            sections.setdefault(_section_for(ln, shared) if shared else current, []).append(ln)

    p["location"] = _find_location(header, sections.get("other", []), {p["name"], p["headline"]})

    d["summary"] = " ".join(sections.get("summary", []))[:1200]
    bullet = _LIST_MARK
    d["experience"], job_projects = _parse_experience(sections.get("experience", []), month_first(text))
    d["education"] = _parse_education(sections.get("education", []), month_first(text))
    skills = _listed_skills(sections.get("skills", []))
    found = [k for k in SKILL_DICT if _named_in(k, text)]
    first_spelling: dict[str, str] = {}
    for skill in skills + found:
        first_spelling.setdefault(skill.lower(), skill)
    d["skills"] = list(first_spelling.values())[:30]
    seen: set[str] = set()
    for project in _parse_projects(sections.get("projects", [])) + job_projects:
        key = project["name"].lower()
        if key and key in seen:
            continue
        seen.add(key)
        d["projects"].append(project)
    if exported:  # LinkedIn prints the company once above all the roles held there
        for above, role in zip(d["experience"], d["experience"][1:], strict=False):
            role["company"] = role["company"] or above["company"]
    for ln in sections.get("certifications", []):
        yr = re.search(r"(?:19|20)\d{2}", ln)
        name = re.sub(r"\(?(?:19|20)\d{2}\)?", "", ln).strip(" ,|–-")
        parts = re.split(r"\s+(?:-|–|\||,)\s+", name, maxsplit=1)
        d["certifications"].append(
            {
                "name": bullet.sub("", parts[0]),
                "issuer": parts[1] if len(parts) > 1 else "",
                "year": yr.group(0) if yr else "",
            }
        )
    d["languages"] = [
        x.strip(" •-*") for x in re.split(r"[,;|\n]", "\n".join(sections.get("languages", []))) if x.strip(" •-*")
    ]
    d["achievements"] = [bullet.sub("", x) for x in sections.get("achievements", [])]
    d["level"] = infer_level(d)
    return d
