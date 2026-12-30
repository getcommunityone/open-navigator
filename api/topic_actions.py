"""What the council or board did on a topic at a meeting: one rule, one place (#5615).

``What happened``, the Votes screen (``/local-actions``), the timeline and the decisions list each read the older AI
reading's outcome (``topic_meeting_lean.outcome_group``, ``data_center_meeting_lean.dc_outcome``) on their own, however
unsure it was. That gave votes to election-night broadcasts, candidate chats and chemical purchases. They now all read
``topic_action`` (``topic_action_ctes``), one row per meeting that acted:

1. **The newer reading of the same meeting decides, where there is one** (``proposition_meeting_reading``, axis
   ``outcome``). The action stays only if that reading shows the same kind of action: a decision for "moved forward" and
   "stopped", a put-off for "put off", either for a data center moratorium (a vote to pause is both).
2. **Where there is none, the older reading must be at least 80% sure** (``MIN_P``). The same holds where the newer reading
   says a decision was made but not which (its label ``unclear``).
3. **The title must be a meeting's** (``not_a_meeting_sql``): never a candidate forum, election coverage, a preview or a
   recap; and never a news conference, an interview, a broadcast or a State of the City address unless the title also
   names a meeting. This holds whatever the readings say, so a candidate's name never stands beside an outcome.
4. **The topic's own meetings, each once** (``topic_meeting``, as for the public's side): of two recordings of a meeting,
   the surer reading stands.
5. **The passage must be about the policy where the topic needs it** (``wording_sql``). Water fluoridation: nothing about
   buying, equipment, fees or grants, and a vote only where the words by "fluoride" are about a vote. Pickleball: a
   notice that courts are closed is not a vote to stop them.

Nothing is estimated and no model is called: a meeting that fails a rule has no action, never a guessed one.
Counts and samples behind each rule: ``web_docs/docs/development/trend-measures.md``.
"""

from __future__ import annotations

import functools
from collections.abc import Iterable

from core_lib.text import place_name_sql

from api.routes.topic_relevance import TOPIC_RULES
from api.student_events import not_student_event
from api.topic_readings import (
    OWN_MEETINGS_SQL,
    TopicSide,
    proposition_literal,
    v4_stance_ctes,
)

DATA_CENTERS_TOPIC_ID = 100001
WATER_FLUORIDATION_TOPIC_ID = 100002
PICKLEBALL_TOPIC_ID = 100006

#: How sure the older reading must be where the newer one doesn't exist.
MIN_P = 0.8

#: The older reading's actions: every topic but data centers, then data centers.
TOPIC_ACTIONS = ("advanced", "blocked", "tabled_or_deferred")
DATA_CENTER_ACTIONS = ("approved", "denied", "moratorium", "tabled_or_deferred")

#: The newer reading's outcomes, by kind (packages/llm/src/llm/typesafe/propositions.py). ``discussed_no_action`` and
#: ``no_item`` are not actions; ``unclear`` is "a decision was made, but the passage does not show which".
DECIDED = ("adopted", "adopted_with_changes", "pilot_approved", "rejected", "repealed_or_removed")
PUT_OFF = ("continued", "referred_or_studied", "placed_on_ballot")

#: Titles that are never the meeting where a body acted.
NEVER_A_MEETING = (
    r"\bcandidates?\b"
    r"|\belections?\s+(?:day|night|coverage|results|special)\b"
    r"|\b(?:political|mayoral|election|voters?)\s+(?:forum|debate)\b"
    r"|\b(?:countdown|recap)\b"
)
#: Titles that are not a meeting unless they also name one ("City Council Meeting and State of the City").
NOT_A_MEETING = (
    r"\b(?:news|press|media)\s+(?:conference|briefing)\b"
    r"|\b(?:interview|podcast|newscast|broadcast)\b"
    r"|\bstate of the (?:city|county|community|town|village|district)\b"
    r"|\bmayor'?s (?:message|minutes)\b"
    r"|\b(?:lacrosse|football|basketball|baseball|softball|soccer|volleyball|hockey|wrestling)\b"
)
NAMES_A_MEETING = r"\b(?:meeting|hearing|session|council|commission|board|committee)\b"

_VOTE_WORDS = r"(?:vote[ds]?|voting|motion|resolutions?|ordinances?|ballot|referendum)"
#: A vote within 80 characters of "fluoride" or "fluoridation".
FLUORIDE_VOTE = rf"\b{_VOTE_WORDS}\b.{{0,80}}\bfluorid|\bfluorid.{{0,80}}\b{_VOTE_WORDS}\b"
FLUORIDE_NOT_POLICY = "|".join(TOPIC_RULES["water-fluoridation"].off)
#: Courts closed for a season or a health order: a notice, not a vote on courts.
COURTS_CLOSED = r"\bclosed\b|\bsocial distanc"


def pg_regex(pattern: str) -> str:
    """A Python pattern as a quoted Postgres literal. ``\\b`` is ``\\y`` there; the rest of what we use is the same."""
    return "'" + pattern.replace(r"\b", r"\y").replace("'", "''") + "'"


def _in(values: Iterable[str]) -> str:
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def not_a_meeting_sql(title: str) -> str:
    """SQL: true when the recording's title says it isn't the meeting itself. A missing title is not evidence of that."""
    return (
        f"(coalesce({title}, '') ~* {pg_regex(NEVER_A_MEETING)} OR (coalesce({title}, '') ~* {pg_regex(NOT_A_MEETING)}"
        f" AND {title} !~* {pg_regex(NAMES_A_MEETING)}))"
    )


def wording_sql(topic_id: str, action: str, passage: str) -> str:
    """SQL: true when the stored passage bears the action out, for the two topics whose keyword also catches other
    things. ``<mark>`` is taken out first, so it never splits a phrase."""
    text = f"regexp_replace(coalesce({passage}, ''), '</?mark>', '', 'g')"
    return (
        f"CASE {topic_id} WHEN {WATER_FLUORIDATION_TOPIC_ID} THEN {text} !~* {pg_regex(FLUORIDE_NOT_POLICY)}"
        f" AND ({action} = 'tabled_or_deferred' OR {text} ~* {pg_regex(FLUORIDE_VOTE)})"
        f" WHEN {PICKLEBALL_TOPIC_ID} THEN {action} <> 'blocked' OR {text} !~* {pg_regex(COURTS_CLOSED)}"
        " ELSE true END"
    )


def topic_action_ctes(data_centers: bool, topic_param: str = "$1", own: str | None = None) -> str:
    """CTE definitions (no leading WITH, no trailing comma) ending in ``topic_action(meeting_key, video_id, state_code,
    state, jurisdiction_name, meeting_date, action, outcome, outcome_p, event_title, video_url)``: one row per meeting
    that acted on the topic. ``action`` is one of ``TOPIC_ACTIONS`` or ``DATA_CENTER_ACTIONS``. ``topic_param`` is the
    integer topic id's placeholder. ``own`` names a CTE of the meetings to read, as in ``v4_stance_ctes``."""
    if data_centers:
        acted = f"""
        SELECT l.video_id, l.dc_outcome AS action, l.dc_outcome AS outcome, l.dc_outcome_p AS outcome_p,
               x.event_title, x.video_url, NULL::text AS evidence_passage
        FROM data_center_meeting_lean l
        LEFT JOIN LATERAL (
            SELECT m.meeting_title AS event_title, m.video_url FROM data_center_meeting_mention m
            WHERE m.video_id = l.video_id ORDER BY m.meeting_title LIMIT 1
        ) x ON TRUE
        WHERE l.dc_outcome IN {_in(DATA_CENTER_ACTIONS)} AND NOT coalesce(l.excluded_no_item, false)"""
    else:
        acted = f"""
        SELECT l.video_id, l.outcome_group AS action, l.outcome, l.outcome_p,
               x.event_title, x.video_url, x.evidence_passage
        FROM topic_meeting_lean l
        LEFT JOIN topic_transcript_link x ON x.video_id = l.video_id AND x.topic_id = l.topic_id
        WHERE l.topic_id = {topic_param} AND l.outcome_group IN {_in(TOPIC_ACTIONS)}
          AND NOT coalesce(l.excluded_no_item, false)"""
    own_cte = "" if own else f"action_own AS ({OWN_MEETINGS_SQL.format(topic=topic_param)}),\n    "
    return own_cte + f"""action_older AS (
        SELECT a.*, o.meeting_key, o.state_code, o.state, o.jurisdiction_name, o.meeting_date
        FROM ({acted}
        ) a
        LEFT JOIN meeting_source_map k ON k.source_id = a.video_id AND k.meeting_key <> k.source_id
        JOIN {own or 'action_own'} o ON o.meeting_key = coalesce(k.meeting_key, a.video_id)
    ),
    action_newer AS (
        SELECT coalesce(k.meeting_key, r.video_id) AS meeting_key,
               bool_or(r.label IN {_in(DECIDED)}) AS decided,
               bool_or(r.label IN {_in(PUT_OFF)}) AS put_off,
               bool_or(r.label = 'unclear') AS decided_unclear
        FROM proposition_meeting_reading r
        LEFT JOIN meeting_source_map k ON k.source_id = r.video_id AND k.meeting_key <> k.source_id
        WHERE r.topic_id = {topic_param} AND r.axis = 'outcome'
          AND r.video_id IN (
              SELECT v.video_id FROM action_older v UNION ALL
              SELECT c.source_id FROM action_older v JOIN meeting_source_map c ON c.meeting_key = v.meeting_key
          )
        GROUP BY 1
    ),
    topic_action AS (
        SELECT DISTINCT ON (a.meeting_key)
               a.meeting_key, a.video_id, a.state_code, a.state, a.jurisdiction_name, a.meeting_date,
               a.action, a.outcome, a.outcome_p, a.event_title, a.video_url
        FROM action_older a
        LEFT JOIN action_newer n ON n.meeting_key = a.meeting_key
        WHERE CASE
                  WHEN n.decided AND a.action <> 'tabled_or_deferred' THEN true
                  WHEN n.put_off AND a.action IN ('tabled_or_deferred', 'moratorium') THEN true
                  WHEN n.meeting_key IS NULL OR n.decided_unclear THEN a.outcome_p >= {MIN_P}
                  ELSE false
              END
          AND NOT {not_a_meeting_sql("a.event_title")}
          AND {not_student_event("a")}
          AND {wording_sql(f"{topic_param}::int", "a.action", "a.evidence_passage")}
        ORDER BY a.meeting_key, a.outcome_p DESC NULLS LAST, (a.video_id = a.meeting_key) DESC, a.video_id
    )"""


def actions_sql(data_centers: bool) -> str:
    """Every action on the topic in scope, newest first, undated last. $1 = topic id, $2 = state code or null,
    $3 = normalized city name or null. What happened and the Votes screen both count these rows."""
    return f"""
    WITH {topic_action_ctes(data_centers)}
    SELECT a.video_id, a.state_code, a.state, a.jurisdiction_name, a.meeting_date, a.action, a.outcome, a.outcome_p,
           a.event_title, a.video_url
    FROM topic_action a
    WHERE ($2::text IS NULL OR a.state_code = $2::text)
      AND ($3::text IS NULL OR {place_name_sql("a.jurisdiction_name", "$3::text")})
    ORDER BY a.meeting_date DESC NULLS LAST, a.video_id
"""


#: ``topic_action a``'s action as one of the three votes. Data centers name theirs differently: approved moved it forward;
#: denied, or a moratorium, stopped or limited it.
VOTE_SQL = (
    "CASE a.action WHEN 'approved' THEN 'advanced' WHEN 'denied' THEN 'blocked' WHEN 'moratorium' THEN 'blocked'"
    " ELSE a.action END"
)


@functools.lru_cache(maxsize=256)
def meeting_labels_sql(proposition: str | None, data_centers: bool) -> str:
    """What the shared counts say about given recordings' meetings: $1 = topic id, $2 = recordings; one row per recording
    with ``public_stance`` (against, for, split, silent or null), ``action`` and ``vote``. A card, passage or decision labelled
    from this never says more than the counts do. ``proposition`` is a slug checked against the topic, or None for a topic
    with no reading (no public side)."""
    stance = (
        v4_stance_ctes(TopicSide.public, proposition_literal(proposition), own="own")
        if proposition
        else "v4_stance AS (SELECT NULL::text AS meeting_key, NULL::text AS stance WHERE false)"
    )
    return f"""
    WITH asked AS (
        SELECT v.video_id, coalesce(k.meeting_key, v.video_id) AS meeting_key
        FROM unnest($2::text[]) AS v(video_id)
        LEFT JOIN meeting_source_map k ON k.source_id = v.video_id
    ),
    own AS (
        {OWN_MEETINGS_SQL.format(topic="$1")} AND m.meeting_key IN (SELECT meeting_key FROM asked)
    ),
    {stance},
    {topic_action_ctes(data_centers, own="own")}
    SELECT q.video_id, s.stance AS public_stance, a.action, {VOTE_SQL} AS vote
    FROM asked q
    LEFT JOIN v4_stance s ON s.meeting_key = q.meeting_key
    LEFT JOIN topic_action a ON a.meeting_key = q.meeting_key
"""
