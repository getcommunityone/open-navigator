"""The day of a meeting whose recording was posted long after it (#5597).

A recording's date in the warehouse is the day it was posted when nothing better is known. A government that posts old
recordings today would then have a 2024 meeting listed as this week's. When the recording's own title gives an earlier
day, that is the day we serve. ``dbt_project/macros/date_in_title.sql`` reads the same three forms; the warehouse uses it
only up to a week back and only for matched copies (``meeting_source_map``, #3218).

The title is evidence, not proof, so the stored day stays when:

* the meeting is Open Publica's: a model writes its titles, and gets the year wrong at times;
* the title's day is the stored one in another year (within a week): "January 6, 2026" typed as 2025;
* the title gives a later day, or one the calendar doesn't have.
"""

from __future__ import annotations

import datetime as dt
import re

_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_NAMED = re.compile(rf"(?<![a-z])({'|'.join(_MONTHS)})[a-z]*\.?\s+([0-3]?\d)(?:st|nd|rd|th)?,?\s+(20\d{{2}})(?!\d)", re.IGNORECASE)
_ISO = re.compile(r"(?<!\d)(20\d{2})-([01]\d)-([0-3]\d)(?!\d)")
_NUMBERS = re.compile(r"(?<![\d.])([01]?\d)[./-]([0-3]?\d)[./-]((?:20)?\d{2})(?!\d)")
_WEEK = dt.timedelta(days=7)


def date_in_title(title: str | None) -> dt.date | None:
    """The first full date written in a title: "April 28, 2026", "2026-04-28", "4.28.26". None when there is none."""
    if not title:
        return None
    if m := _NAMED.search(title):
        parts = int(m[3]), _MONTHS[m[1].lower()], int(m[2])
    elif m := _ISO.search(title):
        parts = int(m[1]), int(m[2]), int(m[3])
    elif m := _NUMBERS.search(title):
        parts = int(m[3]) % 2000 + 2000, int(m[1]), int(m[2])
    else:
        return None
    try:
        return dt.date(*parts)
    except ValueError:
        return None


def _another_year(day: dt.date, stored: dt.date) -> bool:
    """True when only the year sets the two days apart, by a week at most."""
    for year in (stored.year - 1, stored.year, stored.year + 1):
        try:
            if abs(day.replace(year=year) - stored) <= _WEEK:
                return True
        except ValueError:  # February 29
            continue
    return False


def meeting_day(stored: dt.date | None, title: str | None, video_id: str) -> dt.date | None:
    """The stored day, or the title's when the recording was plainly posted long after the meeting."""
    day = date_in_title(title)
    if stored is None or day is None or video_id.startswith("openpublica:"):
        return stored
    return day if stored - day > _WEEK and not _another_year(day, stored) else stored
