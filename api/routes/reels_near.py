"""``POST /api/reels/near`` (#5841): the clips about a reader's block, neighborhood, ZIP or town, and how many each holds.

The area arrives in the body, so it is in no URL, access log or browser history, and it is never logged, put on a span, cached
or returned. ``public.reel_area`` says which clips are about an area: a private home counts for its block only where the site
already names that block, else from its tract up. ``public.census_tract_zip`` widens a tract to its ZIP. A level with no clip
says 0 and is never filled from further out.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict, Field, model_validator

from api.content_safety import is_unsafe
from api.privacy_redaction import SNIPPET_FIELDS, redact_response
from api.routes.reels import REEL_KINDS, ReelKind, ReelList, _clip, _queries, add_summary
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/reels", tags=["reels"])
tracer = trace.get_tracer(__name__)

NearLevel = Literal["block", "block_group", "tract", "zip", "place"]
_TRACT_ZIP_SQL = "SELECT zip FROM census_tract_zip WHERE tract_geoid = $1"


def digits(n: int) -> Any:
    return Field(None, pattern=rf"^[0-9]{{{n}}}$")


class ReelsNearRequest(BaseModel):
    """The narrowest area the reader's device or saved neighborhood gives. The wider ones are worked out from it."""

    model_config = ConfigDict(extra="forbid")

    block: Annotated[str | None, digits(15)] = None
    block_group: Annotated[str | None, digits(12)] = None
    tract: Annotated[str | None, digits(11)] = None
    zip: Annotated[str | None, digits(5)] = None
    #: The town's ``jurisdiction_id``.
    place: str | None = Field(None, min_length=1, max_length=120)
    #: The level to show. Left out: the narrowest one with a clip.
    level: NearLevel | None = None
    kinds: list[ReelKind] = Field(default=list(REEL_KINDS), min_length=1)
    limit: int = Field(12, ge=1, le=60)
    offset: int = Field(0, ge=0)

    @model_validator(mode="after")
    def _one_area(self) -> ReelsNearRequest:
        if sum(x is not None for x in (self.block, self.block_group, self.tract)) > 1:
            raise ValueError("Send the narrowest one of block, block_group and tract.")
        if not any((self.block, self.block_group, self.tract, self.zip, self.place)):
            raise ValueError("Send an area.")
        return self


class NearLevelCount(BaseModel):
    level: NearLevel
    total: int


class ReelsNear(ReelList):
    #: The level ``items`` and ``total`` are about; null when no level has a clip and none was asked for.
    level: NearLevel | None = None
    #: How many clips each level holds, narrowest first. Only levels the request's area reaches.
    levels: list[NearLevelCount] = Field(default_factory=list)


async def area_codes(conn: Any, body: Any) -> list[tuple[NearLevel, str]]:
    """(level, code) of every area the request reaches, narrowest first. ``POST /api/my-block`` uses it too."""
    block_group = body.block[:12] if body.block else body.block_group
    tract = block_group[:11] if block_group else body.tract
    zip_code = body.zip or (await conn.fetchval(_TRACT_ZIP_SQL, tract) if tract else None)
    codes: list[tuple[NearLevel, str | None]] = [
        ("block", body.block), ("block_group", block_group), ("tract", tract), ("zip", zip_code), ("place", body.place),
    ]  # fmt: skip
    return [(level, code) for level, code in codes if code]


@router.post("/near", response_model=ReelsNear)
async def reels_near(body: ReelsNearRequest, response: Response) -> ReelsNear:
    """Clips about the reader's block, neighborhood, ZIP or town, newest meeting first, with the count at every level."""
    response.headers["Cache-Control"] = "no-store"
    kinds = [k for k in REEL_KINDS if k in body.kinds]
    with tracer.start_as_current_span("reels-near") as span:
        # The level only: never the area, its code or the town (reader privacy).
        span.set_attribute("reels.level_asked", body.level or "")
        counts: list[NearLevelCount] = []
        rows: list[Any] = []
        level: NearLevel | None = None
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                queries: dict[str, tuple[str, list[Any]]] = {}
                for name, code in await area_codes(conn, body):
                    where = {"place": code} if name == "place" else {"place": None, "area": (name, code)}
                    count_sql, items_sql, params = _queries(None, kinds=kinds, **where)
                    counts.append(NearLevelCount(level=name, total=int(await conn.fetchval(count_sql, *params) or 0)))
                    queries[name] = (items_sql, params)
                level = body.level or next((c.level for c in counts if c.total > 0), None)
                if level in queries:
                    items_sql, params = queries[level]
                    rows = await conn.fetch(items_sql, *params, body.limit, body.offset)
        except Exception as exc:
            # The type only: an error's text can hold the reader's area.
            logger.error("reels near failed: {}", type(exc).__name__)
            span.set_attribute("reels.failed", type(exc).__name__)
            raise HTTPException(status_code=503, detail="Clips are unavailable right now.") from None

        items = [_clip(r) for r in rows if not is_unsafe(r["headline"], r["body_name"], r["jurisdiction_name"], r["outcome"])]
        add_summary(items)
        span.set_attribute("reels.level", level or "")
        return await redact_response(
            ReelsNear(
                items=items, total=next((c.total for c in counts if c.level == level), 0), kinds=kinds, level=level,
                levels=counts, limit=body.limit, offset=body.offset,
            ),  # fmt: skip
            SNIPPET_FIELDS | {"outcome"},
        )
