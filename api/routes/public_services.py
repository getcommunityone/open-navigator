"""
How to use a common public service where a person lives (#2357, for the help agent's get_service, #2294).

``GET /api/public-services?jurisdiction_id=&service=``
    Rows from ``public.public_service_link``: the official portal, steps and documents in the page's own words, the
    fee wording, phone, the official page read (``source_url``) and the date it was checked. ``service`` is one of
    ``SERVICES`` (#5588 added the last six); leave it out for every service listed for the place.

    A ``local_code`` row can be a link our survey found on the government's own page: it has ``portal_url``,
    ``source_url`` and ``checked_date``, and no steps, documents, fees or phone.

    A place with no row has no checked source: the answer is ``available: true`` with no items, and the caller says
    so. A relation not published yet answers 200 with ``available: false``. Nothing is ever invented, and nothing is
    filed or submitted for anyone.
"""

from __future__ import annotations

import re

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/public-services", tags=["public-services"])
tracer = trace.get_tracer(__name__)

SERVICES = (
    "311",
    "boat_registration",
    "local_code",
    "permits",
    "business_license",
    "trash",
    "short_term_rental",
    "property_tax",
)
_JID_RE = re.compile(r"^[A-Za-z0-9_:.\-]{1,120}$")
# A row read more than this many days ago is flagged stale: show its date and "check the official site".
STALE_DAYS = 365


class PublicService(BaseModel):
    jurisdiction_id: str
    service: str
    service_name: str | None = None
    scope: str
    portal_url: str | None = None
    steps: list[str] = []
    documents: list[str] = []
    fees_text: str | None = None
    phone: str | None = None
    source_url: str
    checked_date: str
    stale: bool = False
    notes: str | None = None
    state_code: str
    state: str | None = None


class PublicServices(BaseModel):
    available: bool = False
    items: list[PublicService] = []
    note: str | None = None


_SQL = """
    SELECT jurisdiction_id, service, service_name, scope, portal_url, steps, documents, fees_text, phone,
           source_url, checked_date, checked_date < current_date - $3::int AS stale, notes, state_code, state
    FROM public_service_link
    WHERE jurisdiction_id = $1 AND ($2::text IS NULL OR service = $2::text)
    ORDER BY service
"""


@router.get("", response_model=PublicServices)
async def public_services(
    jurisdiction_id: str = Query(..., description="A city, town or county jurisdiction_id."),
    service: str | None = Query(None, description=f"One of: {', '.join(SERVICES)}. Omit for all."),
) -> PublicServices:
    jid = jurisdiction_id.strip()
    if not _JID_RE.match(jid):
        raise HTTPException(status_code=422, detail="jurisdiction_id is not valid")
    svc = (service or "").strip() or None
    if svc is not None and svc not in SERVICES:
        raise HTTPException(status_code=422, detail=f"service must be one of: {', '.join(SERVICES)}")
    with tracer.start_as_current_span("public-services.lookup") as span:
        span.set_attribute("services.jurisdiction_id", jid)
        span.set_attribute("services.service", svc or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SQL, jid, svc, STALE_DAYS)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError):
            return PublicServices(note="Not available yet.")
        except Exception as exc:
            logger.exception("public services lookup failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Public services are unavailable right now.") from exc
        items = [
            PublicService(
                **{
                    **dict(r),
                    "steps": list(r["steps"] or []),
                    "documents": list(r["documents"] or []),
                    "checked_date": r["checked_date"].isoformat(),
                    "stale": bool(r["stale"]),
                }
            )
            for r in rows
        ]
        span.set_attribute("services.total", len(items))
        note = None if items else "No checked source for this service here yet."
        return PublicServices(available=True, items=items, note=note)
