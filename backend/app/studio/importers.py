"""LinkedIn import: only the basics a public profile page shows to any visitor (name, headline, current company,
about). Never signs in and never reads anything behind a login."""

import html
import logging
import re
import urllib.error
import urllib.request
from urllib.parse import unquote

from app.studio.catalog import infer_level
from app.studio.rules import blank_data

log = logging.getLogger(__name__)

LINKEDIN_RE = re.compile(
    r"^(?:https?://)?(?:[a-z]{2,3}\.)?(?:www\.)?linkedin\.com/in/([A-Za-z0-9\-_%]+)/?(?:\?.*)?$", re.I
)
MAX_PAGE_BYTES = 2 * 1024 * 1024


class BadLinkedInUrl(ValueError):
    pass


def fetch_page(url: str) -> str | None:
    """The public page's HTML, or None. The only network call here (tests replace it)."""
    request = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (compatible; TechParity/2.0)", "Accept-Language": "en"}
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            if response.status != 200:
                return None
            return response.read(MAX_PAGE_BYTES).decode("utf-8", errors="replace")
    except (urllib.error.URLError, OSError, ValueError) as exc:
        log.info("LinkedIn fetch failed: %s", exc)
        return None


def _name_from_slug(slug: str) -> str:
    slug = unquote(slug)
    slug = re.sub(r"-[0-9a-f]{5,}$", "", slug, flags=re.I)
    slug = re.sub(r"-\d+$", "", slug)
    return " ".join(w.capitalize() for w in re.split(r"[-_]+", slug) if w)


def linkedin_import(url: str) -> dict:
    """{data, note}: a blank resume with the public basics filled in."""
    match = LINKEDIN_RE.match(url.strip())
    if not match:
        raise BadLinkedInUrl("Enter a LinkedIn profile URL like https://www.linkedin.com/in/your-name")
    slug = match.group(1)
    data = blank_data()
    data["personal"]["name"] = _name_from_slug(slug)[:120]
    data["personal"]["linkedin"] = f"linkedin.com/in/{slug}"
    found: list[str] = []
    page = fetch_page(f"https://www.linkedin.com/in/{slug}/")
    if page:
        title = re.search(r"<title>(.*?)</title>", page, re.S | re.I)
        desc = re.search(r'<meta[^>]+(?:name|property)="(?:og:)?description"[^>]+content="([^"]*)"', page, re.I)
        if title:
            bits = [html.unescape(b).strip() for b in re.split(r"\s+[-–|]\s+", title.group(1)) if b.strip()]
            bits = [b for b in bits if b.lower() != "linkedin"]
            if bits and not re.search(r"sign in|log in|join", bits[0], re.I):
                data["personal"]["name"] = bits[0][:120]
                found.append("name")
                if len(bits) > 1:
                    data["personal"]["headline"] = bits[1][:120]
                    found.append("headline")
                if len(bits) > 2:
                    data["experience"].append(
                        {
                            "role": bits[1][:120],
                            "company": bits[2][:120],
                            "location": "",
                            "start": "",
                            "end": "",
                            "current": True,
                            "bullets": [],
                        }
                    )
                    found.append("current company")
        if desc:
            about = html.unescape(desc.group(1)).strip()
            if about and "linkedin" not in about.lower()[:30]:
                data["summary"] = about[:1000]
                found.append("about")
    data["level"] = infer_level(data)
    note = (
        "Imported " + ", ".join(found) + " from your public LinkedIn page."
        if found
        else "LinkedIn didn't share your public details with us, so we filled in your name from the URL."
    )
    note += (
        " For your full experience, education and skills: on LinkedIn open your profile → More → Save to PDF, "
        "then upload that PDF."
    )
    return {"data": data, "note": note}
