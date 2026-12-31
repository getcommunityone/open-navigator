"""GET /api/lookup/school: the public schools a search names, each with the district that runs it (#5832).

Reads ``public_school`` (one row per open public school in the NCES directory) and ``jurisdictions`` for the district's name.

- The search has to name a school: a word such as "elementary", "high" or "school" after a word of its own ("Buhl
  Elementary"). "elementary", "parks" and "high school" name none, and ask the database nothing.
- A name matches by whole words from its start, however either side is written: "Lincoln Elem Sch" is "Lincoln Elementary
  School" (``school_key``). Words that end only in "school" find that name with any ending: "Buhl School" is also Buhl
  Elementary and Buhl High.
- ``total`` counts every match in ``state_code`` (the whole country when that is null); ``items`` holds the first few: the
  names that match in full, then the reader's own town, then their state, then by state.
- A school whose district has no page keeps the directory's name for who runs it, and no page is made up.
- Buildings and offices only: no principal, teacher or student is read.
"""

from __future__ import annotations

import re
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool, name_and_state

router = APIRouter(prefix="/lookup", tags=["lookup"])
tracer = trace.get_tracer(__name__)

# Written as public_school's trigram index writes it. Without the index, small letters in the "C" collation are also the quickest.
_NAME = 'lower(s.name COLLATE "C")'


def school_sql(starts: int) -> str:
    """The schools whose name fits one of ``starts`` patterns ($3 on) and the one further on ($2), in a state ($1) or everywhere.

    The patterns are joined by OR, because the index can't answer LIKE ANY."""
    first = " OR ".join(f"{_NAME} LIKE ${n}" for n in range(3, 3 + starts))
    return f"""
        SELECT s.ncessch, s.name, s.school_type, s.is_charter, s.city, s.state_code, s.state,
               s.school_district_jurisdiction_id, COALESCE(j.name, s.district_name) AS run_by
        FROM public_school s
        LEFT JOIN jurisdictions j ON j.jurisdiction_id = s.school_district_jurisdiction_id
        WHERE ({first}) AND {_NAME} LIKE $2 AND ($1::text IS NULL OR s.state_code = $1)
    """


# How the directory and readers shorten a word. "Int" or "Prep" can be a name's own first word, so these are read only after it.
_SHORT_WORDS = {
    "elem": "elementary", "es": "elementary school", "ms": "middle school", "mid": "middle",
    "hs": "high school", "jhs": "junior high school", "jr": "junior", "sr": "senior", "int": "intermediate",
    "sch": "school", "acad": "academy", "prep": "preparatory", "ctr": "center",
}  # fmt: skip
_SHORT_FIRST_WORDS = {"st": "saint", "mt": "mount", "ft": "fort"}
_FULL_WORDS = {w for full in (*_SHORT_WORDS.values(), *_SHORT_FIRST_WORDS.values()) for w in full.split()}

# The words that say a name is a school's.
_SCHOOL_WORDS = {"school", "elementary", "middle", "high", "intermediate", "primary", "academy"}
# What can follow a school's own name and still be the same name: Lincoln School, Lincoln Junior High School.
_ENDINGS = _SCHOOL_WORDS | {"junior", "senior", "grade", "secondary", "charter", "magnet", "preparatory"}
# Words that don't name a school by themselves: "new high school", "public charter school".
_ORDINARY = _ENDINGS | {
    "a", "the", "our", "my", "new", "old", "public", "private", "local", "community", "city", "county", "town", "state",
    "district", "early", "special", "career", "technical", "alternative", "online", "virtual",
}  # fmt: skip


def _words(name: str) -> list[str]:
    """A name's words, each in full: "LINCOLN JR. H.S." is lincoln, junior, high, school."""
    text = re.sub(r"['’.]", "", (name or "").lower()).replace("&", " and ")
    text = re.sub(r"[\W_]+", " ", text).strip()
    text = re.sub(r"\b[a-z](?: [a-z]\b)+", lambda m: m.group().replace(" ", ""), text)  # "h s", "w a white"
    text = re.sub(r"(?<= )el(?=$| sch(ool)?\b)", "elementary", text)  # "lincoln el", never the El of South El Monte High
    words = [
        w
        for i, word in enumerate(text.split())
        for w in (_SHORT_FIRST_WORDS.get(word) or (_SHORT_WORDS.get(word) if i else None) or word).split()
    ]
    # "King Jr. Elementary" is King Elementary; "Lincoln Jr. High" keeps its word.
    return [w for i, w in enumerate(words) if w != "junior" or words[i + 1 : i + 2] in (["high"], ["senior"])]


def school_key(name: str) -> str:
    """A school's name to compare by: "LINCOLN ELEM. SCH." and "Lincoln Elementary" are both "lincoln elementary"."""
    words = _words(name)
    while len(words) > 1 and words[-1] == "school":
        words.pop()
    return " ".join(words)


def _own_name(key: str) -> str:
    """The name without the kind of school: "lincoln junior high" is lincoln."""
    words = key.split()
    while len(words) > 1 and words[-1] in _ENDINGS:
        words.pop()
    return " ".join(words)


def names_a_school(typed: str) -> bool:
    """Whether the words name one: a school word somewhere after a word of the school's own."""
    words = _words(typed)
    return any(w in _SCHOOL_WORDS and set(words[:i]) - _ORDINARY for i, w in enumerate(words))


def matches(typed: str, name: str) -> bool:
    """Whether a school's name starts with the words typed, or is them with another ending when they say only "school"."""
    asked, key = school_key(typed), school_key(name)
    if asked == _own_name(asked):
        return _own_name(key) == asked
    return key == asked or key.startswith(f"{asked} ")


def name_patterns(typed: str) -> tuple[list[str], str]:
    """A cheap first cut for SQL, which never leaves out a match: how the first word starts, and a word further on."""
    first, *rest = school_key(typed).split()
    starts = {first[:4]} | {short for short, full in _SHORT_FIRST_WORDS.items() if full == first}
    # O'Brien, P.S. and W. A. White are typed "obrien", "ps" and "wa white".
    starts |= {f"{first[0]}{gap}{first[1:4]}" for gap in ("_", "__") if len(first) > 1}
    starts |= {gap.join(first) for gap in ("_", "__") if len(first) == 3}
    word = max((w for w in rest if w not in _FULL_WORDS and w != "and"), key=len, default="")
    return sorted(f"{s}%" for s in starts), f"%{'%'.join(word[:4])}%"


class SchoolNamed(BaseModel):
    ncessch: str = Field(..., description="NCES school id.")
    name: str
    school_type: str | None = None
    is_charter: bool | None = None
    city: str | None = Field(None, description="The town in its address.")
    state_code: str
    state: str | None = None
    run_by: str | None = Field(None, description="The district or other operator that runs it.")
    school_district_jurisdiction_id: str | None = Field(None, description="The district's page; null when it has none.")


class SchoolLookupResponse(BaseModel):
    available: bool = True  # False until public_school is published on this database
    state_code: str | None = Field(None, description="The state the schools are held to; null for the whole country.")
    total: int = Field(0, description="Every open public school that matches, not only the ones listed.")
    items: list[SchoolNamed] = []


@router.get("/school", response_model=SchoolLookupResponse)
async def lookup_school(
    q: str = Query(..., min_length=2, max_length=120, description="A school's name, with or without its state: 'buhl elementary, al'"),
    state: str | None = Query(None, pattern="^[A-Za-z]{2}$", description="Only schools in this state."),
    near_state: str | None = Query(None, max_length=2, description="The reader's own state, whose schools come first."),
    near_city: str | None = Query(None, max_length=80, description="The reader's own town in that state, before the rest of it."),
    limit: int = Query(3, ge=1, le=50),
) -> SchoolLookupResponse:
    """The open public schools a search names, each with the district that runs it."""
    typed = q.replace('"', " ").strip()
    region = state.upper() if state else None
    whole = name_and_state(typed)
    if whole and names_a_school(whole[0]):
        typed, typed_state = whole
        if region and region != typed_state:  # "Buhl High School Idaho" in a search held to Alabama
            return SchoolLookupResponse(state_code=region)
        region = typed_state
    if not names_a_school(typed):
        return SchoolLookupResponse(state_code=region)
    starts, further = name_patterns(typed)
    with tracer.start_as_current_span("school-lookup") as span:
        pool = await get_db_pool()
        try:
            async with pool.acquire() as conn:
                rows = await conn.fetch(school_sql(len(starts)), region, further, *starts)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("public_school not available: {}", type(e).__name__)
            return SchoolLookupResponse(available=False, state_code=region)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("school lookup query failed: {}", type(e).__name__)
            raise HTTPException(status_code=500, detail="Failed to look up the school") from None
        found = [r for r in rows if matches(typed, r["name"])]
        span.set_attribute("school_lookup.rows", len(found))
    asked = school_key(typed)
    home, town = (near_state or "").upper(), (near_city or "").strip().lower()

    def order(r: Any) -> tuple[Any, ...]:
        in_state = r["state_code"] == home
        in_town = in_state and (r["city"] or "").lower() == town
        return school_key(r["name"]) != asked, not in_town, not in_state, r["state_code"], r["name"].lower(), r["ncessch"]

    return SchoolLookupResponse(
        state_code=region, total=len(found), items=[SchoolNamed(**dict(r)) for r in sorted(found, key=order)[:limit]]
    )
