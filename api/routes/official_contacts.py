"""
Official contacts for a place (#2360, part of #2305): who to call or email about a local decision.

``GET /api/officials/contacts?state=&city=&limit=``
    The current local officials of a city or town (``office`` ``government`` or ``executive`` in
    ``public.contact_official``) who have an official phone or email on record, mayor first. Fields the record doesn't
    hold are ``null``; an official with no phone and no email is left out, because there is nothing to act on.

Officials are public in their role (AGENTS.md "Privacy and data ethics"): only the official contact the source
publishes is served, and the site never contacts anyone itself. State legislators aren't returned: which one is yours
depends on your address, which we don't ask for. A relation that is not published yet answers 200 with
``available: false``.
"""

from __future__ import annotations

from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/api/officials", tags=["officials"])
tracer = trace.get_tracer(__name__)

#: Most officials one call returns.
MAX_OFFICIALS = 25


class OfficialContact(BaseModel):
    official_id: str
    name: str
    #: The role as the source gives it ("Mayor", "Council Member, District 3").
    office: str | None = None
    level: str  # local
    district: str | None = None
    phone: str | None = None
    email: str | None = None
    #: The government's own website, where its contact page is.
    contact_url: str | None = None
    #: Where the email was copied from, when a curated override supplied it.
    source_url: str | None = None
    jurisdiction: str | None = None
    state_code: str


class OfficialContacts(BaseModel):
    state_code: str
    city: str
    available: bool = True
    officials: list[OfficialContact] = []


# The place name is the jurisdiction without its " Government" suffix ("Tuscaloosa Government" -> "tuscaloosa"),
# compared with the city as given and with "city of <city>" / "town of <city>".
_SQL = """
    SELECT id, full_name, title, district, phone, email, website_url, email_source_url, jurisdiction, state_code
    FROM contact_official
    WHERE state_code = $1
      AND is_current IS NOT FALSE
      AND office IN ('government', 'executive')
      AND lower(regexp_replace(trim(jurisdiction), '\\s+government$', '', 'i'))
          IN (lower($2), 'city of ' || lower($2), 'town of ' || lower($2), 'village of ' || lower($2))
      AND (nullif(trim(phone), '') IS NOT NULL OR nullif(trim(email), '') IS NOT NULL)
    ORDER BY CASE WHEN title ~* 'mayor' THEN 0 WHEN title ~* 'president|chair' THEN 1 ELSE 2 END,
             district NULLS LAST, full_name
    LIMIT $3
"""


def _clean(v: Any) -> str | None:
    s = str(v).strip() if v is not None else ""
    return s or None


def shape(rows: list[Any]) -> list[OfficialContact]:
    out: list[OfficialContact] = []
    seen: set[str] = set()
    for r in rows:
        name = _clean(r["full_name"])
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append(
            OfficialContact(
                official_id=str(r["id"]),
                name=name,
                office=_clean(r["title"]),
                level="local",
                district=_clean(r["district"]),
                phone=_clean(r["phone"]),
                email=_clean(r["email"]),
                contact_url=_clean(r["website_url"]),
                source_url=_clean(r["email_source_url"]),
                jurisdiction=_clean(r["jurisdiction"]),
                state_code=str(r["state_code"]),
            )
        )
    return out


@router.get("/contacts", response_model=OfficialContacts)
async def official_contacts(
    state: str = Query(..., description="2-letter state code."),
    city: str = Query(..., min_length=2, max_length=80, description="City or town name."),
    limit: int = Query(10, ge=1, le=MAX_OFFICIALS),
) -> OfficialContacts:
    """Current local officials of a city with an official phone or email (#2360)."""
    state_code = _state_code(state)
    if not state_code:
        raise HTTPException(status_code=422, detail="state must be a 2-letter state code")
    city_name = city.strip()
    with tracer.start_as_current_span("officials.contacts") as span:
        span.set_attribute("officials.state", state_code)
        span.set_attribute("officials.city", city_name)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = list(await conn.fetch(_SQL, state_code, city_name, limit))
        except asyncpg.exceptions.UndefinedTableError:
            logger.warning("contact_official is not published yet")
            return OfficialContacts(state_code=state_code, city=city_name, available=False)
        officials = shape(rows)
        span.set_attribute("officials.count", len(officials))
        return OfficialContacts(state_code=state_code, city=city_name, officials=officials)
