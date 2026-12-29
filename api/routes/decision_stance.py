"""``GET /api/decision-stance`` (#854): public comment per decision, counted by stance, for diverging stacked bars.

Reads ``public.decision_public_stance`` (one row per decision with at least one public-comment row of known stance;
``dbt_project/models/marts/decision_public_stance.sql``) joined to ``event_decision`` for the headline and place. Every
figure is the mart's own count; nothing is estimated. A decision with no public comment has no row, so it is never
listed by ``GET /api/decision-stance``; ``GET /api/decision-stance/{event_decision_id}`` answers ``item: null`` for it, and
the decision's own page says "No public comment recorded".

Default order is net support (speakers for minus speakers against), highest first. Net support is a plain count for one
decision, not a trend across places or years (CLAUDE.md, Trends Are Shares).
"""

from __future__ import annotations

from typing import Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.privacy_redaction import SNIPPET_FIELDS, WithDecisionSentence, redact_response
from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/decision-stance", tags=["decision"])
tracer = trace.get_tracer(__name__)

MAX_LIMIT = 100


class DecisionStance(WithDecisionSentence):
    event_decision_id: str
    headline: str | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    state: str | None = None
    meeting_date: str | None = Field(None, description="ISO date of the meeting, when on record.")
    speakers_for: int
    speakers_against: int
    speakers_question: int
    speakers_neutral: int
    speakers_total: int
    net_support: int = Field(..., description="speakers_for - speakers_against.")


class DecisionStanceResponse(BaseModel):
    available: bool = Field(..., description="False while decision_public_stance isn't published; items is then empty.")
    state_code: str | None = None
    city: str | None = None
    order: Literal["net_support", "total"] = "net_support"
    total: int = Field(0, description="Decisions with public comment for these filters, across every page.")
    items: list[DecisionStance] = Field(default_factory=list)


class DecisionStanceOneResponse(BaseModel):
    available: bool = Field(..., description="False while decision_public_stance isn't published; item is then null.")
    item: DecisionStance | None = Field(
        None, description="The decision's counts, or null when it has no public-comment row (no public comment recorded)."
    )


_ORDER = {
    "net_support": "(s.speakers_for - s.speakers_against) DESC, s.speakers_total DESC, s.event_decision_id",
    "total": "s.speakers_total DESC, s.event_decision_id",
}


def build_stance_query(
    state_code: str | None, city: str | None, order: str, limit: int, offset: int
) -> tuple[str, list[Any], str, list[Any]]:
    """(list SQL, params, count SQL, params). The count uses the same join and filters, so ``total`` is the list's."""
    where: list[str] = []
    params: list[Any] = []
    if state_code:
        params.append(state_code)
        where.append(f"d.state_code = ${len(params)}")
    if city:
        params.append(city)
        where.append(f"lower(d.jurisdiction_name) = lower(${len(params)})")
    where_sql = " AND ".join(where) or "TRUE"
    count_sql = f"""
        SELECT count(*)::int AS total
        FROM decision_public_stance s
        JOIN event_decision d ON d.event_decision_id::text = s.event_decision_id
        WHERE {where_sql}
    """
    count_params = list(params)
    params += [limit, offset]
    sql = f"""
        SELECT s.event_decision_id, d.headline, d.decision_statement, d.jurisdiction_name, d.state_code, d.state,
               m.meeting_date, s.speakers_for, s.speakers_against, s.speakers_question, s.speakers_neutral,
               s.speakers_total
        FROM decision_public_stance s
        JOIN event_decision d ON d.event_decision_id::text = s.event_decision_id
        LEFT JOIN LATERAL (
            SELECT CASE
                       WHEN COALESCE(NULLIF(em.event_date, ''), NULLIF(em.meeting_date, '')) ~ '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}'
                       THEN left(COALESCE(NULLIF(em.event_date, ''), NULLIF(em.meeting_date, '')), 10)
                   END AS meeting_date
            FROM event_meeting em WHERE em.event_meeting_id = d.analysis_id
        ) m ON TRUE
        WHERE {where_sql}
        ORDER BY {_ORDER[order]}
        LIMIT ${len(params) - 1} OFFSET ${len(params)}
    """
    return sql, params, count_sql, count_params


def build_one_query(event_decision_id: str) -> tuple[str, list[Any]]:
    """One decision's row (same columns as the list), by its id. No row means no public comment recorded."""
    sql, _params, _c, _cp = build_stance_query(None, None, "net_support", 1, 0)
    sql = sql.replace("WHERE TRUE", "WHERE s.event_decision_id = $1").replace("LIMIT $1 OFFSET $2", "LIMIT 1")
    return sql, [event_decision_id]


def to_item(r: Any) -> DecisionStance:
    f, a = int(r["speakers_for"] or 0), int(r["speakers_against"] or 0)
    return DecisionStance(
        event_decision_id=str(r["event_decision_id"]),
        headline=r["headline"],
        decision_statement=r["decision_statement"],
        jurisdiction_name=r["jurisdiction_name"],
        state_code=r["state_code"],
        state=r["state"],
        meeting_date=r["meeting_date"],
        speakers_for=f,
        speakers_against=a,
        speakers_question=int(r["speakers_question"] or 0),
        speakers_neutral=int(r["speakers_neutral"] or 0),
        speakers_total=int(r["speakers_total"] or 0),
        net_support=f - a,
    )


@router.get("", response_model=DecisionStanceResponse)
async def list_decision_stance(
    state: str | None = Query(None, description="2-letter state code."),
    city: str | None = Query(None, description="The government's whole name (jurisdiction_name), with state."),
    order: Literal["net_support", "total"] = Query("net_support", description="net_support (default) or total."),
    limit: int = Query(25, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
) -> DecisionStanceResponse:
    """Decisions with public comment, each with its counts by stance, sorted by net support."""
    state_code = _state_code(state)
    city = (city or "").strip() or None
    if city and not state_code:
        city = None  # a city name is only unambiguous within a state
    sql, params, count_sql, count_params = build_stance_query(state_code, city, order, limit, offset)
    with tracer.start_as_current_span("decision-stance.list") as span:
        span.set_attribute("decision_stance.state", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(sql, *params)
                total = await conn.fetchval(count_sql, *count_params)
        except asyncpg.exceptions.UndefinedTableError as e:
            logger.warning("decision stance: relation not published yet ({})", e)
            return await redact_response(
                DecisionStanceResponse(available=False, state_code=state_code, city=city, order=order), SNIPPET_FIELDS
            )
        except Exception as exc:
            logger.exception("decision stance failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Public comment by decision is unavailable right now.") from exc
        return await redact_response(DecisionStanceResponse(
            available=True, state_code=state_code, city=city, order=order,
            total=int(total or 0), items=[to_item(r) for r in rows],
        ), SNIPPET_FIELDS)


@router.get("/{event_decision_id}", response_model=DecisionStanceOneResponse)
async def get_decision_stance(event_decision_id: str) -> DecisionStanceOneResponse:
    """One decision's public comment by stance; ``item`` is null when none is recorded (never an estimate)."""
    decision_id = event_decision_id.strip()
    if not decision_id or len(decision_id) > 64:
        raise HTTPException(status_code=422, detail="A decision id is required.")
    sql, params = build_one_query(decision_id)
    with tracer.start_as_current_span("decision-stance.one"):
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(sql, *params)
        except asyncpg.exceptions.UndefinedTableError as e:
            logger.warning("decision stance: relation not published yet ({})", e)
            return await redact_response(DecisionStanceOneResponse(available=False), SNIPPET_FIELDS)
        except Exception as exc:
            logger.exception("decision stance (one) failed")
            raise HTTPException(status_code=503, detail="Public comment for this decision is unavailable right now.") from exc
        return await redact_response(
            DecisionStanceOneResponse(available=True, item=to_item(rows[0]) if rows else None), SNIPPET_FIELDS
        )
