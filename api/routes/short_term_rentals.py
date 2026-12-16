"""Short-term rental platform companies and where they are named (#1015).

Reads ``short_term_rental_company_mention`` (one row per company x meeting / decision, verbatim evidence) and
``mdm_organization_short_term_rental`` (the companies, each a master organization). Counts are distinct meetings
and decisions; nothing is estimated.

``GET /api/short-term-rentals/rule-areas`` (#3102) reads ``place_law_area``: the areas inside a place where its own
zoning ordinance treats short-term rentals differently, each with the rule, its section and its shape.
"""

from __future__ import annotations

import json
from typing import Any, List, Optional

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.privacy_redaction import TEXT_FIELDS, redact_response

router = APIRouter(prefix="/api/short-term-rentals", tags=["short-term-rentals"])
tracer = trace.get_tracer(__name__)


class CompanyMention(BaseModel):
    mention_kind: str
    title: Optional[str] = None
    # Bare ISO date (YYYY-MM-DD) or None.
    date: Optional[str] = None
    jurisdiction_name: Optional[str] = None
    state_code: Optional[str] = None
    url: Optional[str] = None
    # Verbatim passage with the matched words in <mark>; render with highlightSnippet, never as raw HTML.
    evidence: Optional[str] = None


class PlatformCompany(BaseModel):
    master_org_id: str
    company_key: str
    company_name: str
    aliases: List[str] = []
    website_url: Optional[str] = None
    meetings: int
    decisions: int
    newest: Optional[CompanyMention] = None


class PlatformCompanies(BaseModel):
    companies: List[PlatformCompany]


_COMPANIES_SQL = """
    WITH m AS (
        SELECT * FROM short_term_rental_company_mention
        WHERE ($1::text IS NULL OR state_code = $1::text)
    ),
    counts AS (
        SELECT master_org_id,
               count(*) FILTER (WHERE mention_kind = 'meeting')  AS meetings,
               count(*) FILTER (WHERE mention_kind = 'decision') AS decisions
        FROM m GROUP BY master_org_id
    ),
    newest AS (
        SELECT DISTINCT ON (master_org_id) *
        FROM m
        ORDER BY master_org_id, event_date DESC NULLS LAST, mention_kind DESC
    )
    SELECT c.master_org_id, c.company_key, c.company_name, c.aliases, c.website_url,
           coalesce(k.meetings, 0) AS meetings, coalesce(k.decisions, 0) AS decisions,
           n.mention_kind, n.title, n.event_date, n.jurisdiction_name, n.state_code, n.url, n.evidence
    FROM mdm_organization_short_term_rental c
    LEFT JOIN counts k ON k.master_org_id = c.master_org_id
    LEFT JOIN newest n ON n.master_org_id = c.master_org_id
    ORDER BY coalesce(k.meetings, 0) + coalesce(k.decisions, 0) DESC, c.company_name
"""


@router.get("/companies", response_model=PlatformCompanies)
async def platform_companies(
    state: Optional[str] = Query(None, description="Optional 2-letter state code."),
) -> PlatformCompanies:
    """Each short-term rental platform company with the number of meetings and decisions that name it, and its
    newest mention (verbatim). A company with no mention in scope has zero counts and no newest."""
    with tracer.start_as_current_span("short-term-rentals.companies") as span:
        state_code = state.strip().upper() if state and state.strip() else None
        span.set_attribute("str.state", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_COMPANIES_SQL, state_code)
        except Exception as exc:  # noqa: BLE001
            logger.exception("short-term rental companies failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Companies are unavailable right now.") from exc
        span.set_attribute("str.companies", len(rows))
        return await redact_response(PlatformCompanies(
            companies=[
                PlatformCompany(
                    master_org_id=r["master_org_id"],
                    company_key=r["company_key"],
                    company_name=r["company_name"],
                    aliases=list(r["aliases"] or []),
                    website_url=r["website_url"],
                    meetings=int(r["meetings"]),
                    decisions=int(r["decisions"]),
                    newest=(
                        CompanyMention(
                            mention_kind=r["mention_kind"],
                            title=r["title"],
                            date=r["event_date"].isoformat() if r["event_date"] else None,
                            jurisdiction_name=r["jurisdiction_name"],
                            state_code=r["state_code"],
                            url=r["url"],
                            evidence=r["evidence"],
                        )
                        if r["mention_kind"]
                        else None
                    ),
                )
                for r in rows
            ]
        ), TEXT_FIELDS)


class RuleArea(BaseModel):
    place_law_area_id: str
    area_kind: str
    # Plain words for the kind of area, and the area's own name where it has one.
    area_label: str
    area_name: Optional[str] = None
    rule_type: str
    rule_label: str
    palette_key: str
    rule_text: str
    limit_text: Optional[str] = None
    # The most licenses the law allows in this kind of area, and what that cap counts (#4050).
    license_cap: Optional[int] = None
    license_cap_scope: Optional[str] = None
    # The newest count the government gave of what the cap counts; null when none is published.
    license_count: Optional[int] = None
    license_count_on: Optional[str] = None
    license_count_url: Optional[str] = None
    section_cite: str
    law_url: str
    # Bare ISO dates (YYYY-MM-DD).
    law_effective_on: str
    checked_on: str
    # GeoJSON Polygon or MultiPolygon (WGS84); null for a rule that holds everywhere in the place.
    geometry: Optional[dict[str, Any]] = None


class RulePlace(BaseModel):
    jurisdiction_id: str
    jurisdiction_name: str
    state_code: str
    boundary_map_url: Optional[str] = None
    boundary_read_on: Optional[str] = None
    # The newest count for the whole place and what it counts. Not a count against any area's cap (#4050).
    license_count: Optional[int] = None
    license_count_what: Optional[str] = None
    license_count_on: Optional[str] = None
    license_count_url: Optional[str] = None
    areas: List[RuleArea]


class RuleAreas(BaseModel):
    # False when the table hasn't been published here yet; places is then empty.
    available: bool = False
    places: List[RulePlace] = []


_RULE_AREAS_SQL = """
    SELECT place_law_area_id, jurisdiction_id, jurisdiction_name, state_code, area_kind, area_label, area_name,
           rule_type, rule_label, palette_key, rule_text, limit_text, section_cite, law_url, law_effective_on,
           checked_on, geometry, boundary_map_url, boundary_read_at, license_cap, license_cap_scope, license_count,
           license_count_on, license_count_url, place_license_count, place_license_count_what,
           place_license_count_on, place_license_count_url
    FROM place_law_area
    WHERE topic_slug = 'short-term-rentals' AND state_code = $1
    ORDER BY jurisdiction_name, jurisdiction_id, sort_order, area_name NULLS LAST, place_law_area_id
"""


def _day(d) -> Optional[str]:
    return d.isoformat() if d else None


def build_rule_places(rows) -> List[RulePlace]:
    places: dict[str, RulePlace] = {}
    for r in rows:
        place = places.get(r["jurisdiction_id"])
        if place is None:
            read_at = r["boundary_read_at"]
            place = places[r["jurisdiction_id"]] = RulePlace(
                jurisdiction_id=r["jurisdiction_id"],
                jurisdiction_name=r["jurisdiction_name"],
                state_code=r["state_code"],
                boundary_map_url=r["boundary_map_url"],
                boundary_read_on=read_at.date().isoformat() if read_at else None,
                license_count=r["place_license_count"],
                license_count_what=r["place_license_count_what"],
                license_count_on=_day(r["place_license_count_on"]),
                license_count_url=r["place_license_count_url"],
                areas=[],
            )
        geometry = r["geometry"]
        place.areas.append(
            RuleArea(
                place_law_area_id=r["place_law_area_id"],
                area_kind=r["area_kind"],
                area_label=r["area_label"],
                area_name=r["area_name"],
                rule_type=r["rule_type"],
                rule_label=r["rule_label"],
                palette_key=r["palette_key"],
                rule_text=r["rule_text"],
                limit_text=r["limit_text"],
                license_cap=r["license_cap"],
                license_cap_scope=r["license_cap_scope"],
                license_count=r["license_count"],
                license_count_on=_day(r["license_count_on"]),
                license_count_url=r["license_count_url"],
                section_cite=r["section_cite"],
                law_url=r["law_url"],
                law_effective_on=r["law_effective_on"].isoformat(),
                checked_on=r["checked_on"].isoformat(),
                geometry=json.loads(geometry) if isinstance(geometry, str) else geometry,
            )
        )
    return list(places.values())


@router.get("/rule-areas", response_model=RuleAreas)
async def rule_areas(
    state_code: str = Query(..., min_length=2, max_length=2, description="2-letter state code."),
) -> RuleAreas:
    """Where each place in the state allows short-term rentals, by area, as its own ordinance says. A state where no
    place's law has been read yet answers with no places."""
    code = state_code.strip().upper()
    with tracer.start_as_current_span("short-term-rentals.rule-areas") as span:
        span.set_attribute("str.state", code)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_RULE_AREAS_SQL, code)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError):
            logger.warning("place_law_area is not published here yet, or is an older version")
            return RuleAreas(available=False)
        except Exception as exc:  # noqa: BLE001
            logger.exception("short-term rental rule areas failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Rental rules are unavailable right now.") from exc
        span.set_attribute("str.areas", len(rows))
        return RuleAreas(available=True, places=build_rule_places(rows))
