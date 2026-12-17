"""Auto-Merge (FR-OPT-02): append the JD technologies the resume is missing, grouped by category.

The block it adds is a list of keywords, not evidence. A scan reads the resume without it (split_merged) and then
credits the block for the one thing it does: a keyword filter finds the words.
"""

import re
from collections import Counter, defaultdict

from app.engine.techkb import CATEGORIES

MERGE_HEADING = "ATS-ALIGNED SKILLS"
DEFAULT_MARKER = "•"
# The same markers as the frontend's bulletMarker (lib/checkin.ts), so Auto-Merge and Check-in agree.
_MARKER = re.compile(r"^\s*([-*•▪◦·‣●○■►➢✓–])\s+\S")
# A line of the block: "- Cloud & DevOps: Kubernetes, Terraform".
_MERGED_LINE = re.compile(r"^[^:]{2,60}:\s*(\S.*)$")


class NothingToMerge(ValueError):
    pass


def bullet_marker(lines: list[str]) -> str:
    """The resume's most used bullet marker ("-", "•", "▪"...), "•" when it has none; a tie goes to the first used."""
    counts = Counter(m[1] for m in map(_MARKER.match, lines) if m)
    return counts.most_common(1)[0][0] if counts else DEFAULT_MARKER


def merged_lines(lines: list[str]) -> dict[int, str]:
    """Line index -> the keywords on it ("" for the heading) of every block Auto-Merge added. A block ends at the first
    line that isn't one of its "Category: keywords" lines, so whatever the user wrote after it stays theirs."""
    found: dict[int, str] = {}
    inside = started = False
    for index, line in enumerate(lines):
        if MERGE_HEADING in line:
            inside, started = True, False
            found[index] = ""
        elif inside and (match := _MERGED_LINE.match(line)):
            started = True
            found[index] = match[1]
        elif line.strip() or started:  # blank lines only between the heading and its list
            inside = False
    return found


def split_merged(resume_text: str) -> tuple[str, str]:
    """(the resume with every Auto-Merge block blanked out, the keywords those blocks list). Lines are emptied, not
    removed, so line numbers still point into the full text."""
    lines = resume_text.splitlines()
    merged = merged_lines(lines)
    if not merged:
        return resume_text, ""
    own = "\n".join("" if index in merged else line for index, line in enumerate(lines))
    return own, "\n".join(filter(None, merged.values()))


def auto_merge(resume_text: str, missing: list[dict], declined: frozenset[str] = frozenset()) -> tuple[str, list[str]]:
    """Return the new resume text and the names that were added. `declined` holds the requirement ids the user told
    Skill Check-in they haven't done: those are genuine gaps, never listed as skills."""
    if not missing:
        raise NothingToMerge("Every requirement in the job description is already in the resume")
    if all(term.get("listed") for term in missing):
        raise NothingToMerge("The missing keywords are already listed. Show where you used them instead")
    # Experience, education and soft-skill gaps can't be closed by listing a keyword (Claude scans mark them).
    mergeable = [term for term in missing if term.get("mergeable", True)]
    if not mergeable:
        raise NothingToMerge("The remaining gaps are experience or education, which a keyword can't fix")
    mergeable = [term for term in mergeable if term.get("id") not in declined]
    if not mergeable:
        raise NothingToMerge("The remaining gaps are ones you told Skill Check-in you haven't done")

    by_category: dict[str, list[str]] = defaultdict(list)
    for term in mergeable:
        by_category[term["category"]].append(term.get("merge_term") or term["name"])
    order = [*CATEGORIES, *(c for c in by_category if c not in CATEGORIES)]
    marker = bullet_marker(resume_text.splitlines())
    lines = [
        f"{marker} {category}: {', '.join(by_category[category])}" for category in order if category in by_category
    ]

    text = resume_text.rstrip()
    # Merges always append at the end, so a later merge extends the block an earlier one created, if it is still last.
    existing = text.splitlines()
    if len(existing) - 1 not in merged_lines(existing):
        text += f"\n\n{MERGE_HEADING}"
    text += "\n" + "\n".join(lines) + "\n"
    added = [name for category in order for name in by_category.get(category, [])]
    return text, added
