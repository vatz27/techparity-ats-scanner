"""The help chatbot: answers questions about this app from a fixed knowledge base, locally and for free.

Each entry has a few ways people ask the question. A question is matched by meaning (the same bge-small embeddings
the scan engine uses) plus a small bonus for shared words; below MIN_SCORE the bot says it isn't sure and offers the
closest topics instead of guessing. To teach it something new, add an entry to KB.
"""

import logging
import re
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from app.engine.semantic.embedder import embed

log = logging.getLogger(__name__)

MIN_SCORE = 0.72
RELATED = 3
WORD_BONUS = 0.08
# Without the model: two shared words with an entry make a confident match, one makes it a related topic.
WORDS_ONLY_BASE = MIN_SCORE - 2 * WORD_BONUS


@dataclass(frozen=True)
class Entry:
    title: str
    asks: tuple[str, ...]
    answer: str
    link: str | None = None
    link_label: str | None = None


KB: tuple[Entry, ...] = (
    Entry(
        "What this app does",
        (
            "what is this app",
            "what does techparity do",
            "how does this work",
            "what is an ATS scan",
            "explain the tool",
        ),
        "Skora scores your resume against a job description the way two readers would: a keyword ATS (Applicant "
        "Tracking System) that looks for the job's exact words, and a recruiter who also credits equivalent skills. "
        "It shows every requirement, the resume line that proves it, what is missing, and how to fix it.",
        "/audits/new",
        "Start a scan",
    ),
    Entry(
        "How to run a scan",
        (
            "how do I scan my resume",
            "how to start",
            "new audit",
            "upload resume",
            "how to check my resume against a job",
        ),
        "Open New Audit, paste or upload your resume (PDF, DOCX, TXT or MD, up to 5 MB) and paste the job "
        "description, then press Scan. The report opens in a second or two and is saved as version v1.0.",
        "/audits/new",
        "New Audit",
    ),
    Entry(
        "How the scoring model works",
        (
            "how is the score calculated",
            "how does the scoring work",
            "what model do you use",
            "is this AI",
            "how accurate is it",
            "how do you match skills",
        ),
        "The job description is split into requirements (must-have or nice-to-have). Each requirement is matched "
        "against your resume: exact words first, then equivalent tools (OpenShift counts for Kubernetes), then "
        "meaning, "
        "using a small open-source language model that runs on the server. Years, degrees and certifications have "
        "their own checks. Every score is computed by code from those matches, so the same input always gives the "
        "same score, and every match links to the resume line it came from.",
    ),
    Entry(
        "Overall match score",
        ("what is the overall match", "what does overall score mean", "why is my overall score low", "overall percent"),
        "Overall match is 70% the Recruiter view (credit per requirement, equivalents included) and 30% the Keyword "
        "ATS view, then capped if your field is different from the job's (75 for an adjacent field, 35 for a "
        "different one). 75%+ is a strong match, 50-74% partial, under 50% weak.",
    ),
    Entry(
        "ATS view vs Recruiter view",
        (
            "what is the ATS view",
            "what is the recruiter view",
            "difference between ATS and recruiter score",
            "why is my ATS score lower than recruiter",
            "keyword ATS score",
        ),
        "The Keyword ATS view scores what an applicant tracking system checks: hard-skill keywords (35%), must-have "
        "keywords (15%), required experience and education (15%), job title match (10%), keywords inside your work "
        "history (10%), readable format (10%) and soft skills (5%). The 'ATS score breakdown' card shows each one. "
        "The Recruiter view gives credit for equivalents a person would accept. A big gap between them means you "
        "have the skills but not the job's words: use the Evidence map's 'Bridge wording' to name them.",
    ),
    Entry(
        "Score breakdown by category",
        (
            "what are categories",
            "category scorecard",
            "what is biggest hidden gap",
            "what does weight mean",
            "est match column",
        ),
        "The job's requirements are grouped into categories (Architecture, Backend & APIs, Experience & Role "
        "Scope...). "
        "Weight is each category's share of the job; Est. match is how much of it your resume covers. Key alignments "
        "are what you have, Gaps are what is missing (MUST marks a must-have). The Biggest hidden gap is the heavy "
        "category losing you the most points.",
    ),
    Entry(
        "Experience & Role Scope",
        ("what is experience and role scope", "years of experience check", "leadership requirements", "soft skills"),
        "Experience & Role Scope groups the job's years-of-experience, leadership and soft-skill requirements "
        "(stakeholder management, mentoring, communication), since together they decide whether you fit the level of "
        "the role. Years are read from the dates of your roles.",
    ),
    Entry(
        "Evidence map",
        ("what is the evidence map", "which line proves the skill", "show resume line for requirement"),
        "The Evidence map lists every requirement next to your resume. Click a requirement to see the line that "
        "supports it, or a resume line to see which requirements it supports. 'ATS can't see it' marks skills you "
        "have but describe in different words.",
    ),
    Entry(
        "Improving my score",
        (
            "how do I improve my score",
            "how to increase match",
            "how to fix missing skills",
            "what should I change in my resume",
            "tips",
        ),
        "Start with the Biggest hidden gap and the must-have gaps. If you have a missing skill, use Check in to add "
        "one "
        "real bullet about it under the right role. If you have an equivalent, accept the Bridge wording so the ATS "
        "sees "
        "the job's term. Then re-scan: each change is saved as a new version so you can compare.",
    ),
    Entry(
        "Skill Check-in",
        ("what is check in", "skill check-in", "have you done this question", "add a bullet for a missing skill"),
        "Skill Check-in asks 'Have you done this?' for each gap, biggest score gain first. Answer Yes or Some and "
        "describe "
        "what you did: it writes one bullet in your words under the role you pick, adds the term to your skills line, "
        "and re-scans. No marks it as a genuine gap that is never asked again.",
    ),
    Entry(
        "Auto-Merge",
        ("what is auto merge", "add missing keywords automatically", "auto-merge"),
        "Auto-Merge appends the missing keywords to this report's copy of your resume and saves a new version; "
        "your saved resume doesn't change. Listed keywords raise the ATS view only: a must-have counts as met, and the "
        "recruiter view rises, once a role shows you used it. Check-in adds that evidence.",
    ),
    Entry(
        "Credibility and Truth Guard",
        ("what is credibility", "truth guard", "listed not shown", "keyword stuffing", "repeated keyword warning"),
        "Credibility flags what a recruiter would question: a skill only listed in your skills section but never shown "
        "in "
        "a role, a keyword repeated too often, or lines copied from the job ad. 'Back it up' adds a real bullet; "
        "'Remove from line' takes the skill out.",
    ),
    Entry(
        "Resume health",
        ("what is resume health", "parse check", "is my resume ATS friendly", "format check", "tables and columns"),
        "Resume health is advice, never a score: whether an ATS can read your file (tables, columns, images, headers), "
        "your contact details, standard section headings, dates, job title match and bullet strength (numbers, weak "
        "openers, buzzwords). Upload a PDF or DOCX to get the file checks too.",
    ),
    Entry(
        "Apply-or-Skip Triage",
        ("what is triage", "compare many jobs", "which job should I apply to", "apply or skip"),
        "Triage scans up to 20 job descriptions against one resume and gives each a verdict: Apply now, Tailor first, "
        "Stretch or Skip, with the rule behind it, plus the must-haves missing from most of them. Nothing is saved.",
        "/triage",
        "Open Triage",
    ),
    Entry(
        "Versions and re-scan",
        ("what are versions", "v1.0 v1.1", "re-scan", "compare versions", "before and after", "history"),
        "Every change (Check-in, Bridge wording, Auto-Merge, Re-scan) saves a new version; earlier versions never "
        "change. "
        "The report shows Before -> Now per category and a trend chart in Version history.",
    ),
    Entry(
        "Export and download",
        ("download report", "export pdf", "export word", "download my resume", "print report"),
        "Use the Export menu at the top of a report: the report as PDF, Word or text, or the resume of the version "
        "you are viewing as Word or text.",
    ),
    Entry(
        "Free trial and expiry",
        (
            "how long is the free trial",
            "when does my account expire",
            "trial expired",
            "why can't I scan",
            "expiry date",
        ),
        "New accounts get a free trial (7 days unless the admin changed it). Your profile shows the end date. After it "
        "ends you can still sign in, read your saved reports and resumes, edit resumes and change templates. Job "
        "seekers need a membership for new scans, uploads, AI fixes and triage; employers need one to upload and rank "
        "resumes in Talent Match.",
        "/profile",
        "My profile",
    ),
    Entry(
        "Membership and pricing",
        ("how much does it cost", "membership", "pricing", "plans", "how to pay", "subscribe", "become a member"),
        "Membership removes the trial limit. The plans and prices are on the home page and your profile. Online "
        "payment is coming soon; until then an administrator activates your membership. Choosing a plan shows the "
        "administrator's email address.",
        "/#membership",
        "See plans",
    ),
    Entry(
        "My profile",
        ("edit my profile", "change my name", "update phone number", "my account", "subscription info"),
        "Click your name at the top right to open your profile. You can change your name, target role and contact "
        "number, and see your trial or membership status.",
        "/profile",
        "My profile",
    ),
    Entry(
        "Signing in with Google",
        (
            "how do I sign in",
            "how do I create an account",
            "sign up",
            "forgot password",
            "can't log in",
            "account inactive",
        ),
        "Sign in with your Google account: there are no passwords to remember or reset. The first time, a new account "
        "with a free trial is made for your Google email, or you are linked to the account an administrator invited "
        "you to with that email. If sign-in says your account is inactive, an administrator has to reactivate it.",
        "/login",
        "Sign in",
    ),
    Entry(
        "Privacy",
        ("who can see my resume", "is my data private", "privacy", "data sharing", "do you send my resume to AI"),
        "Your audits and resumes are visible to you and to the site administrators. Employers see a resume only if "
        "you tick 'Let employers on Skora find this resume' in the Resume builder (it's off by default): it can "
        "then appear in their Suggested profiles, and an employer who emails you keeps a copy of its text in their "
        "candidate pool for 180 days. Scans run on this server with an open-source model; nothing is sent to an "
        "outside AI service unless the administrator turned on the optional Claude engine.",
    ),
    Entry(
        "Limits",
        ("file size limit", "daily limit", "how many scans per day", "quota", "too many requests"),
        "Uploads can be up to 5 MB, and resume or job text up to 60,000 characters. Each account has daily limits: "
        "30 scans, 40 uploads, 60 triaged jobs, 40 Talent Match runs, and 40 Tech Search insight loads plus 60 "
        "lookups. They reset at midnight UTC. A candidate pool holds up to 200 resumes.",
    ),
    Entry(
        "Tech Search",
        (
            "what is tech search",
            "tech search",
            "technology dictionary",
            "equivalent technologies",
            "parity",
            "look up a technology",
        ),
        "Tech Search (any signed-in account) shows facts about the technologies in your latest resume: a Wikipedia "
        "summary, Stack Overflow activity and related tools, and looks up any technology you type. Only technology "
        "names are sent to those sites, never your resume. It also searches the built-in technology dictionary: each "
        "tool's aliases, its equivalents (which earn partial credit) and modern replacements.",
        "/tech-search",
        "Open Tech Search",
    ),
    Entry(
        "Resume builder (Resume Studio)",
        (
            "resume studio",
            "resume builder",
            "how do I build a resume",
            "create a resume from a template",
            "resume templates",
            "let employers find my resume",
        ),
        "The Resume builder starts a resume five ways: upload a PDF, DOCX, TXT or MD file (up to 5 MB), paste text, "
        "fill an 8-step form with a live preview, import the basics of a public LinkedIn profile, or copy a saved "
        "resume. Pick one of 28 templates (each shows its ATS rating) and save it as a PDF from the print dialog. The "
        "review page adds AI suggestions, tailoring to a job, a cover letter and suggested jobs.",
        "/resumes/new",
        "Open the resume builder",
    ),
    Entry(
        "Live job search",
        (
            "job search",
            "find jobs",
            "suggested jobs",
            "live jobs",
            "jobs that match my resume",
            "where do the jobs come from",
        ),
        "Suggested jobs, on a resume's review page and on a scan report, searches free job boards (Himalayas, "
        "Remotive, Jobicy and Arbeitnow) by role, technology and country, and scores each job against your resume on "
        "skills, title, level and years. Only the search words are sent, never your resume. Jobs you mark as applied "
        "are remembered in this browser only. Links to LinkedIn, Indeed, Glassdoor and Google Jobs are there too.",
        "/dashboard",
        "Application Hub",
    ),
    Entry(
        "Hiring Hub and job openings",
        (
            "hiring hub",
            "how do I post a job",
            "create a job opening",
            "hiring dashboard",
            "review my job description",
            "suggested profiles",
            "email a candidate",
        ),
        "Employer accounts open jobs in the Hiring Hub: role, client, location, status, expiry date, years, skills and "
        "the job description, which Enhance with AI can tidy up. Jobs stay private to you; they aren't published to "
        "job boards. Each job's review scores the description's quality (vague, inflated or biased wording) and the "
        "keywords candidates are scored on. Suggested profiles ranks resumes from job seekers who chose to let "
        "employers find them, plus your own candidate pool; emailing someone adds them to your pool as Contacted.",
        "/hiring",
        "Open the Hiring dashboard",
    ),
    Entry(
        "Talent Match and candidate pool",
        (
            "what is talent match",
            "talent match",
            "rank resumes",
            "candidate pool",
            "upload candidate resumes",
            "blind mode",
        ),
        "Talent Match, for employer accounts, ranks the resumes you received against one job description. Upload up "
        "to 20 files at a time (5 MB each, 200 in your pool) after confirming you obtained them lawfully. Each run "
        "ranks the whole pool with reasons: matched and missing skills, and total, relevant and required years. "
        "Blind mode is on by default (Candidate #id until you shortlist), nobody is rejected automatically, and you "
        "can compare up to three and export CSV. Uploaded resumes are deleted after 180 days.",
        "/hire",
        "Open Talent Match",
    ),
    Entry(
        "Interview prep",
        ("interview prep", "interview questions", "prepare for the interview", "STAR answers"),
        "Every scan report has an Interview prep section: up to 8 questions the job is likely to raise, with talking "
        "points quoted from your own resume. Met must-haves get a STAR outline, equivalents an honest bridge, and "
        "missing must-haves a question about the gap with a learning plan. It is built from the saved scan, so it "
        "uses no scan.",
    ),
    Entry(
        "Path to 85%",
        (
            "path to 85",
            "how do I reach 85",
            "lift plan",
            "which fixes raise my score the most",
            "fewest changes for a strong match",
        ),
        "Path to 85% on a scan report shows what is already working, then the fewest fixes (at most 8) that would "
        "lift your overall match to 85%, with an estimated before and after. Steps are things like answering Skill "
        "Check-in, using the job's exact word, adding evidence under a role, or listing a skill you really have. If "
        "your field differs from the job's, the target drops to the cap (75 or 35) and the plan says why.",
    ),
    Entry(
        "Cover letter",
        ("cover letter", "write a cover letter", "generate a cover letter"),
        "There are two. On a scan report, Cover letter drafts a 180-250 word letter from the requirements you met, "
        "quoting the resume lines that prove them and never mentioning gaps; download it as Word or text. On a "
        "resume's review page, the Cover letter tab writes one for a company and role you enter; that one needs an "
        "active trial or membership.",
    ),
    Entry(
        "Must-have vs nice-to-have",
        ("what is must have", "must-have requirements", "nice to have", "required vs preferred"),
        "Requirements under headings like Requirements or Must have count double; those under Nice to have or "
        "Preferred "
        "count once. Missing must-haves are marked MUST and hurt the score most.",
    ),
    Entry(
        "Domain fit",
        ("what is domain fit", "different field", "score capped", "adjacent field", "career change"),
        "Domain fit compares your whole resume with the whole job. Same field: no cap. Adjacent field: the overall "
        "score "
        "is capped at 75. Different field: capped at 35, because most requirements won't transfer.",
    ),
)

_WORD = re.compile(r"[a-z0-9+#.]+")
_STOP = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "do",
    "does",
    "i",
    "my",
    "me",
    "to",
    "of",
    "in",
    "on",
    "for",
    "and",
    "or",
    "what",
    "how",
    "why",
    "can",
    "it",
    "this",
    "you",
    "your",
    "with",
    "be",
    "should",
    "when",
    "which",
    "who",
    "s",
}


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 1}


@lru_cache(maxsize=1)
def _index() -> tuple[np.ndarray, list[int]]:
    """One vector per (entry, phrasing); the second list maps each row back to its entry."""
    texts, owners = [], []
    for i, entry in enumerate(KB):
        for text in (entry.title, *entry.asks):
            texts.append(text)
            owners.append(i)
    return embed(texts), owners


def _meaning_scores(question: str) -> dict[int, float]:
    """Each entry's closest phrasing by meaning. When the model can't load or run, every entry scores
    WORDS_ONLY_BASE instead, so the bot still answers by shared words rather than failing the request."""
    try:
        vectors, owners = _index()
        sims = vectors @ embed([question])[0]
    # Like the scan engine, the local model can fail in many ways (download, ONNX runtime); the help bot must not.
    except Exception:
        log.exception("Help bot model unavailable; matching by shared words only")
        return dict.fromkeys(range(len(KB)), WORDS_ONLY_BASE)
    best: dict[int, float] = {}
    for row, owner in enumerate(owners):
        best[owner] = max(best.get(owner, -1.0), float(sims[row]))
    return best


def ask(question: str) -> tuple[Entry | None, list[Entry], bool]:
    """The best entry (None when nothing is close), up to RELATED other close entries, and whether the best is a
    confident match."""
    asked = _words(question)
    best = _meaning_scores(question)
    for i, entry in enumerate(KB):
        shared = asked & _words(" ".join((entry.title, *entry.asks)))
        best[i] += WORD_BONUS * min(len(shared), 2)
    ranked = sorted(best, key=best.get, reverse=True)
    top = ranked[0]
    confident = best[top] >= MIN_SCORE
    related = [KB[i] for i in ranked[1 : 1 + RELATED] if best[i] >= MIN_SCORE - 0.1]
    return (KB[top] if confident else None), (related if confident else [KB[i] for i in ranked[:RELATED]]), confident
