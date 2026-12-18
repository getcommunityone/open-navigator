"""``GET /api/ordinances/{local_legislation_id}`` (CORE-1.1.3, #237): one ordinance's status and what happened to it.

Reads ``public.local_legislation`` (#2829, the one legislative item model) and ``public.local_legislation_action``. The
owner decided on 2026-12-16 (#237) that ``local_legislation`` replaces the never-filled ``ordinances`` and
``ordinance_amendments`` marts, so the detail page reads it instead.

- Only an ``item_type = 'ordinance'`` item is served here (an amendment is an ordinance with ``item_subtype =
  'ordinance_amendment'``); a resolution or an unknown id is a 404.
- ``status`` is the shared list (``introduced``, ``pending``, ``passed``, ``enacted``, ``failed``, ``vetoed``) or
  ``null`` when the actions don't say; ``status_raw`` keeps the source's own words. Nothing is guessed.
- ``actions`` are the item's recorded actions, oldest first: the meeting date, the action, the tally when recorded and the
  source's own words, with the meeting it came from (an Open Publica ``meeting_id`` or our ``event_meeting_id``).
- The model holds no ordinance text, so none is served: the page says so and links the source.

While the relations aren't published the route answers 200 with ``available: false`` and no ordinance. A database error
is a 503.
"""

from __future__ import annotations

from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Path
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/ordinances", tags=["ordinances"])
tracer = trace.get_tracer(__name__)


class OrdinanceAction(BaseModel):
    local_legislation_action_id: str
    meeting_date: str | None = None
    action: str
    yes_count: int | None = None
    no_count: int | None = None
    action_text: str | None = None
    source: str
    meeting_id: str | None = None
    event_meeting_id: int | None = None


class Ordinance(BaseModel):
    local_legislation_id: str
    item_subtype: str | None = None
    jurisdiction_id: str | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    identifier: str
    title: str | None = None
    status: str | None = None
    status_raw: str | None = None
    source_url: str | None = None
    introduced_date: str | None = None
    final_action_date: str | None = None


class OrdinanceDetail(BaseModel):
    available: bool = False
    ordinance: Ordinance | None = None
    actions: list[OrdinanceAction] = []
    # False when local_legislation is served but local_legislation_action isn't yet: the actions are unknown, not none.
    actions_available: bool = True


_ORDINANCE_SQL = """
    SELECT local_legislation_id, item_subtype, jurisdiction_id, jurisdiction_name, state_code, identifier, title,
           status, status_raw, source_url, introduced_date, final_action_date
    FROM local_legislation
    WHERE local_legislation_id = $1 AND item_type = 'ordinance'
"""

_ACTIONS_SQL = """
    SELECT local_legislation_action_id, meeting_date, action, yes_count, no_count, action_text, source,
           meeting_id, event_meeting_id
    FROM local_legislation_action
    WHERE local_legislation_id = $1
    ORDER BY meeting_date NULLS LAST, local_legislation_action_id
"""


def _iso(d: Any) -> str | None:
    return d.isoformat() if d is not None else None


def _text(v: Any) -> str | None:
    s = str(v).strip() if v is not None else ""
    return s or None


def _http(v: Any) -> str | None:
    """Only an http(s) link is passed on."""
    s = _text(v)
    return s if s and s.lower().startswith(("http://", "https://")) else None


def _int(v: Any) -> int | None:
    return int(v) if v is not None else None


async def _actions(conn: Any, local_legislation_id: str) -> tuple[list[Any], bool]:
    """(actions, available). The actions table can be published after the items table, so its absence is reported, not
    turned into "no actions"."""
    try:
        return list(await conn.fetch(_ACTIONS_SQL, local_legislation_id)), True
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
        logger.warning("ordinances: local_legislation_action not published yet ({})", e)
        return [], False


@router.get("/{local_legislation_id}", response_model=OrdinanceDetail)
async def ordinance_detail(
    local_legislation_id: str = Path(
        ..., min_length=1, max_length=64, description="The ordinance's local_legislation_id (an md5)."
    ),
) -> OrdinanceDetail:
    """One ordinance with its status and recorded actions, each traceable to its meeting."""
    with tracer.start_as_current_span("ordinances.detail") as span:
        span.set_attribute("ordinances.id", local_legislation_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                row = await conn.fetchrow(_ORDINANCE_SQL, local_legislation_id)
                actions, actions_available = (await _actions(conn, local_legislation_id)) if row else ([], True)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("ordinances: relation not published yet ({})", e)
            return OrdinanceDetail()
        except Exception as exc:
            logger.exception("ordinance detail failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Ordinances are unavailable right now.") from exc
        if row is None:
            raise HTTPException(status_code=404, detail="No ordinance with that id.")
        ordinance = Ordinance(
            local_legislation_id=row["local_legislation_id"],
            item_subtype=_text(row["item_subtype"]),
            jurisdiction_id=_text(row["jurisdiction_id"]),
            jurisdiction_name=_text(row["jurisdiction_name"]),
            state_code=_text(row["state_code"]),
            identifier=row["identifier"],
            title=_text(row["title"]),
            status=_text(row["status"]),
            status_raw=_text(row["status_raw"]),
            source_url=_http(row["source_url"]),
            introduced_date=_iso(row["introduced_date"]),
            final_action_date=_iso(row["final_action_date"]),
        )
        span.set_attribute("ordinances.actions", len(actions))
        return OrdinanceDetail(
            available=True,
            ordinance=ordinance,
            actions_available=actions_available,
            actions=[
                OrdinanceAction(
                    local_legislation_action_id=a["local_legislation_action_id"],
                    meeting_date=_iso(a["meeting_date"]),
                    action=a["action"],
                    yes_count=_int(a["yes_count"]),
                    no_count=_int(a["no_count"]),
                    action_text=_text(a["action_text"]),
                    source=a["source"],
                    meeting_id=_text(a["meeting_id"]),
                    event_meeting_id=_int(a["event_meeting_id"]),
                )
                for a in actions
            ],
        )
