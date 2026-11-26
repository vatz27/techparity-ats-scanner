"""Line edits to a resume's text. Pure: no I/O.

Lines are numbered like evidence_line, as indexes into resume_text.splitlines(). An edit names the text it expects
on the line, so an edit made against an older version is refused instead of overwriting a line that has changed.
Every edit in a batch refers to the lines as they were before the batch, so an insert never shifts another edit.
Two replacements of one line combine only when each adds text at its own place, as Parity Bridges do.
"""

MAX_EDITS = 20
MAX_LINE_CHARS = 1000
# A Skill Check-in bullet is one line of the user's own words, not a block of keywords.
MAX_INSERT_CHARS = 300


class StaleEdit(ValueError):
    """The line no longer holds the text the edit was made against."""


def _insertion(old: str, new: str) -> tuple[int, str] | None:
    """(position, added text) when `new` is `old` with one run of text added."""
    added = len(new) - len(old)
    if added <= 0:
        return None
    at = (k for k in range(len(old) + 1) if new[:k] == old[:k] and new[k + added :] == old[k:])
    return next(((k, new[k : k + added]) for k in at), None)


def _combine(index: int, old: str, news: list[str]) -> str:
    """The line's new text; several replacements must each add text at a different place in `old`."""
    if len(news) == 1:
        return news[0]
    insertions = [_insertion(old, new) for new in news]
    if None in insertions or len({k for k, _ in insertions}) < len(insertions):
        raise StaleEdit(f"Line {index + 1} is replaced twice in one change")
    for k, added in sorted(insertions, reverse=True):
        old = old[:k] + added + old[k:]
    return old


def apply_edits(resume_text: str, edits: list[dict]) -> str:
    """Apply `replace_line` and `insert_after_line` edits ({type, line, old, text}); every other line, and every line
    ending, is kept. Several inserts after one line keep their order."""
    lines = resume_text.splitlines(keepends=True)
    texts = [line.splitlines()[0] for line in lines]
    replaced: dict[int, list[str]] = {}
    inserted: dict[int, list[str]] = {}
    for edit in edits:
        index = edit["line"]
        if not 0 <= index < len(lines) or texts[index] != edit["old"]:
            raise StaleEdit(f"Line {index + 1} has changed since this report was made. Reload it and try again")
        target = inserted if edit.get("type") == "insert_after_line" else replaced
        target.setdefault(index, []).append(edit["text"])
    texts_after = {index: _combine(index, texts[index], news) for index, news in replaced.items()}
    out = []
    for index, (line, text) in enumerate(zip(lines, texts, strict=True)):
        ending = line[len(text) :]
        # The last line may have no line ending; inserted lines after it still need one between them.
        out.append((ending or "\n").join([texts_after.get(index, text), *inserted.get(index, [])]) + ending)
    return "".join(out)
