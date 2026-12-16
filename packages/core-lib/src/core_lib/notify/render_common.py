"""What the weekly email (#3577) and the topic alerts (#3578) render with: colours, the date words and the Settings link."""

from __future__ import annotations

from datetime import date

SETTINGS_PATH = "/settings?section=account&tab=following"
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
INK = "#1f2937"
MUTED = "#6b7280"
LINK = "#1d6b5f"


def day_label(day: date | None) -> str | None:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}" if day else None
