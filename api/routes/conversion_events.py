"""Count a meeting action step, with no identity (#2297, step 3 of the design).

``POST /api/conversion-events``
    Body: ``{action, step, surface, topic_slug?, state_code?, jurisdiction_id?, meeting_id?, calendar?}``.
    Appends one row to ``bronze.bronze_conversion_event`` and answers 204.

The attribute list is closed (``extra="forbid"``): a body with any other key, such as a name, email, phone, address,
the letter text or a location, is refused with 422 and nothing is stored. Every value is checked against the lists in
the design page. The row keeps no IP, header, user agent, session or user id, and ``received_at`` is truncated to the
hour, so two events can't be put in order within the hour or tied to one visitor.

The web app (step 5) and the MCP server (step 4) send these; ``conversion_event_daily`` (step 6) counts them. Design:
``web_docs/docs/development/meeting-actions-and-conversions.md``. Rate limit: ``/api/conversion-events`` in
``api/main.py`` (#2280).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/api", tags=["conversion-events"])
tracer = trace.get_tracer(__name__)

EVENT_TABLE = "bronze.bronze_conversion_event"

#: The steps of each action, from the design page's "Conversion events" table.
ACTION_STEPS: dict[str, tuple[str, ...]] = {
    "letter": ("opened", "drafted", "copied", "mailto_opened"),
    "call": ("opened", "script_viewed", "number_opened"),
    "attend": ("opened", "directions_opened", "calendar_added"),
    "ask_city": ("opened", "mailto_opened", "number_opened", "copied", "reply_sent"),  # #4059
}

#: The whole attribute list. A test asserts the model accepts no other key.
EVENT_ATTRIBUTES = (
    "action",
    "step",
    "surface",
    "topic_slug",
    "state_code",
    "jurisdiction_id",
    "meeting_id",
    "calendar",
)

_TOPIC_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")
_STATE_CODE = re.compile(r"[A-Z]{2}")
#: ``<name-slug>_<Census GEOID>``, e.g. ``tuscaloosa_0177256``: it must end in ``_`` and the GEOID digits.
_JURISDICTION_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,80}_[0-9]{2,12}")
#: A ``topic_upcoming_id`` (32 hex) or an ``event_meeting_id`` (digits), as ``GET .../calendar.ics`` takes.
_MEETING_ID = re.compile(r"[0-9a-f]{32}|[1-9][0-9]{0,9}")

CREATE_EVENT_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {EVENT_TABLE} (
    bronze_conversion_event_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    event_date      date NOT NULL,
    action          text NOT NULL,
    step            text NOT NULL,
    surface         text NOT NULL,
    topic_slug      text,
    state_code      text,
    jurisdiction_id text,
    meeting_id      text,
    calendar        text,
    received_at     timestamptz NOT NULL
)
"""

INSERT_EVENT_SQL = f"""
INSERT INTO {EVENT_TABLE}
    (event_date, action, step, surface, topic_slug, state_code, jurisdiction_id, meeting_id, calendar, received_at)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
"""


def _check(pattern: re.Pattern[str], name: str, value: str | None) -> str | None:
    if value is None:
        return None
    if not pattern.fullmatch(value):
        raise ValueError(f"{name} is not a valid value")
    return value


class ConversionEventIn(BaseModel):
    """One action step. No other key is accepted, so an identity can't be sent by mistake."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["letter", "call", "attend", "ask_city"]
    step: str = Field(..., max_length=40)
    surface: Literal["site", "mcp"]
    topic_slug: str | None = Field(None, max_length=60)
    state_code: str | None = Field(None, max_length=2)
    jurisdiction_id: str | None = Field(None, max_length=120)
    meeting_id: str | None = Field(None, max_length=32)
    calendar: Literal["ics", "google", "outlook"] | None = None

    @field_validator("topic_slug")
    @classmethod
    def _topic_slug(cls, v: str | None) -> str | None:
        return _check(_TOPIC_SLUG, "topic_slug", v)

    @field_validator("state_code")
    @classmethod
    def _state_code(cls, v: str | None) -> str | None:
        return _check(_STATE_CODE, "state_code", v)

    @field_validator("jurisdiction_id")
    @classmethod
    def _jurisdiction_id(cls, v: str | None) -> str | None:
        return _check(_JURISDICTION_ID, "jurisdiction_id", v)

    @field_validator("meeting_id")
    @classmethod
    def _meeting_id(cls, v: str | None) -> str | None:
        return _check(_MEETING_ID, "meeting_id", v)

    @model_validator(mode="after")
    def _step_belongs_to_action(self) -> ConversionEventIn:
        if self.step not in ACTION_STEPS[self.action]:
            raise ValueError(f"step {self.step!r} is not a step of {self.action!r}")
        is_calendar_step = self.action == "attend" and self.step == "calendar_added"
        if is_calendar_step and self.calendar is None:
            raise ValueError("calendar is required on attend.calendar_added")
        if not is_calendar_step and self.calendar is not None:
            raise ValueError("calendar is only sent on attend.calendar_added")
        return self


_table_ready = False


async def _ensure_event_table(conn) -> None:
    """Create the table on the first write of this process only, not on every event."""
    global _table_ready
    if _table_ready:
        return
    try:
        await conn.execute(CREATE_EVENT_TABLE_SQL)
    except asyncpg.UniqueViolationError:
        pass  # two first writes raced to create it; the other one won.
    _table_ready = True


def received_hour(now: datetime | None = None) -> datetime:
    """The receive time truncated to the hour (UTC), the only time kept besides the date."""
    now = now or datetime.now(timezone.utc)
    return now.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)


def event_row(event: ConversionEventIn, now: datetime | None = None) -> tuple:
    """The values stored for one event, in ``INSERT_EVENT_SQL`` order. Nothing from the request but the body."""
    hour = received_hour(now)
    return (
        hour.date(),
        event.action,
        event.step,
        event.surface,
        event.topic_slug,
        event.state_code,
        event.jurisdiction_id,
        event.meeting_id,
        event.calendar,
        hour,
    )


@router.post("/conversion-events", status_code=204, response_class=Response)
async def record_conversion_event(event: ConversionEventIn) -> Response:
    """Append one identity-free conversion event. 204 when stored, 503 when the store is unavailable."""
    with tracer.start_as_current_span("conversion_event.record") as span:
        span.set_attribute("conversion.action", event.action)
        span.set_attribute("conversion.step", event.step)
        span.set_attribute("conversion.surface", event.surface)
        span.add_event(f"conversion.{event.action}.{event.step}")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                await _ensure_event_table(conn)
                await conn.execute(INSERT_EVENT_SQL, *event_row(event))
        except ValueError as e:
            raise HTTPException(
                status_code=503, detail="Database not configured"
            ) from e
        except (asyncpg.PostgresError, OSError) as e:
            logger.warning("conversion event not stored: {}", type(e).__name__)
            raise HTTPException(
                status_code=503, detail="Conversion events are unavailable"
            ) from e
        return Response(status_code=204)
