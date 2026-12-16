"""
Where to check an ER's wait, an urgent care's line or a clinic's open appointments (#2897, phase 1: links only).

``GET /api/help/care-links?jurisdiction_id=&kind=er|urgent|clinic``
    For each facility in the place, the ways it publishes to check a wait or book a visit, each with the date it was last
    checked by hand: its own posted wait page, its online check-in, its public "find care / schedule" page, its patient
    portal's public page, and its official phone ("call to ask if they're running behind"). Rows come from
    ``public.facility_care_link`` (a hand-checked seed: one row per facility and ``link_kind``), which already leaves out
    links checked more than 180 days ago and third-party links whose terms aren't recorded as allowing a link; the route
    applies the 180-day rule again so a stale row can never be served.

Every answer starts with the emergency notice (call 911; don't wait on a website) and says it isn't medical advice.
Nothing about the reader is taken, stored, logged or put on a span beyond the place asked about: no patient portal
login, no health detail, no care search tied to a person (AGENTS.md, "Privacy and data ethics").

A facility with no web link to check, but an official phone, gets the phone fallback, not an empty promise. A facility
with neither is left out. Until ``facility_care_link`` is published, the route answers 200 with ``available: false``,
the notice and no facilities: never a made-up link. Any other failure answers the same way (with the error logged), so
the 911 notice is never missing.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

import asyncpg
from fastapi import APIRouter, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/help", tags=["help"])
tracer = trace.get_tracer(__name__)

EMERGENCY_NOTICE = "In an emergency, call 911 or go to the nearest emergency room. Don't wait on a website."
NOT_MEDICAL_ADVICE = "This isn't medical advice. Wait times change quickly; the facility's own page or phone is the source."
MAX_LINK_AGE_DAYS = 180

CareKind = Literal["er", "urgent", "clinic"]
LinkKind = Literal["er_wait", "urgent_wait", "online_check_in", "find_care_schedule", "patient_portal_public", "phone"]

#: The link kinds that answer each question, in the order they're shown: the posted wait first, the phone last.
KIND_LINKS: dict[str, tuple[str, ...]] = {
    "er": ("er_wait", "online_check_in", "phone"),
    "urgent": ("urgent_wait", "online_check_in", "phone"),
    "clinic": ("find_care_schedule", "patient_portal_public", "online_check_in", "phone"),
}
ALL_LINKS: tuple[str, ...] = (
    "er_wait",
    "urgent_wait",
    "online_check_in",
    "find_care_schedule",
    "patient_portal_public",
    "phone",
)
LINK_LABEL: dict[str, str] = {
    "er_wait": "Posted emergency room wait",
    "urgent_wait": "Posted urgent care wait",
    "online_check_in": "Check in online",
    "find_care_schedule": "Find care or book a visit",
    "patient_portal_public": "Patient portal (its public page)",
    "phone": "Call to ask if they're running behind",
}

SELECT_SQL = f"""
SELECT facility_care_link_id, ccn, facility_name, jurisdiction_id, link_kind, url_or_phone, publisher, checked_on
FROM facility_care_link
WHERE jurisdiction_id = $1
  AND link_kind = ANY($2::text[])
  AND checked_on >= current_date - {MAX_LINK_AGE_DAYS}
ORDER BY facility_name, facility_care_link_id
"""


class CareLink(BaseModel):
    link_kind: LinkKind
    label: str = Field(..., description="What the link is for, in plain words.")
    url_or_phone: str
    publisher: Literal["facility", "health_system", "third_party"]
    checked_on: date = Field(..., description="When the link was last checked by hand against the facility's own site.")


class CareFacility(BaseModel):
    facility_name: str
    ccn: str | None = Field(None, description="CMS certification number; null for a clinic that isn't a hospital.")
    links: list[CareLink] = Field(default_factory=list)
    fallback: str | None = Field(
        None, description="When the facility posts no web link to check, the line that tells the reader to call."
    )


class CareLinksResponse(BaseModel):
    available: bool = Field(False, description="False until facility_care_link is published; then no facilities.")
    emergency_notice: str = EMERGENCY_NOTICE
    not_medical_advice: str = NOT_MEDICAL_ADVICE
    facilities: list[CareFacility] = Field(default_factory=list)
    note: str | None = None


def build_facilities(rows: list[dict], kind: str | None) -> list[CareFacility]:
    """Group link rows by facility, in the order the kind asks for; add the phone fallback; drop empty facilities."""
    order = KIND_LINKS.get(kind or "", ALL_LINKS)
    rank = {k: i for i, k in enumerate(order)}
    grouped: dict[tuple[str, str | None], list[dict]] = {}
    for row in rows:
        if row.get("link_kind") not in rank or not (row.get("url_or_phone") or "").strip():
            continue
        grouped.setdefault((row["facility_name"], row.get("ccn")), []).append(row)
    out: list[CareFacility] = []
    for (name, ccn), links in grouped.items():
        links.sort(key=lambda r: rank[r["link_kind"]])
        care = [
            CareLink(
                link_kind=r["link_kind"],
                label=LINK_LABEL[r["link_kind"]],
                url_or_phone=r["url_or_phone"].strip(),
                publisher=r["publisher"],
                checked_on=r["checked_on"],
            )
            for r in links
        ]
        web = [c for c in care if c.link_kind != "phone"]
        phone = next((c for c in care if c.link_kind == "phone"), None)
        fallback = None
        if not web and phone is not None:
            fallback = f"{name} posts no wait or booking page we could check. Call {phone.url_or_phone} and ask if they're running behind."
        out.append(CareFacility(facility_name=name, ccn=ccn, links=care, fallback=fallback))
    return out


@router.get("/care-links", response_model=CareLinksResponse)
async def care_links(
    jurisdiction_id: str = Query(..., min_length=1, description="The place (jurisdictions.jurisdiction_id)."),
    kind: CareKind | None = Query(None, description="er, urgent or clinic; every kind of link when left out."),
) -> CareLinksResponse:
    """Ways to check a wait or book a visit near a place, with the 911 notice first. Links only, never live numbers."""
    jid = jurisdiction_id.strip()
    with tracer.start_as_current_span("help.care-links") as span:
        # The place and the kind only: nothing about the reader (AGENTS.md, "Our users' data").
        span.set_attribute("care_links.jurisdiction_id", jid)
        span.set_attribute("care_links.kind", kind or "all")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(SELECT_SQL, jid, list(KIND_LINKS.get(kind or "", ALL_LINKS)))
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as exc:
            span.set_attribute("care_links.available", False)
            logger.info("help: facility_care_link isn't published here yet ({})", exc)
            return CareLinksResponse(
                available=False, note="Wait-time and booking links aren't loaded yet. Call the facility to ask."
            )
        except Exception as exc:  # noqa: BLE001 - the 911 notice must reach the reader whatever failed
            # Any other failure still answers with the 911 notice: a reader asking about a wait must always get it.
            span.record_exception(exc)
            span.set_attribute("care_links.available", False)
            logger.error("help care-links failed: {}", exc)
            return CareLinksResponse(
                available=False, note="Wait-time and booking links couldn't be loaded just now. Call the facility to ask."
            )
        facilities = build_facilities([dict(r) for r in rows], kind)
        span.set_attribute("care_links.facilities", len(facilities))
        note = None if facilities else "No facility here has wait-time or booking links on record yet."
        return CareLinksResponse(available=True, facilities=facilities, note=note)
