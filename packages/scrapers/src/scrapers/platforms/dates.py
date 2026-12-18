"""Find a meeting date in the text and links a portal page already gives us (#3562).

The meeting-platform readers saved thousands of meetings with no date (launch discovery audit,
2026-12-14: Granicus 3,961, Municode Meetings 1,137, IQM2 90, CivicWeb 64, eScribe 52) because they
only parsed a date that filled a whole cell, or a spelled-out month inside text. Portals also write
dates as ``12/02/2025 - 06:00 PM``, ``Council 12-02-2025``, ``2025-12-02T18:00:00``,
``Sept. 2, 2025``, ``Dec 2nd, 2025`` and ``02 Dec 2025``, and some put the date only in a file name.

:func:`find_date` finds the first plausible date in a piece of text; :func:`url_date` finds one in a
link's path or query. Both refuse impossible dates and years outside ``MIN_YEAR`` .. next year + 2,
so a clip id or a phone number never becomes a date.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Optional
from urllib.parse import unquote, urlsplit

MIN_YEAR = 1990

_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}
_MONTH = (
    r"(?P<mon>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
)
_ORD = r"(?:st|nd|rd|th)?"

# Order matters: the unambiguous forms first.
_PATTERNS: tuple[re.Pattern[str], ...] = (
    # 2025-12-02, 2025/12/02, 2025-12-02T18:00:00
    re.compile(r"(?<!\d)(?P<y>\d{4})[-/](?P<m>\d{1,2})[-/](?P<d>\d{1,2})(?!\d)"),
    # Dec 2, 2025 / December 2nd 2025 / Sept. 2, 2025
    re.compile(rf"\b{_MONTH}\s+(?P<d>\d{{1,2}}){_ORD},?\s+(?P<y>\d{{4}})(?!\d)", re.I),
    # 02 Dec 2025 / 2nd December, 2025 / 02-Dec-2025
    re.compile(rf"(?<!\d)(?P<d>\d{{1,2}}){_ORD}[\s-]+{_MONTH},?[\s-]+(?P<y>\d{{4}})(?!\d)", re.I),
    # 12/02/2025, 12-02-2025, 12.02.2025 (US order: month first)
    re.compile(r"(?<![\d/.-])(?P<m>\d{1,2})[/.-](?P<d>\d{1,2})[/.-](?P<y>\d{4})(?![\d/.-])"),
    # 12/02/25 (two-digit year, slashes only so "1-2-25" item numbers stay out)
    re.compile(r"(?<![\d/])(?P<m>\d{1,2})/(?P<d>\d{1,2})/(?P<y>\d{2})(?![\d/])"),
)

# Compact dates in file names: _12022025 (MMDDYYYY, CivicPlus style) or 20251202 (YYYYMMDD).
_COMPACT = re.compile(r"(?<!\d)(\d{8})(?!\d)")
_FILE_EXTENSION = re.compile(r"\.(?:pdf|docx?|rtf|odt)$", re.IGNORECASE)


def _max_year() -> int:
    return date.today().year + 2


def _make(y: int, m: int, d: int) -> Optional[date]:
    if y < 100:
        y += 2000 if y <= (_max_year() % 100) else 1900
    if not (MIN_YEAR <= y <= _max_year()):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _from_match(match: re.Match[str]) -> Optional[date]:
    groups = match.groupdict()
    if groups.get("mon"):
        key = groups["mon"].lower().rstrip(".")
        month = _MONTHS.get(key[:4]) if key[:4] == "sept" else _MONTHS.get(key[:3])
    else:
        month = int(groups["m"])
    if not month:
        return None
    return _make(int(groups["y"]), month, int(groups["d"]))


def _dated_matches(text: Optional[str]) -> list[tuple[int, date]]:
    if not text:
        return []
    s = " ".join(str(text).replace("\xa0", " ").split())
    found: list[tuple[int, date]] = []
    for pattern in _PATTERNS:
        for match in pattern.finditer(s):
            when = _from_match(match)
            if when is not None:
                found.append((match.start(), when))
    return sorted(found, key=lambda x: x[0])


def find_date(text: Optional[str]) -> Optional[date]:
    """The first plausible calendar date written in ``text``, or None."""
    found = _dated_matches(text)
    return found[0][1] if found else None


def all_dates(text: Optional[str]) -> set[date]:
    """Every plausible calendar date written in ``text`` (to tell one meeting's row from a list of meetings)."""
    return {when for _, when in _dated_matches(text)}


def _compact(stamp: str) -> Optional[date]:
    for y, m, d in ((stamp[4:], stamp[:2], stamp[2:4]), (stamp[:4], stamp[4:6], stamp[6:])):
        found = _make(int(y), int(m), int(d))
        if found is not None:
            return found
    return None


def url_date(url: Optional[str]) -> Optional[date]:
    """A date written in a link's path or query (``.../Agenda_12022025.pdf``, ``?date=2025-12-02``), or None.

    Only separated dates, and 8-digit stamps in the path, count; a bare id such as ``clip_id=1234`` never does.
    """
    if not url:
        return None
    parts = urlsplit(url)
    # "Minutes_12-02-2026.pdf": the dot of the extension would otherwise end the date, and the date is not found (#4572).
    path = _FILE_EXTENSION.sub("", unquote(parts.path))
    text = f"{path} {unquote(parts.query)}".replace("_", " ").replace("+", " ")
    found = find_date(text)
    if found is not None:
        return found
    # 8-digit stamps only in the path (file names); a query's ids and hashes stay out
    for match in _COMPACT.finditer(path):
        found = _compact(match.group(1))
        if found is not None:
            return found
    return None
