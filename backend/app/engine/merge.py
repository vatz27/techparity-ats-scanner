"""Auto-Merge (FR-OPT-02): append the JD technologies the resume is missing, grouped by category."""

import re
from collections import Counter, defaultdict

from app.engine.techkb import CATEGORIES

MERGE_HEADING = "ATS-ALIGNED SKILLS"
DEFAULT_MARKER = "•"
# The same markers as the frontend's bulletMarker (lib/checkin.ts), so Auto-Merge and Check-in agree.
_MARKER = re.compile(r"^\s*([-*•▪◦·‣●○■►➢✓–])\s+\S")


class NothingToMerge(ValueError):
    pass


def bullet_marker(lines: list[str]) -> str:
    """The resume's most used bullet marker ("-", "•", "▪"...), "•" when it has none; a tie goes to the first used."""
    counts = Counter(m[1] for m in map(_MARKER.match, lines) if m)
    return counts.most_common(1)[0][0] if counts else DEFAULT_MARKER


def auto_merge(resume_text: str, missing: list[dict], declined: frozenset[str] = frozenset()) -> tuple[str, list[str]]:
    """Return the new resume text and the names that were added. `declined` holds the requirement ids the user told
    Skill Check-in they haven't done: those are genuine gaps, never listed as skills."""
    if not missing:
        raise NothingToMerge("Every requirement in the job description is already in the resume")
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
    # Merges always append at the end, so a later merge can extend the block an earlier one created.
    if MERGE_HEADING not in text:
        text += f"\n\n{MERGE_HEADING}"
    text += "\n" + "\n".join(lines) + "\n"
    added = [name for category in order for name in by_category.get(category, [])]
    return text, added
