"""ATS readiness of a Resume builder resume: ten weighted checks on its structure and wording (ported from
Profiletemplate's python_engine.ats). Separate from a job scan: this needs no job description."""

import re

from app.studio.text import lines_of, plain

TYPOS = {
    "experiance": "experience",
    "managment": "management",
    "developement": "development",
    "recieve": "receive",
    "acheive": "achieve",
    "acheived": "achieved",
    "sucessfully": "successfully",
    "succesful": "successful",
    "teh": "the",
    "responsiblity": "responsibility",
    "seperate": "separate",
    "occured": "occurred",
    "enviroment": "environment",
    "comunication": "communication",
    "knowlege": "knowledge",
    "proffesional": "professional",
    "buisness": "business",
    "begining": "beginning",
    "accomodate": "accommodate",
    "maintainance": "maintenance",
}
STRONG_VERBS = {
    "achieved",
    "architected",
    "automated",
    "built",
    "championed",
    "contributed",
    "created",
    "cut",
    "delivered",
    "designed",
    "developed",
    "directed",
    "drove",
    "engineered",
    "established",
    "expanded",
    "generated",
    "grew",
    "implemented",
    "improved",
    "increased",
    "introduced",
    "launched",
    "led",
    "managed",
    "mentored",
    "negotiated",
    "optimized",
    "optimised",
    "orchestrated",
    "owned",
    "pioneered",
    "reduced",
    "redesigned",
    "scaled",
    "secured",
    "spearheaded",
    "streamlined",
    "trained",
    "transformed",
    "won",
    "accelerated",
    "boosted",
    "coordinated",
    "conducted",
    "analyzed",
    "analysed",
    "authored",
    "published",
    "taught",
    "supervised",
    "resolved",
    "closed",
    "migrated",
    "modernised",
    "modernized",
    "integrated",
    "deployed",
    "configured",
    "administered",
    "partnered",
    "upgraded",
    "refactored",
    "standardised",
    "standardized",
    "enabled",
    "replaced",
    "tested",
    "wrote",
    "maintained",
    "supported",
    "collaborated",
    "documented",
    "provided",
    "planned",
    "organised",
    "organized",
    "prepared",
    "handled",
}
WORD = re.compile(r"[A-Za-z']+")


def dicts(value) -> list[dict]:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def _texts(data: dict) -> list[str]:
    out = [plain(data.get("summary"))]
    for e in dicts(data.get("experience")):
        out += [plain(e.get("role")), plain(e.get("company")), *lines_of(e.get("bullets"))]
    for p in dicts(data.get("projects")):
        out += [plain(p.get("name")), plain(p.get("desc")), plain(p.get("role")), *lines_of(p.get("responsibilities"))]
    out += lines_of(data.get("achievements"))
    return out


def typo_list(data: dict) -> list[str]:
    return [w for t in _texts(data) for w in WORD.findall(t) if w.lower() in TYPOS]


def is_strong(bullet: str) -> bool:
    match = WORD.search(bullet)
    return bool(match) and match.group(0).lower() in STRONG_VERBS


def ats(data: dict) -> dict:
    """{score, grade, checks: [{id, ok, weight, label, fix}], stats}. `fix` names the AI action that helps, if any."""
    data = data if isinstance(data, dict) else {}
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    exp = dicts(data.get("experience"))
    bullets = [b for e in exp for b in lines_of(e.get("bullets"))]
    quantified = [b for b in bullets if re.search(r"\d", b)]
    strong = [b for b in bullets if is_strong(b)]
    words = len(plain(data.get("summary")).split())
    skills = lines_of(data.get("skills"))
    typos = typo_list(data)
    fresher = str(data.get("level") or "") == "Fresher"
    checks = [
        (
            "contact",
            all(plain(personal.get(k)).strip() for k in ("name", "email", "phone", "location")),
            10,
            "Contact details complete (name, email, phone, location)",
            None,
        ),
        ("linkedin", bool(plain(personal.get("linkedin")).strip()), 5, "LinkedIn URL included", None),
        ("summary", 35 <= words <= 110, 12, f"Summary is 35–110 words (now {words})", "summary"),
        (
            "experience",
            bool(exp) or (fresher and bool(dicts(data.get("projects")))),
            12,
            "At least one work experience (or projects for freshers)",
            None,
        ),
        (
            "bullets_count",
            bool(exp) and all(len(lines_of(e.get("bullets"))) >= 3 for e in exp),
            10,
            "Every role has 3+ bullet points",
            "bullets",
        ),
        (
            "quantified",
            bool(bullets) and len(quantified) / len(bullets) >= 0.6,
            14,
            f"60%+ bullets show measurable impact ({len(quantified)}/{len(bullets)})",
            "bullets",
        ),
        (
            "verbs",
            bool(bullets) and len(strong) == len(bullets),
            12,
            f"Bullets start with strong action verbs ({len(strong)}/{len(bullets)})",
            "bullets",
        ),
        (
            "spelling",
            not typos,
            10,
            f"{len(typos)} spelling issue(s) found" if typos else "No spelling issues found",
            "typos",
        ),
        ("skills", len(skills) >= 8, 8, f"8+ relevant skills listed (now {len(skills)})", "skills"),
        ("education", bool(dicts(data.get("education"))), 7, "Education included", None),
    ]
    score = sum(weight for _, ok, weight, _, _ in checks if ok)
    if score >= 80:
        grade = "Strong — ready to send"
    elif score >= 60:
        grade = "Good — a few fixes will help"
    else:
        grade = "Needs work — apply the suggestions"
    return {
        "score": score,
        "grade": grade,
        "checks": [{"id": i, "ok": ok, "weight": w, "label": label, "fix": fix} for i, ok, w, label, fix in checks],
        "stats": {
            "bullets": len(bullets),
            "quantified": len(quantified),
            "strong": len(strong),
            "typos": typos,
            "summary_words": words,
            "skills": len(skills),
        },
    }
