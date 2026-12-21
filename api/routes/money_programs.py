"""
Resident-facing money programs, tax incentives, deductions, short-term rental licenses/fees,
and boat/gun licenses (which appear in both Money and Entertainment).

``GET /api/money-programs?jurisdiction_id=&section=``
    Rows from ``public.resident_money_program``. ``section`` is ``money`` or ``entertainment``;
    omit it for every item listed for the place.

    A place with no row answers ``available: true`` with empty ``items`` and a neutral note.
    A relation not published yet answers 200 with ``available: false``. Nothing is invented,
    and nothing is filed or submitted for anyone.
"""

from __future__ import annotations

import re

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/money-programs", tags=["money-programs"])
tracer = trace.get_tracer(__name__)

SECTIONS = ("money", "entertainment")
_JID_RE = re.compile(r"^[A-Za-z0-9_:.\-]{1,120}$")
STALE_DAYS = 365


class MoneyProgram(BaseModel):
    jurisdiction_id: str
    program_key: str
    program_name: str
    category: str
    sections: list[str] = []
    scope: str
    summary: str | None = None
    eligibility: str | None = None
    fees_text: str | None = None
    steps: list[str] = []
    documents: list[str] = []
    portal_url: str | None = None
    source_url: str
    phone: str | None = None
    checked_date: str
    stale: bool = False
    notes: str | None = None
    state_code: str
    state: str | None = None


class MoneyPrograms(BaseModel):
    available: bool = False
    items: list[MoneyProgram] = []
    note: str | None = None


_SQL = """
    SELECT jurisdiction_id, program_key, program_name, category, sections, scope,
           summary, eligibility, fees_text, steps, documents, portal_url, source_url,
           phone, checked_date, checked_date < current_date - $3::int AS stale,
           notes, state_code, state
    FROM resident_money_program
    WHERE jurisdiction_id = $1
      AND ($2::text IS NULL OR $2::text = ANY(sections))
    ORDER BY (scope = 'local') DESC, category, program_name
"""


@router.get("", response_model=MoneyPrograms)
async def money_programs(
    jurisdiction_id: str = Query(..., description="A city, town or county jurisdiction_id."),
    section: str | None = Query(None, description="money or entertainment; omit for all."),
) -> MoneyPrograms:
    jid = jurisdiction_id.strip()
    if not _JID_RE.match(jid):
        raise HTTPException(status_code=422, detail="jurisdiction_id is not valid")
    sec = (section or "").strip().lower() or None
    if sec is not None and sec not in SECTIONS:
        raise HTTPException(status_code=422, detail=f"section must be one of: {', '.join(SECTIONS)}")
    with tracer.start_as_current_span("money-programs.lookup") as span:
        span.set_attribute("money_programs.jurisdiction_id", jid)
        span.set_attribute("money_programs.section", sec or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SQL, jid, sec, STALE_DAYS)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError):
            return MoneyPrograms(note="Not available yet.")
        except Exception as exc:
            logger.exception("money programs lookup failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Money programs are unavailable right now.") from exc
        items = [
            MoneyProgram(
                **{
                    **dict(r),
                    "sections": list(r["sections"] or []),
                    "steps": list(r["steps"] or []),
                    "documents": list(r["documents"] or []),
                    "checked_date": r["checked_date"].isoformat(),
                    "stale": bool(r["stale"]),
                }
            )
            for r in rows
        ]
        span.set_attribute("money_programs.total", len(items))
        note = None if items else "No checked incentives, programs, or licenses on record for this place yet."
        return MoneyPrograms(available=True, items=items, note=note)
