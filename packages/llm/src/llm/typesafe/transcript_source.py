"""Where the Jev meeting screens read their transcripts from (#2933).

``youtube`` (the default) is ``bronze.bronze_event_youtube_transcript``, keyed by the YouTube ``video_id``.
``openpublica`` is ``bronze.bronze_openpublica_transcript`` joined to ``public.meeting_openpublica`` for state, date
and title, keyed ``video_id = 'openpublica:' || meeting_id``, the key ``event_documents`` and ``topic_transcript_link``
already use for Open Publica. The stores keep their ``video_id`` column, so both sources land in the same tables.

Open Publica keeps one text per meeting (``segments`` is empty), so it is cut at sentence ends and the screens chunk
it exactly as they chunk YouTube captions.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

SOURCES: tuple[str, ...] = ("youtube", "openpublica", "internet_archive")
DEFAULT_SOURCE = "youtube"
OPENPUBLICA_PREFIX = "openpublica:"
INTERNET_ARCHIVE_PREFIX = "ia:"

# Same split as llm.openpublica.jev_screen.sentences (#2779).
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")

OPENPUBLICA_TRANSCRIPT_SQL = """
    SELECT %(key)s AS video_id, t.transcript_text AS raw_text
    FROM bronze.bronze_openpublica_transcript t
    WHERE t.meeting_id = %(meeting_id)s AND t.status = 'ok' AND t.transcript_text IS NOT NULL
    LIMIT 1
"""
OPENPUBLICA_SECONDS_SQL = "SELECT duration_seconds FROM public.meeting_openpublica WHERE meeting_id = %s LIMIT 1"


def check_source(source: str) -> str:
    if source not in SOURCES:
        raise ValueError(f"unknown source {source!r}; use one of {', '.join(SOURCES)}")
    return source


def openpublica_key(meeting_id: str) -> str:
    """``openpublica:<meeting_id>``, the ``video_id`` Open Publica meetings carry everywhere."""
    return f"{OPENPUBLICA_PREFIX}{meeting_id}"


def is_openpublica_key(video_id: str | None) -> bool:
    return bool(video_id) and str(video_id).startswith(OPENPUBLICA_PREFIX)


def is_internet_archive_key(video_id: str | None) -> bool:
    return bool(video_id) and str(video_id).startswith(INTERNET_ARCHIVE_PREFIX)


def meeting_id_of(video_id: str) -> str:
    return video_id[len(OPENPUBLICA_PREFIX) :]


def sentences(text: str | None) -> list[str]:
    return [s for s in _SENTENCE_RE.split(text or "") if s.strip()]


def load_openpublica_row(conn: Any, video_id: str) -> dict[str, Any] | None:
    """One Open Publica transcript as ``{"video_id", "raw_text"}``, or ``None`` without text."""
    from psycopg2.extras import RealDictCursor

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            OPENPUBLICA_TRANSCRIPT_SQL,
            {"key": video_id, "meeting_id": meeting_id_of(video_id)},
        )
        row = cur.fetchone()
    return dict(row) if row else None


def openpublica_seconds(conn: Any, video_id: str) -> float | None:
    with conn.cursor() as cur:
        cur.execute(OPENPUBLICA_SECONDS_SQL, [meeting_id_of(video_id)])
        row = cur.fetchone()
    conn.rollback()
    return float(row[0]) if row and row[0] else None


def row_segment_texts(row: dict[str, Any]) -> list[str] | None:
    """Sentence segments for an Open Publica or Internet Archive row; ``None`` for YouTube captions."""
    vid = row.get("video_id")
    if not (is_openpublica_key(vid) or is_internet_archive_key(vid)):
        return None
    return sentences(row.get("raw_text"))


def state_list(states: Sequence[str] | None) -> list[str]:
    return [s.strip().upper() for s in (states or []) if s and s.strip()]
