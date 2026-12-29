"""
A town's public safety stations (#4225): ``GET /api/places/{jurisdiction_id}/public-safety``.

The fire and EMS stations and police stations the U.S. Geological Survey lists in its National Structures Dataset
(``public.public_safety_station``, #4220), for the Public Safety tab of the Your town pages. A city or town lists the
stations placed inside it; a county lists every station in the county. Buildings only: no person, call or incident is in
this source, so nothing here can tie a private person to an arrest, a victim or a health condition (AGENTS.md, "Privacy
and data ethics"). ``summary=true`` gives only the count, for a page deciding whether to show the tab.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import asyncpg
from core_lib.privacy.news_gate import has_initial, is_excluded_source, mostly_capitals, names_unexplained, public_figures
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.place_scope import clean_place_id, place_by_id
from api.privacy_redaction import ensure_officials, officials_for, redact_text
from api.routes.news import ensure_place_names, place_names_for
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/places", tags=["places"])
tracer = trace.get_tracer(__name__)

_MISSING = (
    asyncpg.exceptions.UndefinedTableError,
    asyncpg.exceptions.UndefinedColumnError,
)

ATTRIBUTION = "U.S. Geological Survey, The National Map, National Structures Dataset (public domain)"
SOURCE_URL = "https://www.usgs.gov/programs/national-geospatial-program/national-map"

# The column of public_safety_station that holds a place of each kind.
_SCOPE = {
    "city": "jurisdiction_id",
    "town": "jurisdiction_id",
    "county": "county_jurisdiction_id",
}
# Fire and EMS first, as the site map lists them.
KINDS = ("fire_ems", "police")


class SafetyStation(BaseModel):
    station_id: str = Field(..., description="public_safety_station_id.")
    kind: str = Field(
        ...,
        description="fire_ems (USGS lists fire and EMS stations under one code) or police.",
    )
    name: str
    address: str | None = None
    city: str | None = None
    zip: str | None = None
    lat: float | None = None
    lon: float | None = None


class PlacePublicSafety(BaseModel):
    total: int = Field(0, description="Stations here, of every kind.")
    fire_ems: int = Field(0, description="Fire and EMS stations here.")
    police: int = Field(0, description="Police stations here.")
    stations: list[SafetyStation] = []
    attribution: str = ATTRIBUTION
    source_url: str = SOURCE_URL


async def _place(conn: Any, jurisdiction_id: str) -> Any:
    try:
        jid = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    row = await place_by_id(conn, jid)
    if row is None:
        raise HTTPException(status_code=404, detail="No place matches")
    return row


def build(rows: list[Any]) -> PlacePublicSafety:
    """The response from the station rows, kinds in site-map order, then by name."""
    out = PlacePublicSafety()
    order = {k: i for i, k in enumerate(KINDS)}
    for r in sorted(
        rows, key=lambda r: (order.get(r["station_kind"], 9), (r["name"] or "").lower())
    ):
        kind = r["station_kind"]
        if kind not in KINDS:
            continue
        lat, lon = r["latitude"], r["longitude"]
        out.stations.append(
            SafetyStation(
                station_id=r["public_safety_station_id"],
                kind=kind,
                name=r["name"],
                address=r["address"],
                city=r["city"],
                zip=r["zip"],
                lat=round(float(lat), 5) if lat is not None else None,
                lon=round(float(lon), 5) if lon is not None else None,
            )
        )
        setattr(out, kind, getattr(out, kind) + 1)
    out.total = out.fire_ems + out.police
    return out


PUBLIC_SAFETY_TOPICS = (
    "violent-crime",
    "theft-and-break-ins",
    "youth-crime",
    "police-staffing",
    "fire-and-ems",
    "guns",
    "license-plate-readers",
)

_DUP_KEY_RE = re.compile(r"\W+")
_POSSESSIVE_NAME_RE = re.compile(r"\b[A-Z][a-z]+\s+[A-Z][a-z]+['’]s\b")


class PublicSafetyNewsItem(BaseModel):
    news_item_id: str
    topic_slug: str
    title: str
    url: str
    publisher: str | None = None
    story_at: datetime | None = None
    topic_confidence: float | None = None
    is_serious_public_safety_p: float | None = None
    is_policy_or_budget_p: float | None = None
    severity_score: float | None = None
    source_layer: str = Field(..., description="'news_story' (government-action feed) or 'jev_classified'.")


class PublicSafetyNewsResponse(BaseModel):
    items: list[PublicSafetyNewsItem] = []
    total: int = 0
    withheld_private_names: int = 0


def _headline_key(title: str) -> str:
    # Strip trailing " | Outlet Name" before deduping syndicated headlines.
    base = (title or "").split(" | ")[0]
    return _DUP_KEY_RE.sub(" ", base.lower()).strip()


def _passes_private_name_only_gate(title: str, state_code: str | None, jurisdiction_name: str | None) -> bool:
    """Block any headline that names a private person, has an initial, or is mostly capitals.

    Unlike `news_gate`, this keeps serious crime/fire headlines that do not name a private person so
    the Public Safety tab can show crime and fire coverage alongside policy items (#5009).
    """
    if has_initial(title) or mostly_capitals(title):
        return False
    # Catch uncommon given names in possessive form ("Nivea Moore's family...") that aren't in news_given_names.
    if _POSSESSIVE_NAME_RE.search(title):
        return False
    if names_unexplained(
        title, officials_for(state_code, jurisdiction_name), public_figures(), state_code, place_names_for(state_code)
    ):
        return False
    return redact_text(title, state_code, jurisdiction_name) == title


def _filter_public_safety_news(rows: list[Any]) -> tuple[list[PublicSafetyNewsItem], int]:
    kept: list[PublicSafetyNewsItem] = []
    seen: set[str] = set()
    withheld = 0
    for r in rows:
        title = (r.get("title") or "").strip()
        url = (r.get("url") or "").strip()
        if not title or not url.lower().startswith(("http://", "https://")):
            continue
        key = _headline_key(title)
        if not key or key in seen:
            continue
        if is_excluded_source(url, r.get("publisher")):  # a hate site or one side's own outlet (#5603): not news
            continue
        if not _passes_private_name_only_gate(title, r.get("state_code"), r.get("jurisdiction_name")):
            withheld += 1
            continue
        seen.add(key)
        kept.append(
            PublicSafetyNewsItem(
                news_item_id=r["news_item_id"],
                topic_slug=r["topic_slug"],
                title=title,
                url=url,
                publisher=r.get("publisher"),
                story_at=r.get("story_at"),
                topic_confidence=r.get("topic_confidence"),
                is_serious_public_safety_p=r.get("is_serious_public_safety_p"),
                is_policy_or_budget_p=r.get("is_policy_or_budget_p"),
                severity_score=r.get("severity_score"),
                source_layer=r.get("source_layer") or "jev_classified",
            )
        )
    return kept, withheld


@router.get("/{jurisdiction_id}/public-safety-news", response_model=PublicSafetyNewsResponse)
async def place_public_safety_news(
    jurisdiction_id: str = Path(..., description="A jurisdiction_id, or a census geoid."),
    limit: int = Query(12, ge=1, le=50),
) -> PublicSafetyNewsResponse:
    """Public-safety news (including Jev-classified crime and fire items with private names withheld) for one place (#5009)."""
    with tracer.start_as_current_span("places.public_safety_news") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                place = await _place(conn, jurisdiction_id)
                jid = place["jurisdiction_id"]
                span.set_attribute("places.jurisdiction_id", jid)
                rows: list[Any] = []
                try:
                    rows.extend(
                        await conn.fetch(
                            """
                            SELECT
                                coalesce(s.news_item_id, s.news_story_id) AS news_item_id,
                                s.topic_slug,
                                s.title,
                                s.url,
                                s.publisher,
                                s.story_at,
                                jv.topic_confidence,
                                jv.is_serious_public_safety_p,
                                jv.is_policy_or_budget_p,
                                jv.severity_score,
                                s.state_code,
                                j.name AS jurisdiction_name,
                                'news_story'::text AS source_layer
                            FROM news_story s
                            LEFT JOIN jurisdictions j ON j.jurisdiction_id = s.jurisdiction_id
                            LEFT JOIN staging.stg_jev__public_safety_news jv ON jv.news_item_id = s.news_item_id
                            WHERE s.jurisdiction_id = $1
                              AND s.topic_slug = ANY($2::text[])
                            ORDER BY s.story_at DESC NULLS LAST
                            LIMIT 60
                            """,
                            jid,
                            list(PUBLIC_SAFETY_TOPICS),
                        )
                    )
                except _MISSING as e:
                    logger.warning("places.public_safety_news: news_story unavailable ({})", e)
                try:
                    rows.extend(
                        await conn.fetch(
                            """
                            SELECT
                                n.news_item_id,
                                jv.public_safety_topic AS topic_slug,
                                n.title,
                                n.url,
                                n.publisher,
                                n.story_at,
                                jv.topic_confidence,
                                jv.is_serious_public_safety_p,
                                jv.is_policy_or_budget_p,
                                jv.severity_score,
                                nj.state_code,
                                j.name AS jurisdiction_name,
                                'jev_classified'::text AS source_layer
                            FROM staging.stg_jev__public_safety_news jv
                            JOIN staging.stg_news_item sn ON sn.news_item_id = jv.news_item_id
                            JOIN gold.news_item n ON n.url = sn.url
                            JOIN gold.news_item_jurisdiction nj ON nj.news_item_id = n.news_item_id
                            LEFT JOIN jurisdictions j ON j.jurisdiction_id = nj.jurisdiction_id
                            WHERE nj.jurisdiction_id = $1
                              AND jv.public_safety_topic = ANY($2::text[])
                              AND coalesce(jv.topic_confidence, 0) >= 0.5
                            ORDER BY jv.severity_score DESC NULLS LAST, n.story_at DESC NULLS LAST
                            LIMIT 100
                            """,
                            jid,
                            list(PUBLIC_SAFETY_TOPICS),
                        )
                    )
                except _MISSING as e:
                    logger.warning("places.public_safety_news: jev/news_item tables unavailable ({})", e)
                await ensure_place_names(conn, [place["state_code"], *(r.get("state_code") for r in rows)])
            await ensure_officials()
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            span.record_exception(exc)
            logger.error("places.public_safety_news failed: {}", exc)
            raise HTTPException(status_code=500, detail="Failed to load public safety news") from None
        kept, withheld = _filter_public_safety_news(rows)
        span.set_attribute("places.public_safety_news_kept", len(kept))
        span.set_attribute("places.public_safety_news_withheld", withheld)
        return PublicSafetyNewsResponse(items=kept[:limit], total=len(kept), withheld_private_names=withheld)


@router.get("/{jurisdiction_id}/public-safety", response_model=PlacePublicSafety)
async def place_public_safety(
    jurisdiction_id: str = Path(
        ..., description="A jurisdiction_id, or a census geoid."
    ),
    summary: bool = Query(
        False,
        description="Only the counts, for a page deciding whether to show a Public Safety tab.",
    ),
) -> PlacePublicSafety:
    """
    The fire and EMS stations and police stations in a city, town or county, from the USGS National Structures Dataset.

    Example:
        GET /api/places/tuscaloosa_0177256/public-safety
    """
    with tracer.start_as_current_span("places.public_safety") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                place = await _place(conn, jurisdiction_id)
                span.set_attribute("places.jurisdiction_id", place["jurisdiction_id"])
                column = _SCOPE.get(place["jurisdiction_type"])
                if column is None:
                    return PlacePublicSafety()
                try:
                    if summary:
                        rows = await conn.fetch(
                            f"SELECT station_kind, count(*) AS n FROM public_safety_station WHERE {column} = $1 "
                            "GROUP BY station_kind",
                            place["jurisdiction_id"],
                        )
                        n = {r["station_kind"]: int(r["n"]) for r in rows}
                        fire, police = n.get("fire_ems", 0), n.get("police", 0)
                        return PlacePublicSafety(
                            total=fire + police, fire_ems=fire, police=police
                        )
                    rows = await conn.fetch(
                        "SELECT public_safety_station_id, station_kind, name, address, city, zip, latitude, longitude "
                        f"FROM public_safety_station WHERE {column} = $1",
                        place["jurisdiction_id"],
                    )
                except _MISSING as e:
                    logger.warning(
                        "places.public_safety: public_safety_station isn't published here yet ({})",
                        e,
                    )
                    return PlacePublicSafety()
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("places.public_safety failed: {}", e)
            raise HTTPException(
                status_code=500, detail="Failed to load public safety stations"
            ) from None
        out = build(list(rows))
        span.set_attribute("places.stations", out.total)
        return out
