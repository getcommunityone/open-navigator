"""``GET /api/ordinances/{ordinance_uid}`` (CORE-1.1.3, #237): one ordinance's text, status and amendments.

Reads ``public.ordinances`` and ``public.ordinance_amendments`` (the CORE-1.1.1 marts, #256). Every field traces to the
source document: ``source_url`` on the ordinance and on each amendment. ``status`` is the shared vocabulary
(``introduced``, ``awaiting_signature``, ``signed``, ``vetoed``, ``failed``) or ``null`` when the source's own status
(kept in ``status_raw``) doesn't map to it unambiguously. It is never guessed.

While the relations aren't published the route answers 200 with ``available: false`` and no ordinance, so a page can
show an explicit "not available yet" state. An unknown uid is a 404 and a database error is a 503.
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


class OrdinanceAmendment(BaseModel):
    amendment_uid: str
    identifier: str | None = None
    description: str | None = None
    amended_date: str | None = None
    source_url: str


class Ordinance(BaseModel):
    ordinance_uid: str
    jurisdiction_id: str
    platform_code: str
    identifier: str
    title: str | None = None
    status: str | None = None
    status_raw: str | None = None
    full_text: str | None = None
    source_url: str
    introduced_date: str | None = None
    final_action_date: str | None = None


class OrdinanceDetail(BaseModel):
    available: bool = False
    ordinance: Ordinance | None = None
    amendments: list[OrdinanceAmendment] = []


_ORDINANCE_SQL = """
    SELECT ordinance_uid, jurisdiction_id, platform_code, identifier, title, status, status_raw, full_text,
           source_url, introduced_date, final_action_date
    FROM ordinances
    WHERE ordinance_uid = $1
"""

_AMENDMENTS_SQL = """
    SELECT amendment_uid, identifier, description, amended_date, source_url
    FROM ordinance_amendments
    WHERE ordinance_uid = $1
    ORDER BY amended_date NULLS LAST, amendment_uid
"""


def _iso(d: Any) -> str | None:
    return d.isoformat() if d is not None else None


def _text(v: Any) -> str | None:
    s = str(v).strip() if v is not None else ""
    return s or None


@router.get("/{ordinance_uid}", response_model=OrdinanceDetail)
async def ordinance_detail(
    ordinance_uid: str = Path(..., min_length=1, max_length=64, description="The ordinance's uid (an md5)."),
) -> OrdinanceDetail:
    """One ordinance with its full text, status and amendments, each with its source document."""
    with tracer.start_as_current_span("ordinances.detail") as span:
        span.set_attribute("ordinances.uid", ordinance_uid)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                row = await conn.fetchrow(_ORDINANCE_SQL, ordinance_uid)
                amendments = list(await conn.fetch(_AMENDMENTS_SQL, ordinance_uid)) if row else []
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
            ordinance_uid=row["ordinance_uid"],
            jurisdiction_id=row["jurisdiction_id"],
            platform_code=row["platform_code"],
            identifier=row["identifier"],
            title=_text(row["title"]),
            status=row["status"],
            status_raw=_text(row["status_raw"]),
            full_text=row["full_text"] if _text(row["full_text"]) else None,
            source_url=row["source_url"],
            introduced_date=_iso(row["introduced_date"]),
            final_action_date=_iso(row["final_action_date"]),
        )
        span.set_attribute("ordinances.amendments", len(amendments))
        return OrdinanceDetail(
            available=True,
            ordinance=ordinance,
            amendments=[
                OrdinanceAmendment(
                    amendment_uid=a["amendment_uid"],
                    identifier=_text(a["identifier"]),
                    description=_text(a["description"]),
                    amended_date=_iso(a["amended_date"]),
                    source_url=a["source_url"],
                )
                for a in amendments
            ],
        )
