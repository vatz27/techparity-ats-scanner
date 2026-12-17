"""Truth Guard: what a recruiter spots in six seconds. Skills that are listed but never shown in a role, keywords
repeated too often, lines pasted from the job ad and Auto-Merge's keyword block.

Pure functions over the scan's rows, the parsed resume and vectors the scan has already embedded. Only one flag
changes the score: a resume with no role or project at all (a keyword dump) is capped at EVIDENCE_CAP.
"""

from dataclasses import asdict

import numpy as np

from app.engine.assess import keyword_pattern
from app.engine.merge import MERGE_HEADING
from app.engine.semantic.glossary import meaning
from app.engine.semantic.languages import unread_language
from app.engine.semantic.parse import WORK_SECTIONS, ParsedResume

TRUTH_MAX_REPEATS = 5
JD_COPY_SIM = 0.92
JD_COPY_MIN = 3
EVIDENCE_CAP = 50
# Sections that only claim a skill; experience and projects show it being used.
CLAIM_SECTIONS = {"skills", "summary"}


def _flag(kind: str, message: str, fix: str, *, requirement_id=None, term=None, line=None) -> dict:
    return {"kind": kind, "requirement_id": requirement_id, "term": term, "line": line, "message": message, "fix": fix}


def _lines_with(cv: ParsedResume, spellings: list[str]) -> list[tuple[int, str]]:
    """(line, section) of every unit that names one of the spellings."""
    patterns = [keyword_pattern(s) for s in spellings if len(s.strip()) >= 2]
    return [
        (line, section)
        for unit, line, section in zip(cv.units, cv.unit_lines, cv.unit_sections, strict=True)
        if any(p.search(unit) for p in patterns)
    ]


def _no_role_evidence(cv: ParsedResume) -> list[dict]:
    # A dated role, or a line under a real Experience or Projects heading (the heading alone is not enough).
    # In a language whose headings the parser doesn't know, not finding any says nothing about the person.
    if (
        cv.roles
        or any(
            section in WORK_SECTIONS and line not in cv.heading_lines
            for line, section in zip(cv.unit_lines, cv.unit_sections, strict=True)
        )
        or unread_language(cv.text)
    ):
        return []
    return [
        _flag(
            "no_role_evidence",
            f"No job or project with dates was found, so nothing shows where these skills were used. "
            f"The overall score is capped at {EVIDENCE_CAP}.",
            "Add an Experience or Projects section: each role with its dates and what you did there.",
            line=cv.unit_lines[0] if cv.units else None,
        )
    ]


def _unsupported(rows: list[dict], cv: ParsedResume) -> list[dict]:
    """Requirements the resume names only in its skills list or summary, never in a role."""
    flags, seen = [], set()
    for row in sorted(rows, key=lambda r: r["importance"] != "must"):
        term = row["literal"]
        if not term or term.lower() in seen:
            continue
        seen.add(term.lower())
        # GA4 in the skills list is backed by "Google Analytics 4" in a role.
        found = _lines_with(cv, [term, *row["keywords"], meaning(term) or ""])
        if found and {section for _, section in found} <= CLAIM_SECTIONS:
            flags.append(
                _flag(
                    "unsupported_claim",
                    f"{term} is listed but not shown in any role or project.",
                    f"Add a bullet to the role where you used {term}, or remove it if you haven't.",
                    requirement_id=row["id"],
                    term=term,
                    line=found[0][0],
                )
            )
    return flags


def _repetition(rows: list[dict], cv: ParsedResume) -> list[dict]:
    flags, seen = [], set()
    for row in rows:
        term = row["literal"]
        if not term or term.lower() in seen:
            continue
        seen.add(term.lower())
        count = len(keyword_pattern(term).findall(cv.text))
        if count > TRUTH_MAX_REPEATS:
            found = _lines_with(cv, [term])
            flags.append(
                _flag(
                    "repetition",
                    f"{term} appears {count} times. Repeating a keyword reads as stuffing.",
                    f"Keep {term} where you describe using it and cut the extra mentions.",
                    requirement_id=row["id"],
                    term=term,
                    line=found[0][0] if found else None,
                )
            )
    return flags


def _jd_copy(cv: ParsedResume, unit_vectors: np.ndarray, jd_vectors: dict[str, np.ndarray]) -> list[dict]:
    """Resume lines that are near copies of job-ad lines; flagged only when there are JD_COPY_MIN or more."""
    if not jd_vectors or not cv.units:
        return []
    ids = list(jd_vectors)
    similarity = unit_vectors @ np.stack([jd_vectors[i] for i in ids]).T
    closest = similarity.argmax(axis=1)
    copied = [i for i in range(len(cv.units)) if similarity[i, closest[i]] >= JD_COPY_SIM]
    if len(copied) < JD_COPY_MIN:
        return []
    return [
        _flag(
            "jd_copy",
            f"This line is almost word for word the job ad's {ids[closest[i]]}.",
            "Rewrite it in your own words: what you did, where, and the result.",
            requirement_id=ids[closest[i]],
            line=cv.unit_lines[i],
        )
        for i in copied
    ]


def _legacy_block(cv: ParsedResume) -> list[dict]:
    line = next((line for unit, line in zip(cv.units, cv.unit_lines, strict=True) if MERGE_HEADING in unit), None)
    if line is None:
        return []
    return [
        _flag(
            "legacy_block",
            f"The {MERGE_HEADING} block added by Auto-Merge is a keyword list with no context.",
            "Move each skill you have used into the role where you used it, then delete the block.",
            line=line,
        )
    ]


def credibility(
    rows: list[dict], cv: ParsedResume, unit_vectors: np.ndarray, jd_vectors: dict[str, np.ndarray]
) -> dict:
    """Flags, most serious first. `jd_vectors` maps requirement ids to the vectors of their JD lines."""
    flags = [
        *_no_role_evidence(cv),
        *_unsupported(rows, cv),
        *_repetition(rows, cv),
        *_jd_copy(cv, unit_vectors, jd_vectors),
        *_legacy_block(cv),
    ]
    return {"flags": flags, "unsupported_count": sum(f["kind"] == "unsupported_claim" for f in flags)}


def evidence_cap(result: dict) -> int | None:
    return EVIDENCE_CAP if any(f["kind"] == "no_role_evidence" for f in result["flags"]) else None


def resume_map(cv: ParsedResume) -> dict:
    return {
        "roles": [asdict(role) for role in cv.roles],
        "undated": [asdict(role) for role in cv.undated],
        "skills_lines": cv.skills_lines,
    }
