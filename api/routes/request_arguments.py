"""Why land-use requests get approved or denied in a place (#6019): ``GET /api/places/{jurisdiction_id}/request-arguments``.

Reads ``public.land_use_request`` and ``public.land_use_request_argument``. It counts what the record holds and takes no
side. A share is always of the denials, or of the approvals with an objection on record: most
approvals have none, so a share of all approvals would mislead.
"""

from __future__ import annotations

import asyncio
import json
from collections import Counter
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Path
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.place_scope import clean_place_id
from api.privacy_redaction import (
    OfficialsSnapshot,
    current_officials_snapshot,
    ensure_officials,
    redact_text,
)
from api.routes.search_postgres import get_db_pool

router = APIRouter(tags=["meetings"])
tracer = trace.get_tracer(__name__)

#: Fewer denials, or fewer approvals with an objection, than this say nothing about a place.
MIN_EACH = 5
EXAMPLES = 2


class RequestExample(BaseModel):
    headline: str
    outcome: str = Field(description="approved or denied")
    meeting_date: str
    url: str = Field(description="Our own page for the decision.")


class RequestArgument(BaseModel):
    argument_slug: str
    label: str
    denied: int = Field(description="Denials whose recorded reasoning has this argument.")
    approved: int = Field(description="Approvals with this objection on record.")
    examples: list[RequestExample] = Field(default_factory=list, description="The newest denials and approvals with it.")


class RequestTypeCount(BaseModel):
    request_type: str
    approved: int
    denied: int


class RequestArgumentsResponse(BaseModel):
    jurisdiction_id: str
    available: bool = Field(description="False when the place isn't covered yet or has too few decisions to compare.")
    approved: int = 0
    denied: int = 0
    approved_with_objection: int = Field(0, description="Approvals with an objection on record.")
    first_date: str | None = None
    last_date: str | None = None
    arguments: list[RequestArgument] = Field(default_factory=list, description="Most often given in denials first.")
    request_types: list[RequestTypeCount] = Field(default_factory=list)


SQL = """
    SELECT r.event_decision_id, r.headline, r.meeting_date, r.request_type, r.outcome_code, r.has_objection,
           r.state_code, j.name AS jurisdiction_name,
           coalesce(jsonb_agg(jsonb_build_object('slug', a.argument_slug, 'label', a.label, 'display_order', a.display_order))
                    FILTER (WHERE a.argument_slug IS NOT NULL), '[]'::jsonb)::text AS arguments
    FROM land_use_request AS r
    LEFT JOIN jurisdictions AS j ON j.jurisdiction_id = r.jurisdiction_id
    LEFT JOIN land_use_request_argument AS a ON a.event_decision_id = r.event_decision_id
    WHERE r.jurisdiction_id = $1::text
    GROUP BY r.event_decision_id, r.headline, r.meeting_date, r.request_type, r.outcome_code, r.has_objection,
             r.state_code, j.name
    ORDER BY r.meeting_date DESC, r.event_decision_id
"""


def summarize(place_id: str, rows: list[dict[str, Any]], officials: OfficialsSnapshot | None = None) -> RequestArgumentsResponse:
    """Count the rows. ``rows`` are newest first, each with its ``arguments`` as a list of slug, label, display_order."""
    denied = [r for r in rows if r["outcome_code"] == "denied"]
    approved = [r for r in rows if r["outcome_code"] == "approved"]
    objected = [r for r in approved if r["has_objection"]]
    if len(denied) < MIN_EACH or len(objected) < MIN_EACH:
        return RequestArgumentsResponse(jurisdiction_id=place_id, available=False)

    known = {a["slug"]: a for r in rows for a in r["arguments"]}

    def having(group: list[dict[str, Any]], slug: str) -> list[dict[str, Any]]:
        return [r for r in group if any(a["slug"] == slug for a in r["arguments"])]

    def example(r: dict[str, Any]) -> RequestExample:
        headline = redact_text(r["headline"], r["state_code"], r["jurisdiction_name"], _officials=officials)
        return RequestExample(
            headline=headline or "Land-use request",
            outcome=r["outcome_code"],
            meeting_date=r["meeting_date"].isoformat(),
            url=f"/decisions/{r['event_decision_id']}",
        )

    arguments = []
    for slug, a in known.items():
        no, yes = having(denied, slug), having(objected, slug)
        arguments.append((-len(no), -len(yes), a["display_order"], RequestArgument(
            argument_slug=slug, label=a["label"], denied=len(no), approved=len(yes),
            examples=[example(r) for r in no[:EXAMPLES] + yes[:EXAMPLES]],
        )))
    types = Counter((r["request_type"], r["outcome_code"]) for r in rows)
    names = sorted({t for t, _ in types}, key=lambda t: (-types[t, "approved"] - types[t, "denied"], t))
    return RequestArgumentsResponse(
        jurisdiction_id=place_id,
        available=True,
        approved=len(approved),
        denied=len(denied),
        approved_with_objection=len(objected),
        first_date=min(r["meeting_date"] for r in rows).isoformat(),
        last_date=max(r["meeting_date"] for r in rows).isoformat(),
        arguments=[a[-1] for a in sorted(arguments, key=lambda a: a[:3])],
        request_types=[RequestTypeCount(request_type=t, approved=types[t, "approved"], denied=types[t, "denied"]) for t in names],
    )


@router.get("/places/{jurisdiction_id}/request-arguments", response_model=RequestArgumentsResponse)
async def get_request_arguments(
    jurisdiction_id: str = Path(..., min_length=1, max_length=128),
) -> RequestArgumentsResponse:
    """The main arguments recorded when a place's land-use requests were denied, and when they were approved anyway (#6019)."""
    pid = clean_place_id(jurisdiction_id)
    if not pid:
        raise HTTPException(status_code=400, detail="Invalid jurisdiction_id")
    try:
        with tracer.start_as_current_span("request_arguments.get") as span:
            span.set_attribute("place.jurisdiction_id", pid)
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                fetched = await conn.fetch(SQL, pid)
    except asyncpg.UndefinedTableError:
        logger.warning("land_use_request not published yet; nothing to show for {}", pid)
        return RequestArgumentsResponse(jurisdiction_id=pid, available=False)
    except Exception as exc:
        logger.error("request arguments query failed for {}: {}", pid, exc)
        raise HTTPException(status_code=500, detail="Failed to load request arguments.") from exc
    if not fetched:
        return RequestArgumentsResponse(jurisdiction_id=pid, available=False)
    rows = [{**dict(r), "arguments": json.loads(r["arguments"])} for r in fetched]
    await ensure_officials()
    return await asyncio.to_thread(summarize, pid, rows, current_officials_snapshot())
