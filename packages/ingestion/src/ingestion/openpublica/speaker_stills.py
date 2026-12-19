"""Pure-Python selector for archive.org one-a-minute speaker stills (#4241).

Archive.org generates one JPEG thumbnail per minute for each video it holds:
``<item>.thumbs/<file>_004320.jpg`` (the trailing 6 digits are seconds into the
recording). This module turns an archive.org item's ``files`` metadata and
Open Publica speaker turns into rows shaped like
``gold.openpublica_speaker_still``:

- Primary key grain: one row per ``(meeting_id, speaker_number)``.
- Privacy (AGENTS.md, #4241):
  * Officials and staff only (``role in {'official', 'staff'}``). Residents'
    stills wait for the owner's decision.
  * Never emit a still for a speaker flagged ``mentions_minor=True``.
  * Never emit a still for a school board meeting (``is_school_board=True``).
- URL safety: only ``https://archive.org/`` URLs are accepted or emitted.
- Selection rule: pick the whole-minute thumbnail at least ``min_margin_seconds``
  (default 2) inside an eligible turn, preferring the speaker's longest turn
  that holds such a thumbnail and the thumbnail nearest that turn's midpoint.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlsplit

ARCHIVE_HOST = "archive.org"
ALLOWED_ROLES: frozenset[str] = frozenset({"official", "staff"})
DEFAULT_MIN_MARGIN_SECONDS = 2

_ITEM_PATH_RE = re.compile(r"^/(?:details|download|embed)/([A-Za-z0-9._-]+)(?:/|$)")
_ITEM_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_THUMB_NAME_RE = re.compile(r"^[^/]+\.thumbs/.+_(\d{5,})\.jpg$", re.IGNORECASE)


@dataclass(frozen=True)
class ArchiveThumb:
    """One archive.org thumbnail entry parsed from item metadata."""

    seconds: int
    still_url: str
    item_url: str


@dataclass(frozen=True)
class SpeakerTurn:
    """One contiguous speaking turn in an Open Publica meeting."""

    meeting_id: str
    speaker_number: int
    start_seconds: int
    end_seconds: int
    role: str
    mentions_minor: bool = False
    is_school_board: bool = False


@dataclass(frozen=True)
class SpeakerStillRow:
    """Row shaped like ``gold.openpublica_speaker_still`` (#4241)."""

    meeting_id: str
    speaker_number: int
    still_url: str
    still_seconds: int
    turn_start_seconds: int
    turn_end_seconds: int


def extract_archive_item(url: str | None) -> str | None:
    """Extract the archive.org item identifier from an ``https://archive.org/`` URL."""
    if not url:
        return None
    raw = url.strip()
    parts = urlsplit(raw)
    if parts.scheme != "https" or parts.netloc.lower() != ARCHIVE_HOST:
        return None
    match = _ITEM_PATH_RE.match(parts.path)
    if not match:
        return None
    item = match.group(1)
    if ".." in item or not _ITEM_ID_RE.match(item):
        return None
    return item


def archive_item_url(item: str) -> str:
    """Canonical ``https://archive.org/details/<item>`` link back to the item."""
    if ".." in item or not _ITEM_ID_RE.match(item):
        raise ValueError(f"Invalid archive.org item id: {item!r}")
    return f"https://{ARCHIVE_HOST}/details/{quote(item, safe='._-')}"


def parse_archive_thumbnails(item: str, files: Iterable[Mapping[str, Any]]) -> list[ArchiveThumb]:
    """Parse ``<item>.thumbs/<file>_NNNNNN.jpg`` entries from archive.org ``files`` metadata."""
    item_link = archive_item_url(item)
    seen: dict[int, ArchiveThumb] = {}
    for entry in files:
        name = str(entry.get("name") or "").strip().lstrip("/")
        if not name or "\\" in name or ".." in name.split("/"):
            continue
        match = _THUMB_NAME_RE.match(name)
        if not match:
            continue
        seconds = int(match.group(1))
        if seconds in seen:
            continue
        quoted_path = quote(name, safe="/._-~")
        still_url = f"https://{ARCHIVE_HOST}/download/{quote(item, safe='._-')}/{quoted_path}"
        seen[seconds] = ArchiveThumb(seconds=seconds, still_url=still_url, item_url=item_link)
    return sorted(seen.values(), key=lambda t: t.seconds)


def _pick_turn_thumb(
    thumbs: list[ArchiveThumb],
    turn: SpeakerTurn,
    min_margin_seconds: int,
) -> ArchiveThumb | None:
    lo = turn.start_seconds + min_margin_seconds
    hi = turn.end_seconds - min_margin_seconds
    if lo > hi:
        return None
    interior = [t for t in thumbs if lo <= t.seconds <= hi]
    if not interior:
        return None
    midpoint = (turn.start_seconds + turn.end_seconds) / 2.0
    return min(interior, key=lambda t: (abs(t.seconds - midpoint), t.seconds))


def select_speaker_stills(
    thumbs: list[ArchiveThumb],
    turns: Iterable[SpeakerTurn],
    *,
    min_margin_seconds: int = DEFAULT_MIN_MARGIN_SECONDS,
) -> list[SpeakerStillRow]:
    """Pick at most one still per ``(meeting_id, speaker_number)``.

    Enforces #4241 privacy rules strictly:
    - Officials and staff only (``role in ALLOWED_ROLES``).
    - Skips any speaker with ``mentions_minor=True``.
    - Skips any meeting with ``is_school_board=True``.
    - Only considers thumbnails within ``[start + margin, end - margin]`` (inclusive).
    - Prefers each speaker's longest eligible turn that contains an interior thumbnail.
    """
    if min_margin_seconds < 0:
        raise ValueError(f"min_margin_seconds must be non-negative (got {min_margin_seconds})")
    if not thumbs:
        return []

    ordered_thumbs = sorted(
        (
            t for t in thumbs
            if extract_archive_item(t.still_url) is not None
            and ".." not in urlsplit(t.still_url).path.split("/")
        ),
        key=lambda t: t.seconds,
    )
    if not ordered_thumbs:
        return []

    by_meeting: dict[str, list[SpeakerTurn]] = {}
    school_board_meetings: set[str] = set()
    for turn in turns:
        by_meeting.setdefault(turn.meeting_id, []).append(turn)
        if turn.is_school_board:
            school_board_meetings.add(turn.meeting_id)

    best: dict[tuple[str, int], tuple[int, SpeakerStillRow]] = {}
    for meeting_id, meeting_turns in by_meeting.items():
        if meeting_id in school_board_meetings:
            continue
        minor_speakers = {t.speaker_number for t in meeting_turns if t.mentions_minor}
        for turn in meeting_turns:
            if turn.speaker_number in minor_speakers:
                continue
            if turn.role.strip().lower() not in ALLOWED_ROLES:
                continue
            duration = turn.end_seconds - turn.start_seconds
            if duration < 2 * min_margin_seconds:
                continue
            chosen = _pick_turn_thumb(ordered_thumbs, turn, min_margin_seconds)
            if chosen is None:
                continue
            key = (turn.meeting_id, turn.speaker_number)
            row = SpeakerStillRow(
                meeting_id=turn.meeting_id,
                speaker_number=turn.speaker_number,
                still_url=chosen.still_url,
                still_seconds=chosen.seconds,
                turn_start_seconds=turn.start_seconds,
                turn_end_seconds=turn.end_seconds,
            )
            prev = best.get(key)
            if prev is None or duration > prev[0]:
                best[key] = (duration, row)

    return [best[k][1] for k in sorted(best)]
