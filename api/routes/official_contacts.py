"""
Official contacts for a place (#2360, part of #2305): who to call or email about a local decision.

``GET /api/officials/contacts?state=&city=&limit=``
    The current local officials of a city or town (``office`` ``government`` or ``executive`` in
    ``public.contact_official``) who have an official phone or email on record, mayor first. Fields the record doesn't
    hold are ``null``; an official with no phone and no email is left out, because there is nothing to act on.

    ``members`` names the council members the government's own page lists, when we hold no phone or email for them (#5794, read by #3052):
    there is no contact to act on, but a reader should see who sits on the council. The mayor is named there too when no
    phone or email is on record, whatever the source, with ``source_name`` saying which list it is (#5934, #5943).

    ``city`` may be the name the Census Bureau uses for a joint city-county government ("Nashville-Davidson metropolitan
    government (balance)"), and "St." matches "Saint" (#5943).

Officials are public in their role (AGENTS.md "Privacy and data ethics"): only the official contact the source
publishes is served, and the site never contacts anyone itself. State legislators aren't returned: which one is yours
depends on your address, which we don't ask for. A relation that is not published yet answers 200 with
``available: false``.

    ``office_contact`` is the place's general office (city hall) phone and email from ``public.jurisdiction_contact``
    (#2481), so the list can say "Call city hall" when no official has a direct line. It is ``null`` when the place has
    no row there, or while that relation isn't published.

``GET /api/officials/county-contacts?state=&county=&limit=``
    The same, for a county's elected officers (``office = 'county'``: commissioners, judge, sheriff, clerk and so on),
    from CivicPatch / CivicMirror Civic-Data (CC0; #2480). The county is matched by name, with or without the word
    "County" ("Anderson", "Anderson County"; the source names it "County of Anderson" or "Anderson County"). Many of
    these records are machine-extracted and Texas ones are 2024 winners, not a verified 2026 incumbency check, so the
    page that shows them says so.
"""

from __future__ import annotations

import re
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


class OfficeContact(BaseModel):
    """The place's general office (city hall), from ``public.jurisdiction_contact`` (#2481)."""

    phone: str | None = None
    email: str | None = None
    #: Where the phone and email were copied from (a state municipal league page, the city's own site).
    source_url: str | None = None


class OfficialMember(BaseModel):
    """A council member or mayor we hold no phone or email for (#5794): from the government's own page, or a mayor from
    the U.S. Conference of Mayors (#5934)."""

    official_id: str
    name: str
    #: The seat as the page prints it ("Council Member - Place 2").
    office: str | None = None
    #: The government's own website.
    contact_url: str | None = None
    #: The outside list the name comes from; null when it is the government's own page.
    source_name: str | None = None


class OfficialContacts(BaseModel):
    state_code: str
    city: str
    available: bool = True
    officials: list[OfficialContact] = []
    #: Council members we hold no phone or email for, from the government's own page (#5794).
    members: list[OfficialMember] = []
    #: City hall's phone and email; null when we hold none for the place.
    office_contact: OfficeContact | None = None


# The place name is the jurisdiction without its " Government" suffix ("Tuscaloosa Government" -> "tuscaloosa"),
# compared with the city as given and with "city of <city>" / "town of <city>".
_SQL = """
    SELECT id, full_name, title, district, phone, email, website_url, email_source_url, jurisdiction, state_code
    FROM contact_official
    WHERE state_code = $1
      AND is_current IS NOT FALSE
      AND office IN ('government', 'executive')
      AND regexp_replace(lower(regexp_replace(trim(jurisdiction), '\\s+government$', '', 'i')),
                         '^((city|town|village) of )?st\\.? ', '\\1saint ') = ANY($2::text[])
      AND (nullif(trim(phone), '') IS NOT NULL OR nullif(trim(email), '') IS NOT NULL)
    ORDER BY CASE WHEN title ~* 'mayor' THEN 0 WHEN title ~* 'president|chair' THEN 1 ELSE 2 END,
             district NULLS LAST, full_name
    LIMIT $3
"""

# The Census Bureau's names for a city that runs one government with its county. dbt does the same in the macro
# city_match_key; both are tested on the same names.
_JOINT_ENDINGS = tuple(
    f" {kind}{government}"
    for kind in ("metropolitan", "metro", "consolidated", "unified")
    for government in (" government", "")
) + (" urban county",)
_JOINT_NAMES = {"macon-bibb county", "anaconda-deer lodge county", "hartsville/trousdale county", "butte-silver bow"}


def _with_saint(name: str) -> str:
    """"st. paul" and "st paul" -> "saint paul", after "city of", "town of" or "village of" too, as the SQL does."""
    kind = next((k for k in ("city of ", "town of ", "village of ") if name.startswith(k)), "")
    rest = name.removeprefix(kind)
    st = next((k for k in ("st. ", "st ") if rest.startswith(k)), None)
    return f"{kind}saint {rest.removeprefix(st)}" if st else name


def place_names(city: str) -> list[str]:
    """Every name, lower case, a source may file this city under: as given, and its everyday name when the Census Bureau's
    is longer ("Macon-Bibb County" -> "macon"), each also as "city of", "town of" and "village of", "St." as "Saint"."""
    given = " ".join(city.lower().split())
    names = [given, given.removesuffix(" government")]
    # Plain string work, no regex on a reader's input.
    short = given.removesuffix("(balance)").strip()
    if short in _JOINT_NAMES or short.endswith(_JOINT_ENDINGS):
        names.append(re.split(r"[-/,]", short, maxsplit=1)[0].strip())
    elif given == "urban honolulu":
        names.append("honolulu")
    else:
        names.append(short.removesuffix(" municipality"))
    unique = list(dict.fromkeys(_with_saint(n) for n in names))
    return unique + [f"{kind} of {n}" for n in unique for kind in ("city", "town", "village")]


# Two sources are named in full without a contact, known by their ids: a government's own council page (#3052) and the
# mayors from the U.S. Conference of Mayors (#5906). From the others only the mayor is (#5943): they also hold committee
# members and seats that say nothing without a contact.
#: The list's ids ("uscm:…") and the election winners' ("uscm_election:…", #5913).
_USCM_IDS = ("uscm:", "uscm_election:")
_USCM_NAME = "U.S. Conference of Mayors"
_MEMBERS_FROM = """
    SELECT id, full_name, title, website_url
    FROM contact_official
    WHERE state_code = $1
      AND is_current IS NOT FALSE
      AND (id LIKE 'official\\_page:%' OR id LIKE 'uscm:%' OR id LIKE 'uscm\\_election:%'
           OR title ~* '^mayor(,.*)?$')
      AND nullif(trim(phone), '') IS NULL
      AND nullif(trim(email), '') IS NULL
"""
_MEMBERS_ORDER = """
    ORDER BY CASE WHEN title ~* 'mayor' THEN 0 WHEN title ~* 'president|chair' AND title !~* 'vice|pro.?tem' THEN 1
                  WHEN title ~* 'president|chair' THEN 2 ELSE 3 END, title, full_name
    LIMIT 25
"""
_MEMBERS_SQL = (
    _MEMBERS_FROM
    + """      AND office = 'government'
      AND regexp_replace(lower(regexp_replace(trim(jurisdiction), '\\s+government$', '', 'i')),
                         '^((city|town|village) of )?st\\.? ', '\\1saint ') = ANY($2::text[])"""
    + _MEMBERS_ORDER
)
_COUNTY_MEMBERS_SQL = (
    _MEMBERS_FROM
    + "      AND office = 'county' AND lower(regexp_replace(jurisdiction, '\\s+(county|parish)$', '', 'i')) = lower($2)"
    + _MEMBERS_ORDER
)


#: The outside list each id comes from. Ids of the government's own pages ("official_page:", "ocd-membership/scraped-")
#: aren't here: their source is the government.
_SOURCE_NAMES = (
    (_USCM_IDS, _USCM_NAME),
    ("civicpatch:", "CivicPatch"),
    ("tml:", "Texas Municipal League"),
)


def source_name(official_id: str) -> str | None:
    if official_id.startswith("ocd-membership/"):
        return None if official_id.startswith("ocd-membership/scraped-") else "Open States"
    return next((name for ids, name in _SOURCE_NAMES if official_id.startswith(ids)), None)


async def council_members(conn: Any, sql: str, state_code: str, place: str | list[str]) -> list[OfficialMember]:
    return [
        OfficialMember(
            official_id=str(r["id"]),
            name=name,
            office=_clean(r["title"]),
            contact_url=_clean(r["website_url"]),
            source_name=source_name(str(r["id"])),
        )
        for r in await conn.fetch(sql, state_code, place)
        if (name := _clean(r["full_name"]))
    ]


_MAYOR = re.compile(r"^mayor(,|$)", re.IGNORECASE)


def not_listed_yet(members: list[OfficialMember], officials: list[OfficialContact]) -> list[OfficialMember]:
    """The members the contacts don't already show. A second source may spell a name another way, so once a mayor has a
    contact, no other row for that one seat is listed (#5943)."""
    shown = {o.name.lower() for o in officials}
    has_mayor = any(_MAYOR.match(o.office or "") for o in officials)
    out: list[OfficialMember] = []
    for m in members:
        is_mayor = bool(_MAYOR.match(m.office or ""))
        if m.name.lower() in shown or (is_mayor and has_mayor):
            continue
        shown.add(m.name.lower())
        has_mayor = has_mayor or is_mayor
        out.append(m)
    return out


# City hall for the same place (#2481): the city or town whose name is the city as given, or "<city> city|town|village"
# (the Census form). A city and a town of one name in one state can't be told apart, so two matches answer none.
_OFFICE_SQL = """
    SELECT jc.phone, jc.email, jc.source_url
    FROM jurisdiction_contact jc
    JOIN jurisdictions j ON j.jurisdiction_id = jc.jurisdiction_id
    WHERE j.state_code = $1
      AND j.jurisdiction_type IN ('city', 'town', 'municipality')
      AND lower(j.name) IN (lower($2), lower($2) || ' city', lower($2) || ' town', lower($2) || ' village')
      AND (nullif(trim(jc.phone), '') IS NOT NULL OR nullif(trim(jc.email), '') IS NOT NULL)
    LIMIT 2
"""


async def office_contact(conn: Any, state_code: str, city: str) -> OfficeContact | None:
    """City hall's phone and email, or ``None`` (no row, an ambiguous name, or the relation not published yet)."""
    try:
        rows = list(await conn.fetch(_OFFICE_SQL, state_code, city))
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError):
        logger.info("jurisdiction_contact is not published yet")
        return None
    if len(rows) != 1:
        return None
    r = rows[0]
    contact = OfficeContact(phone=_clean(r["phone"]), email=_clean(r["email"]), source_url=_clean(r["source_url"]))
    return contact if contact.phone or contact.email else None


class CountyOfficialContacts(BaseModel):
    state_code: str
    county: str
    available: bool = True
    officials: list[OfficialContact] = []
    #: Members of the county's governing body we hold no phone or email for, from its own page (#5794).
    members: list[OfficialMember] = []


# The county name is the jurisdiction without "County of " / " County" / " County Government" / " Government"
# ("County of Anderson" -> "anderson"); the caller's name loses a trailing " county" the same way.
_COUNTY_SQL = """
    SELECT id, full_name, title, district, phone, email, website_url, email_source_url, jurisdiction, state_code
    FROM contact_official
    WHERE state_code = $1
      AND is_current IS NOT FALSE
      AND office = 'county'
      AND lower(regexp_replace(regexp_replace(trim(jurisdiction), '^county of\\s+', '', 'i'),
                               '\\s+(county|parish)(\\s+government)?$|\\s+government$', '', 'i')) = lower($2)
      AND (nullif(trim(phone), '') IS NOT NULL OR nullif(trim(email), '') IS NOT NULL)
    ORDER BY CASE WHEN title ~* 'judge|chair' THEN 0 WHEN title ~* 'commissioner' THEN 1 ELSE 2 END,
             district NULLS LAST, full_name
    LIMIT $3
"""

_COUNTY_SUFFIXES = {"county", "parish"}


def _county_key(name: str) -> str:
    """The county name without a trailing "County" or "Parish" (split on whitespace: no regex on user input)."""
    words = name.split()
    if len(words) > 1 and words[-1].lower() in _COUNTY_SUFFIXES:
        words = words[:-1]
    return " ".join(words)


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
    names = place_names(city_name)
    with tracer.start_as_current_span("officials.contacts") as span:
        span.set_attribute("officials.state", state_code)
        span.set_attribute("officials.city", city_name)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                office = await office_contact(conn, state_code, city_name)
                try:
                    rows = list(await conn.fetch(_SQL, state_code, names, limit))
                    members = await council_members(conn, _MEMBERS_SQL, state_code, names)
                except asyncpg.exceptions.UndefinedTableError:
                    logger.warning("contact_official is not published yet")
                    return OfficialContacts(
                        state_code=state_code, city=city_name, available=False, office_contact=office
                    )
        except asyncpg.exceptions.UndefinedTableError:
            logger.warning("contact_official is not published yet")
            return OfficialContacts(state_code=state_code, city=city_name, available=False)
        officials = shape(rows)
        members = not_listed_yet(members, officials)
        span.set_attribute("officials.count", len(officials))
        span.set_attribute("officials.office_contact", office is not None)
        return OfficialContacts(
            state_code=state_code, city=city_name, officials=officials, members=members, office_contact=office
        )


@router.get("/county-contacts", response_model=CountyOfficialContacts)
async def county_official_contacts(
    state: str = Query(..., description="2-letter state code."),
    county: str = Query(..., min_length=2, max_length=80, description="County name, with or without 'County'."),
    limit: int = Query(10, ge=1, le=MAX_OFFICIALS),
) -> CountyOfficialContacts:
    """Current county officers with an official phone or email (#2480)."""
    state_code = _state_code(state)
    if not state_code:
        raise HTTPException(status_code=422, detail="state must be a 2-letter state code")
    county_name = county.strip()
    key = _county_key(county_name)
    with tracer.start_as_current_span("officials.county_contacts") as span:
        span.set_attribute("officials.state", state_code)
        span.set_attribute("officials.county", county_name)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = list(await conn.fetch(_COUNTY_SQL, state_code, key, limit))
                members = await council_members(conn, _COUNTY_MEMBERS_SQL, state_code, key)
        except asyncpg.exceptions.UndefinedTableError:
            logger.warning("contact_official is not published yet")
            return CountyOfficialContacts(state_code=state_code, county=county_name, available=False)
        officials = shape(rows)
        span.set_attribute("officials.count", len(officials))
        return CountyOfficialContacts(state_code=state_code, county=county_name, officials=officials, members=members)
