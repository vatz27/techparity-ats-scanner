"""Text helpers: rich text (a small HTML subset) to plain text and back, a sanitiser for stored rich text, and the
plain-text rendering of a Resume builder resume that scans read."""

import html
import re
from collections.abc import Callable
from html.parser import HTMLParser

_TAG = re.compile(r"<[^>]*>")
_BREAK = re.compile(r"<\s*(br|/li|/p|/div|/h[1-6])\s*/?>", re.I)
_LIST_ITEM = re.compile(r"<\s*li\b[^>]*>", re.I)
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
    text = re.sub(r"<\s*br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<\s*/\s*(p|div|li|h[1-6]|ul|ol)\s*>", "\n", text, flags=re.I)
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
        head = _joined(e.get("role"), e.get("company"), e.get("location"))
        when = _when(e.get("start"), e.get("end"), e.get("current"))
        if head or when:
            exp.append(f"{head} ({when})" if head and when else head or when)
        exp += [f"- {b}" for b in lines_of(e.get("bullets"))]
    section("EXPERIENCE", exp)

    projects: list[str] = []
    for p in data.get("projects") or []:
        if not isinstance(p, dict):
            continue
        head = _joined(p.get("name"), p.get("role"))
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
