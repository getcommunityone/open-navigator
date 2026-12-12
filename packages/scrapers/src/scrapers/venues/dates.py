"""Dates and times as a venue prints them (#3380): no year, 12-hour clock."""

from __future__ import annotations

import re
from datetime import date, time

MONTHS = {
    m: i
    for i, m in enumerate(
        [
            "jan",
            "feb",
            "mar",
            "apr",
            "may",
            "jun",
            "jul",
            "aug",
            "sep",
            "oct",
            "nov",
            "dec",
        ],
        1,
    )
}
WEEKDAYS = {
    d: i for i, d in enumerate(["mon", "tue", "wed", "thu", "fri", "sat", "sun"])
}
_DATE_RE = re.compile(
    r"(?:(?P<wd>[A-Za-z]{3})[a-z]*\.?,?\s+)?(?P<mon>[A-Za-z]{3})[a-z]*\.?\s+(?P<day>\d{1,2})\b(?!\s*,?\s*\d{4})"
)
_TIME_RE = re.compile(r"(\d{1,2})(?::(\d{2}))?\s*([AaPp])\.?[Mm]\.?")
MAX_YEARS_AHEAD = 8


def parse_time(text: str | None) -> time | None:
    """'6:00 PM' / '7 pm' -> time; None when there is no clock time."""
    m = _TIME_RE.search(text or "")
    if not m:
        return None
    hour, minute, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3).lower()
    if not (1 <= hour <= 12 and 0 <= minute < 60):
        return None
    return time(hour % 12 + (12 if ap == "p" else 0), minute)


def resolve_yearless_date(text: str, fetched_on: date) -> tuple[date, bool] | None:
    """A date with no year ('Thu, Apr 1') -> (its next occurrence on or after ``fetched_on``, date_inferred=True).

    When the text names a weekday, the year is the first one whose date falls on that weekday, which fixes the
    year a bare 'Apr 1' leaves open. A weekday that matches no year within MAX_YEARS_AHEAD (a typo on the page) is
    ignored and the plain next occurrence is used. Returns None when the text is not a month and a day.
    """
    m = _DATE_RE.search(text or "")
    if not m or m.group("mon").lower()[:3] not in MONTHS:
        return None
    month, day = MONTHS[m.group("mon").lower()[:3]], int(m.group("day"))
    weekday = WEEKDAYS.get((m.group("wd") or "").lower()[:3])
    candidates: list[date] = []
    for year in range(fetched_on.year, fetched_on.year + MAX_YEARS_AHEAD + 1):
        try:
            d = date(year, month, day)
        except ValueError:  # Feb 29 in a common year
            continue
        if d >= fetched_on:
            candidates.append(d)
    if not candidates:
        return None
    if weekday is not None:
        for d in candidates:
            if d.weekday() == weekday:
                return d, True
    return candidates[0], True
