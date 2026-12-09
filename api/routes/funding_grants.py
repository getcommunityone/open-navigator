"""``GET /api/funding/grants?audience=nonprofit&topic=jobs-and-workforce`` (#2835).

Open Grants.gov opportunities a nonprofit can apply for that are about jobs and workforce, read from
``public.grant_opportunity``. A row matches when it is open, open to nonprofits (eligibility codes 12, 13 or 99) and any of:
a funding category of ELT or BC, a Department of Labor agency (code ``DOL*``), Assistance Listing ``17.*``, or a title with a
phrase from ``public.grants_workforce_keyword``. ``match_reason`` says which applied first (category, agency, aln, keyword),
so the tile can show why it is listed. Only the public schema is read.
"""

from __future__ import annotations

from typing import Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/funding", tags=["funding"])
tracer = trace.get_tracer(__name__)

LIMIT = 50

_SQL = """
    WITH kw AS (SELECT array_agg(keyword) AS words FROM grants_workforce_keyword),
    hit AS (
        SELECT g.opportunity_id, g.title, g.agency_name, g.close_date, g.external_url, g.fetched_at,
               CASE
                   WHEN g.funding_category_codes && ARRAY['ELT','BC']::text[] THEN 'category'
                   WHEN g.agency_code LIKE 'DOL%' THEN 'agency'
                   WHEN g.aln LIKE '17.%' THEN 'aln'
                   WHEN EXISTS (SELECT 1 FROM unnest(kw.words) w WHERE g.title ILIKE '%' || w || '%') THEN 'keyword'
               END AS match_reason
        FROM grant_opportunity g CROSS JOIN kw
        WHERE g.is_open
          AND g.eligibility_codes && ARRAY['12','13','99']::text[]
    )
    SELECT opportunity_id, title, agency_name, close_date, external_url, match_reason,
           (SELECT max(fetched_at) FROM grant_opportunity) AS as_of
    FROM hit
    WHERE match_reason IS NOT NULL
    ORDER BY close_date ASC NULLS LAST, opportunity_id
    LIMIT $1
"""

_AS_OF_SQL = "SELECT max(fetched_at) AS as_of FROM grant_opportunity"


class FundingGrant(BaseModel):
    opportunity_id: str
    title: str | None = None
    agency_name: str | None = None
    # ISO date, or None when the opportunity has no deadline.
    close_date: str | None = None
    external_url: str | None = None
    # Why it is listed: category | agency | aln | keyword.
    match_reason: Literal["category", "agency", "aln", "keyword"]


class FundingGrants(BaseModel):
    # When the opportunities were last fetched from Grants.gov (ISO), or None when the table is empty.
    as_of: str | None = None
    items: list[FundingGrant] = []


@router.get("/grants", response_model=FundingGrants)
async def funding_grants(
    audience: Literal["nonprofit"] = Query(..., description="Who the grant is open to. Only 'nonprofit'."),
    topic: Literal["jobs-and-workforce"] = Query(..., description="The topic. Only 'jobs-and-workforce'."),
) -> FundingGrants:
    """Open workforce grants a nonprofit can apply for, soonest deadline first (at most 50)."""
    with tracer.start_as_current_span("funding.grants") as span:
        span.set_attribute("funding.audience", audience)
        span.set_attribute("funding.topic", topic)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SQL, LIMIT)
                if rows:
                    as_of = rows[0]["as_of"]
                else:
                    as_of = (await conn.fetchrow(_AS_OF_SQL) or {}).get("as_of")
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("funding grants: relation not published yet ({})", e)
            return FundingGrants()
        except Exception as exc:
            logger.exception("funding grants failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Grants are unavailable right now.") from exc
        items = [
            FundingGrant(
                opportunity_id=str(r["opportunity_id"]),
                title=r["title"],
                agency_name=r["agency_name"],
                close_date=r["close_date"].isoformat() if r["close_date"] else None,
                external_url=r["external_url"],
                match_reason=r["match_reason"],
            )
            for r in rows
        ]
        span.set_attribute("funding.items", len(items))
        return FundingGrants(as_of=as_of.isoformat() if as_of else None, items=items)
