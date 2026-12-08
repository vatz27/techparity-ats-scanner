"""Rule-based resume writing help, used whenever Claude is not configured or unavailable (ported from Profiletemplate).

It never invents facts or numbers: anything only the person knows becomes a [placeholder] they fill in.
"""

import copy
import re

from app.engine.techkb import TERMS
from app.studio.catalog import SKILL_DICT, infer_level, match_roles, years_experience
from app.studio.readiness import TYPOS, dicts, is_strong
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
    def repl(match: re.Match) -> str:
        word = match.group(0)
        fixed = TYPOS.get(word.lower())
        if not fixed:
            return word
        return fixed.capitalize() if word[0].isupper() else fixed

    return WORD.sub(repl, text)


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
    if not t or is_heading(t):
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
    if not re.search(r"\d", t) and not OUTCOME_RE.search(t) and len(t.split()) < 18:
        tail = next((v for p, v in TAILS if re.search(p, t, re.I)), "improving [metric] by [X%]")
        t += ", " + tail
    return t


def improve_summary(data: dict) -> str:
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    yrs = years_experience(data)
    skills = lines_of(data.get("skills"))[:4]
    head = plain(personal.get("headline")).strip() or "Professional"
    level = infer_level(data)
    exp = dicts(data.get("experience"))
    win = next((b for e in exp for b in lines_of(e.get("bullets")) if re.search(r"\d", b)), None)
    company = plain(exp[0].get("company")).strip() if exp else ""
    skills_text = ", ".join(skills) or "[core skills]"
    if level == "Fresher":
        edu = dicts(data.get("education"))
        degree = plain(edu[0].get("degree")).strip() if edu else ""
        return (
            f"Motivated {head} with a {degree or '[degree]'} and hands-on project experience in {skills_text}. "
            "Quick learner who enjoys solving real problems, works well in teams and is eager to contribute "
            "from day one."
        )
    years_text = f"{yrs}+ years" if yrs else "[N] years"
    parts = [
        f"{head} with {years_text} of experience delivering reliable, high-impact work"
        + (f" at companies like {company}" if company else "")
        + "."
    ]
    highlight = ""
    if win:
        better = improve_bullet(win)
        highlight = f"; recent highlight: {better[0].lower() + better[1:]}"
    parts.append(f"Skilled in {skills_text}{highlight}.")
    parts.append(
        "Known for building high-performing organisations, setting strategy and delivering results at scale."
        if level == "Director & Executive"
        else "Known for ownership, clear communication and raising the bar for the team."
    )
    return " ".join(parts)


def suggest_skills(data: dict) -> list[str]:
    have = {s.lower() for s in lines_of(data.get("skills"))}
    out: list[str] = []
    for role in match_roles(data, top=2):
        for skill in role["missing"]:
            if skill.lower() not in have and skill not in out:
                out.append(skill)
    return out[:8]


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
    "summary": r"(professional\s+)?summary|profile|about( me)?|objective|career objective",
    "experience": r"(work\s+|professional\s+)?experience|employment( history)?|work history|career history",
    "education": r"education|academics?|qualifications?",
    "skills": r"(technical\s+|key\s+|core\s+)?skills|competencies|technologies|tech stack",
    "projects": r"projects?|personal projects|academic projects",
    "certifications": r"certifications?|licenses?|courses",
    "languages": r"languages",
    "achievements": r"achievements|awards|honou?rs|accomplishments",
}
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


_LIST_MARK = re.compile(r"^[•\-*▪●◦·]\s*")
_ROLE_SPLIT = re.compile(r"\s*(?:\s(?:at|@)\s|\||,|\s–\s|\s-\s)\s*")


def _role_company(head: str) -> tuple[str, str]:
    """(role, company) from "Title, Company", "Title at Company" or "Title | Company"."""
    parts = _ROLE_SPLIT.split(head, maxsplit=1)
    role = parts[0].strip() if parts else ""
    company = parts[1].strip(" ,|–-") if len(parts) > 1 else ""
    return role, company


def _is_date_line(line: str) -> bool:
    """A line holding only a date range: "2016 - 2020", "(Jan 2019 – Present)"."""
    found = None if _LIST_MARK.match(line) else find_range(line)
    if not found:
        return False
    a, b = found[3]
    return not re.sub(r"[\s()\[\]|,:–-]", "", line[:a] + line[b:])


def _starts_role(line: str, next_line: str) -> bool:
    """A role heading in the "Title, Company" then dates layout: a line that is not a bullet and not a sentence carried
    over from one (lower-case start, or a trailing full stop or comma), directly above a line of dates only."""
    if not next_line or _LIST_MARK.match(line) or line[0].islower() or line.endswith((".", ",", ";")):
        return False
    return _is_date_line(next_line)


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
    if m := re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-%]+", text, re.I):
        p["linkedin"] = re.sub(r"^https?://(www\.)?", "", m.group(0))
    if m := re.search(r"(?:https?://)?(?:www\.)?github\.com/[\w\-]+", text, re.I):
        p["github"] = re.sub(r"^https?://(www\.)?", "", m.group(0))
    first = re.split(r"\s+[|•·]\s+", lines[0])[0].strip()
    if len(first) <= 60 and "@" not in first and not re.search(r"\d{3}", first):
        p["name"] = first.title() if first.isupper() else first
    for ln in lines[:5]:
        segments = [s.strip() for s in re.split(r"\s*[|•·]\s*", ln)]
        if ln == lines[0]:
            segments = segments[1:]
        else:
            low = ln.lower().strip(" :")
            if any(re.fullmatch(pat, low) for pat in SECTION_RE.values()):
                break
        candidate = next(
            (
                s
                for s in segments
                if s
                and len(s) <= 80
                and "@" not in s
                and not re.search(r"\d{4}|https?:|www\.|linkedin|github", s, re.I)
            ),
            "",
        )
        if candidate:
            p["headline"] = candidate
            break
    for ln in lines[:5]:  # contact line: "email | phone | City, Country"
        if "@" in ln or find_phone(ln):
            for seg in re.split(r"\s*[|•·]\s*|\s{2,}", ln):
                seg = seg.strip(" ,;")
                if (
                    seg
                    and seg != p["headline"]
                    and seg != p["name"]
                    and "@" not in seg
                    and not re.search(r"\d{5,}|\d{3}[\s-]\d{3}|https?:|www\.|linkedin|github|\.com", seg, re.I)
                    and re.search(r"[A-Za-z]{3,}", seg)
                    and len(seg) <= 50
                    and "," in seg
                ):
                    p["location"] = seg
                    break
            if p["location"]:
                break

    sections: dict[str, list[str]] = {}
    current = None
    for ln in lines[1:]:
        key = next(
            (k for k, pat in SECTION_RE.items() if re.fullmatch(r"(" + pat + r")\s*:?", ln.strip().lower())), None
        )
        if key:
            current = key
            sections.setdefault(key, [])
        elif current:
            sections[current].append(ln)

    d["summary"] = " ".join(sections.get("summary", []))[:1200]
    bullet = _LIST_MARK
    exp_lines = sections.get("experience", [])
    for i, ln in enumerate(exp_lines):
        dr = find_range(ln) if not bullet.match(ln) else None
        if dr:
            start, end, cur, (a, b) = dr
            head = (ln[:a] + " " + ln[b:]).strip()
            head = re.sub(r"[()\[\]]", " ", head).strip(" |,–-:")
            role, company = _role_company(head)
            if not role and d["experience"] and not d["experience"][-1]["start"]:
                d["experience"][-1].update({"start": start, "end": end, "current": cur})
                continue
            d["experience"].append(_new_role(role, company, start, end, cur))
        elif _starts_role(ln, exp_lines[i + 1] if i + 1 < len(exp_lines) else ""):
            # "Software Engineer, Beta Logistics" above "2016 - 2020": a new role, its dates on the next line.
            d["experience"].append(_new_role(*_role_company(ln)))
        elif d["experience"]:
            d["experience"][-1]["bullets"].append(bullet.sub("", ln))
        else:
            d["experience"].append(_new_role(ln))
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
    for ln in sections.get("projects", []):
        if bullet.match(ln) and d["projects"]:
            d["projects"][-1]["desc"] = (d["projects"][-1]["desc"] + " " + bullet.sub("", ln)).strip()
        else:
            name, _, desc = ln.partition(":")
            d["projects"].append(
                {
                    "name": name.strip()[:80],
                    "link": "",
                    "role": "",
                    "start": "",
                    "end": "",
                    "current": False,
                    "desc": desc.strip(),
                    "responsibilities": [],
                    "skills": [],
                }
            )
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
