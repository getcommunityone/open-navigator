"""``GET /api/jobs/unemployment-help?state=`` (#3129): where a state takes unemployment claims, for the jobs map.

Most states take unemployment claims online or by phone, not at an office, so this is one row per state with no point to
place: the claim site and phone line from CareerOneStop's Unemployment Insurance Information download, read from
``public.state_unemployment_help``. A state with no row, or a relation not published yet, answers ``null``: the map then
shows no "File for unemployment" line, never a guessed link or number (CLAUDE.md, No Fabricated Data).
"""

from __future__ import annotations

from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/jobs", tags=["jobs"])
tracer = trace.get_tracer(__name__)


class StateUnemploymentHelp(BaseModel):
    """One state's unemployment claim channels, as CareerOneStop lists them. A channel the file leaves blank is null."""

    state_code: str = Field(..., description="2-letter state code (the primary key of state_unemployment_help).")
    state: str | None = Field(None, description="Full state name.")
    claim_url: str | None = Field(None, description="The state's online claim site (http(s) only).")
    claim_phone: str | None = Field(None, description="The state's claim phone line, as the file gives it.")
    info_url: str | None = Field(None, description="The state's unemployment information page (http(s) only).")
    source_url: str | None = Field(None, description="The CareerOneStop download the row comes from.")
    source_updated_at: str | None = Field(None, description="When CareerOneStop last updated the file (ISO date).")


_SQL = """
    SELECT state_code, state, claim_url, claim_phone, info_url, source_url, source_updated_at
    FROM state_unemployment_help
    WHERE state_code = $1::text
    LIMIT 1
"""


def _web_url(value: Any) -> str | None:
    """A served link only when it is http(s): anything else in the file is left out rather than linked."""
    s = str(value).strip() if value is not None else ""
    return s if s.lower().startswith(("http://", "https://")) else None


def _text(value: Any) -> str | None:
    s = str(value).strip() if value is not None else ""
    return s or None


def to_help(row: Any) -> StateUnemploymentHelp | None:
    """The served row, or ``None`` when it names neither a claim site nor a phone line (nothing to file with)."""
    if row is None:
        return None
    claim_url = _web_url(row["claim_url"])
    claim_phone = _text(row["claim_phone"])
    if claim_url is None and claim_phone is None:
        return None
    updated = row["source_updated_at"]
    return StateUnemploymentHelp(
        state_code=row["state_code"],
        state=_text(row["state"]),
        claim_url=claim_url,
        claim_phone=claim_phone,
        info_url=_web_url(row["info_url"]),
        source_url=_web_url(row["source_url"]),
        source_updated_at=updated.isoformat() if hasattr(updated, "isoformat") else _text(updated),
    )


@router.get("/unemployment-help", response_model=StateUnemploymentHelp | None)
async def unemployment_help(
    state: str = Query(..., description="2-letter state code."),
) -> StateUnemploymentHelp | None:
    """The state's claim link and phone, or ``null`` when the state has no row or the table isn't published yet."""
    state_code = _state_code(state)
    if state_code is None:
        raise HTTPException(status_code=400, detail="state must be a 2-letter state code.")
    with tracer.start_as_current_span("jobs.unemployment-help") as span:
        span.set_attribute("jobs.state", state_code)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                row = await conn.fetchrow(_SQL, state_code)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("unemployment help: relation not published yet ({})", e)
            return None
        except Exception as exc:
            logger.exception("unemployment help failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Unemployment help is unavailable right now.") from exc
        got = to_help(row)
        span.set_attribute("jobs.unemployment_help.found", got is not None)
        return got
