"""
Free medicine from patient assistance programs (#2945) for the Access to health care story.

``GET /api/health/free-medicine?state=&tax_year=``
    The patient assistance programs in ``public.patient_assistance_grant`` (#1074: 990 and 990-PF grant lines the
    ``patient_assistance_pattern`` seed classifies as free medicine, kept out of ``grant``), one item per program and
    tax year: the filer's EIN and name, the total amount filed for that year, and a link to one of the returns. Amounts
    are as filed, which for most of these programs is the value of the drugs given (usually at drug prices), not cash.
    They are never ranked against cash grants. ``state`` keeps the lines whose recipient state, as filed, is that state;
    most lines name patients, not a place, so a state view is partial and says so (``state_note``).

``company_name`` is the drug company behind the program. No served table holds that link yet, so it is null rather
than guessed from the program's name (CLAUDE.md "No Fabricated Data"). A relation not published yet answers 200 with
``available: false``. ``tax_year`` is a string on the wire (CLAUDE.md "Calendar Years").
"""

from __future__ import annotations

import time
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/health", tags=["health"])
tracer = trace.get_tracer(__name__)

ATTRIBUTION = "IRS Form 990 and 990-PF grant lines, via the GivingTuesday data lake"
HOW_VALUED = (
    "Amounts are as each program filed them. Most patient assistance programs report the value of the medicine they "
    "gave, usually at drug prices, so these are not cash grants and are never ranked with them."
)
STATE_NOTE = (
    "Most lines name patients rather than a place, so a state shows only the lines whose recipient state, as filed, "
    "is that state."
)
DEFAULT_LIMIT = 100
MAX_LIMIT = 500
_CACHE_TTL_S = 600
_CACHE_MAX = 256
_cache: dict[tuple, tuple[float, FreeMedicine]] = {}


class FreeMedicineItem(BaseModel):
    grantor_ein: str
    grantor_name: str | None = None
    company_name: str | None = None
    tax_year: str
    amount: int | None = None
    grant_lines: int
    source_url: str | None = None


class FreeMedicine(BaseModel):
    available: bool = False
    as_of: str | None = None
    state_code: str | None = None
    tax_year: str | None = None
    attribution: str = ATTRIBUTION
    how_valued: str = HOW_VALUED
    state_note: str | None = None
    items: list[FreeMedicineItem] = []


# $1 state or null, $2 tax year or null, $3 limit. One row per program (EIN) and tax year, largest first.
_SQL = """
    SELECT grantor_ein,
           max(grantor_name) AS grantor_name,
           tax_year,
           sum(amount) AS amount,
           count(*) AS grant_lines,
           max(source_url) AS source_url,
           max(max(dbt_loaded_at)) OVER () AS as_of
    FROM patient_assistance_grant
    WHERE ($1::text IS NULL OR upper(grantee_state_code) = $1::text)
      AND ($2::int IS NULL OR tax_year = $2::int)
      AND tax_year IS NOT NULL
    GROUP BY grantor_ein, tax_year
    ORDER BY sum(amount) DESC NULLS LAST, grantor_ein, tax_year DESC
    LIMIT $3
"""


def _tax_year(value: str | None) -> int | None:
    if value is None or not value.strip():
        return None
    v = value.strip()
    if not (len(v) == 4 and v.isdigit()):
        raise HTTPException(status_code=400, detail="tax_year must be a 4-digit year.")
    return int(v)


def build(
    rows: list[Any], state_code: str | None, tax_year: int | None
) -> FreeMedicine:
    out = FreeMedicine(
        available=True,
        state_code=state_code,
        tax_year=str(tax_year) if tax_year is not None else None,
        state_note=STATE_NOTE if state_code else None,
    )
    for r in rows:
        if out.as_of is None and r["as_of"] is not None:
            out.as_of = r["as_of"].isoformat()
        out.items.append(
            FreeMedicineItem(
                grantor_ein=r["grantor_ein"],
                grantor_name=r["grantor_name"],
                company_name=None,
                tax_year=str(int(r["tax_year"])),
                amount=int(r["amount"]) if r["amount"] is not None else None,
                grant_lines=int(r["grant_lines"]),
                source_url=r["source_url"],
            )
        )
    return out


@router.get("/free-medicine", response_model=FreeMedicine)
async def free_medicine(
    state: str | None = Query(
        None, description="Optional 2-letter state code (recipient state as filed)."
    ),
    tax_year: str | None = Query(None, description="Optional 4-digit tax year."),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
) -> FreeMedicine:
    state_code = _state_code(state)
    year = _tax_year(tax_year)
    key = (state_code, year, limit)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL_S:
        return hit[1]
    with tracer.start_as_current_span("health.free-medicine") as span:
        span.set_attribute("health.state", state_code or "")
        span.set_attribute("health.tax_year", str(year or ""))
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SQL, state_code, year, limit)
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as exc:
            logger.warning("free medicine: relation not published yet ({})", exc)
            return FreeMedicine(
                state_code=state_code, tax_year=str(year) if year else None
            )
        except Exception as exc:
            logger.exception("free medicine failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503,
                detail="Free medicine figures are unavailable right now.",
            ) from exc
        out = build(rows, state_code, year)
        span.set_attribute("health.items", len(out.items))
        if len(_cache) >= _CACHE_MAX:
            _cache.clear()
        _cache[key] = (time.monotonic(), out)
        return out
