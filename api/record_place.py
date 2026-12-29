"""The town a decision's or a meeting's page opens and follows (#5569).

The id is the meeting's own link (``event_meeting_jurisdiction``), and it goes through the check the meeting cards use
(``_vouch_places``, #5479) before it is served: a meeting linked to a town of the same name in another state, or to a
place with another name, has no id here either. A town is never found by its name.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from loguru import logger

from api.routes.meeting_browse import _vouch_places

RECORD_PLACE_SQL = """
    SELECT jurisdiction_id
    FROM event_meeting_jurisdiction
    WHERE event_meeting_id = $1 AND jurisdiction_id IS NOT NULL
"""


async def record_place(
    conn: Any, event_meeting_id: int | None, *, state_code: str | None, jurisdiction: str | None, city: str | None
) -> tuple[str | None, str | None]:
    """(``jurisdiction_id``, the name a follow of it is listed under), or (None, None) when it can't be vouched for."""
    if event_meeting_id is None:
        return None, None
    try:
        rows = await conn.fetch(RECORD_PLACE_SQL, event_meeting_id)
        if not rows:
            return None, None
        card = SimpleNamespace(
            jurisdiction_id=rows[0]["jurisdiction_id"], jurisdiction_place_name=None,
            state_code=state_code, jurisdiction=jurisdiction, city=city,
        )
        await _vouch_places(conn, [card])
    except Exception as err:  # noqa: BLE001 - an extra must never fail the page; unchecked, no id is served
        logger.warning("Town lookup failed for meeting {}: {!r}", event_meeting_id, err)
        return None, None
    return card.jurisdiction_id, card.jurisdiction_place_name
