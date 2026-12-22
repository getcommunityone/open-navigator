"""GET /api/topics/{topic}/survey-map (#3112): the topic map's Survey option.

One survey measure per topic, from a free, professionally run survey (CDC PLACES by county, Census Household Pulse by
state), mapped at the finest level the source publishes (owner, 2026-12-10). The rows come from
``public.survey_measure`` and ``public.survey_area_estimate``; nothing is rolled up or filled in here.

* A topic with no survey measure returns ``measure: null`` and no areas. The map then offers no Survey option.
* ``state`` limits the areas to one state (its counties, or the state itself for a state-level source). Without it,
  every area is returned: every US county for a county-level measure, every state for a state-level one.
* ``county_fips`` (#3117), for a county-level measure, adds that county's ZIP areas (``zctas``) from
  ``public.survey_zcta_estimate``: CDC PLACES ZCTA estimates, each ZCTA under the county holding most of its homes. A
  ZIP area with no published estimate has no row. Without ``county_fips`` the list is empty.
* Survey values are their own reading. They never mix into the meeting shares or the divergence reading
  (CLAUDE.md, "Trends Are Shares").

Dates go on the wire as ISO strings.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/api/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

#: A topic slug or its numeric id, resolved to the curated slug ``survey_measure.topic_key`` holds.
_TOPIC_SQL = "SELECT topic_id, query_id FROM civicsearch_topic WHERE query_id = $1::text OR topic_id::text = $1::text LIMIT 1"

#: $1 topic slug. One measure per topic at launch; the newest period wins if a later release is added.
_MEASURE_SQL = """
    SELECT measure_id, topic_key, kind, publisher, survey_name, measure_label, definition, population, unit,
           higher_means, is_modelled, area_level, period_start, period_end, source_url, citation_text, fetched_at
    FROM survey_measure
    WHERE topic_key = $1::text
    ORDER BY period_end DESC NULLS LAST, measure_id
    LIMIT 1
"""

#: $1 measure_id, $2 state_code (or null for every area).
_AREAS_SQL = """
    SELECT jurisdiction_id, fips_code, state_code, state, county_name, value_pct, ci_low, ci_high, sample_size,
           pollster, question_text, population, field_start, field_end, favor_label, favor_pct, unsure_pct, poll_url
    FROM survey_area_estimate
    WHERE measure_id = $1::text
      AND ($2::text IS NULL OR state_code = $2::text)
    ORDER BY fips_code
"""


#: $1 measure_id, $2 5-digit county FIPS (#3117).
_ZCTAS_SQL = """
    SELECT zcta, county_fips, state_code, state, value_pct, ci_low, ci_high
    FROM survey_zcta_estimate
    WHERE measure_id = $1::text AND county_fips = $2::text
    ORDER BY zcta
"""


class SurveyMeasure(BaseModel):
    measure_id: str
    kind: str = Field(..., description="'experience' (what residents report, e.g. uninsured) or 'opinion' (for or against).")
    publisher: str
    survey_name: str
    measure_label: str = Field(..., description="The measure in plain words.")
    definition: str = Field(..., description="The question or measure wording, as the publisher gives it.")
    population: str | None = None
    unit: str = "percent"
    higher_means: str | None = Field(None, description="What a higher value means, in plain words.")
    is_modelled: bool = Field(False, description="True for model-based small-area estimates (CDC PLACES).")
    area_level: str = Field(..., description="'county' or 'state': the finest level the source publishes.")
    period_start: str | None = None
    period_end: str | None = None
    source_url: str
    citation_text: str | None = None
    fetched_at: str | None = None


class SurveyArea(BaseModel):
    jurisdiction_id: str
    fips_code: str
    state_code: str
    state: str | None = None
    county_name: str | None = None
    value_pct: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    sample_size: int | None = None
    # State opinion polls only (#3444): each state's own poll, because the wording differs by state. value_pct is
    # then the share opposed. Null for other surveys.
    pollster: str | None = None
    question_text: str | None = Field(None, description="The poll's question, word for word as the pollster published it.")
    population: str | None = Field(None, description="Who was polled (registered voters, likely voters, adults).")
    field_start: str | None = None
    field_end: str | None = None
    favor_label: str | None = Field(None, description="The pollster's word for the favouring answer (Support, Favor).")
    favor_pct: float | None = None
    unsure_pct: float | None = None
    poll_url: str | None = Field(None, description="The pollster's own page or topline the figure was read from.")


class SurveyZcta(BaseModel):
    """One ZIP area's published estimate (#3117). ZCTAs are the Census's approximations of ZIP codes."""

    zcta: str
    county_fips: str = Field(..., description="The county holding most of the ZIP area's homes (HUD crosswalk).")
    state_code: str
    state: str | None = None
    value_pct: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None


class TopicSurveyMap(BaseModel):
    topic_id: int | None = None
    topic_slug: str
    state_code: str | None = None
    county_fips: str | None = None
    available: bool = Field(True, description="False when the survey tables aren't published yet.")
    measure: SurveyMeasure | None = None
    areas: list[SurveyArea] = Field(default_factory=list)
    zctas: list[SurveyZcta] = Field(
        default_factory=list, description="The county's ZIP areas, when county_fips is given and the measure is by county."
    )


def _iso(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return str(v)


def _num(v: Any) -> float | None:
    return None if v is None else float(v)


def shape_measure(r: dict[str, Any]) -> SurveyMeasure:
    return SurveyMeasure(
        measure_id=r["measure_id"], kind=r["kind"], publisher=r["publisher"], survey_name=r["survey_name"],
        measure_label=r["measure_label"], definition=r["definition"], population=r.get("population"),
        unit=r.get("unit") or "percent", higher_means=r.get("higher_means"), is_modelled=bool(r.get("is_modelled")),
        area_level=r["area_level"], period_start=_iso(r.get("period_start")), period_end=_iso(r.get("period_end")),
        source_url=r["source_url"], citation_text=r.get("citation_text"), fetched_at=_iso(r.get("fetched_at")),
    )


def shape_area(r: dict[str, Any]) -> SurveyArea:
    return SurveyArea(
        jurisdiction_id=str(r["jurisdiction_id"]), fips_code=str(r["fips_code"]), state_code=r["state_code"],
        state=r.get("state"), county_name=r.get("county_name"), value_pct=_num(r.get("value_pct")),
        ci_low=_num(r.get("ci_low")), ci_high=_num(r.get("ci_high")),
        sample_size=None if r.get("sample_size") is None else int(r["sample_size"]),
        pollster=r.get("pollster"), question_text=r.get("question_text"), population=r.get("population"),
        field_start=_iso(r.get("field_start")), field_end=_iso(r.get("field_end")), favor_label=r.get("favor_label"),
        favor_pct=_num(r.get("favor_pct")), unsure_pct=_num(r.get("unsure_pct")), poll_url=r.get("poll_url"),
    )


def shape_zcta(r: dict[str, Any]) -> SurveyZcta:
    return SurveyZcta(
        zcta=str(r["zcta"]), county_fips=str(r["county_fips"]), state_code=r["state_code"], state=r.get("state"),
        value_pct=_num(r.get("value_pct")), ci_low=_num(r.get("ci_low")), ci_high=_num(r.get("ci_high")),
    )


@router.get("/{topic}/survey-map", response_model=TopicSurveyMap)
async def topic_survey_map(
    topic: str = Path(..., description="Curated topic slug or numeric id."),
    state: str | None = Query(None, min_length=2, max_length=2, description="Optional 2-letter state: only its areas."),
    county_fips: str | None = Query(
        None, pattern=r"^\d{5}$", description="Optional 5-digit county FIPS: adds that county's ZIP areas (#3117)."
    ),
) -> TopicSurveyMap:
    key = topic.strip().lower()
    state_code = state.strip().upper() if state and state.strip() else None
    with tracer.start_as_current_span("topic-survey-map") as span:
        span.set_attribute("topics.topic", key)
        span.set_attribute("topics.state", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                t = await conn.fetchrow(_TOPIC_SQL, key)
                if t is None:
                    raise HTTPException(status_code=404, detail="Unknown topic.")
                slug = t["query_id"] or key
                out = TopicSurveyMap(
                    topic_id=t["topic_id"], topic_slug=slug, state_code=state_code, county_fips=county_fips
                )
                m = await conn.fetchrow(_MEASURE_SQL, slug)
                if m is None:
                    return out
                rows = await conn.fetch(_AREAS_SQL, m["measure_id"], state_code)
                zrows: list[Any] = []
                if county_fips and m["area_level"] == "county":
                    try:
                        zrows = await conn.fetch(_ZCTAS_SQL, m["measure_id"], county_fips)
                    except asyncpg.exceptions.UndefinedTableError as e:
                        # The ZIP-area table isn't published yet: the county map still answers.
                        logger.warning("topic survey map: ZIP areas not published yet ({})", e)
        except HTTPException:
            raise
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("topic survey map: survey tables not published yet ({})", e)
            return TopicSurveyMap(topic_slug=key, state_code=state_code, available=False)
        except Exception as exc:
            logger.exception("topic survey map failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Survey results are unavailable right now.") from exc
        out.measure = shape_measure(dict(m))
        out.areas = [shape_area(dict(r)) for r in rows]
        out.zctas = [shape_zcta(dict(r)) for r in zrows]
        span.set_attribute("topics.survey_zctas", len(out.zctas))
        span.set_attribute("topics.survey_areas", len(out.areas))
        return out
