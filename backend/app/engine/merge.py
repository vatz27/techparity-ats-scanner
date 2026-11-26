"""Auto-Merge (FR-OPT-02): append the JD technologies the resume is missing, grouped by category."""

from collections import defaultdict

from app.engine.techkb import CATEGORIES

MERGE_HEADING = "ATS-ALIGNED SKILLS"


class NothingToMerge(ValueError):
    pass


def auto_merge(resume_text: str, missing: list[dict]) -> tuple[str, list[str]]:
    """Return the new resume text and the names that were added."""
    if not missing:
        raise NothingToMerge("Every requirement in the job description is already in the resume")
    # Experience, education and soft-skill gaps can't be closed by listing a keyword (Claude scans mark them).
    mergeable = [term for term in missing if term.get("mergeable", True)]
    if not mergeable:
        raise NothingToMerge("The remaining gaps are experience or education, which a keyword can't fix")

    by_category: dict[str, list[str]] = defaultdict(list)
    for term in mergeable:
        by_category[term["category"]].append(term.get("merge_term") or term["name"])
    order = [*CATEGORIES, *(c for c in by_category if c not in CATEGORIES)]
    lines = [f"• {category}: {', '.join(by_category[category])}" for category in order if category in by_category]

    text = resume_text.rstrip()
    # Merges always append at the end, so a later merge can extend the block an earlier one created.
    if MERGE_HEADING not in text:
        text += f"\n\n{MERGE_HEADING}"
    text += "\n" + "\n".join(lines) + "\n"
    added = [name for category in order for name in by_category.get(category, [])]
    return text, added
