"""Dates and years as people write them on resumes and job ads. The one recogniser the engine (parse.py) and the
builder's import (studio/rules.py) share, so a format is read the same way everywhere.

Covers English, German, French, Spanish, Portuguese, Dutch and Italian, plus the dates and "present" words of
Japanese, Chinese and Arabic. Text is untrusted: every repeat in these patterns is bounded.
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

CENTURY = 100
MONTHS_IN_YEAR = 12


def _fold_char(char: str) -> str:
    if char.isdigit():
        return str(unicodedata.digit(char))
    return unicodedata.normalize("NFKD", char)[0].lower()[0]


def fold(text: str) -> str:
    """Lower-case text without accents or full-width forms and with plain digits ("März" -> "marz", "２０２０" and
    "٢٠٢٠" -> "2020"). One character out per character in, so a position in it is the same position in the text."""
    return text.lower() if text.isascii() else "".join(_fold_char(c) for c in text)


# Month names and their usual abbreviations, folded: en, de, fr, es, pt, nl, it, ar.
_MONTH_NAMES = [
    "january jan januar janner januari janvier janv enero ene janeiro gennaio gen يناير",
    "february feb februar februari fevrier fevr fev febrero fevereiro febbraio febb فبراير",
    "march mar mars marz maerz mrz maart mrt marzo marco مارس",
    "april apr avril avr abril abr aprile ابريل",
    "may mai mei mayo maio maggio mag مايو",
    "june jun juni juin junio junho giugno giu يونيو",
    "july jul juli juillet juil julio julho luglio lug يوليو",
    "august aug augustus aout agosto ago اغسطس",
    "september sept sep septembre septiembre setiembre setembro set settembre sett سبتمبر",
    "october oct oktober okt octobre octubre outubro out ottobre ott اكتوبر",
    "november nov novembre noviembre novembro نوفمبر",
    "december dec dezember dez decembre diciembre dic dezembro dicembre ديسمبر",
]
MONTHS = {fold(name): number for number, names in enumerate(_MONTH_NAMES, start=1) for name in names.split()}

_S = r"\s{0,3}"
_NOT_IN_WORD = r"(?![^\W\d_])"
_MONTH = rf"(?:{'|'.join(sorted(MONTHS, key=len, reverse=True))}){_NOT_IN_WORD}\.?"
_YEAR = r"(?:19|20)\d\d(?!\d)"
# A two-digit year ("Mar'21", "Sep 21"), never the day of "June 30, 2022".
_YY = rf"\d\d(?!\d|[:,]?{_S}\d{{4}})"
_MM = r"(?:0?[1-9]|1[0-2])"
_DAY = r"\d{1,2}(?:st|nd|rd|th|er|o|\.)?"
_OF = r"(?:del?\s{1,3})?"
# Between a month name and its year: "Jan 2020", "jan/2020", "Jan-20", "Mar '21", "Sept, 2021", "enero de 2020".
_JOIN = rf"(?:,?\s{{1,3}}{_OF}|{_S}['’]{_S}|[-/]|)"
# One date with its month and year; a day is read past, never as a month or a year.
_DATE = re.compile(
    rf"(?<![a-z0-9_/.])(?:"
    # 2020-01-15, 2020/01/15
    rf"(?P<iso_y>(?:19|20)\d\d)(?P<iso_sep>[-/.])(?P<iso_m>{_MM})(?P=iso_sep)\d{{1,2}}(?!\d)|"
    # 2020年1月15日, 2020年
    rf"(?P<cjk_y>(?:19|20)\d\d){_S}年度?(?:{_S}(?P<cjk_m>{_MM}){_S}月(?:{_S}\d{{1,2}}{_S}[日号])?)?|"
    # 15/01/2020, 01/15/2020, 15.01.20
    rf"(?P<n1>\d{{1,2}})(?P<n_sep>[-/.])(?P<n2>\d{{1,2}})(?P=n_sep)(?P<n_y>{_YEAR}|\d\d(?!\d))|"
    # 15 Jan 2020, 1st March 2020, 15. März 2020, 15 de enero de 2020, 15-Jan-20
    rf"{_DAY}(?:\s{{1,3}}{_OF}|[-/.]|)(?P<dmy>{_MONTH}){_JOIN}(?P<dmy_y>{_YEAR}|{_YY})|"
    # January 15, 2020
    rf"(?P<mdy>{_MONTH})\s{{1,3}}{_DAY}(?:,{_S}|\s{{1,3}})(?P<mdy_y>{_YEAR})|"
    # Jan 2020
    rf"(?P<my>{_MONTH}){_JOIN}(?P<my_y>{_YEAR}|{_YY})|"
    # 01/2020, 01.2020, 01-2020
    rf"(?P<nm>{_MM})(?:{_S}[/.]{_S}|-)(?P<nm_y>{_YEAR})|"
    # 2020, 2020/01, 2020-01, '20
    rf"(?:(?P<y>{_YEAR})(?:{_S}/{_S}(?P<y_m>{_MM})(?!\d)|[-.](?P<y_i>0[1-9]|1[0-2])(?!\d|[-/.]\d{{4}}))?|"
    rf"['’]{_S}(?P<yy>\d\d)(?!\d))"
    rf")"
)
# A cheap first look: most lines have no two digits in a row and can't hold a date.
_HAS_DATE = re.compile(r"\d\d")
_TO = re.compile(
    rf"{_S}(?:[-‐‑‒–—―−~〜→]{{1,2}}|(?:to|until|till|through|bis|hasta|ate|jusqu['’]?en|au|al?|tot|t/m|fino\s{{1,3}}ad?)"
    rf"{_NOT_IN_WORD}|から|到|至|الى|حتى){_S}"
)
_NOW = re.compile(
    r"(?:(?:till|until|up\s{1,3}to|to|the|bis|zum|jusqu['’]?a|al?|la|el|o|ate|hasta|tot|fino|ad)\s{1,3}|حتى\s{0,3}|至|到){0,3}"
    r"(?:(?:present(?:ly|e)?|current(?:ly)?|now|date|today|ongoing|heute|aktuell|laufend|jetzt|derzeit|gegenwart|"
    r"dato|aujourd['’]?hui|ce\s{1,3}jour|en\s{1,3}cours|actuel(?:lement)?|maintenant|actualidad|actual(?:mente)?|hoy|"
    r"fecha|en\s{1,3}curso|momento|atual(?:mente)?|hoje|em\s{1,3}andamento|heden|nu|vandaag|huidig|oggi|attuale|"
    rf"attualmente|in\s{{1,3}}corso){_NOT_IN_WORD}|"
    r"現在|现在|今|目前|現職|在職中|在职|الان|الوقت الحاضر|الحاضر|حاليا|اليوم)(?![\d/])"
)
# "2019-24": a range whose end is a two-digit year.
_END_YY = re.compile(r"\d\d(?![\d/])")
# An open start: "since 2019", "seit 03/2021", "from Jan 2020 onwards", "2020年以降".
_SINCE_BEFORE = re.compile(
    r"(?<![^\W_])(?:since|from|seit|ab|depuis|desde|sinds|vanaf|dal|منذ)\s{1,3}(?:(?:le|o|el|dem)\s{1,3})?$"
)
_SINCE_AFTER = re.compile(rf"{_S}(?:onwards?{_NOT_IN_WORD}|以降|以来|起)")
_SINCE_REACH = 20
# Longer than any one date.
_DATE_REACH = 60

# The word for years in a phrase like "5+ years": en, de, fr, es, pt, nl, it ("3-jährige" is German for "3-year").
YEAR_WORD = r"(?:years?|yrs?|jahre?n?|j[aä]hrig\w{0,3}|ans|an(?=\s{1,3}d)|ann[eé]es?|a[nñ]os?|jaar|jaren|ann[io])"
_MONTH_WORD = r"(?:months?|mos?|monate?n?|mois|m[eê]s(?:es)?|maand(?:en)?|mes[ie])"
# The length LinkedIn and others print after the dates: "· 7 yrs", "(2 years 3 months)", "· 1 yr 2 mos".
_DURATION = re.compile(
    rf"{_S}[·•|,(\[-]?{_S}(?:\d{{1,2}}{_S}{YEAR_WORD}\b\.?(?:{_S}(?:,|and|und|et|y|e|en)?{_S}\d{{1,2}}{_S}{_MONTH_WORD}\b\.?)?|"
    rf"\d{{1,2}}{_S}{_MONTH_WORD}\b\.?){_S}[)\]]?"
)


@dataclass(frozen=True)
class DateRange:
    """A range read from a line. `start` and `end` are its first and last month (year * 12 + month), the end clamped
    to today; a month that isn't written is None."""

    start_year: int
    start_month: int | None
    end_year: int
    end_month: int | None
    current: bool
    since: bool  # "since 2019": only a start is written
    start: int
    end: int
    span: tuple[int, int]


@dataclass(frozen=True)
class _Token:
    year: int
    month: int | None
    has_day: bool
    short_year: bool
    start: int
    end: int
    # "2010-12": December 2010 when a range follows ("2010-12 - 2012-03"), else the years 2010 to 2012.
    dashed_month: bool = False


def _full_year(text: str, today: date) -> int:
    """A four-digit year, or a two-digit one ("'21") in this century unless that would be in the future."""
    year = int(text)
    if year >= CENTURY:
        return year
    return today.year - today.year % CENTURY + year - (CENTURY if year > today.year % CENTURY else 0)


def _numeric_month(first: int, second: int, month_first: bool) -> int | None:
    """The month of a "15/01/2020" or "01/15/2020": the part that can be one, else by the document's own order."""
    if max(first, second) > MONTHS_IN_YEAR:
        month = min(first, second)
        return month if month and max(first, second) <= 31 else None
    return (first if month_first else second) or None


def month_first(text: str) -> bool:
    """Whether the text writes dates month first ("03/31/2023"), told by the ones that can only be read one way."""
    pairs = [(int(m["n1"]), int(m["n2"])) for m in _DATE.finditer(fold(text)) if m["n1"]]
    return any(b > MONTHS_IN_YEAR >= a for a, b in pairs) and not any(a > MONTHS_IN_YEAR for a, _ in pairs)


def _token(m: re.Match[str], today: date, us_order: bool) -> _Token | None:
    year = next(m[g] for g in ("iso_y", "cjk_y", "n_y", "dmy_y", "mdy_y", "my_y", "nm_y", "y", "yy") if m[g])
    if m["n1"]:
        month = _numeric_month(int(m["n1"]), int(m["n2"]), us_order)
        if month is None:
            return None
    elif name := m["dmy"] or m["mdy"] or m["my"]:
        month = MONTHS[name.rstrip(".")]
    else:
        number = m["iso_m"] or m["cjk_m"] or m["nm"] or m["y_m"] or m["y_i"]
        month = int(number) if number else None
    has_day = bool(m["iso_y"] or m["n1"] or m["dmy"] or m["mdy"])
    return _Token(
        _full_year(year, today), month, has_day, len(year) == 2, m.start(), m.end(), bool(m["y_i"]) and "-" in m[0]
    )


def _range_end(folded: str, at: int, start: _Token, today: date, us_order: bool) -> tuple[int, int | None, bool, int]:
    """(year, month, current, position after) of what follows a start date; the year is 0 when it is no range."""
    none = (0, None, False, 0)
    to = _TO.match(folded, at)
    if not to:
        if start.dashed_month:  # "2010-12" alone is 2010 to 2012
            return start.year - start.year % CENTURY + (start.month or 0), None, False, at
        return none
    if now := _NOW.match(folded, to.end()):
        return today.year, today.month, True, now.end()
    # The date pattern looks behind for a word or a separator, which here is the range's own dash.
    rest = folded[to.end() : to.end() + _DATE_REACH]
    if (found := _DATE.match(rest)) and not re.match(r"[\d/]", rest[found.end() :]):
        end = _token(found, today, us_order)
        # "Jan 15 - Mar 20, 2020": the 15 is a day, not 2015.
        if end and not (start.short_year and not start.has_day and end.has_day):
            return end.year, end.month, False, to.end() + end.end
        return none
    if short := _END_YY.match(folded, to.end()):
        return start.year - start.year % CENTURY + int(short[0]), None, False, short.end()
    return none


def find_ranges(line: str, today: date | None = None, us_order: bool = False) -> list[DateRange]:
    """Every date range in a line, in order. "2019 - present", "till date" and "since 2019" end today. `us_order` is
    the document's order for a date that could be read both ways ("03/04/2020"), from month_first()."""
    folded = fold(line)
    if not _HAS_DATE.search(folded):
        return []
    today = today or date.today()
    now = today.year * MONTHS_IN_YEAR + today.month
    us_order = us_order or month_first(line)
    found: list[DateRange] = []
    at = 0
    while m := _DATE.search(folded, at):
        at = m.end()
        start = _token(m, today, us_order)
        if start is None:
            continue
        begin = start.start
        year, month, current, stop = _range_end(folded, m.end(), start, today, us_order)
        since = False
        if not year:
            before = _SINCE_BEFORE.search(folded[max(0, begin - _SINCE_REACH) : begin])
            after = _SINCE_AFTER.match(folded, m.end())
            if (not before and not after) or _TO.match(folded, m.end()):
                continue
            year, month, current, since = today.year, today.month, True, True
            begin -= len(before[0]) if before else 0
            stop = after.end() if after else m.end()
        # "2010-12" read as the years 2010 to 2012 has no months.
        month_from = None if start.dashed_month and stop == start.end else start.month
        first = start.year * MONTHS_IN_YEAR + (month_from or 1)
        last = min(now, year * MONTHS_IN_YEAR + (month or MONTHS_IN_YEAR))
        if last < first:
            continue
        found.append(DateRange(start.year, month_from, year, month, current, since, first, last, (begin, stop)))
        at = stop
    return found


def without_ranges(line: str, ranges: list[DateRange]) -> str:
    """The line with its date ranges cut out, each with the length printed after it ("· 7 yrs")."""
    folded, kept, at = fold(line), [], 0
    for found in ranges:
        start, end = found.span
        duration = _DURATION.match(folded, end)
        kept.append(line[at:start])
        at = duration.end() if duration else end
    return " ".join([*kept, line[at:]])


# Numbers as words, folded: en, de, fr, es, pt, nl, it.
_NUMBER_WORDS = {
    1: "one ein eine un une una uno um uma een",
    2: "two zwei deux dos dois duas twee due",
    3: "three drei trois tres drie tre",
    4: "four vier quatre cuatro quatro quattro",
    5: "five funf fuenf cinq cinco vijf cinque",
    6: "six sechs seis zes sei",
    7: "seven sieben sept siete sete zeven sette",
    8: "eight acht huit ocho oito otto",
    9: "nine neun neuf nueve nove negen",
    10: "ten zehn dix diez dez tien dieci",
    11: "eleven elf onze undici",
    12: "twelve zwolf douze doce doze twaalf dodici",
    13: "thirteen",
    14: "fourteen",
    15: "fifteen funfzehn quinze quince vijftien quindici",
    16: "sixteen",
    17: "seventeen",
    18: "eighteen",
    19: "nineteen",
    20: "twenty zwanzig vingt veinte vinte twintig venti",
}
_NUMBERS = {word: number for number, words in _NUMBER_WORDS.items() for word in words.split()}
# A count of years in folded text: "5", "3.5" (read as 3), "five".
COUNT = rf"(?:(?<!\d)(?<!\d[.,])\d{{1,2}}(?:[.,]\d)?(?!\d)|\b(?:{'|'.join(sorted(_NUMBERS, key=len, reverse=True))})\b)"


def count_value(text: str) -> int:
    """The number a COUNT names."""
    return _NUMBERS[text] if text in _NUMBERS else int(re.split(r"[.,]", text)[0])
