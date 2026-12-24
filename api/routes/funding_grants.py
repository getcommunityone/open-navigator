"""``GET /api/funding/grants?audience=nonprofit&topic=jobs-and-workforce`` (#2835).

Open Grants.gov opportunities a nonprofit can apply for that are about jobs and workforce, read from
``public.grant_opportunity``. A row matches when it is open, open to nonprofits (eligibility codes 12, 13 or 99) and any of:
a funding category of ELT or BC, a Department of Labor agency (code ``DOL*``), Assistance Listing ``17.*``, or a title with a
phrase from ``public.grants_workforce_keyword``. ``match_reason`` says which applied first (category, agency, aln, keyword),
so the tile can show why it is listed. Only the public schema is read.

``GET /api/funding/funders?topic=jobs-and-workforce&state=XX`` (#2838): who funds job and workforce nonprofits in a state, from
``public.funder_topic_state`` (IRS Forms 990 and 990-PF, the three most recent tax years held), and how to apply to the
private foundations among them, from ``public.foundation_application_info`` (#5230).

``GET /api/funding/business-programs?state=XX`` (#2836): government programs that help people start or grow a business, from
``public.business_program``: the federal ones, and the state's own when a state is given.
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


FUNDERS_LIMIT = 10
#: Below this many funders in a state we give the counts and no ranking.
MIN_FUNDERS = 5

_FUNDERS_SQL = """
    SELECT f.grantor_ein, f.grantor_name, f.total_amount, f.grant_count, f.latest_tax_year, f.sample_source_url,
           a.accepts_unsolicited, a.deadline_text, a.restriction_text, a.tax_year AS application_tax_year,
           a.source_url AS application_source_url,
           count(*) OVER () AS funder_count,
           sum(grant_count) OVER () AS all_grants,
           min(first_tax_year) OVER () AS first_year,
           max(latest_tax_year) OVER () AS last_year,
           max(f.as_of) OVER () AS as_of
    FROM funder_topic_state f
    LEFT JOIN foundation_application_info a ON a.foundation_ein = f.grantor_ein
    WHERE f.topic_slug = $1 AND f.grantee_state_code = $2
    ORDER BY f.total_amount DESC, f.grantor_ein
    LIMIT $3
"""


class Funder(BaseModel):
    grantor_ein: str
    grantor_name: str | None = None
    # Dollars, the sum of the grants as reported.
    total_amount: float
    grant_count: int
    # A bare year is a string on the wire.
    latest_tax_year: str
    # One IRS filing that lists such a grant.
    source_url: str
    # From a private foundation's newest Form 990-PF (#5230). True: it says how to apply. False: it gives only to charities
    # it chooses. None: the filing says neither, or the funder files Form 990, which has no such section.
    accepts_unsolicited: bool | None = None
    # The filing's own words, or 'No deadline'. None when it gives none, or when the text holds a person's contact details.
    deadline_text: str | None = None
    restriction_text: str | None = None
    # The filing those three come from, and its tax year (a bare year is a string on the wire).
    application_source_url: str | None = None
    application_tax_year: str | None = None


class Funders(BaseModel):
    # When the filings were last loaded (ISO date), or None when we hold none for the state.
    as_of: str | None = None
    # The tax years the grants run from and to; the newest years are only partly filed.
    first_tax_year: str | None = None
    latest_tax_year: str | None = None
    # Every funder and grant found, not only those listed.
    funder_count: int = 0
    grant_count: int = 0
    # Largest total first, at most 10; empty when fewer than 5 funders were found.
    items: list[Funder] = []


@router.get("/funders", response_model=Funders)
async def funding_funders(
    topic: Literal["jobs-and-workforce"] = Query(..., description="The topic. Only 'jobs-and-workforce'."),
    state: str = Query(..., pattern="^[A-Za-z]{2}$", description="2-letter code of the state the grants went to."),
) -> Funders:
    """Who funds job and workforce nonprofits in a state, largest total first, from grants reported to the IRS."""
    with tracer.start_as_current_span("funding.funders") as span:
        span.set_attribute("funding.topic", topic)
        span.set_attribute("funding.state", state.upper())
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_FUNDERS_SQL, topic, state.upper(), FUNDERS_LIMIT)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("funding funders: relation not published yet ({})", e)
            return Funders()
        except Exception as exc:
            logger.exception("funding funders failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Funders are unavailable right now.") from exc
        if not rows:
            return Funders()
        first = rows[0]
        enough = first["funder_count"] >= MIN_FUNDERS
        return Funders(
            as_of=first["as_of"].isoformat() if first["as_of"] else None,
            first_tax_year=str(first["first_year"]),
            latest_tax_year=str(first["last_year"]),
            funder_count=first["funder_count"],
            grant_count=first["all_grants"],
            items=[
                Funder(
                    grantor_ein=r["grantor_ein"],
                    grantor_name=r["grantor_name"],
                    total_amount=float(r["total_amount"]),
                    grant_count=r["grant_count"],
                    latest_tax_year=str(r["latest_tax_year"]),
                    source_url=r["sample_source_url"],
                    accepts_unsolicited=r["accepts_unsolicited"],
                    deadline_text=r["deadline_text"],
                    restriction_text=r["restriction_text"],
                    application_source_url=r["application_source_url"],
                    application_tax_year=str(r["application_tax_year"]) if r["application_tax_year"] else None,
                )
                for r in rows
            ]
            if enough
            else [],
        )


_BUSINESS_PROGRAMS_SQL = """
    SELECT program_id, name, agency, level, description, website_url, max(fetched_at) OVER () AS as_of
    FROM business_program
    WHERE level = 'federal' OR state_code = $1
    ORDER BY (level = 'state') DESC, agency, name, program_id
"""


class BusinessProgram(BaseModel):
    program_id: str
    name: str
    # The federal agency that runs it, or that lists the state's center.
    agency: str
    level: Literal["federal", "state"]
    # What the program is. For a federal program, a sentence from its official page.
    description: str
    website_url: str


class BusinessPrograms(BaseModel):
    # When the official pages were last confirmed (ISO), or None when there are no programs.
    as_of: str | None = None
    # The state's own first, then federal programs by agency and name. The order is not a ranking.
    items: list[BusinessProgram] = []


@router.get("/business-programs", response_model=BusinessPrograms)
async def funding_business_programs(
    state: str | None = Query(None, pattern="^[A-Za-z]{2}$", description="2-letter state code. Adds that state's programs."),
) -> BusinessPrograms:
    """Government programs that help people start or grow a business. A listing is not an endorsement."""
    with tracer.start_as_current_span("funding.business_programs") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_BUSINESS_PROGRAMS_SQL, state.upper() if state else None)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("business programs: relation not published yet ({})", e)
            return BusinessPrograms()
        except Exception as exc:
            logger.exception("business programs failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Business programs are unavailable right now.") from exc
        if not rows:
            return BusinessPrograms()
        return BusinessPrograms(
            as_of=rows[0]["as_of"].isoformat(),
            items=[BusinessProgram(**{f: r[f] for f in BusinessProgram.model_fields}) for r in rows],
        )
