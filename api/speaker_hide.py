"""Clear a self-introduction name when the speaker asked to hide or remove it (#1281).

The #1064 store is ``speaker_claim``. For this path the key in ``public_comment_id`` is a
``meeting_passage_speaker_id`` or a ``meeting_speaker_intro_id``, and ``comment_source`` is
``passage_speaker``. A hide or remove that is still pending, or already approved, clears the
name. A rejected request does not, and neither does claim, correct or feedback. A database
without the store leaves the mart's name in place.
"""

from __future__ import annotations

from typing import Any

import asyncpg
from loguru import logger
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

_KEY_COLUMNS = ("meeting_passage_speaker_id", "meeting_speaker_intro_id")

HIDDEN_PASSAGE_SQL = """
    SELECT public_comment_id
    FROM speaker_claim
    WHERE comment_source = 'passage_speaker'
      AND requested_action IN ('hide', 'remove')
      AND status IN ('pending', 'approved')
      AND public_comment_id = ANY($1::text[])
"""


def passage_speaker_keys(row: Any) -> list[str]:
    """The passage id and the introduction id on one speaker row, when the query selected them."""
    item = dict(row)
    return [str(item[col]) for col in _KEY_COLUMNS if item.get(col)]


async def hidden_passage_speaker_ids(conn: Any, candidate_ids: list[str]) -> set[str]:
    """Ids in ``candidate_ids`` that a pending or approved hide or remove covers."""
    ids = list(dict.fromkeys(i for i in candidate_ids if i))
    if not ids:
        return set()
    with tracer.start_as_current_span("speaker_hide.lookup") as span:
        span.set_attribute("speaker_hide.candidates", len(ids))
        try:
            found = await conn.fetch(HIDDEN_PASSAGE_SQL, ids)
        except asyncpg.exceptions.PostgresError as exc:
            logger.warning("speaker hide store unavailable ({}); names stay as the mart serves them", exc)
            span.set_attribute("speaker_hide.unavailable", True)
            return set()
        hidden: set[str] = set()
        for row in found:
            key = dict(row).get("public_comment_id")
            if key:
                hidden.add(str(key))
        span.set_attribute("speaker_hide.hidden", len(hidden))
        return hidden


async def without_hidden_speakers(conn: Any, rows: list[Any]) -> list[dict[str, Any]]:
    """Speaker rows whose passage id and introduction id are not hidden."""
    dicts = [dict(row) for row in rows]
    hidden = await hidden_passage_speaker_ids(conn, [key for row in dicts for key in passage_speaker_keys(row)])
    if not hidden:
        return dicts
    return [row for row in dicts if not any(key in hidden for key in passage_speaker_keys(row))]


def blank_hidden_speaker(row: dict[str, Any], hidden: set[str]) -> dict[str, Any]:
    """A copy with the name and role cleared when this row's passage or introduction is hidden."""
    if not hidden or not any(key in hidden for key in passage_speaker_keys(row)):
        return row
    cleared = dict(row)
    cleared["speaker_display_name"] = None
    cleared["speaker_role"] = None
    return cleared
