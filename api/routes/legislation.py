"""
Legislative items: GET /api/legislation and GET /api/legislation/facets (#2893).

Bills, resolutions, ordinances and ballot measures in one list, read from the served
public.legislative_item table (one row per item per government per source, #2892;
design: web_docs/docs/development/legislative-item-model.md). NO transformation logic
lives here: the table is modeled in dbt, and this module only filters, orders, pages
and shapes rows for the wire.

Filters (all query-time, shared by the list and the facets so their counts agree):
- status          -> li.status
- state           -> normalize_state_input() -> li.state_code
- jurisdiction_id -> li.jurisdiction_id
- city            -> local items only; ILIKE on the jurisdiction's name
                     (public.jurisdictions, falling back to local_legislation)
- body            -> local items only; public.local_legislation.body_type
- q               -> title full-text (plainto_tsquery, the GIN expression index)
- type / subtype  -> list only. The facets ignore them: they list the types and the
                     subtypes in the same scope, with counts that equal the list totals
                     for those filters plus that type or subtype.

The list is ordered newest action first: coalesce(final_action_date, introduced_date)
DESC NULLS LAST, then identifier. ``url`` is the site's bill page (/bill/{bill_uid})
for a state bill or resolution, the site's ordinance page
(/ordinances/{local_legislation_id}) for a local ordinance, and the source's own page
otherwise.
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool, normalize_state_input

router = APIRouter(prefix="/legislation", tags=["legislation"])
tracer = trace.get_tracer(__name__)

ItemType = Literal["bill", "resolution", "ordinance", "ballot_measure"]
ItemSubtype = Literal[
    "bill",
    "proposed_bill",
    "constitutional_amendment",
    "simple",
    "joint",
    "concurrent",
    "resolution",
    "ordinance",
    "ordinance_amendment",
    "rezoning",
    "initiative",
    "legislative_referendum",
    "popular_referendum",
    "other",
]
ItemStatus = Literal[
    "introduced",
    "pending",
    "passed",
    "enacted",
    "failed",
    "vetoed",
    "qualified",
    "approved_by_voters",
    "rejected_by_voters",
]
BodyKind = Literal[
    "council",
    "county_commission",
    "school_board",
    "planning_zoning",
    "committee",
    "board_of_health",
    "parks_recreation",
    "housing_authority",
    "other_board",
]

TYPE_LABELS = {
    "bill": "Bills",
    "resolution": "Resolutions",
    "ordinance": "Ordinances",
    "ballot_measure": "Ballot measures",
}


def subtype_label(item_type: str, item_subtype: str) -> str:
    """Plain-words label for a subtype (a resolution's subtypes read differently per level)."""
    labels = {
        ("bill", "bill"): "Bill",
        ("bill", "proposed_bill"): "Proposed bill",
        ("bill", "constitutional_amendment"): "Constitutional amendment",
        ("resolution", "simple"): "Simple resolution",
        ("resolution", "joint"): "Joint resolution",
        ("resolution", "concurrent"): "Concurrent resolution",
        ("resolution", "resolution"): "Local resolution",
        ("ordinance", "ordinance"): "Ordinance",
        ("ordinance", "ordinance_amendment"): "Ordinance amendment",
        ("ordinance", "rezoning"): "Rezoning",
        ("ballot_measure", "initiative"): "Initiative",
        ("ballot_measure", "legislative_referendum"): "Legislative referendum",
        ("ballot_measure", "popular_referendum"): "Popular referendum",
        ("ballot_measure", "other"): "Other ballot measure",
    }
    return labels.get(
        (item_type, item_subtype), item_subtype.replace("_", " ").capitalize()
    )


class LegislationItem(BaseModel):
    """One legislative item card — real data only; nulls are honest."""

    legislative_item_id: str
    item_type: str
    item_subtype: str
    level: str
    identifier: str | None = None
    title: str | None = None
    status: str | None = None
    introduced_date: str | None = None
    final_action_date: str | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    state: str | None = None
    source_url: str | None = None
    url: str | None = None


class LegislationListResponse(BaseModel):
    items: list[LegislationItem]
    total: int


class SubtypeFacet(BaseModel):
    item_subtype: str
    label: str
    count: int


class TypeFacet(BaseModel):
    item_type: str
    label: str
    count: int
    subtypes: list[SubtypeFacet]


class LegislationFacetsResponse(BaseModel):
    types: list[TypeFacet]


# Joined only when a filter or the card needs them.
_LL_JOIN = "LEFT JOIN local_legislation ll ON ll.local_legislation_id = li.local_legislation_id"
_J_JOIN = "LEFT JOIN jurisdictions j ON j.jurisdiction_id = li.jurisdiction_id"
_NAME = "COALESCE(j.name, ll.jurisdiction_name)"
_ACTION_DATE = "COALESCE(li.final_action_date, li.introduced_date)"


def _scope(
    status: str | None,
    state_code: str | None,
    jurisdiction_id: str | None,
    city: str | None,
    body: str | None,
    q: str | None,
) -> tuple[list[str], list[Any], list[str]]:
    """The scope predicates shared by the list and the facets: (clauses, params, joins)."""
    clauses: list[str] = []
    params: list[Any] = []
    joins: list[str] = []

    def add(sql: str, value: Any) -> None:
        params.append(value)
        clauses.append(sql.replace("$#", f"${len(params)}"))

    if status:
        add("li.status = $#", status)
    if state_code:
        add("li.state_code = $#", state_code)
    if jurisdiction_id and jurisdiction_id.strip():
        add("li.jurisdiction_id = $#", jurisdiction_id.strip())
    if city and city.strip():
        joins += [_LL_JOIN, _J_JOIN]
        clauses.append("li.level = 'local'")
        add(f"{_NAME} ILIKE $#", f"%{city.strip()}%")
    if body:
        if _LL_JOIN not in joins:
            joins.append(_LL_JOIN)
        clauses.append("li.level = 'local'")
        add("ll.body_type = $#", body)
    if q and q.strip():
        add(
            "to_tsvector('english', COALESCE(li.title, '')) @@ plainto_tsquery('english', $#)",
            q.strip(),
        )
    return clauses, params, joins


def _where(clauses: list[str]) -> str:
    return " AND ".join(clauses) if clauses else "TRUE"


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _item_url(row: Any) -> str | None:
    if row["bill_uid"]:
        return f"/bill/{row['bill_uid']}"
    if row["item_type"] == "ordinance" and row.get("local_legislation_id"):
        return f"/ordinances/{row['local_legislation_id']}"
    return row["source_url"]


@router.get("/facets", response_model=LegislationFacetsResponse)
async def legislation_facets(
    status: ItemStatus | None = Query(
        None, description="Keep only items with this status."
    ),
    state: str | None = Query(
        None, description="2-letter code or full state name (normalized)."
    ),
    city: str | None = Query(
        None, description="Local items whose jurisdiction name matches (ILIKE)."
    ),
    jurisdiction_id: str | None = Query(None, description="Exact jurisdiction id."),
    body: BodyKind | None = Query(
        None, description="Local items passed by this body type."
    ),
    q: str | None = Query(None, description="Title full-text filter."),
) -> LegislationFacetsResponse:
    """
    The types, and the subtypes within each, present in this scope, most items first.

    Same filters as GET /api/legislation except type and subtype; each count equals the
    list's ``total`` for the same filters plus that type (or subtype).
    """
    state_code = normalize_state_input(state)
    clauses, params, joins = _scope(status, state_code, jurisdiction_id, city, body, q)
    sql = f"""
        SELECT li.item_type, li.item_subtype, COUNT(*)::int AS n
        FROM legislative_item li
        {" ".join(joins)}
        WHERE {_where(clauses)}
        GROUP BY li.item_type, li.item_subtype
    """
    with tracer.start_as_current_span("legislation-facets") as span:
        span.set_attribute("legislation.state_code", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                with tracer.start_as_current_span("legislation-facets.query"):
                    rows = await conn.fetch(sql, *params)
        except Exception as e:  # noqa: BLE001 — surface a clean 500
            span.record_exception(e)
            logger.error("Legislation facets query failed: {}", e)
            raise HTTPException(
                status_code=500, detail="Failed to load legislation facets"
            )

    by_type: dict[str, list[SubtypeFacet]] = {}
    for r in rows:
        by_type.setdefault(r["item_type"], []).append(
            SubtypeFacet(
                item_subtype=r["item_subtype"],
                label=subtype_label(r["item_type"], r["item_subtype"]),
                count=int(r["n"]),
            )
        )
    types = []
    for item_type, subs in by_type.items():
        subs.sort(key=lambda s: (-s.count, s.label))
        types.append(
            TypeFacet(
                item_type=item_type,
                label=TYPE_LABELS.get(
                    item_type, item_type.replace("_", " ").capitalize()
                ),
                count=sum(s.count for s in subs),
                subtypes=subs,
            )
        )
    types.sort(key=lambda t: (-t.count, t.label))
    return LegislationFacetsResponse(types=types)


@router.get("", response_model=LegislationListResponse)
async def list_legislation(
    type: ItemType | None = Query(None, description="Item type."),
    subtype: ItemSubtype | None = Query(None, description="Item subtype."),
    status: ItemStatus | None = Query(
        None, description="Keep only items with this status."
    ),
    state: str | None = Query(
        None, description="2-letter code or full state name (normalized)."
    ),
    city: str | None = Query(
        None, description="Local items whose jurisdiction name matches (ILIKE)."
    ),
    jurisdiction_id: str | None = Query(None, description="Exact jurisdiction id."),
    body: BodyKind | None = Query(
        None, description="Local items passed by this body type."
    ),
    q: str | None = Query(None, description="Title full-text filter."),
    limit: int = Query(24, ge=1, le=100, description="Page size (1..100)."),
    offset: int = Query(0, ge=0, description="Pagination offset."),
) -> LegislationListResponse:
    """Flat, paginated list of legislative items, newest action first."""
    state_code = normalize_state_input(state)
    clauses, params, joins = _scope(status, state_code, jurisdiction_id, city, body, q)
    if type:
        params.append(type)
        clauses.append(f"li.item_type = ${len(params)}")
    if subtype:
        params.append(subtype)
        clauses.append(f"li.item_subtype = ${len(params)}")
    where = _where(clauses)
    count_sql = (
        f"SELECT COUNT(*) FROM legislative_item li {' '.join(joins)} WHERE {where}"
    )
    n = len(params)
    # Page first, then attach the name: the page is at most 100 rows.
    list_sql = f"""
        SELECT page.*, COALESCE(j.name, ll.jurisdiction_name) AS jurisdiction_name
        FROM (
            SELECT li.legislative_item_id, li.item_type, li.item_subtype, li.level, li.identifier,
                   li.title, li.status, li.introduced_date, li.final_action_date, li.state_code,
                   li.state, li.source_url, li.bill_uid, li.jurisdiction_id, li.local_legislation_id,
                   {_ACTION_DATE} AS action_date
            FROM legislative_item li
            {" ".join(joins)}
            WHERE {where}
            ORDER BY {_ACTION_DATE} DESC NULLS LAST, li.identifier, li.legislative_item_id
            LIMIT ${n + 1} OFFSET ${n + 2}
        ) page
        LEFT JOIN jurisdictions j ON j.jurisdiction_id = page.jurisdiction_id
        LEFT JOIN local_legislation ll ON ll.local_legislation_id = page.local_legislation_id
        ORDER BY page.action_date DESC NULLS LAST, page.identifier, page.legislative_item_id
    """
    with tracer.start_as_current_span("legislation-list") as span:
        span.set_attribute("legislation.state_code", state_code or "")
        span.set_attribute("legislation.type", type or "")
        span.set_attribute("legislation.subtype", subtype or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                with tracer.start_as_current_span("legislation-list.query") as qspan:
                    total = int(await conn.fetchval(count_sql, *params) or 0)
                    rows = await conn.fetch(list_sql, *params, limit, offset)
                    qspan.set_attribute("legislation.total", total)
        except Exception as e:  # noqa: BLE001 — surface a clean 500
            span.record_exception(e)
            logger.error("Legislation list query failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load legislation")

    items = [
        LegislationItem(
            legislative_item_id=r["legislative_item_id"],
            item_type=r["item_type"],
            item_subtype=r["item_subtype"],
            level=r["level"],
            identifier=r["identifier"],
            title=r["title"],
            status=r["status"],
            introduced_date=_iso(r["introduced_date"]),
            final_action_date=_iso(r["final_action_date"]),
            jurisdiction_name=r["jurisdiction_name"],
            state_code=r["state_code"],
            state=r["state"],
            source_url=r["source_url"],
            url=_item_url(r),
        )
        for r in rows
    ]
    return LegislationListResponse(items=items, total=total)
