"""Rule-based resume writing help, used whenever Claude is not configured or unavailable (ported from Profiletemplate).

It never invents facts or numbers: anything only the person knows becomes a [placeholder] they fill in.
"""

import copy
import re

from app.engine.scan import find_terms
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
    outcome with a [placeholder] for the figure (never an invented one)."""
    t = fix_typos(plain(bullet).strip()).rstrip(".;").strip()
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


def _polish(text: str) -> str:
    t = fix_typos(plain(text).strip())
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
    title = plain(personal.get("headline")).strip() or first_role or "Professional"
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
    parts = [
        f"{title} with {f'{yrs}+' if yrs else '[N]'} years of experience"
        + (f" {'across' if len(companies) > 1 else 'at'} {_and_list(companies)}" if companies else "")
        + f", specialising in {skills_text}."
    ]
    measured = [b for e in exp for b in achievement_lines(e) if re.search(r"\d", b)]
    # The strongest figure first: a percentage or money outcome reads better than a count.
    win = next((b for b in measured if re.search(r"%|₹|\$|\b(crore|lakh|million|cost|revenue|saving)", b, re.I)), None)
    win = win or next(iter(measured), None)
    if win:
        better = improve_bullet(win).rstrip(".")
        if len(better.split()) <= 30:
            parts.append(f"Key achievement: {lower_first(better)}.")
    parts.append(
        {
            "Director & Executive": "Sets technology strategy, builds high-performing organisations and delivers "
            "measurable business outcomes at scale.",
            "Manager": "Leads cross-functional teams, mentors engineers and turns business goals into dependable, "
            "on-time delivery.",
        }.get(
            level,
            "Brings strong ownership, clear communication with stakeholders and a steady focus on quality, "
            "reliability and results.",
        )
    )
    return " ".join(parts)


def improve_summary(data: dict) -> str:
    """A summary of 35–110 words: a long one is condensed in the person's own words; a short or missing one is
    written from the resume's facts."""
    current = plain(data.get("summary")).strip()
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


def suggest_skills(data: dict) -> list[str]:
    """Skills the resume already shows but doesn't list first, then skills common to the roles it matches."""
    have_lower = {s.lower() for s in lines_of(data.get("skills"))}
    out: list[str] = []

    def add(name: str) -> None:
        if name.lower() not in have_lower and name.lower() not in {o.lower() for o in out}:
            out.append(name)

    for name in mentioned_skills(data):
        add(name)
    for role in match_roles(data, top=2):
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
    "skills": r"((technical|key|core|it|professional|software)\s+)?skills( set| summary)?|skill ?set"
    r"|(core )?competencies|technologies|tech stack|technical (expertise|proficiency|summary)|areas of expertise"
    r"|tools( (and|&) technologies)?",
    "projects": r"((key|academic|personal|major|notable|selected|professional|client|other|side|college|mini|live"
    r"|significant)\s+)?projects?( details| undertaken| handled| experience| summary| profile| work)?",
    "certifications": r"certifications?( (and|&) (trainings?|courses))?|licenses?( (and|&) certifications?)?|courses"
    r"|trainings?( (and|&) certifications?)?",
    "languages": r"languages( known)?",
    "achievements": r"achievements|awards( (and|&) (achievements|recognitions?))?|honou?rs( (and|&) awards)?"
    r"|accomplishments|recognitions?",
    # Read for contact details only, so they don't run into the section above them.
    "other": r"personal (details|information|profile|data)|declaration|hobbies|interests|strengths|references"
    r"|(extra|co)[- ]?curricular( activities)?|contact( details| information| info)?",
}


def _section_of(line: str) -> str | None:
    """The section a heading line opens ("WORK EXPERIENCE", "// Projects", "— SKILLS —", "Key Projects:"), or None."""
    s = re.sub(r"^\W+|\W+$", "", line.strip().lower())
    s = re.sub(r"(?<=\b\w) (?=\w\b)", "", s)  # letter-spaced "E X P E R I E N C E"
    s = re.sub(r"\s+", " ", s)
    return next((k for k, pat in SECTION_RE.items() if re.fullmatch(pat, s)), None)


MONTHS = {
    m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])
}
_MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_TOK = rf"(?:{_MON}\s*'?\d{{2,4}}|\d{{4}}\s*[-/.]\s*\d{{1,2}}(?!\d)|\d{{1,2}}\s*[-/.]\s*\d{{4}}|\d{{4}})"
_NOW = r"(?:present|current|now|till date|to date|today|ongoing)"
RANGE_RE = re.compile(rf"({_TOK})\s*(?:-|–|—|to|until|till)\s*({_TOK}|{_NOW})", re.I)


def _tok_ym(token: str) -> str:
    """'Jan 2019' / '2019-01' / '01/2019' / '2019' -> 'YYYY-MM' or 'YYYY'."""
    t = token.strip().lower()
    if m := re.match(rf"({_MON})\s*'?(\d{{2,4}})", t):
        year = m.group(2)
        year = ("20" + year) if len(year) == 2 else year
        return f"{year}-{MONTHS.get(m.group(1)[:3], 1):02d}"
    if m := re.match(r"(\d{4})\s*[-/.]\s*(\d{1,2})$", t):
        return f"{m.group(1)}-{min(max(int(m.group(2)), 1), 12):02d}"
    if m := re.match(r"(\d{1,2})\s*[-/.]\s*(\d{4})$", t):
        return f"{m.group(2)}-{min(max(int(m.group(1)), 1), 12):02d}"
    return t[:4]


def find_range(line: str) -> tuple[str, str, bool, tuple[int, int]] | None:
    """A job date range in a line: (start, end, is_current, span)."""
    m = RANGE_RE.search(line)
    if not m:
        return None
    current = bool(re.fullmatch(_NOW, m.group(2).strip(), re.I))
    return _tok_ym(m.group(1)), ("" if current else _tok_ym(m.group(2))), current, m.span()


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
# Words that make a heading part a job title, a company or a place. Title words win over company words ("Systems
# Engineer"), unless the part ends in a legal suffix ("Engineers India Limited").
_ROLE_WORD = re.compile(
    r"\b(engineer|developer|analyst|consultant|manager|lead|architect|intern|trainee|apprentice|specialist"
    r"|administrator|designer|scientist|tester|programmer|associate|assistant|executive|officer|director|head"
    r"|president|vp|founder|co-founder|owner|partner|coordinator|representative|accountant|advisor|technician"
    r"|researcher|lecturer|professor|teacher|supervisor|member|staff|sde|sdet|sre|qa|devops|cto|ceo|cfo|coo|fellow"
    r"|freelancer|contractor|instructor|writer|editor|recruiter|strategist|auditor|scrum master|product owner)\b",
    re.I,
)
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
    r"vijayawada|warangal|bhopal|patna|ranchi|guwahati|goa|remote|hybrid|onsite|india|usa|uk|uae|singapore|dubai|"
    r"canada|australia|germany|netherlands|ireland|london|toronto|sydney|karnataka|kerala|telangana|maharashtra|"
    r"gujarat|rajasthan|haryana|punjab|odisha|bihar|new delhi|navi mumbai|tamil nadu|andhra pradesh|west bengal|"
    r"uttar pradesh|madhya pradesh|united states|united kingdom|new york|san francisco",
    re.I,
)
_US_PLACE = re.compile(r"[A-Z][a-zA-Z.]+(?: [A-Z][a-zA-Z.]+)*,\s*[A-Z]{2}")
_PIN = re.compile(r"[\s,\-–]*\b\d{5,6}\b\s*$")


def _is_place(text: str) -> bool:
    """A place on its own: "Chennai", "Bengaluru, India", "Portland, OR", "Remote"."""
    text = _PIN.sub("", text).strip(" ,.")
    if _US_PLACE.fullmatch(text):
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
        and not _ROLE_WORD.search(text)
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
    return (first in GERUNDS or first in PRESENT) and not _ROLE_WORD.search(line)


def _header_like(line: str) -> bool:
    """A short heading line: not a bullet, not a sentence or its carry-over, not a "Label: value" line."""
    if not line or _LIST_MARK.match(line) or line[0].islower() or line.endswith((".", ",", ";", ":")):
        return False
    return len(line.split()) <= 12 and len(line) <= 100 and not _verb_start(line) and _label(line) is None


def _entity_like(line: str) -> bool:
    """A heading line that names a title, a company or a place, so it can sit above another heading line."""
    return any(
        _ROLE_WORD.search(p) or _COMPANY_WORD.search(p) or _is_place(p) or (p.isupper() and len(p) > 1)
        for p in _parts(line)
    )


_SPLIT = re.compile(r"\s+(?:at|@)\s+|\s*[|·•]\s*|\s+[–—-]\s+|\t|\s{3,}", re.I)


def _parts(text: str) -> list[str]:
    """A heading split into its pieces: "Software Engineer, Paytm, Noida" -> ["Software Engineer", "Paytm", "Noida"].
    A place keeps its commas ("Bengaluru, India") and a legal suffix stays on its company ("Acme, Inc.")."""
    out: list[str] = []
    for seg in _SPLIT.split(text):
        seg = seg.strip(" ,:;()[]")
        if not seg:
            continue
        if _is_place(seg):
            out.append(seg)
            continue
        for piece in seg.split(","):
            piece = piece.strip(" ()[]")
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
    role_i = next((i for i, p in enumerate(rest) if _ROLE_WORD.search(p) and not legal.search(p)), None)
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
    "name": r"project( name| title)?|title",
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


def _dates_into(entry: dict, text: str) -> bool:
    found = find_range(text)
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
        p["skills"] += [s.strip(" .") for s in re.split(r"[,;]", value) if s.strip(" .")]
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
    elif not p["role"] and len(seg.split()) <= 5 and _ROLE_WORD.search(seg) and not _COMPANY_WORD.search(seg):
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
    return _header_like(line) or bool(re.match(r"^[^:]{2,50}:\s", line) and len(line.split(":")[0].split()) <= 6)


def _ends_project(cur: dict, duties: bool, rest: list[str]) -> bool:
    """Whether a heading-like line starts the next project: the current one has a body (and no "Responsibilities:"
    list is open), or the line is followed by a "Client:" / "Technologies:" label, as a project title is."""
    nxt = _label(rest[0]) if rest else None
    opens = nxt is not None and nxt[0] != "name"
    written = bool(cur["desc"] or cur["responsibilities"])  # not just the title line's own pieces
    return (opens and (_has_body(cur) or bool(cur["org"]))) or (written and not duties)


def _parse_projects(lines: list[str], titles: bool = True) -> list[dict]:
    """Projects from their lines: "Project: X" / "Client: Y" / "Duration:" / "Technologies:" labels, bullets as
    responsibilities, and (with titles) a short heading line after a project's body as the next project."""
    projects: list[dict] = []
    duties = False
    for i, raw in enumerate(lines):
        marked = bool(_LIST_MARK.match(raw))
        line = _LIST_MARK.sub("", raw).strip()
        if not line:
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
            if line[0].islower() and cur["responsibilities"]:  # a wrapped line
                cur["responsibilities"][-1] += " " + line
            elif marked or duties or _verb_start(line) or cur["responsibilities"]:
                cur["responsibilities"].append(line)
            else:
                _add_desc(cur, line)
    return projects


def _range_text(line: str) -> str:
    """A dated heading line without its dates: "Developer at Acme (2019 - Present)" -> "Developer at Acme"."""
    found = find_range(line)
    if not found:
        return line
    a, b = found[3]
    return re.sub(r"[()\[\]]", " ", line[:a] + " " + line[b:]).strip(" |,–-:")


def _parse_experience(lines: list[str]) -> tuple[list[dict], list[dict]]:
    """Roles and the projects listed under them. A role is anchored on its date range; its title, company and place
    come from that line and the heading lines just above it (or the one just below), in any order. "Project #1:" and
    "Client:" blocks under a role become projects."""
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
    for a in anchors:
        text = _range_text(lines[a])
        fields = _head_fields([text]) if text else {"role": "", "company": ""}
        back: list[int] = []
        j = a - 1
        while j > last and len(back) < 2 and not (fields["role"] and fields["company"]) and _header_like(lines[j]):
            # The line right above a dates-only line is its heading; any other must name a title, company or place.
            if (text or back) and not _entity_like(lines[j]):
                break
            back.insert(0, j)
            fields = _head_fields([lines[k] for k in back] + [text])
            j -= 1
        heads[a] = back
        claimed.update(back)
        last = a
    for a in anchors:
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
            start, end, cur, _ = find_range(ln) or ("", "", False, (0, 0))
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
        elif lab and (lab[0] == "name" and lab[1].startswith("project") or (lab[0] == "org" and block is None)):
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
                _dates_into(roles[-1], lab[2])
            elif lab[1] in ("location", "place", "city") and roles:
                roles[-1]["location"] = roles[-1]["location"] or lab[2]
            elif lab[2] and roles:
                roles[-1]["bullets"].append(lab[2] if lab[0] == "duties" else _LIST_MARK.sub("", ln))
        elif roles:
            roles[-1]["bullets"].append(_LIST_MARK.sub("", ln))
        else:
            roles.append(_new_role(ln))
    flush()
    return roles, projects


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
            seg = _PIN.sub("", seg.strip(" ,;")).strip(" ,;")
            if seg and seg not in skip and _looks_like_location(seg):
                return seg
    for ln in header:
        if (m := _US_PLACE.search(ln)) and m.group(0) not in skip:
            return m.group(0)
    return ""


def links_into(personal: dict, links: list[str]) -> None:
    """A LinkedIn or GitHub profile linked behind a file's text fills that contact field when it is still empty."""
    for url in links:
        if m := re.search(r"linkedin\.com/((?:in|pub)/[\w\-%]+)", url, re.I):
            personal["linkedin"] = personal.get("linkedin") or "linkedin.com/" + m.group(1)
        elif m := re.search(r"github\.com/[\w\-]+", url, re.I):
            personal["github"] = personal.get("github") or m.group(0)


def parse_resume_text(text: str) -> dict:
    """Best-effort structure from resume text: contact details, sections by heading, roles by date ranges."""
    d = blank_data()
    lines = [ln.strip() for ln in text.replace("\r", "").split("\n")]
    lines = [ln for ln in lines if ln]
    if not lines:
        return d
    p = d["personal"]
    if m := re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
        p["email"] = m.group(0)
    p["phone"] = find_phone(text)
    # A URL wrapped onto the next line ("linkedin.com/in/maya-lindqvist-examp" / "le") is joined back.
    wrapped = r"(?-i:\n((?=[a-z\d\-%]*[a-z])[a-z\d\-%]{1,20})$)?"
    if m := re.search(r"linkedin\.com/((?:in|pub)/[\w\-%]+)" + wrapped, text.replace("\r", ""), re.I | re.M):
        p["linkedin"] = "linkedin.com/" + m.group(1) + (m.group(2) or "")
    elif m := re.search(r"linked\s?in\s*(?:id|profile|url)?\s*[:\-–]\s*([\w\-%]{3,60})\s*$", text, re.I | re.M):
        p["linkedin"] = "linkedin.com/in/" + m.group(1)
    if m := re.search(r"(?:https?://)?(?:www\.)?github\.com/[\w\-]+", text, re.I):
        p["github"] = re.sub(r"^https?://(www\.)?", "", m.group(0))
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
        candidate = next(
            (
                s
                for s in segments
                if s
                and len(s) <= 80
                and "@" not in s
                and not re.search(r"\d{4}|https?:|www\.|linkedin|github", s, re.I)
                and not _looks_like_location(s)
            ),
            "",
        )
        if candidate:
            p["headline"] = candidate
            break

    sections: dict[str, list[str]] = {}
    current = None
    for ln in lines[1:]:
        key = _section_of(ln)
        if key == "skills" and current in ("projects", "experience") and _label(ln):
            key = None  # "Technologies:" inside a project is its label, not the skills heading
        if key:
            current = key
            sections.setdefault(key, [])
        elif current:
            sections[current].append(ln)

    p["location"] = _find_location(header, sections.get("other", []), {p["name"], p["headline"]})

    d["summary"] = " ".join(sections.get("summary", []))[:1200]
    bullet = _LIST_MARK
    d["experience"], job_projects = _parse_experience(sections.get("experience", []))
    for ln in sections.get("education", []):
        yrs = re.findall(r"(?:19|20)\d{2}", ln)
        clean = re.sub(r"\(?(?:19|20)\d{2}\)?\s*(?:-|–|to)?\s*", "", ln).strip(" ,|–-")
        if yrs or not d["education"]:
            parts = re.split(r"\s*(?:,|\||–| - | at )\s*", clean, maxsplit=1)
            d["education"].append(
                {
                    "degree": parts[0],
                    "school": parts[1] if len(parts) > 1 else "",
                    "start": yrs[0] if len(yrs) > 1 else "",
                    "end": yrs[-1] if yrs else "",
                    "score": "",
                }
            )
        elif d["education"] and not d["education"][-1]["school"]:
            d["education"][-1]["school"] = clean
    skills_text = " , ".join(sections.get("skills", []))
    skills = [s.strip(" •-*·") for s in re.split(r"[,;|•·\n]", skills_text) if 1 < len(s.strip(" •-*·")) <= 40]
    found = [s for s in SKILL_DICT if re.search(r"(?<![A-Za-z])" + re.escape(s) + r"(?![A-Za-z])", text, re.I)]
    d["skills"] = list(dict.fromkeys(skills + found))[:30]
    seen: set[str] = set()
    for project in _parse_projects(sections.get("projects", [])) + job_projects:
        key = project["name"].lower()
        if key and key in seen:
            continue
        seen.add(key)
        d["projects"].append(project)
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
