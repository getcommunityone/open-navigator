"""The town a decision's or a meeting's page opens and follows (#5569).

The id is the meeting's own link (``event_meeting_jurisdiction``), and it goes through the check the meeting cards use
(``_vouch_places``, #5479) before it is served: a meeting linked to a town of the same name in another state, or to a
place with another name, has no id here either. A town is never found by its name.

Many records name no place at all (5,512 of 12,840 decisions on 2026-12-29), so that check has no name to compare. The
meeting's body often does: "Nelson City Council" meetings are linked to Pickens County, and a reader must not be told that
the county decided. There the body's own name takes the id away (``_another_government``).
"""

from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any

from loguru import logger

from api.routes.meeting_browse import _vouch_places

RECORD_PLACE_SQL = """
    SELECT jurisdiction_id, state_code
    FROM event_meeting_jurisdiction
    WHERE event_meeting_id = $1 AND jurisdiction_id IS NOT NULL
"""

RECORDING_SQL = tuple(
    f"""
    SELECT meeting_title, meeting_date::text AS meeting_date, jurisdiction_id, jurisdiction_name, city, state_code
    FROM {table}
    WHERE video_id = $1
"""
    for table in ("recent_transcribed_meeting", "place_transcribed_meeting")
)

# An archive.org recording (#5700) the lists above don't hold: an older meeting, or one with no words yet.
ARCHIVE_RECORDING_SQL = """
    SELECT a.title AS meeting_title, a.meeting_date::text AS meeting_date, a.jurisdiction_id, j.name AS jurisdiction_name,
           CASE WHEN j.jurisdiction_type <> 'county' THEN j.name END AS city, j.state_code
    FROM meeting_internet_archive a
    JOIN jurisdictions j ON j.jurisdiction_id = a.jurisdiction_id
    WHERE a.identifier = substr($1::text, 4)
"""

# "Nelson City Council", "City of Mobile City Council", "Winnebago County Board": whose body it is, and of what kind.
_BODY_OF_RE = re.compile(
    r"^(?P<who>.+?)\s+(?P<kind>city|town|village|county|borough|township)\s+(?:council|commission|board|select)", re.IGNORECASE
)
# Words of a body's name that name no place ("Regular City Council", "Joint Meeting of the City Council").
_NO_PLACE = frozenset({
    "the", "of", "and", "for", "a", "city", "town", "village", "county", "borough", "township", "board", "commission",
    "council", "committee", "joint", "meeting", "mayor", "regular", "special", "public", "session", "work",
})


def _another_government(body_name: str | None, place_name: str) -> bool:
    """Whether the body's own name gives another government than the place: another name, or a county for a city."""
    m = _BODY_OF_RE.match((body_name or "").strip())
    who = set(re.findall(r"[^\W\d_]+", m["who"].lower())) - _NO_PLACE if m else set()
    if not m or not who:
        return False
    place = place_name.lower()
    if not who & set(re.findall(r"[^\W\d_]+", place)):
        return True
    return m["kind"].lower() in {"city", "county"} and (m["kind"].lower() == "county") != place.endswith((" county", " parish"))


async def _vouched(
    conn: Any, jurisdiction_id: str | None, *, state_code: str | None, jurisdiction: str | None, city: str | None
) -> SimpleNamespace:
    """The place as a meeting card holds it, after the cards' own check: its id is None when it can't be vouched for."""
    card = SimpleNamespace(
        jurisdiction_id=jurisdiction_id, jurisdiction_place_name=None, state_code=state_code, jurisdiction=jurisdiction, city=city
    )
    await _vouch_places(conn, [card])
    return card


async def recording_details(conn: Any, video_id: str) -> dict[str, Any]:
    """What we hold on a recording nobody has read yet: its title, day and place, as its card in the meeting lists says.

    {} when no list has it. The tables are the lists' own (``meeting_browse.py``), so the page and the card agree.
    """
    for sql in (*RECORDING_SQL, ARCHIVE_RECORDING_SQL) if video_id.startswith("ia:") else RECORDING_SQL:
        try:
            row = await conn.fetchrow(sql, video_id)
        except Exception as err:  # noqa: BLE001 - a table not published yet: the page keeps its plain title
            logger.warning("Recording lookup failed for {}: {!r}", video_id, err)
            continue
        if row is None:
            continue
        held = dict(row)
        name, state = held.get("jurisdiction_name"), held.get("state_code")
        try:
            place = await _vouched(conn, held.get("jurisdiction_id"), state_code=state, jurisdiction=name, city=held.get("city"))
        except Exception as err:  # noqa: BLE001 - unchecked, no id is served
            logger.warning("Town lookup failed for recording {}: {!r}", video_id, err)
            place = SimpleNamespace(jurisdiction_id=None, jurisdiction_place_name=None)
        return {
            "title": held.get("meeting_title"),
            "meeting_date": held.get("meeting_date"),
            "jurisdiction_name": name or held.get("city"),
            "state_code": state,
            "jurisdiction_id": place.jurisdiction_id,
            "jurisdiction_place_name": place.jurisdiction_place_name if place.jurisdiction_id else None,
        }
    return {}


async def record_place(
    conn: Any, event_meeting_id: int | None, *, state_code: str | None, jurisdiction: str | None, city: str | None,
    body_name: str | None = None,
) -> tuple[str | None, str | None, str | None]:
    """(``jurisdiction_id``, the name a follow of it is listed under, its state), all None when it can't be vouched for.

    The state is the place's own, for a record that gives none: "Mission" alone doesn't say which Mission.
    """
    if event_meeting_id is None:
        return None, None, None
    try:
        rows = await conn.fetch(RECORD_PLACE_SQL, event_meeting_id)
        if not rows:
            return None, None, None
        card = await _vouched(conn, rows[0]["jurisdiction_id"], state_code=state_code, jurisdiction=jurisdiction, city=city)
    except Exception as err:  # noqa: BLE001 - an extra must never fail the page; unchecked, no id is served
        logger.warning("Town lookup failed for meeting {}: {!r}", event_meeting_id, err)
        return None, None, None
    if card.jurisdiction_id is None:
        return None, None, None
    if not (jurisdiction or city) and _another_government(body_name, card.jurisdiction_place_name):
        return None, None, None
    return card.jurisdiction_id, card.jurisdiction_place_name, rows[0]["state_code"]
