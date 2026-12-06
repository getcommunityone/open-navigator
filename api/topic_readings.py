"""Serve the v4 proposition readings to the topic story maps (#2016, design: jev-topic-positions-design.md).

One place for three rules, so the meeting list, the state map and the county map agree:

1. **Routing.** A topic with any row in ``proposition_meeting_reading`` is read from the v4 readings; every other topic
   keeps the v1 ``topic_meeting_lean`` path (``topic_has_v4``).
2. **Label -> stance** (``axis_stance`` / ``combine_stances`` / ``side_stance``, and the SQL fragment
   ``v4_stance_ctes`` that builds the same thing in the database). Per meeting and axis, over the episodes (and
   propositions) read with ``enough_evidence`` (a reading without enough evidence is ignored, as the publish floor does):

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
3. **Publish gate.** A place, county or state is coloured only where ``publishable`` (>= 5 meetings with enough
   evidence AND validation passed) in ``proposition_place_summary`` / ``proposition_area_summary`` for the side's axis
   (public -> public_presence, council -> officials, all -> either). Where it is not, the counts are still returned
   with ``publishable = False`` and a reason (``publish_reason``): ``below_floor``, ``not_validated`` (floor met, the
   known-answer check has not passed), or ``no_reading`` (no summary row). Nothing is estimated.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Iterable, Optional

import asyncpg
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


# --- the same mapping as SQL -------------------------------------------------------------------------------------


def _in(labels: Iterable[str]) -> str:
    return "(" + ", ".join(f"'{label}'" for label in labels) + ")"


def v4_stance_ctes(side: TopicSide, topic_param: str = "$1") -> str:
    """CTE definitions (no leading WITH, no trailing comma) giving ``v4_stance(video_id, state_code, jurisdiction_id,
    stance)``: one row per meeting read for the topic, with ``stance`` as ``axis_stance`` / ``combine_stances`` say.
    ``side`` is a validated enum, so it is safe to inline."""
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
               bool_or(r.enough_evidence AND r.label IN {_in(FOR_LABELS)}) AS has_for,
               bool_or(r.enough_evidence AND r.label IN {_in(AGAINST_LABELS)}) AS has_against,
               bool_or(r.enough_evidence AND CASE {silent_case} ELSE false END) AS has_silent
        FROM proposition_meeting_reading r
        WHERE r.topic_id = {topic_param} AND r.axis IN {axis_list}
        GROUP BY r.video_id, r.axis
    )"""
    if side is not TopicSide.all:
        return axis_cte + f""",
    v4_stance AS (
        SELECT a.video_id, a.state_code, a.jurisdiction_id,
               {stance_expr.replace('has_', 'a.has_')} AS stance
        FROM v4_axis a
    )"""
    both = {
        axis: stance_expr.replace("has_", "a.has_") for axis in axes
    }
    return axis_cte + f""",
    v4_pc AS (
        SELECT a.video_id, max(a.state_code) AS state_code, max(a.jurisdiction_id) AS jurisdiction_id,
               max(CASE WHEN a.axis = '{PUBLIC_AXIS}' THEN {both[PUBLIC_AXIS]} END) AS pub,
               max(CASE WHEN a.axis = '{COUNCIL_AXIS}' THEN {both[COUNCIL_AXIS]} END) AS cou
        FROM v4_axis a GROUP BY a.video_id
    ),
    v4_stance AS (
        SELECT c.video_id, c.state_code, c.jurisdiction_id,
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


def v4_counts_by(key: str, side: TopicSide) -> str:
    """A full query counting the topic's meetings per ``key`` column of ``v4_stance`` by stance. $1 = topic id;
    $2 (when ``key`` is state_code) = optional state; the places query adds its own filter."""
    return f"""
    WITH {v4_stance_ctes(side)}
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


# --- routing -----------------------------------------------------------------------------------------------------

_HAS_V4_SQL = "SELECT 1 FROM proposition_meeting_reading WHERE topic_id = $1 LIMIT 1"


async def topic_has_v4(conn: Any, topic_id: int) -> bool:
    """True when the topic has any v4 proposition reading; False too when the relation isn't served yet (v1 path)."""
    with tracer.start_as_current_span("topic-readings.route") as span:
        span.set_attribute("topics.topic_id", topic_id)
        try:
            found = bool(await conn.fetch(_HAS_V4_SQL, topic_id))
        except asyncpg.exceptions.PostgresError as e:
            logger.warning("topic readings: proposition_meeting_reading unavailable ({}); v1 path", e)
            found = False
        span.set_attribute("topics.reading", "v4" if found else "v1")
        return found


# --- publish gate ------------------------------------------------------------------------------------------------

PUBLISH_REASONS = ("below_floor", "not_validated", "no_reading")

#: Best summary row per place, for the side's axes: publishable first, then floor met, then the most evidence.
PLACE_GATE_SQL = """
    SELECT DISTINCT ON (p.jurisdiction_id)
           p.jurisdiction_id, p.axis, p.meetings_read, p.meetings_enough_evidence, p.for_only_meetings,
           p.against_only_meetings, p.both_heard_meetings, p.label_counts::text AS label_counts,
           p.meets_floor, p.validation_passed, p.publishable
    FROM proposition_place_summary p
    WHERE p.topic_id = $1 AND p.state_code = $2 AND p.axis = ANY($3::text[])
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
      AND a.axis = ANY($4::text[])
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
