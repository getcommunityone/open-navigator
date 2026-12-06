"""Serve the v4 proposition readings to the topic story maps (#2016, design: jev-topic-positions-design.md).

One place for three rules, so the meeting list, the state map and the county map agree:

1. **Routing.** A topic with any row in ``proposition_meeting_reading`` is read from the v4 readings; every other topic
   keeps the v1 ``topic_meeting_lean`` path (``resolve_proposition``).
2. **One proposition at a time.** A topic's propositions point in opposite directions (``bike-lanes.p1-add-lane`` vs
   ``p2-remove-lane``: "for" the second is against bike lanes), so nothing is ever aggregated across them. Every
   stance, count and gate is scoped to one ``proposition_slug``: the requested one, else the most contested for the
   request's scope, else the topic's lowest ``pN`` (``resolve_proposition``, #2101). A slug that is not one of the topic's propositions is a 422.
3. **Label -> stance** (``axis_stance`` / ``combine_stances`` / ``side_stance``, and the SQL fragment
   ``v4_stance_ctes`` that builds the same thing in the database). Per meeting and axis, over the episodes of the
   proposition read with ``enough_evidence`` (a reading without enough evidence is ignored, as the publish floor does):

   ===========  ====================================================  =========================================
   axis         for / against / split                                 silent
   ===========  ====================================================  =========================================
   public       for_only / against_only / both_heard                  did_not_speak, no_stance
   council      for_only / against_only / both_heard (``officials``)  no_stance, consent_vote, procedural_only
   ===========  ====================================================  =========================================

   ``both_heard`` is a split by itself; ``for_only`` and ``against_only`` both present is a split. ``unclear`` (and
   anything not listed) says nothing: a meeting whose readings are all unclear has stance ``None`` (not read).
   Side ``all``: ``split`` if the public and the council disagree or either is split; else the side that has a
   position; else ``silent`` if either is silent; else ``None``.
4. **Publish gate.** A place, county or state is coloured only where ``publishable`` (>= 5 meetings with enough
   evidence AND validation passed) in ``proposition_place_summary`` / ``proposition_area_summary`` for the side's axis
   (public -> public_presence, council -> officials, all -> either). Where it is not, the counts are still returned
   with ``publishable = False`` and a reason (``publish_reason``): ``below_floor``, ``not_validated`` (floor met, the
   known-answer check has not passed), or ``no_reading`` (no summary row). Nothing is estimated.
"""

from __future__ import annotations

import functools
import re
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable, Optional

import asyncpg
from core_lib.text import place_name_sql
from fastapi import HTTPException
from loguru import logger
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

PUBLIC_AXIS = "public_presence"
COUNCIL_AXIS = "officials"

#: Labels that put a side of the question on the record, per axis (``both_heard`` is both at once).
FOR_LABELS = ("for_only", "both_heard")
AGAINST_LABELS = ("against_only", "both_heard")
#: Labels that say the axis was read and nobody took a position.
SILENT_LABELS = {
    PUBLIC_AXIS: ("did_not_speak", "no_stance"),
    COUNCIL_AXIS: ("no_stance", "consent_vote", "procedural_only"),
}

STANCES = ("for", "against", "split", "silent")


class TopicSide(str, Enum):
    """Whose position the map shows."""

    public = "public"
    council = "council"
    all = "all"


#: The summary axes each side reads.
SIDE_AXES: dict[TopicSide, tuple[str, ...]] = {
    TopicSide.public: (PUBLIC_AXIS,),
    TopicSide.council: (COUNCIL_AXIS,),
    TopicSide.all: (PUBLIC_AXIS, COUNCIL_AXIS),
}


# --- label -> stance (pure) --------------------------------------------------------------------------------------


def axis_stance(readings: Iterable[tuple[Optional[str], bool]], axis: str) -> Optional[str]:
    """A meeting's stance on one axis from its (label, enough_evidence) readings, one per episode and proposition."""
    has_for = has_against = has_silent = False
    for label, enough in readings:
        if not enough or label is None:
            continue
        has_for = has_for or label in FOR_LABELS
        has_against = has_against or label in AGAINST_LABELS
        has_silent = has_silent or label in SILENT_LABELS[axis]
    if has_for and has_against:
        return "split"
    if has_for:
        return "for"
    if has_against:
        return "against"
    return "silent" if has_silent else None


def combine_stances(public: Optional[str], council: Optional[str]) -> Optional[str]:
    """Side ``all``: split if they disagree or either is split; else whichever has a position; else silent."""
    if "split" in (public, council):
        return "split"
    positions = [s for s in (public, council) if s in ("for", "against")]
    if len(set(positions)) > 1:
        return "split"
    if positions:
        return positions[0]
    return "silent" if "silent" in (public, council) else None


def side_stance(
    side: TopicSide,
    public_readings: Iterable[tuple[Optional[str], bool]],
    council_readings: Iterable[tuple[Optional[str], bool]],
) -> Optional[str]:
    """A meeting's stance for ``side`` from its public-axis and officials-axis readings."""
    if side is TopicSide.public:
        return axis_stance(public_readings, PUBLIC_AXIS)
    if side is TopicSide.council:
        return axis_stance(council_readings, COUNCIL_AXIS)
    return combine_stances(axis_stance(public_readings, PUBLIC_AXIS), axis_stance(council_readings, COUNCIL_AXIS))


def proposition_side_stance(
    side: TopicSide,
    rows: Iterable[tuple[str, str, Optional[str], bool]],
    proposition: str,
) -> Optional[str]:
    """A meeting's stance for ``side`` on ONE proposition from its (proposition_slug, axis, label, enough_evidence)
    readings. Readings of the topic's other propositions are ignored, never merged: a for_only on p1 and an
    against_only on p2 are two different questions, not a split on p1."""
    mine = [(axis, label, enough) for slug, axis, label, enough in rows if slug == proposition]
    return side_stance(
        side,
        [(label, enough) for axis, label, enough in mine if axis == PUBLIC_AXIS],
        [(label, enough) for axis, label, enough in mine if axis == COUNCIL_AXIS],
    )


# --- the same mapping as SQL -------------------------------------------------------------------------------------


def _in(labels: Iterable[str]) -> str:
    return "(" + ", ".join(f"'{label}'" for label in labels) + ")"


def v4_stance_ctes(side: TopicSide, proposition_sql: str, topic_param: str = "$1") -> str:
    """CTE definitions (no leading WITH, no trailing comma) giving ``v4_stance(video_id, state_code, jurisdiction_id,
    stance)``: one row per meeting read for the topic's ONE proposition (only readings with a jurisdiction, the same rule
    as proposition_place_summary / proposition_area_summary, so the counts and the area panel agree), with ``stance`` as ``axis_stance`` /
    ``combine_stances`` say. ``side`` is a validated enum, so it is safe to inline; ``proposition_sql`` is a bind
    placeholder (``$3``) or ``proposition_literal(slug)``."""
    axes = SIDE_AXES[side]
    axis_list = _in(axes)
    stance_expr = (
        "CASE WHEN has_for AND has_against THEN 'split' WHEN has_for THEN 'for' WHEN has_against THEN 'against' "
        "WHEN has_silent THEN 'silent' END"
    )
    silent_case = " ".join(
        f"WHEN r.axis = '{axis}' THEN r.label IN {_in(labels)}" for axis, labels in SILENT_LABELS.items()
    )
    axis_cte = f"""v4_axis AS (
        SELECT r.video_id, r.axis, max(r.state_code) AS state_code, max(r.jurisdiction_id) AS jurisdiction_id,
               max(r.jurisdiction_name) AS jurisdiction_name,
               bool_or(r.enough_evidence AND r.label IN {_in(FOR_LABELS)}) AS has_for,
               bool_or(r.enough_evidence AND r.label IN {_in(AGAINST_LABELS)}) AS has_against,
               bool_or(r.enough_evidence AND CASE {silent_case} ELSE false END) AS has_silent
        FROM proposition_meeting_reading r
        WHERE r.topic_id = {topic_param} AND r.proposition_slug = {proposition_sql} AND r.jurisdiction_id IS NOT NULL AND r.axis IN {axis_list}
        GROUP BY r.video_id, r.axis
    )"""
    if side is not TopicSide.all:
        return axis_cte + f""",
    v4_stance AS (
        SELECT a.video_id, a.state_code, a.jurisdiction_id, a.jurisdiction_name,
               {stance_expr.replace('has_', 'a.has_')} AS stance
        FROM v4_axis a
    )"""
    both = {
        axis: stance_expr.replace("has_", "a.has_") for axis in axes
    }
    return axis_cte + f""",
    v4_pc AS (
        SELECT a.video_id, max(a.state_code) AS state_code, max(a.jurisdiction_id) AS jurisdiction_id,
               max(a.jurisdiction_name) AS jurisdiction_name,
               max(CASE WHEN a.axis = '{PUBLIC_AXIS}' THEN {both[PUBLIC_AXIS]} END) AS pub,
               max(CASE WHEN a.axis = '{COUNCIL_AXIS}' THEN {both[COUNCIL_AXIS]} END) AS cou
        FROM v4_axis a GROUP BY a.video_id
    ),
    v4_stance AS (
        SELECT c.video_id, c.state_code, c.jurisdiction_id, c.jurisdiction_name, c.pub, c.cou,
               CASE
                   WHEN c.pub = 'split' OR c.cou = 'split' THEN 'split'
                   WHEN c.pub IN ('for', 'against') AND c.cou IN ('for', 'against')
                        THEN CASE WHEN c.pub = c.cou THEN c.pub ELSE 'split' END
                   WHEN c.pub IN ('for', 'against') THEN c.pub
                   WHEN c.cou IN ('for', 'against') THEN c.cou
                   WHEN c.pub = 'silent' OR c.cou = 'silent' THEN 'silent'
               END AS stance
        FROM v4_pc c
    )"""


#: The per-meeting stance column for a side, from the ``side=all`` CTEs (which carry both axes as ``pub`` / ``cou`` and the
#: combined ``stance``). Caption facts and /positions read both axes at once, so they always build the ``all`` CTEs.
SIDE_STANCE_COLUMN = {TopicSide.public: "s.pub", TopicSide.council: "s.cou", TopicSide.all: "s.stance"}


def v4_counts_by(key: str, side: TopicSide) -> str:
    """A full query counting the topic's meetings per ``key`` column of ``v4_stance`` by stance. $1 = topic id;
    $2 = optional state; $3 = the proposition slug."""
    return f"""
    WITH {v4_stance_ctes(side, "$3")}
    SELECT s.{key} AS {key},
           count(*) FILTER (WHERE s.stance IS NOT NULL)::int AS read_meetings,
           count(*) FILTER (WHERE s.stance = 'for')::int AS for_meetings,
           count(*) FILTER (WHERE s.stance = 'against')::int AS against_meetings,
           count(*) FILTER (WHERE s.stance = 'split')::int AS split_meetings,
           count(*) FILTER (WHERE s.stance = 'silent')::int AS silent_meetings
    FROM v4_stance s
    WHERE s.{key} IS NOT NULL {'AND ($2::text IS NULL OR s.state_code = $2::text)' if key == 'state_code' else ''}
    GROUP BY s.{key}
"""


# --- routing and the proposition in use --------------------------------------------------------------------------

_SLUG_OK = re.compile(r"^[a-z0-9][a-z0-9.\-]{0,127}$")
_PN = re.compile(r"\.p(\d+)(?:-|$)")

_TOPIC_PROPOSITIONS_SQL = "SELECT DISTINCT proposition_slug FROM proposition_meeting_reading WHERE topic_id = $1"


def proposition_literal(slug: str) -> str:
    """A validated proposition slug as a SQL string literal, for the SQL that cannot take another bind parameter (the
    "What was said" list). Only a slug already checked against the topic's own propositions is passed here."""
    if not _SLUG_OK.match(slug):
        raise ValueError(f"not a proposition slug: {slug!r}")
    return "'" + slug + "'"


def proposition_order(slug: str) -> tuple[int, str]:
    """Sort key putting p1 before p2 ... p10 (numeric, not alphabetical)."""
    m = _PN.search(slug)
    return (int(m.group(1)) if m else 10**6, slug)


@functools.lru_cache(maxsize=1)
def _registry_labels() -> dict[int, dict[str, str]]:
    """topic_id -> {proposition slug: verb phrase} from the proposition registry (llm.typesafe.propositions), the
    label shown for a slug; {} when the package is not importable."""
    try:
        from llm.typesafe.propositions import all_propositions
    except Exception as e:  # noqa: BLE001
        logger.warning("topic readings: proposition registry unavailable ({}); slugs only", e)
        return {}
    out: dict[int, dict[str, str]] = {}
    for p in all_propositions():
        out.setdefault(p.topic_id, {})[p.slug] = p.verb_phrase
    return out


#: A proposition needs this many positioned meetings (for + against) in the scope before it can be the contested pick (#2101).
CONTESTED_FLOOR = 5

DEFAULT_REASONS = ("most_coloured", "most_contested", "fallback_p1", "explicit", "unavailable")


class _PickUnavailable(Exception):
    """The summary mart could not be read, so the scope's pick is unknown (not the same as nothing contested)."""


@dataclass(frozen=True)
class PropositionChoice:
    """The proposition a map request reads, and the topic's propositions (slug, label), lowest pN first.
    ``default_reason`` says how it was chosen (#2101; "unavailable" = p1 because the summary could not be read); ``contested`` / ``contested_counts`` describe the pick."""

    slug: str
    propositions: tuple[tuple[str, str], ...]
    default_reason: str = "explicit"
    contested: bool = False
    contested_counts: Optional[tuple[int, int]] = None  # (for, against), public axis, in ``count_unit``
    count_unit: Optional[str] = None  # "areas" (states or places leaning each way, #2123) or "meetings" (a town, #2101)

    def response_fields(self) -> dict[str, Any]:
        """The #2101 response fields (``default_reason``, ``contested``, ``contested_counts``, ``count_unit``)."""
        return {
            "default_reason": self.default_reason,
            "contested": self.contested,
            "contested_counts": self.counts_dict(),
            "count_unit": self.count_unit,
        }

    def counts_dict(self) -> Optional[dict[str, int]]:
        return None if self.contested_counts is None else {"for": self.contested_counts[0], "against": self.contested_counts[1]}


def pick_most_contested(rows: Iterable[Any], order: list[str]) -> Optional[tuple[str, int, int]]:
    """(slug, for, against) of the most contested proposition among summary ``rows`` (public_presence axis, one row per
    slug), or None. for = for_only + both_heard, against = against_only + both_heard; at least ``CONTESTED_FLOOR``
    positioned meetings (for + against); contested = min(for, against) / (for + against). The max wins; ties go to more
    positioned meetings, then registry order (``order``, lowest pN first). A best pick with no for or no against side
    is not a contest: None, so the caller falls back to p1."""
    best: Optional[tuple[tuple[float, int, int], str, int, int]] = None
    for r in rows:
        slug = r.get("proposition_slug")
        if slug not in order or r.get("for_only_meetings") is None:
            continue
        both = int(r.get("both_heard_meetings") or 0)
        f = int(r.get("for_only_meetings") or 0) + both
        a = int(r.get("against_only_meetings") or 0) + both
        if f + a < CONTESTED_FLOOR:
            continue
        key = (min(f, a) / (f + a), f + a, -order.index(slug))
        if best is None or key > best[0]:
            best = (key, slug, f, a)
    if best is None or best[2] == 0 or best[3] == 0:
        return None
    return best[1], best[2], best[3]


_SCOPE_COLS = (
    "proposition_slug, sum(for_only_meetings)::int AS for_only_meetings, "
    "sum(against_only_meetings)::int AS against_only_meetings, sum(both_heard_meetings)::int AS both_heard_meetings"
)
_AREA_SCOPE_SQL = (
    f"SELECT {_SCOPE_COLS} FROM proposition_area_summary WHERE topic_id = $1 AND axis = 'public_presence' "
    "AND area_level = $2 AND area_id = $3 AND publishable GROUP BY proposition_slug"
)
_PLACE_SCOPE_SQL = (
    f"SELECT {_SCOPE_COLS} FROM proposition_place_summary WHERE topic_id = $1 AND axis = 'public_presence' "
    "AND state_code = $2 AND publishable AND " + place_name_sql("jurisdiction_name", "$3") + " GROUP BY proposition_slug"
)

#: An area (a state, or a place in a state) is coloured when it has this many positioned public meetings (the light
#: "leans" tint starts at 2) and more than half of them on one side (#2123).
COLOUR_MIN_MEETINGS = 2

_COLOUR_COLS = (
    "proposition_slug, "
    "count(*) FILTER (WHERE for_only_meetings + against_only_meetings + both_heard_meetings >= $3 "
    "AND for_only_meetings > (for_only_meetings + against_only_meetings + both_heard_meetings) / 2.0)::int AS teal_areas, "
    "count(*) FILTER (WHERE for_only_meetings + against_only_meetings + both_heard_meetings >= $3 "
    "AND against_only_meetings > (for_only_meetings + against_only_meetings + both_heard_meetings) / 2.0)::int AS red_areas, "
    f"{_SCOPE_COLS.split(', ', 1)[1]}"
)
#: The national map's states, one row per proposition (#2123).
_NATION_COLOUR_SQL = (
    f"SELECT {_COLOUR_COLS} FROM proposition_area_summary WHERE topic_id = $1 AND axis = 'public_presence' "
    "AND area_level = 'state' AND publishable AND $2::text IS NULL GROUP BY proposition_slug"
)
#: A state's county map: its places, one row per proposition (#2123).
_STATE_COLOUR_SQL = (
    f"SELECT {_COLOUR_COLS} FROM proposition_place_summary WHERE topic_id = $1 AND axis = 'public_presence' "
    "AND state_code = $2 AND publishable GROUP BY proposition_slug"
)


def pick_most_coloured(rows: Iterable[Any], order: list[str]) -> Optional[tuple[str, int, int]]:
    """(slug, teal areas, red areas) of the proposition whose map shows the most colour, or None when no area is
    coloured (#2123, owner 2026-12-06: "red and green at national and state level"). Score: teal + red + 2 x min(teal,
    red), so a question both sides show up on beats a slightly larger one-sided one. Ties go to the #2101 contested score
    on summed meetings, then registry order. Colour is never invented: an area counts only from its own readings."""
    best: Optional[tuple[tuple[int, float, int], str, int, int]] = None
    for r in rows:
        slug = r.get("proposition_slug")
        if slug not in order:
            continue
        t, rd = int(r.get("teal_areas") or 0), int(r.get("red_areas") or 0)
        if t + rd == 0:
            continue
        both = int(r.get("both_heard_meetings") or 0)
        f = int(r.get("for_only_meetings") or 0) + both
        a = int(r.get("against_only_meetings") or 0) + both
        ratio = min(f, a) / (f + a) if f + a else 0.0
        key = (t + rd + 2 * min(t, rd), ratio, -order.index(slug))
        if best is None or key > best[0]:
            best = (key, slug, t, rd)
    return None if best is None else (best[1], best[2], best[3])


_CONTEST_TTL_SECONDS = 300.0
_CONTEST_CACHE_MAX = 512  # town scopes come from ?city=, so the cache is capped: past the cap it starts over
_contest_cache: dict[tuple[Any, ...], tuple[float, Optional[tuple[str, int, int, str]]]] = {}


def _scope_key(topic_id: int, state_code: Optional[str], city_like: Optional[str], county_geoid: Optional[str]) -> tuple[Any, ...]:
    return (topic_id, state_code, city_like, county_geoid)


async def _scope_pick(
    conn: Any, topic_id: int, order: list[str], state_code: Optional[str], city_like: Optional[str], county_geoid: Optional[str]
) -> Optional[tuple[str, int, int, str]]:
    """The scope's pick (slug, for, against, unit), read once and cached for a few minutes (the marts change on a dbt
    run, not per request). The nation and a state pick the most coloured map (#2123, unit "areas"); a town or a county
    picks the most contested question on summed meetings (#2101, unit "meetings")."""
    key = _scope_key(topic_id, state_code, city_like, county_geoid)
    hit = _contest_cache.get(key)
    if hit and time.monotonic() - hit[0] < _CONTEST_TTL_SECONDS:
        return hit[1]
    coloured = False
    if city_like and state_code:
        sql, args = _PLACE_SCOPE_SQL, (topic_id, state_code, city_like)
    elif county_geoid:
        sql, args = _AREA_SCOPE_SQL, (topic_id, "county", county_geoid)
    elif state_code:
        sql, args, coloured = _STATE_COLOUR_SQL, (topic_id, state_code, COLOUR_MIN_MEETINGS), True
    else:
        sql, args, coloured = _NATION_COLOUR_SQL, (topic_id, None, COLOUR_MIN_MEETINGS), True
    with tracer.start_as_current_span("topic-readings.contested-pick") as span:
        try:
            rows = [dict(r) for r in await conn.fetch(sql, *args)]
        except asyncpg.exceptions.PostgresError as e:
            logger.warning("topic readings: summary unavailable for the contested pick ({}); p1", e)
            raise _PickUnavailable from e  # not cached: a missing mart may be back next request
        raw = pick_most_coloured(rows, order) if coloured else pick_most_contested(rows, order)
        pick = None if raw is None else (*raw, "areas" if coloured else "meetings")
        span.set_attribute("topics.contested", pick is not None)
        if pick:
            span.set_attribute("topics.contested_pick", pick[0])
    if len(_contest_cache) >= _CONTEST_CACHE_MAX:
        _contest_cache.clear()
    _contest_cache[key] = (time.monotonic(), pick)
    return pick


async def resolve_proposition(
    conn: Any,
    topic_id: int,
    requested: Optional[str],
    *,
    state_code: Optional[str] = None,
    city_like: Optional[str] = None,
    county_geoid: Optional[str] = None,
) -> Optional[PropositionChoice]:
    """Route and scope one request. None = the topic has no v4 reading rows: the v1 ``topic_meeting_lean`` path (a
    ``requested`` slug is still checked against the proposition registry, so a typo is a 422, not silently ignored).
    Otherwise the requested slug (422 unless it is one of the topic's propositions; ``default_reason`` "explicit"), else
    the most contested proposition for the request's scope (#2101: ``city_like`` + ``state_code`` a town, ``county_geoid``
    a county, ``state_code`` a state, none the nation), else the topic's lowest pN with ``contested`` false. This is the
    ONE place the default is picked, called once per request, so every map endpoint agrees for the same scope."""
    with tracer.start_as_current_span("topic-readings.route") as span:
        span.set_attribute("topics.topic_id", topic_id)
        try:
            rows = list(await conn.fetch(_TOPIC_PROPOSITIONS_SQL, topic_id))
        except asyncpg.exceptions.PostgresError as e:
            logger.warning("topic readings: proposition_meeting_reading unavailable ({}); v1 path", e)
            rows = []
        labels = _registry_labels().get(topic_id, {})
        slugs = sorted({str(r["proposition_slug"]) for r in rows}, key=proposition_order)
        known = slugs or sorted(labels, key=proposition_order)
        if requested is not None and requested not in known:
            raise HTTPException(
                status_code=422, detail=f"proposition {requested!r} is not one of topic {topic_id}'s propositions"
            )
        span.set_attribute("topics.reading", "v4" if slugs else "v1")
        if not slugs:
            return None
        props = tuple((s, labels.get(s, s)) for s in slugs)
        if requested:
            span.set_attribute("topics.proposition", requested)
            return PropositionChoice(slug=requested, propositions=props)
        try:
            pick = await _scope_pick(conn, topic_id, slugs, state_code, city_like, county_geoid)
        except _PickUnavailable:
            # p1, but not "nothing contested": the UI must not report a finding about the scope it could not read.
            choice = PropositionChoice(slug=slugs[0], propositions=props, default_reason="unavailable")
            span.set_attribute("topics.proposition", choice.slug)
            span.set_attribute("topics.default_reason", choice.default_reason)
            return choice
        if pick:
            areas = pick[3] == "areas"
            choice = PropositionChoice(
                slug=pick[0], propositions=props,
                default_reason="most_coloured" if areas else "most_contested",
                contested=min(pick[1], pick[2]) > 0, contested_counts=(pick[1], pick[2]), count_unit=pick[3],
            )
        else:
            choice = PropositionChoice(slug=slugs[0], propositions=props, default_reason="fallback_p1")
        span.set_attribute("topics.proposition", choice.slug)
        span.set_attribute("topics.default_reason", choice.default_reason)
        return choice


# --- publish gate ------------------------------------------------------------------------------------------------

PUBLISH_REASONS = ("below_floor", "not_validated", "no_reading")

#: One proposition's summary row per place: of the side's axes, publishable first, then floor met, then most evidence
#: (only side=all has two axes to choose between).
PLACE_GATE_SQL = """
    SELECT DISTINCT ON (p.jurisdiction_id)
           p.jurisdiction_id, p.axis, p.meetings_read, p.meetings_enough_evidence, p.for_only_meetings,
           p.against_only_meetings, p.both_heard_meetings, p.label_counts::text AS label_counts,
           p.meets_floor, p.validation_passed, p.publishable
    FROM proposition_place_summary p
    WHERE p.topic_id = $1 AND p.state_code = $2 AND p.axis = ANY($3::text[]) AND p.proposition_slug = $4
    ORDER BY p.jurisdiction_id, p.publishable DESC, p.meets_floor DESC, p.meetings_enough_evidence DESC, p.axis
"""

#: Same for counties and the state of one state (area_id is the 5-digit county geoid or the state code).
AREA_GATE_SQL = """
    SELECT DISTINCT ON (a.area_level, a.area_id)
           a.area_level, a.area_id, a.area_name, a.state_code, a.axis, a.meetings_read, a.meetings_enough_evidence,
           a.for_only_meetings, a.against_only_meetings, a.both_heard_meetings, a.label_counts::text AS label_counts,
           a.meets_floor, a.validation_passed, a.publishable
    FROM proposition_area_summary a
    WHERE a.topic_id = $1 AND ($2::text IS NULL OR a.state_code = $2::text) AND a.area_level = ANY($3::text[])
      AND a.axis = ANY($4::text[]) AND a.proposition_slug = $5
    ORDER BY a.area_level, a.area_id, a.publishable DESC, a.meets_floor DESC, a.meetings_enough_evidence DESC, a.axis
"""


def publish_gate(row: Optional[Any]) -> tuple[bool, Optional[str]]:
    """(publishable, reason) from a summary row (or None when there is none). Never invents a pass."""
    if row is None:
        return False, "no_reading"
    if row["publishable"]:
        return True, None
    return False, ("not_validated" if row["meets_floor"] else "below_floor")


def silent_from_label_counts(raw: Any, axis: str) -> int:
    """Meetings read as silent on ``axis`` from a summary row's ``label_counts`` (JSON text or dict)."""
    import json

    if raw is None:
        return 0
    counts = json.loads(raw) if isinstance(raw, (str, bytes)) else dict(raw)
    return sum(int(counts.get(label) or 0) for label in SILENT_LABELS.get(axis, ()))


async def fetch_gate(conn: Any, sql: str, *params: Any) -> Optional[list[Any]]:
    """Summary rows for the gate, or None when the summary isn't served in this database (everything then reads
    ``no_reading``, never published)."""
    with tracer.start_as_current_span("topic-readings.gate") as span:
        try:
            return list(await conn.fetch(sql, *params))
        except asyncpg.exceptions.PostgresError as e:
            logger.warning("topic readings: summary unavailable ({}); nothing published", e)
            span.set_attribute("topics.summary_available", False)
            return None


# --- Public vs. voting officials divergence (#2038) ---------------------------------------------------------------

#: Meetings with a position each side needs before it can hold a majority: the same 5 as the publish floor.
DIVERGENCE_FLOOR = 5


class NeutralMode(str, Enum):
    """Whether meetings where a side was heard but no side was taken count in a side's base (#2038)."""

    exclude = "exclude"
    include = "include"


#: The two axes' summary rows for ONE proposition, one row per (area, axis). $1 = topic, $2 = state (or null),
#: $3 = area levels, $4 = proposition slug.
DIVERGENCE_SRC_SQL = """
    SELECT a.area_level, a.area_id, a.area_name, a.axis, a.for_only_meetings AS for_m, a.against_only_meetings AS against_m,
           a.both_heard_meetings AS neutral_m, a.meetings_enough_evidence AS meetings, a.publishable, a.validation_passed
    FROM proposition_area_summary a
    WHERE a.topic_id = $1 AND ($2::text IS NULL OR a.state_code = $2::text) AND a.area_level = ANY($3::text[])
      AND a.axis IN ('public_presence', 'officials') AND a.proposition_slug = $4
"""


def divergence_sql(src: str = DIVERGENCE_SRC_SQL, include_param: str = "$5") -> str:
    """The divergence rule, in SQL, over ``src`` (rows shaped like ``DIVERGENCE_SRC_SQL``). Per area and axis: the meetings
    with a position (for + against, plus the no-side meetings when ``include_param`` is true), the side holding more than
    half of them, and its share. An area diverges when BOTH axes are publishable (floor + validation), each has at least
    ``DIVERGENCE_FLOOR`` meetings with a position and a majority side, and the two sides are opposite. ``divergence_reason``
    says why not otherwise. Nothing is estimated: a missing axis is a missing reading."""
    floor = DIVERGENCE_FLOOR
    return f"""
    WITH src AS ({src}),
    per_axis AS (
        SELECT s.area_level, s.area_id, s.area_name, s.axis, s.meetings, s.publishable, s.validation_passed,
               s.for_m, s.against_m, s.neutral_m,
               (s.for_m + s.against_m + CASE WHEN {include_param}::boolean THEN s.neutral_m ELSE 0 END) AS positioned
        FROM src s
    ),
    sided AS (
        SELECT p.*,
               CASE WHEN p.for_m * 2 > p.positioned THEN 'for' WHEN p.against_m * 2 > p.positioned THEN 'against' END AS majority
        FROM per_axis p
    ),
    pub AS (SELECT * FROM sided WHERE axis = 'public_presence'),
    off AS (SELECT * FROM sided WHERE axis = 'officials'),
    joined AS (
        SELECT coalesce(p.area_level, o.area_level) AS area_level, coalesce(p.area_id, o.area_id) AS area_id,
               coalesce(p.area_name, o.area_name) AS area_name,
               p.for_m AS pub_for, p.against_m AS pub_against, p.neutral_m AS pub_neutral, p.positioned AS pub_positioned,
               p.majority AS pub_majority, coalesce(p.publishable, false) AS pub_publishable,
               o.for_m AS off_for, o.against_m AS off_against, o.neutral_m AS off_neutral, o.positioned AS off_positioned,
               o.majority AS off_majority, coalesce(o.publishable, false) AS off_publishable,
               coalesce(o.validation_passed, false) AS off_validated,
               greatest(coalesce(p.meetings, 0), coalesce(o.meetings, 0)) AS meetings
        FROM pub p FULL JOIN off o ON o.area_level = p.area_level AND o.area_id = p.area_id
    )
    SELECT j.*,
           CASE WHEN j.pub_majority IS NOT NULL THEN round(100.0 * greatest(j.pub_for, j.pub_against) / j.pub_positioned)::int END AS pub_pct,
           CASE WHEN j.off_majority IS NOT NULL THEN round(100.0 * greatest(j.off_for, j.off_against) / j.off_positioned)::int END AS off_pct,
           (j.pub_publishable AND j.off_publishable AND coalesce(j.pub_positioned, 0) >= {floor} AND coalesce(j.off_positioned, 0) >= {floor}
            AND j.pub_majority IS NOT NULL AND j.off_majority IS NOT NULL AND j.pub_majority <> j.off_majority) AS divergence,
           CASE
               WHEN NOT j.off_validated THEN 'officials_not_validated'
               WHEN NOT j.pub_publishable THEN 'public_not_publishable'
               WHEN NOT j.off_publishable THEN 'officials_below_floor'
               WHEN coalesce(j.pub_positioned, 0) < {floor} THEN 'public_few_positions'
               WHEN coalesce(j.off_positioned, 0) < {floor} THEN 'officials_few_positions'
               WHEN j.pub_majority IS NULL THEN 'public_no_majority'
               WHEN j.off_majority IS NULL THEN 'officials_no_majority'
               WHEN j.pub_majority = j.off_majority THEN 'same_side'
               ELSE 'divergent'
           END AS divergence_reason
    FROM joined j
    ORDER BY j.area_level, j.area_id
"""
