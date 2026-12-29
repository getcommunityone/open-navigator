"""A signed-in reader's alerts on the website (#4295): what is coming up on the topics they follow, in their places.

Routes (prefix ``/api/me/alerts``), sign-in required (401 without it), never cached:

* ``GET /api/me/alerts`` records the reader's new matches, then lists every one still to come, soonest first, with how
  many are new to them.
* ``POST /api/me/alerts/read`` marks them all read: the alerts page calls it once it has shown them.

Every line is a ``topic_upcoming`` row's own words and link. Logs and spans hold counts only, never the user.
Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Alerts on the website").
"""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

import asyncpg
from core_lib.notify.site_alerts import MAX_SITE_ITEMS, mark_read, site_alerts
from fastapi import APIRouter, Depends, HTTPException, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.auth import require_auth
from api.models import User
from api.privacy_redaction import current_officials_snapshot, ensure_officials
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/me/alerts", tags=["alerts"])
tracer = trace.get_tracer(__name__)

NO_STORE = "no-store"
UNAVAILABLE = "Your alerts can't be loaded right now."


class Alert(BaseModel):
    alert_match_id: int
    topic_slug: str
    topic_name: str
    title: str
    where: str = Field(..., description="The government's place: 'Tuscaloosa, AL'.")
    body: str | None = Field(None, description="The board, when the source names one.")
    date: str = Field(..., description="YYYY-MM-DD.")
    time: str | None = Field(None, description="The time as the source wrote it.")
    tentative: bool = False
    url: str = Field(..., description="The agenda or the official notice.")
    is_new: bool
    kind: str = Field(..., description="meeting or hearing, as the source has it.")
    state_code: str
    jurisdiction_name: str | None = None
    source_label: str = Field(..., description="What the link is: 'Agenda', 'Official notice'.")


class Alerts(BaseModel):
    unread: int
    follows_topic: bool = Field(..., description="Follows at least one topic with its alerts on.")
    follows_place: bool = Field(..., description="Follows at least one place. An alert needs both.")
    total: int = Field(..., description="How many are coming up; items holds the soonest.")
    items: list[Alert]


class MarkedRead(BaseModel):
    marked: int


def reader_today() -> date:
    """Today in Hawaii, the last US state to finish a day: tonight's meeting never drops off a reader's list early."""
    return datetime.now(ZoneInfo("Pacific/Honolulu")).date()


def _unavailable(exc: Exception) -> HTTPException:
    # The class name only: the error's text can quote the user id.
    logger.error("site alerts: {}", type(exc).__name__)
    return HTTPException(status_code=503, detail=UNAVAILABLE, headers={"Cache-Control": NO_STORE})


@router.get("", response_model=Alerts)
async def get_alerts(response: Response, current_user: User = Depends(require_auth)) -> Alerts:
    """The reader's alerts still to come, soonest first."""
    response.headers["Cache-Control"] = NO_STORE
    with tracer.start_as_current_span("site-alerts.get") as span:
        try:
            await ensure_officials()  # the list this API already holds, not one read per page view
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                # The readers' tables and the served ones are in the same database here.
                found = await site_alerts(
                    conn,
                    conn,
                    user_id=current_user.user_id,
                    today=reader_today(),
                    officials=current_officials_snapshot(),
                )
        except (asyncpg.PostgresError, OSError, ValueError) as exc:
            raise _unavailable(exc) from None
        span.set_attribute("site_alerts.total", len(found.alerts))
        span.set_attribute("site_alerts.unread", found.unread)
    return Alerts(
        unread=found.unread,
        follows_topic=found.follows_topic,
        follows_place=found.follows_place,
        total=len(found.alerts),
        items=[
            Alert(
                alert_match_id=a.item.match_id,
                topic_slug=a.topic_slug,
                topic_name=a.topic_name,
                title=a.item.title,
                where=a.item.where,
                body=a.item.body,
                date=a.item.item_date.isoformat(),
                time=a.item.time,
                tentative=a.item.tentative,
                url=a.item.url,
                is_new=a.is_new,
                kind=a.kind,
                state_code=a.state_code,
                jurisdiction_name=a.jurisdiction_name,
                source_label=a.source_label,
            )
            for a in found.alerts[:MAX_SITE_ITEMS]
        ],
    )


@router.post("/read", response_model=MarkedRead)
async def read_alerts(response: Response, current_user: User = Depends(require_auth)) -> MarkedRead:
    """Mark the reader's alerts read."""
    response.headers["Cache-Control"] = NO_STORE
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            return MarkedRead(marked=await mark_read(conn, user_id=current_user.user_id))
    except (asyncpg.PostgresError, OSError, ValueError) as exc:
        raise _unavailable(exc) from None
