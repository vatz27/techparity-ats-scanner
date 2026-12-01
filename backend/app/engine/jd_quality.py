"""JD quality review for Talent Match: rule-based suggestions with machine-applicable fixes, plus a tailored JD.

Deterministic (no AI): the same JD always gets the same review. Skills come from the Tech KB (find_terms).
Output matches the frontend JdReview type: {title, level, years_required, skills, quality, suggestions,
strengths, tailored_jd}; each suggestion is {id, severity, title, desc, evidence?, fixes}.
"""

import re

from app.engine.scan import find_terms

SECTION_RE = {
    "about": r"about (?:us|the company|the team)|who we are|company overview",
    "responsibilities": r"responsibilit|what you(?:'|’)ll do|the role|key duties|your impact|day[- ]to[- ]day",
    "requirements": r"requirement|qualification|what you(?:'|’)ll need|what we(?:'|’| a)re looking for|looking for|"
    r"must[- ]have|you have|skills (?:required|&)|key skills|who you are|about you|your (?:profile|background|skills)|"
    r"ideal candidate|experience required",
    "nice": r"nice[- ]to[- ]have|preferred|bonus|good to have|plus",
    "benefits": r"benefit|perks|what we offer|why join|compensation",
}

# Exclusionary wording -> a neutral alternative. An empty alternative means the whole line should go: an age,
# gender or marital-status condition has no neutral rewording.
BIASED = {
    "rockstar": "skilled",
    "ninja": "skilled",
    "guru": "specialist",
    "young": "motivated",
    "energetic": "motivated",
    "manpower": "workforce",
    "he/she": "they",
    "salesman": "salesperson",
    "chairman": "chair",
    "native english": "fluent English",
    "aggressive": "ambitious",
    "digital native": "comfortable with digital tools",
    "recent graduate": "early-career",
    "culture fit": "shares our values",
    "mature": "professional",
    "male candidates only": "",
    "female candidates only": "",
    "local candidates only": "candidates able to work from our location",
    "unmarried": "",
    "able-bodied": "able to perform the essential duties, with reasonable adjustments",
    "clean-shaven": "well presented",
    "upto 30 years age": "",
    "age below": "",
}

BULLET_RE = re.compile(r"^\s*(?:[-•*▪●◦·]|\d+[.)])\s+")
GERUND = {
    "managing": "Manage",
    "developing": "Develop",
    "leading": "Lead",
    "designing": "Design",
    "building": "Build",
    "creating": "Create",
    "maintaining": "Maintain",
    "ensuring": "Ensure",
    "providing": "Provide",
    "coordinating": "Coordinate",
    "supporting": "Support",
    "writing": "Write",
    "handling": "Handle",
    "working": "Work",
    "implementing": "Implement",
    "reviewing": "Review",
    "overseeing": "Oversee",
    "driving": "Drive",
    "owning": "Own",
    "delivering": "Deliver",
    "collaborating": "Collaborate",
    "testing": "Test",
    "analyzing": "Analyze",
    "analysing": "Analyse",
    "preparing": "Prepare",
    "monitoring": "Monitor",
    "planning": "Plan",
    "running": "Run",
    "mentoring": "Mentor",
    "communicating": "Communicate",
    "defining": "Define",
    "troubleshooting": "Troubleshoot",
    "optimizing": "Optimize",
    "optimising": "Optimise",
    "documenting": "Document",
    "tracking": "Track",
    "setting": "Set",
    "identifying": "Identify",
    "resolving": "Resolve",
    "establishing": "Establish",
    "improving": "Improve",
    "executing": "Execute",
    "participating": "Take part",
    "conducting": "Conduct",
    "assisting": "Assist",
    "debugging": "Debug",
    "deploying": "Deploy",
    "integrating": "Integrate",
    "migrating": "Migrate",
    "automating": "Automate",
    "configuring": "Configure",
    "administering": "Administer",
    "gathering": "Gather",
    "translating": "Translate",
    "partnering": "Partner",
    "presenting": "Present",
    "negotiating": "Negotiate",
    "recruiting": "Recruit",
    "hiring": "Hire",
    "training": "Train",
    "coaching": "Coach",
    "architecting": "Architect",
    "scaling": "Scale",
    "securing": "Secure",
    "modernizing": "Modernize",
    "evaluating": "Evaluate",
    "researching": "Research",
    "producing": "Produce",
    "selling": "Sell",
    "generating": "Generate",
    "closing": "Close",
    "processing": "Process",
}
CLICHES = {
    "team player": "collaborative teammate",
    "self-starter": "independent worker",
    "self starter": "independent worker",
    "go-getter": "proactive person",
    "hit the ground running": "contribute quickly",
    "think outside the box": "solve problems creatively",
    "wear many hats": "take on varied responsibilities",
}
SEVERITY_COST = {"high": 18, "medium": 10, "low": 4}

_YEARS_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)", re.I)
# "5+ years of experience", "3 years in", never "upto 30 years age" or "aged 12 years".
_EXPERIENCE_YEARS_RE = re.compile(
    r"(?<!aged )(?<!age )(?<![\d.])(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)'?\s+(?!(?:of )?age\b|old\b)",
    re.I,
)
_LEVELS = [
    (r"\b(intern|internship|trainee)\b", "Intern"),
    (r"\b(junior|jr|graduate|entry|fresher|associate)\b", "Junior"),
    (r"\b(principal|staff|distinguished)\b", "Principal"),
    (r"\b(head|director|vp|chief)\b", "Director"),
    (r"\b(manager)\b", "Manager"),
    (r"\b(lead|architect)\b", "Lead"),
    (r"\b(senior|sr)\b", "Senior"),
]


def _norm(jd: str) -> str:
    return re.sub(r"[ \t]+", " ", (jd or "").replace("\r", "")).strip()


def sections(jd: str) -> dict[str, list[str]]:
    """Split a JD into sections by its headings; lines before any heading go to 'intro'."""
    out: dict[str, list[str]] = {"intro": []}
    cur = "intro"
    for raw in _norm(jd).split("\n"):
        line = raw.strip(" -•*·▪●◦\t")
        if not line:
            continue
        is_head = len(line) < 60 and (
            line.endswith(":") or line.isupper() or (len(line.split()) <= 6 and not line.endswith("."))
        )
        hit = next((k for k, rx in SECTION_RE.items() if re.search(rx, line, re.I)), None) if is_head else None
        if re.match(r"(location|work mode|salary|ctc|compensation|job type|employment type)\s*:", line, re.I):
            out.setdefault("meta", []).append(line)
            continue
        if hit:
            cur = hit
            out.setdefault(cur, [])
            continue
        out.setdefault(cur, []).append(line)
    return {k: v for k, v in out.items() if v}


def job_level(title: str) -> str:
    return next((label for rx, label in _LEVELS if re.search(rx, title or "", re.I)), "Mid-level")


def years_required(jd: str) -> int | None:
    """The largest "N+ years" experience need the JD states."""
    found = [int(m.group(1)) for m in _EXPERIENCE_YEARS_RE.finditer(jd or "")]
    return max(found) if found else None


def skills_in(text: str) -> list[str]:
    return [hit.term.name for hit in find_terms(text).values()]


def _cap(s: str) -> str:
    s = s.strip()
    return s[:1].upper() + s[1:] if s else s


def _from_phrase(rest: str) -> str:
    m = re.match(r"(\w+ing)\b(.*)$", rest.strip(), re.I)
    if m and m.group(1).lower() in GERUND:
        return GERUND[m.group(1).lower()] + m.group(2)
    return "Own " + rest.strip()


_REWRITES = [
    (
        r"^(?:you will be |you'll be |will be |the (?:ideal |successful )?candidate will be |candidate will be |"
        r"the role is )?responsible for (.+)$",
        lambda m: _from_phrase(m.group(1)),
    ),
    (
        r"^(?:duties|responsibilities|the role|this role|the job) "
        r"(?:include|includes|will include|involves?)\s*:?\s*(.+)$",
        lambda m: _from_phrase(m.group(1)),
    ),
    (
        r"^(?:must|should) (?:have|possess) (?:at least |minimum (?:of )?)?"
        r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)(?: of)?\s*(.*)$",
        lambda m: f"{m.group(1)}+ years of {m.group(2)}".rstrip(" of"),
    ),
    (
        r"^(?:must|should) (?:have|possess) (?:a |an )?(?:good|strong|sound|excellent|solid|thorough)?\s*"
        r"(knowledge|understanding|experience|exposure|hands-on experience|working knowledge) (of|in|with) (.+)$",
        lambda m: f"Solid {m.group(1)} {m.group(2)} {m.group(3)}",
    ),
    (
        r"^(?:the (?:ideal |successful )?candidate|you|the incumbent|candidates?|applicants?) "
        r"(?:will|shall|is expected to|are expected to)(?: be able to| be required to)? (?!be\b|have\b)(\w+)(.*)$",
        lambda m: _cap(m.group(1)) + m.group(2),
    ),
]


def _rewrite(line: str) -> str | None:
    """Turns passive / filler phrasing into a direct line that starts with a verb. None when the line is fine."""
    text = line.strip()
    for rx, fn in _REWRITES:
        m = re.match(rx, text, re.I)
        if m:
            out = _cap(fn(m)).strip()
            return out if out and out.lower() != text.lower() else None
    return None


def _clean_lines(jd: str) -> list[str]:
    return [BULLET_RE.sub("", x).strip() for x in jd.split("\n") if x.strip()]


def _phrase_re(phrase: str) -> str:
    return r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])"


def _rule_suggestions(
    role: str, jd: str, secs: dict, skills: list[str], yrs: int | None
) -> tuple[list[dict], list[str]]:
    t = jd.lower()
    lines = _clean_lines(jd)
    out: list[dict] = []
    good: list[str] = []

    def add(sev, sid, title, desc, evidence=None, fixes=None):
        item = {"id": sid, "severity": sev, "title": title, "desc": desc, "fixes": fixes or []}
        if evidence:
            item["evidence"] = "\n".join(evidence)
        out.append(item)

    # 1. exact title
    if role and role.lower() not in t:
        add(
            "medium",
            "title",
            f"Add the job title “{role}” to the JD",
            "Job boards and ATS rank listings by title matches; the title never appears in the text.",
            fixes=[{"op": "prepend", "to": role}],
        )
    elif role:
        good.append("The job title appears in the text")

    # 2. location
    if not re.search(r"\b(remote|hybrid|on-?site|location|based in|office)\b", t):
        add(
            "medium",
            "location",
            "Say where the job is",
            "Candidates filter by location first; the JD doesn't say where.",
        )
    else:
        good.append("Location is stated")

    # 3a. repeated lines (fixed before rewrites, so 'Fix all' removes them first)
    seen, dups = set(), []
    for ln in lines:
        key = ln.lower()
        if key in seen and len(ln) > 15:
            dups.append(ln)
        seen.add(key)
    if dups:
        add(
            "low",
            "dupes",
            "Remove repeated lines",
            "The same line appears more than once.",
            evidence=dups[:4],
            fixes=[{"op": "line", "find": d, "to": ""} for d in dict.fromkeys(dups)],
        )
    # 3b. weak / passive lines
    rewrites = list(dict.fromkeys((ln, new) for ln in lines if (new := _rewrite(ln))))
    if rewrites:
        add(
            "medium",
            "verbs",
            f"Rewrite {len(rewrites)} line{'s' if len(rewrites) > 1 else ''} to start with an action verb",
            "“Responsible for…”, “The candidate will…” and “Must have…” bury the point. Direct lines are easier to "
            "scan and match.",
            evidence=[f"{a}  →  {b}" for a, b in rewrites[:8]],
            fixes=[{"op": "line", "find": a, "to": b} for a, b in rewrites],
        )

    # 4. biased / exclusionary wording
    biased = [(w, alt) for w, alt in BIASED.items() if re.search(_phrase_re(w), t)]
    if biased:
        fixes = []
        for w, alt in biased:
            if alt:
                fixes.append({"op": "word", "find": w, "to": alt})
            else:  # an age, gender or marital-status condition: drop the line
                fixes += [{"op": "line", "find": ln, "to": ""} for ln in lines if re.search(_phrase_re(w), ln.lower())]
        add(
            "high",
            "inclusive",
            "Replace exclusionary wording",
            "These words put off qualified applicants and can breach equal-opportunity rules. Age, gender, marital "
            "status and appearance are never job requirements.",
            evidence=list(dict.fromkeys(next((ln for ln in lines if w in ln.lower()), w) for w, _ in biased))[:5],
            fixes=fixes,
        )

    # 5. clichés
    cliches = [(w, alt) for w, alt in CLICHES.items() if w in t and w not in BIASED]
    if cliches:
        add(
            "low",
            "cliche",
            "Swap clichés for plain descriptions",
            "Vague buzzwords don't tell candidates what the job needs.",
            evidence=[f"{w}  →  {alt}" for w, alt in cliches],
            fixes=[{"op": "word", "find": w, "to": alt} for w, alt in cliches],
        )

    # 6. missing structure
    if "requirements" not in secs and len(skills) >= 3:
        core, extra = skills[:4], skills[4:8]
        block = (
            ["Requirements:"]
            + ([f"- {yrs}+ years of relevant experience"] if yrs else [])
            + [f"- Hands-on experience with {', '.join(core[:-1])} and {core[-1]}"]
        )
        if extra:
            block.append(f"- Working knowledge of {', '.join(extra)}")
        add(
            "high",
            "requirements",
            "Add a Requirements section",
            "Skills are scattered through the text. A short list built from the skills you already mention makes the "
            f"must-haves clear. Built from: {', '.join(skills[:8])}.",
            fixes=[{"op": "append", "to": "\n".join(block)}],
        )
    if "responsibilities" not in secs:
        add(
            "high",
            "responsibilities",
            "Add what the person will do",
            "There's no Responsibilities section. List 4–6 day-to-day outcomes; it's the part candidates read first.",
        )
    if "requirements" in secs and "responsibilities" in secs:
        good.append("Clear Responsibilities and Requirements sections")

    # 7. experience consistency
    # Overall years only: "5+ years of Java" is a per-skill need and doesn't contradict "7+ years overall".
    yrs_lines = [(ln, int(m.group(1))) for ln in lines if (m := _EXPERIENCE_YEARS_RE.search(ln)) and not find_terms(ln)]
    distinct = sorted({y for _, y in yrs_lines})
    if len(distinct) > 1:
        add(
            "medium",
            "years",
            "Experience requirements disagree",
            f"The JD asks for {', '.join(f'{y}+' for y in distinct)} years in different places. Pick one number or "
            "a range.",
            evidence=[ln for ln, _ in yrs_lines][:4],
        )
    rl = (role or "").lower()
    if yrs is not None:
        if re.search(r"\b(junior|jr|intern|graduate|trainee|entry|fresher)\b", rl) and yrs >= 3:
            add(
                "high",
                "level",
                "Title and experience don't match",
                f"“{role}” is entry-level, but the JD asks for {yrs}+ years.",
                evidence=[ln for ln, y in yrs_lines if y == yrs][:2],
            )
        elif re.search(r"\b(senior|sr|lead|principal|staff|architect|manager|head)\b", rl) and yrs < 3:
            add(
                "medium",
                "level",
                "Title and experience don't match",
                f"“{role}” reads senior, but the JD only asks for {yrs}+ years.",
                evidence=[ln for ln, y in yrs_lines if y == yrs][:2],
            )
        elif len(distinct) <= 1:
            good.append(f"Experience requirement is clear ({yrs}+ years)")

    # 8. too many skills without priorities
    if len(skills) > 15 and "nice" not in secs:
        counts = {sk: sum(1 for ln in lines if re.search(_phrase_re(sk.lower()), ln.lower())) for sk in skills}
        once = [sk for sk, n in counts.items() if n <= 1][:8]
        add(
            "medium",
            "priorities",
            f"Separate must-haves from nice-to-haves ({len(skills)} skills listed)",
            "Long, unranked skill lists stop good candidates from applying. Keep 5–8 must-haves."
            + (f" Mentioned only once, so likely nice-to-have: {', '.join(once)}." if once else ""),
        )
    elif len(skills) >= 5:
        good.append(f"{len(skills)} concrete skills for matching")
    elif len(skills) < 3:
        add(
            "medium", "skills", "Name the tools and skills", "Few concrete skills were found, so matching will be weak."
        )

    # 9. very long lines
    long = [ln for ln in lines if len(ln.split()) > 40]
    if long:
        add(
            "low",
            "long",
            "Split very long sentences",
            "Lines over 40 words are hard to scan on job boards and phones.",
            evidence=[ln[:110] + "…" for ln in long[:3]],
        )
    return out, good


def _neutral(line: str) -> str | None:
    """The line with clichés and biased words swapped; None when it states a condition that must go entirely."""
    for w, alt in {**CLICHES, **BIASED}.items():
        if not re.search(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", line, re.I):
            continue
        if not alt:
            return None
        line = re.sub(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", alt, line, flags=re.I)
    return line


def _tailored_jd(role: str, secs: dict, skills: list[str], level: str, yrs: int | None) -> str:
    must = skills[:8]

    def fix(xs):
        return [(_rewrite(x) or x) for x in xs]

    intro = " ".join((secs.get("intro") or secs.get("about") or [])[:3]) or f"We're hiring a {role} to join our team."
    resp = fix(secs.get("responsibilities") or [])
    req = fix(
        secs.get("requirements")
        or ([f"{yrs}+ years of relevant experience"] if yrs else [])
        + [f"Hands-on experience with {s}" for s in must[:5]]
    )
    lines = [role or "Job title", "", intro]
    if resp:
        lines += ["", "What you'll do"] + [f"• {x}" for x in resp[:10]]
    lines += ["", "What you'll bring"] + [f"• {x}" for x in req[:10]]
    if secs.get("nice"):
        lines += ["", "Nice to have"] + [f"• {x}" for x in secs["nice"][:6]]
    if secs.get("benefits"):
        lines += ["", "What we offer"] + [f"• {x}" for x in secs["benefits"][:8]]
    lines += ["", *secs.get("meta", []), f"Level: {level}" + (f" · {yrs}+ years" if yrs else "")]
    out, seen = [], set()
    for ln in lines:
        neutral = _neutral(ln)
        if neutral is None or (neutral.strip() and neutral.lower() in seen):
            continue
        seen.add(neutral.lower())
        out.append(neutral)
    return "\n".join(out)


def _valid_fixes(fixes: list[dict], jd: str) -> list[dict]:
    """Keeps only fixes that can be applied: 'line' / 'word' must quote text that really is in the JD."""
    low, out = jd.lower(), []
    for f in fixes or []:
        op, find, to = f.get("op"), (f.get("find") or "").strip(), f.get("to") or ""
        if op in ("prepend", "append") and to.strip():
            out.append({"op": op, "to": to.strip()})
        elif op == "line" and find and find in jd or op == "word" and find and find.lower() in low:
            out.append({"op": op, "find": find, "to": to.strip()})
    return out


def _default_title(jd: str) -> str:
    first = next((ln.strip(" -•*:") for ln in jd.split("\n") if ln.strip()), "")
    return first if 0 < len(first) <= 80 and not first.endswith(".") else ""


def review(jd_text: str, title: str | None = None) -> dict:
    """The JdReview for one JD. `title` defaults to the JD's first line when that reads like a title."""
    jd = _norm(jd_text)
    role = (title or "").strip() or _default_title(jd)
    skills = skills_in(role + "\n" + jd)
    level, yrs = job_level(role), years_required(jd)
    secs = sections(jd)
    suggestions, strengths = _rule_suggestions(role, jd, secs, skills, yrs)
    suggestions = [{**s, "fixes": _valid_fixes(s["fixes"], jd)} for s in suggestions]
    quality = max(10, 100 - sum(SEVERITY_COST[s["severity"]] for s in suggestions))
    return {
        "title": role,
        "level": level,
        "years_required": yrs,
        "skills": skills,
        "quality": quality,
        "suggestions": suggestions,
        "strengths": strengths,
        "tailored_jd": _tailored_jd(role, secs, skills, level, yrs),
    }
