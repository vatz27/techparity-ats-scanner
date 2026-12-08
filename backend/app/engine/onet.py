"""O*NET 31.0 data: occupations, named software tools by category, and related occupations.

Source: O*NET 31.0 Database by the U.S. Department of Labor, Employment and Training Administration,
licensed under CC BY 4.0 (https://www.onetcenter.org/database.html). The CSVs are downloaded on first use
into backend/data/onet/ and are not committed.
"""

import csv
import logging
import re
import threading
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.engine.techkb import TERMS

log = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "onet"
BASE_URL = "https://www.onetcenter.org/dl_files/database/db_31_0_csv/"
FILES = ("occupation_data.csv", "software_skills.csv", "related_occupations.csv")
DOWNLOAD_TIMEOUT = 60

# Categories so broad that two tools in them are not interchangeable (Excel vs SAP, C++ vs Spark).
GENERIC_CATEGORIES = {
    "Analytical or scientific software",
    "Data base user interface and query software",
    "Office suite software",
    "Spreadsheet software",
    "Word processing software",
    "Operating system software",
    "Electronic mail software",
    "Internet browser software",
    "Presentation software",
    "Object or component oriented development software",
    "Development environment software",
    "Web platform development software",
    "Program testing software",
    "Enterprise resource planning ERP software",
    "Data base management system software",
    "Graphics or photo imaging software",
    "Video creation and editing software",
    "Document management software",
    "Project management software",
}
# Trailing words dropped to get the name people actually write: "Workday software" -> "Workday".
SUFFIXES = {"software", "systems", "system", "inc", "inc.", "corporation", "corp", "llc", "technologies"}
# A first word shared by this many tools is treated as a brand on its own: "Cerner Millennium" -> "Cerner".
MIN_TOOLS_FOR_BRAND = 3
MAX_BRAND_CATEGORIES = 2
DICTIONARY = Path("/usr/share/dict/words")
# Where there is no system word list (Windows, slim Linux images), the same list macOS ships, Webster's Second
# International (public domain), is downloaded instead. Without one, generic O*NET entries such as "Life",
# "Client" or "Agency" are read as software names and show up as categories ("Medical", "Document management").
WORDS_URL = "https://raw.githubusercontent.com/freebsd/freebsd-src/main/share/dict/web2"
WORDS_FALLBACK = DATA_DIR / "words.txt"
# Well-known products whose names are also English words. Other one-word names that are dictionary words
# ("Scheduling", "Automated") are generic descriptions in O*NET, not products, and are skipped.
BRAND_WORDS = {
    "Epic",
    "Workday",
    "Oracle",
    "Slack",
    "Zoom",
    "Box",
    "Teams",
    "Jira",
    "Confluence",
    "Salesforce",
    "Tableau",
    "Excel",
    "Outlook",
    "Word",
    "Access",
    "Visio",
    "Python",
    "Ruby",
    "Swift",
    "Spark",
    "Looker",
    # Products named like a plural of an English word.
    "SAS",
    "Grails",
    "Synopsys",
    "ShipWorks",
    "Juris",
}
# Tools O*NET lists only under their vendor's name, and the names people actually write. These are trusted as written:
# a dictionary word here ("Illustrator") is still matched case-sensitively.
COMMON_NAMES: dict[str, tuple[str, ...]] = {
    "Atlassian JIRA": ("Jira",),
    "Atlassian Confluence": ("Confluence",),
    "Atlassian Bitbucket": ("Bitbucket",),
    "Google Looker Analytics": ("Looker",),
    "Microsoft Excel": ("Excel",),
    "Microsoft PowerPoint": ("PowerPoint",),
    "Intuit QuickBooks": ("QuickBooks",),
    "Dassault Systemes SolidWorks": ("SolidWorks",),
    "PTC Creo Parametric": ("Creo",),
    "Autodesk AutoCAD": ("AutoCAD",),
    "Adobe Illustrator": ("Illustrator",),
    "Corel CorelDraw Graphics Suite": ("CorelDRAW", "Corel Draw"),
    "MICROS Systems OPERA Property Management System PMS": ("Opera PMS", "Oracle Opera", "OPERA Cloud"),
}
# Tools O*NET lacks (regional or newer products), with their O*NET categories and the names people write.
EXTRA_TOOLS: dict[str, tuple[frozenset[str], tuple[str, ...]]] = {
    "Tally": (
        frozenset({"Accounting software"}),
        ("Tally", "TallyPrime", "Tally Prime", "Tally ERP 9", "Tally.ERP 9", "Tally ERP"),
    ),
    "Zoho Books": (frozenset({"Accounting software"}), ("Zoho Books",)),
    "Xero": (frozenset({"Accounting software"}), ("Xero",)),
    "SAP SuccessFactors": (frozenset({"Human resources software"}), ("SuccessFactors",)),
    "Darwinbox": (frozenset({"Human resources software"}), ("Darwinbox",)),
    "BambooHR": (frozenset({"Human resources software"}), ("BambooHR",)),
    "Greenhouse": (frozenset({"Applicant tracking software"}), ("Greenhouse",)),
    "Lever": (frozenset({"Applicant tracking software"}), ("Lever",)),
    "Workable": (frozenset({"Applicant tracking software"}), ("Workable",)),
    "SmartRecruiters": (frozenset({"Applicant tracking software"}), ("SmartRecruiters",)),
    "Fidelio": (frozenset({"Hotel property management software"}), ("Fidelio", "Micros Fidelio", "Fidelio Suite 8")),
    "Allen-Bradley PLC": (
        frozenset({"Industrial control software"}),
        ("Allen-Bradley", "Allen Bradley", "Studio 5000", "ControlLogix", "CompactLogix"),
    ),
    "Siemens PLC": (
        frozenset({"Industrial control software"}),
        ("Siemens PLC", "Siemens S7", "SIMATIC S7", "TIA Portal", "S7-1200", "S7-1500", "S7-300"),
    ),
}
# Categories O*NET leaves out, so tools that do the same job share a specific one: it files Workday only as ERP, the
# applicant tracking systems only as HR software, and Illustrator and CorelDRAW only under generic graphics.
EXTRA_CATEGORIES: dict[str, frozenset[str]] = {
    "Workday software": frozenset({"Human resources software"}),
    "ICIMS": frozenset({"Applicant tracking software"}),
    "iCIMS Talent Cloud software": frozenset({"Applicant tracking software"}),
    "Oracle Taleo": frozenset({"Applicant tracking software"}),
    "Adobe Illustrator": frozenset({"Vector graphics software"}),
    "Corel CorelDraw Graphics Suite": frozenset({"Vector graphics software"}),
    "MICROS Systems OPERA Property Management System PMS": frozenset({"Hotel property management software"}),
}
# Words after which a product name that is also an English word is the ordinary word: "greenhouse gas", "lever arch".
ORDINARY_AFTER = {
    "Greenhouse": ("gas", "gases", "effect", "emissions"),
    "Lever": ("arch",),
    "Tally": ("sheet", "sheets", "marks", "counter"),
}

_WORD_ENDINGS = ("ed", "ing", "ion", "ment", "ness", "ity", "ies", "al")

_download_lock = threading.Lock()


@dataclass(frozen=True)
class Tool:
    name: str
    categories: frozenset[str]

    @property
    def specific_categories(self) -> frozenset[str]:
        return self.categories - GENERIC_CATEGORIES


@dataclass(frozen=True)
class Occupation:
    code: str
    title: str
    description: str


@dataclass
class Onet:
    occupations: list[Occupation]
    # spelling (as written) -> tool
    tools: dict[str, Tool]
    # occupation code -> closely related occupation codes
    related: dict[str, set[str]]
    patterns: list[tuple[str, re.Pattern[str], Tool, str]]


def _download(url: str, target: Path) -> None:
    tmp = target.with_suffix(".part")
    with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT) as response:
        tmp.write_bytes(response.read())
    tmp.replace(target)


def ensure_files() -> None:
    with _download_lock:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        for name in FILES:
            target = DATA_DIR / name
            if target.exists() and target.stat().st_size > 0:
                continue
            log.info("Downloading O*NET %s", name)
            _download(BASE_URL + name, target)
        if not DICTIONARY.exists() and not WORDS_FALLBACK.exists():
            log.info("No system word list at %s; downloading %s", DICTIONARY, WORDS_URL)
            try:
                _download(WORDS_URL, WORDS_FALLBACK)
            except OSError as error:  # scans still work, only with noisier O*NET matches
                log.warning("Word list download failed (%s); generic O*NET entries will not be filtered", error)


def _rows(name: str) -> list[dict]:
    with open(DATA_DIR / name, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _english_words() -> set[str]:
    source = DICTIONARY if DICTIONARY.exists() else WORDS_FALLBACK
    if not source.exists():
        return set()
    return {w.strip().lower() for w in source.read_text(encoding="utf-8", errors="ignore").splitlines()}


def _plural(word: str, words: set[str]) -> bool:
    """The plural of an English word ("accounts", "sales"): word lists hold singulars only."""
    return word.endswith("s") and word[:-1] in words


def _ordinary(word: str, words: set[str]) -> bool:
    return word in words or word.endswith(_WORD_ENDINGS) or _plural(word, words)


def _short_name(name: str) -> str | None:
    words = name.split()
    while len(words) > 1 and words[-1].lower() in SUFFIXES:
        words.pop()
    short = " ".join(words)
    return short if short != name else None


def _usable(spelling: str | None, kb_spellings: set[str], words: set[str]) -> bool:
    if not spelling or len(spelling) < 3 or spelling.lower() in kb_spellings:
        return False
    if not (spelling[0].isupper() or spelling[0].isdigit()):
        return False
    parts = spelling.split()
    if len(parts) == 1:
        if spelling in BRAND_WORDS:
            return True
        return not _ordinary(spelling.lower(), words)
    # "Scheduling software", "Microservices architecture": an ordinary word then lowercase words is a description.
    first = parts[0].lower()
    ordinary_first = _ordinary(first, words)
    return not (ordinary_first and all(p.islower() for p in parts[1:]))


def _tool_spellings(tools: dict[str, set[str]]) -> dict[str, Tool]:
    kb_spellings = {s.lower() for term in TERMS for s in term.spellings}
    words = _english_words()
    spellings: dict[str, Tool] = {}
    for name, (categories, names) in EXTRA_TOOLS.items():
        tools.setdefault(name, set()).update(categories)
        for spelling in names:
            if spelling.lower() not in kb_spellings:
                spellings.setdefault(spelling, Tool(name, frozenset(tools[name])))
    for name, categories in tools.items():
        tool = Tool(name, frozenset(categories | EXTRA_CATEGORIES.get(name, frozenset())))
        for spelling in COMMON_NAMES.get(name, ()):
            if spelling.lower() not in kb_spellings:
                spellings.setdefault(spelling, tool)
        for spelling in (name, _short_name(name)):
            if _usable(spelling, kb_spellings, words):
                spellings.setdefault(spelling, tool)

    # Brands: a first word used by several tools that all sit in one or two categories.
    by_brand: dict[str, list[str]] = defaultdict(list)
    for name in tools:
        first = name.split()[0]
        if len(name.split()) > 1 and len(first) >= 4 and first[0].isupper():
            by_brand[first].append(name)
    for brand, names in by_brand.items():
        categories = set().union(*(tools[n] for n in names))
        if (
            len(names) >= MIN_TOOLS_FOR_BRAND
            and len(categories) <= MAX_BRAND_CATEGORIES
            and brand.lower() not in words
            and (brand in BRAND_WORDS or not _plural(brand.lower(), words))
            and brand.lower() not in kb_spellings
            and brand not in spellings
        ):
            spellings[brand] = Tool(brand, frozenset(categories))
    return spellings


def _pattern(spelling: str, words: set[str]) -> re.Pattern[str]:
    # A one-word name that is also an English word is matched case-sensitively ("Slack" the tool, not "slack").
    sensitive = " " not in spelling and spelling.lower() in words
    flags = 0 if sensitive else re.IGNORECASE
    ordinary = "|".join(ORDINARY_AFTER.get(spelling, ()))
    not_ordinary = rf"(?!\s+(?i:{ordinary})\b)" if ordinary else ""
    return re.compile(rf"(?<![A-Za-z0-9+#]){re.escape(spelling)}(?![A-Za-z0-9+#]){not_ordinary}", flags)


@lru_cache(maxsize=1)
def load() -> Onet:
    ensure_files()
    occupations = [Occupation(r["O*NET-SOC Code"], r["Title"], r["Description"]) for r in _rows("occupation_data.csv")]

    tools: dict[str, set[str]] = defaultdict(set)
    for r in _rows("software_skills.csv"):
        tools[r["Workplace Example"].strip()].add(r["Element Name"].strip())
    spellings = _tool_spellings(tools)

    related: dict[str, set[str]] = defaultdict(set)
    for r in _rows("related_occupations.csv"):
        if r["Relatedness Tier"].startswith("Primary"):
            related[r["O*NET-SOC Code"]].add(r["Related O*NET-SOC Code"])

    words = _english_words()
    patterns = [(s.lower(), _pattern(s, words), tool, s) for s, tool in spellings.items()]
    log.info("O*NET loaded: %d occupations, %d tool spellings", len(occupations), len(patterns))
    return Onet(occupations, spellings, related, patterns)


def find_tools(text: str) -> list[tuple[Tool, str, int]]:
    """Named tools in text as (tool, spelling found, position), longest spelling first at each position."""
    data = load()
    lowered = text.lower()
    hits: list[tuple[Tool, str, int]] = []
    for key, pattern, tool, _ in data.patterns:
        if key not in lowered:
            continue
        for match in pattern.finditer(text):
            hits.append((tool, match.group(0), match.start()))
    # Drop hits nested inside a longer hit ("Cerner" inside "Cerner Millennium").
    hits.sort(key=lambda h: (h[2], -len(h[1])))
    kept: list[tuple[Tool, str, int]] = []
    covered_until = -1
    for tool, found, start in hits:
        if start >= covered_until:
            kept.append((tool, found, start))
            covered_until = start + len(found)
    return kept
