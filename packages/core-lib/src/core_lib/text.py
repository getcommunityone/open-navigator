"""Small pure text helpers shared across packages.

``slug_snake_case`` lives here (a low-level home) so callers such as
``core_lib.jurisdictions`` and ``scrapers.youtube`` can depend on it without
pointing the dependency arrow upward into ``scrapers``.
"""

from __future__ import annotations

import re

__all__ = [
    "has_inline_timestamps",
    "inline_timestamp_segments",
    "normalize_place_name",
    "place_name_sql",
    "slug_snake_case",
    "strip_inline_timestamps",
]

# "[0:04:18]" or "[04:18]" at the start of a caption line (LocalView v27, #4305). "[7:30 p.m.]" is not a stamp.
_INLINE_STAMP = re.compile(r"\[(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\]")
_INLINE_STAMP_WS = re.compile(r"\s*" + _INLINE_STAMP.pattern + r"\s*")
_STAMP_PROBE_CHARS = 256


def has_inline_timestamps(text: str | None) -> bool:
    """Whether a transcript opens with caption time stamps (its first 256 characters hold one)."""
    return bool(text and _INLINE_STAMP.search(text[:_STAMP_PROBE_CHARS]))


def strip_inline_timestamps(text: str | None) -> str:
    """The transcript without its "[H:MM:SS]" stamps, which split names and phrases in two (#4305). A text that doesn't
    open with stamps comes back unchanged. Same rule as the dbt macro ``strip_inline_timestamps``."""
    if not text or not has_inline_timestamps(text):
        return text or ""
    return _INLINE_STAMP_WS.sub(" ", text).strip()


def inline_timestamp_segments(text: str | None) -> list[dict[str, float | str]]:
    """``[{"text", "start"}]``, one per stamped caption line, or ``[]`` when the text isn't stamped. Words before the
    first stamp start at 0."""
    if not text or not has_inline_timestamps(text):
        return []
    marks = list(_INLINE_STAMP.finditer(text))
    out: list[dict[str, float | str]] = []
    if lead := " ".join(text[: marks[0].start()].split()):
        out.append({"text": lead, "start": 0.0})
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        if body := " ".join(text[m.end() : end].split()):
            out.append({"text": body, "start": float(int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3]))})
    return out


def slug_snake_case(text: str, *, max_length: int = 64) -> str:
    """Lowercase snake_case for cache directory names (non-alphanumeric → single ``_``)."""
    if not text:
        return "unknown"
    s = str(text).strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return (s[:max_length].rstrip("_") or "unknown")


_PLACE_PREFIX = r"^(city|town|village|borough) of "
_PLACE_SUFFIX = r" (city|town|village|borough)$"


def normalize_place_name(name: str) -> str:
    """Lowercase, trim and drop a leading "City of" or trailing " City" style word (#946), so "Jefferson", "City of
    Jefferson" and "Jefferson city" are one place. "Jefferson County" stays distinct: a county is its own scope."""
    cleaned = re.sub(r"\s+", " ", name.strip().lower())
    return re.sub(_PLACE_SUFFIX, "", re.sub(_PLACE_PREFIX, "", cleaned))


def place_name_sql(column: str, param: str) -> str:
    """SQL: ``column``, normalized like ``normalize_place_name``, equals the bound parameter ``param`` (``"$3"`` or
    ``"$3::text"``). A city scope compares whole names, never substrings, so "Tuscaloosa" does not count
    "Tuscaloosa County" (#946, #1171). Bind ``normalize_place_name(city)``."""
    return (
        f"regexp_replace(regexp_replace(lower(btrim({column})), '{_PLACE_PREFIX}', ''), "
        f"'{_PLACE_SUFFIX}', '') = {param}"
    )
