"""Skill Check-in's skills-line edit: the job's word for an answered gap, appended to the resume's skills line.

A Check-in may change an existing line only this way: the line keeps its text and gains a list of terms, each one a
JD keyword or the name of a requirement the user answered Yes or Some to.
"""

import re

from app.engine.edits import _insertion

_LIST_SEPARATORS = re.compile(r"\s*[,;|•·]\s*")


def answered_terms(bullets: list[dict], answered: set[str]) -> set[str]:
    """Lower-cased JD keywords and labels of the requirements answered Yes or Some."""
    terms = set()
    for bullet in bullets:
        if bullet.get("id") in answered:
            names = [*(bullet.get("keywords") or []), *(t["name"] for t in bullet.get("terms", []))]
            terms |= {name.strip().lower() for name in names if name.strip()}
    return terms


def appends_terms(old: str, new: str, terms: set[str]) -> bool:
    """Whether `new` is `old` with only a list of `terms` (and separators) added."""
    found = _insertion(old, new)
    if found is None:
        return False
    added = [part for part in _LIST_SEPARATORS.split(found[1].strip()) if part]
    return bool(added) and all(part.lower() in terms for part in added)
