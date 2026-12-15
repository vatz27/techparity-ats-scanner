"""Text helpers: rich text (a small HTML subset) to plain text and back, a sanitiser for stored rich text, and the
plain-text rendering of a Resume builder resume that scans read."""

import html
import re
from collections.abc import Callable
from html.parser import HTMLParser
from typing import Any

_TAG = re.compile(r"<[^>]*>")
_BREAK = re.compile(r"<\s*(br|/li|/p|/div|/h[1-6])\s*/?>", re.I)
_LIST_ITEM = re.compile(r"<\s*li\b[^>]*>", re.I)
# Opening and closing block tags: either one starts a new line (Chrome saves "text<div>line 2</div>").
_BLOCK = re.compile(r"<\s*/?\s*(?:br|p|div|li|h[1-6]|ul|ol)\b[^>]*>", re.I)
_BULLET = re.compile(r"^\s*(?:[-•*▪●◦·]|\d+[.)])\s+")


def plain(value) -> str:
    """Removes tags (line-breaking tags become spaces) and decodes entities. Resume fields hold a small HTML subset
    from the editor; scans and rules work on plain text."""
    if value is None or isinstance(value, (dict, list)):
        return ""
    text = str(value)
    if "<" not in text and "&" not in text:
        return text
    text = _BREAK.sub(" ", text)
    text = _TAG.sub("", text)
    text = html.unescape(text).replace("\xa0", " ")
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def plain_data(obj):
    """Deep copy of resume data with every string converted to plain text."""
    if isinstance(obj, str):
        return plain(obj)
    if isinstance(obj, list):
        return [plain_data(x) for x in obj]
    if isinstance(obj, dict):
        return {k: plain_data(v) for k, v in obj.items()}
    return obj


def lines_of(value) -> list[str]:
    """A list field (or a newline-separated string) as non-empty plain-text lines."""
    if isinstance(value, str):
        value = value.split("\n")
    if not isinstance(value, list):
        return []
    out = []
    for item in value:
        text = plain(item).strip()
        if text:
            out.append(text)
    return out


def html_to_text(markup: str) -> str:
    """Rich-text job description to plain text: one line per paragraph or list item, list items as "- " bullets."""
    if not markup:
        return ""
    text = _LIST_ITEM.sub("\n- ", markup)
    text = _BLOCK.sub("\n", text)
    text = _TAG.sub("", text)
    text = html.unescape(text).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line and line != "-")


def text_to_html(text: str, is_heading: Callable[[str], bool] | None = None) -> str:
    """Plain text back to the editor's rich text: bullets become a list, heading lines become bold paragraphs."""
    parts: list[str] = []
    items: list[str] = []

    def flush() -> None:
        if items:
            parts.append("<ul>" + "".join(f"<li>{html.escape(item, quote=False)}</li>" for item in items) + "</ul>")
            items.clear()

    for raw in (text or "").replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            flush()
            continue
        if _BULLET.match(line):
            items.append(_BULLET.sub("", line).strip())
            continue
        flush()
        heading = line.rstrip(":").strip()
        if (len(line) <= 60 and line.endswith(":")) or (is_heading is not None and is_heading(heading)):
            parts.append(f"<p><b>{html.escape(heading, quote=False)}</b></p>")
        else:
            parts.append(f"<p>{html.escape(line, quote=False)}</p>")
    flush()
    return "".join(parts)


ALLOWED_TAGS = {"p", "br", "b", "strong", "i", "em", "u", "ul", "ol", "li", "h1", "h2", "h3", "h4", "div", "span"}
_DROP_CONTENT = {"script", "style", "iframe", "object", "template", "noscript"}


class _Sanitiser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in _DROP_CONTENT:
            self.skip += 1
        elif tag in ALLOWED_TAGS and not self.skip:
            self.out.append(f"<{tag}>")

    def handle_startendtag(self, tag, attrs):
        if tag in ALLOWED_TAGS and not self.skip:
            self.out.append("<br>" if tag == "br" else f"<{tag}></{tag}>")

    def handle_endtag(self, tag):
        if tag in _DROP_CONTENT:
            self.skip = max(0, self.skip - 1)
        elif tag in ALLOWED_TAGS and tag != "br" and not self.skip:
            self.out.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data, quote=False))


def sanitize_html(markup: str) -> str:
    """Keeps only simple formatting tags, without attributes, so stored rich text can't carry script or links."""
    parser = _Sanitiser()
    parser.feed(markup or "")
    parser.close()
    return "".join(parser.out)


def _when(start, end, current) -> str:
    start, end = plain(start).strip(), plain(end).strip()
    if current:
        end = "Present"
    if start and end:
        return f"{start} - {end}"
    return start or end


def _joined(*parts) -> str:
    return ", ".join(x for x in (plain(p).strip() for p in parts) if x)


def _experience_head(e: dict) -> str:
    """A role's heading line as render_text writes it: "Role, Company, Location (start - end)"."""
    head = _joined(e.get("role"), e.get("company"), e.get("location"))
    when = _when(e.get("start"), e.get("end"), e.get("current"))
    return f"{head} ({when})" if head and when else head or when


def render_text(data: dict) -> str:
    """The plain-text resume a scan reads: contact block, then one section per heading, bullets as "- " lines."""
    data = data if isinstance(data, dict) else {}
    personal = data.get("personal") if isinstance(data.get("personal"), dict) else {}
    out: list[str] = []
    name = plain(personal.get("name")).strip()
    if name:
        out.append(name)
    keys = ("headline", "email", "phone", "location", "linkedin", "github", "website")
    contact = [c for c in (plain(personal.get(k)).strip() for k in keys) if c]
    if contact:
        out.append(" | ".join(contact))

    def section(title: str, body: list[str]) -> None:
        if body:
            out.extend(["", title, *body])

    summary = plain(data.get("summary")).strip()
    section("SUMMARY", [summary] if summary else [])

    exp: list[str] = []
    for e in data.get("experience") or []:
        if not isinstance(e, dict):
            continue
        head = _experience_head(e)
        if head:
            exp.append(head)
        exp += [f"- {b}" for b in lines_of(e.get("bullets"))]
    section("EXPERIENCE", exp)

    projects: list[str] = []
    for p in data.get("projects") or []:
        if not isinstance(p, dict):
            continue
        name = " · ".join(x for x in (plain(p.get("name")).strip(), plain(p.get("org")).strip()) if x)
        head = _joined(name, p.get("role"))
        when = _when(p.get("start"), p.get("end"), p.get("current"))
        if head or when:
            projects.append(f"{head} ({when})" if head and when else head or when)
        desc = plain(p.get("desc")).strip()
        if desc:
            projects.append(desc)
        projects += [f"- {r}" for r in lines_of(p.get("responsibilities"))]
        tech = lines_of(p.get("skills"))
        if tech:
            projects.append("Technologies: " + ", ".join(tech))
    section("PROJECTS", projects)

    education: list[str] = []
    for e in data.get("education") or []:
        if not isinstance(e, dict):
            continue
        head = _joined(e.get("degree"), e.get("school"))
        when = _when(e.get("start"), e.get("end"), False)
        line = f"{head} ({when})" if head and when else head or when
        score = plain(e.get("score")).strip()
        if score:
            line = f"{line}, {score}" if line else score
        if line:
            education.append(line)
    section("EDUCATION", education)

    skills = lines_of(data.get("skills"))
    section("SKILLS", [", ".join(skills)] if skills else [])

    certs: list[str] = []
    for c in data.get("certifications") or []:
        if not isinstance(c, dict):
            continue
        line = _joined(c.get("name"), c.get("issuer"))
        year = plain(c.get("year")).strip()
        if line:
            certs.append(f"- {line} ({year})" if year else f"- {line}")
    section("CERTIFICATIONS", certs)

    languages = lines_of(data.get("languages"))
    section("LANGUAGES", [", ".join(languages)] if languages else [])
    section("ACHIEVEMENTS", [f"- {a}" for a in lines_of(data.get("achievements"))])
    return "\n".join(out).strip()


# ---------------------------------------------------------------- report edits back into the structured resume

_MARKER = re.compile(r"^\s*(?:[-*•▪◦·‣●○■►➢✓–]|\d{1,2}[.)])\s+")
_ITEM_SPLIT = re.compile(r"\s*[,;|•·]\s*")
_LABEL = re.compile(r"^[A-Za-z][\w &+.-]{0,40}:\s*")


def _bare(text: str) -> str:
    return _MARKER.sub("", text).strip()


def _key(text) -> str:
    """A line or field compared by its words: plain text, no bullet marker, single spaces, any case."""
    return re.sub(r"\s+", " ", _bare(plain(text))).casefold()


def _item_key(text: str) -> str:
    return _key(_LABEL.sub("", text.strip()))


def _items(line: str) -> list[str]:
    return [item for item in _ITEM_SPLIT.split(_bare(line)) if _item_key(item)]


def _dict_list(value) -> list[dict]:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def _bullet_lists(data: dict) -> list[list]:
    """Every list of one-line strings a scanned line can come from: role bullets, project duties, achievements."""
    lists = [e.get("bullets") for e in _dict_list(data.get("experience"))]
    lists += [p.get("responsibilities") for p in _dict_list(data.get("projects"))]
    lists.append(data.get("achievements"))
    return [x for x in lists if isinstance(x, list)]


def _field_slots(data: dict) -> list[tuple[Any, Any]]:
    """(container, key) of every string field a scanned line can be: bullets, the summary, project descriptions."""
    slots: list[tuple[Any, Any]] = [(lst, i) for lst in _bullet_lists(data) for i in range(len(lst))]
    slots.append((data, "summary"))
    slots += [(p, "desc") for p in _dict_list(data.get("projects"))]
    return [(box, at) for box, at in slots if isinstance(box[at], str)]


def _write(box: Any, at: Any, text: str) -> None:
    """A rich-text field keeps its markup rules: the new text is escaped when the field holds HTML."""
    old = box[at]
    new = html.escape(text, quote=False) if "<" in old else text
    if not new and isinstance(box, list):
        del box[at]
    else:
        box[at] = new


def _replace_field(data: dict, old: str, new: str) -> bool:
    key = _key(old)
    hits = [slot for slot in _field_slots(data) if _key(slot[0][slot[1]]) == key]
    if len(hits) == 1:
        _write(*hits[0], _bare(new))
        return True
    if hits or not key:
        return False  # the same line twice: don't guess which one
    # One line of a longer plain field (a pasted summary over several lines): replace it inside that field.
    old_text = _bare(old)
    inside = [(box, at) for box, at in _field_slots(data) if str(box[at]).count(old_text) == 1]
    if len(inside) != 1 or "<" in inside[0][0][inside[0][1]]:
        return False
    box, at = inside[0]
    box[at] = re.sub(r"\s{2,}", " ", box[at].replace(old_text, _bare(new))).strip()
    return True


def _replace_in_list(data: dict, old: str, new: str) -> bool:
    """A skills line: drop the items the edit removed and add the ones it added, in the matching skills list."""
    old_items, new_items = _items(old), _items(new)
    new_keys, old_keys = {_item_key(x) for x in new_items}, {_item_key(x) for x in old_items}
    removed = {_item_key(x) for x in old_items} - new_keys
    added = [x.strip() for x in new_items if _item_key(x) not in old_keys]
    lists = [data.get("skills"), *(p.get("skills") for p in _dict_list(data.get("projects")))]
    for skills in (x for x in lists if isinstance(x, list)):
        have = {_item_key(str(s)) for s in skills}
        # The line must be this list: every removed item is in it and at least half of the line's items are.
        if not old_items or not removed <= have or 2 * len(old_keys & have) < len(old_keys):
            continue
        skills[:] = [s for s in skills if _item_key(str(s)) not in removed]
        skills += [x for x in added if _item_key(x) not in have]
        return True
    return False


def _insert_after(data: dict, anchor: str, texts: list[str]) -> bool:
    """New bullets after a bullet line, or first under a role whose heading line is the anchor."""
    key = _key(anchor)
    hits = [(lst, i) for lst in _bullet_lists(data) for i, b in enumerate(lst) if isinstance(b, str) and _key(b) == key]
    new = [_bare(text) for text in texts]
    if len(hits) == 1:
        lst, i = hits[0]
        lst[i + 1 : i + 1] = new
        return True
    if hits:
        return False
    roles = _dict_list(data.get("experience"))
    heads = [e for e in roles if _key(_experience_head(e)) == key] or [
        e for e in roles if _key(e.get("role")) and _key(e.get("role")) in key and _key(e.get("company")) in key
    ]
    if len(heads) != 1 or not isinstance(heads[0].get("bullets", []), list):
        return False
    heads[0]["bullets"] = new + list(heads[0].get("bullets") or [])
    return True


def apply_line_edits(data: dict, replaced: list[tuple[str, str]], inserted: list[tuple[str, list[str]]]) -> list[str]:
    """Puts report edits made on the scanned text (a line replaced with new text, "" to delete it; bullets inserted
    after a line) into the structured resume, in place. Returns the lines it couldn't place, which it leaves alone."""
    missed = [anchor for anchor, texts in inserted if not _insert_after(data, anchor, texts)]
    missed += [old for old, new in replaced if not (_replace_field(data, old, new) or _replace_in_list(data, old, new))]
    return missed


def add_skills(data: dict, names: list[str]) -> bool:
    """Adds skill names (Auto-Merge) to the resume's skills list, skipping ones already there."""
    skills = data.get("skills")
    if not isinstance(skills, list):
        return False
    have = {_item_key(str(s)) for s in skills}
    skills += [name for name in dict.fromkeys(names) if _item_key(name) not in have]
    return True
