"""Caption facts for a topic story or tile (#1125): ``GET /api/topics/{topic}/caption-facts?state=&city=``.

The web caption picker (``web_app/src/utils/storyCaption.ts``) chooses the strongest statement the record supports for
one topic and one scope (national, state or city). This route only gathers the real counts it chooses from:

- meetings in scope, and meetings per state for the whole country (never narrowed, so a state can be ranked), each state
  with its population when ``jurisdictions`` has it on record;
- per state, the topic's meetings and all recorded meetings in this calendar year and last (#2464,
  ``topic_meeting_year`` over ``recorded_meeting_year``, as ``/api/topics/yoy``), so the caption can say where it is rising;
- for a city scope, meetings per place in that state, so the city can be ranked among its neighbours;
- for data centers, the counted speakers for and against and the recorded votes (``data_center_meeting_position``,
  #1289), with how many meetings were reviewed;
- the AI meeting readings: ``data_center_meeting_lean`` for data centers, ``topic_meeting_lean`` (#1126) for any other
  topic. Every optional read is wrapped on its own: a missing table or column gives null, never a 500, and never a 0
  that would read as "none".

Meeting counts: ``meetings`` is always the count the map shows for the same topic and place, at every level: nation,
state, county and city (AGENTS.md, "Our numbers match", #5103). Data centers read the v4 proposition readings and the same meeting counts as the maps (``topic_meeting_year``,
the figure the story's map title states, #2077), with side and proposition honoured as for any topic; the v1 speaker, vote
and comment fields stay, labelled by ``v1_basis`` (the wider ``data_center_meeting_mention`` set, with its own meeting
count). A data-centers topic with no v4 readings keeps the v1 count and lean. Every other topic reads the browse transcript-count marts, which equal the distinct meetings in
``topic_transcript_link`` for curated topics. Nothing here is estimated. Decision record:
``web_docs/docs/development/story-captions.md``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

import asyncpg
from core_lib.text import normalize_place_name, place_name_sql
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api import topic_readings as readings
from api.routes.search_postgres import get_db_pool
from api.routes.topics import (
    _fetch_topic_places,
    _fetch_topic_state_counts,
    _from_topic_meeting_year,
    _parse_keywords,
    county_geoid_of,
    fetch_county_of,
)
from api.topic_readings import TopicSide

router = APIRouter(prefix="/api/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

DATA_CENTERS_TOPIC_ID = 100001
"""The curated "Data centers" topic (#500): its meetings and readings come from the data-center marts."""

TOPIC_ALIASES: dict[str, str] = {
    # The home strip's Flock card and License plate readers card share one curated topic.
    "flock": "license-plate-readers",
}


class CaptionScope(BaseModel):
    level: str = Field(..., description="national, state, county or city.")
    state_code: str | None = None
    state: str | None = None
    city: str | None = None
    county_geoid: str | None = None
    county: str | None = None


class CaptionStateCount(BaseModel):
    state_code: str
    state: str | None = None
    meetings: int
    population: int | None = Field(None, description="The state's population from jurisdictions; null when not on record.")
    # #2464: the two calendar years behind a "rising fastest" headline (topic_meeting_year over recorded_meeting_year,
    # the /api/topics/yoy sources). Null where the year has no recorded meetings in the state, or the read failed.
    meetings_this_year: int | None = Field(
        None, description="#2464: meetings on the topic in the state in this_year (to date); null when not on record."
    )
    meetings_last_year: int | None = Field(
        None, description="#2464: meetings on the topic in the state in last_year; null when not on record."
    )
    recorded_this_year: int | None = Field(
        None, description="#2464: all recorded meetings in the state in this_year (the share base); null when none."
    )
    recorded_last_year: int | None = Field(
        None, description="#2464: all recorded meetings in the state in last_year (the share base); null when none."
    )


class CaptionPlaceCount(BaseModel):
    name: str
    meetings: int


class CaptionSpeakers(BaseModel):
    for_: int = Field(0, alias="for")
    against: int = 0
    question: int = 0
    neutral: int = 0
    states: int = Field(
        0, description="States in scope with any hand-counted speaker (#1134), so a basis can say where they were counted."
    )
    meetings_reviewed: int = Field(
        0, description="Meetings in scope reviewed by hand (#1289): 0 speakers here means nobody spoke in these meetings."
    )

    model_config = {"populate_by_name": True}


class CaptionVotes(BaseModel):
    """Recorded votes in scope (#1289), so the stance headline is checked against what officials voted."""

    decisions: int = Field(0, description="Decisions with a recorded tally in scope.")
    for_: int = Field(0, alias="for", description="Votes for, summed over those decisions.")
    against: int = Field(0, description="Votes against, summed over those decisions.")
    decisions_for: int | None = Field(
        None,
        description="#1290: decisions whose vote went for the data center (with these, decisions / for / against are read "
        "from data_center_decision too) (data_center_decision.vote_side); null when "
        "that column or table isn't in this database.",
    )
    decisions_against: int | None = Field(
        None, description="#1290: decisions whose vote went against it (vote_side); null when not available."
    )

    model_config = {"populate_by_name": True}


class CaptionComments(BaseModel):
    """Public comments on a data center item in scope, all years: segmented from our own YouTube captions (#1290,
    ``data_center_comment``) plus Open Publica's public comments (#2980, ``data_center_openpublica_comment``; a meeting
    in both is counted once, as YouTube). They never set a stance; they say people spoke where no side was counted."""

    comments: int = Field(0, description="Public comments on a data center item, both sources together.")
    governments: int = Field(0, description="Local governments those comments were made at.")
    youtube: int = Field(0, description="#2980: of `comments`, those segmented from our YouTube captions.")
    openpublica: int | None = Field(
        None, description="#2980: of `comments`, those from Open Publica; null where that table isn't in this database."
    )


class CaptionClassifierSpeakers(BaseModel):
    """#1391: public speakers in scope whose OWN words on the topic a classifier (TypeSafe Jev) read with confidence
    (``meeting_speaker_topic_side``, side_confidence at or above its floor; low-confidence readings are never served).
    A separate, labelled source: never added to the hand-counted ``speakers``."""

    source: str = Field("speakers' own words, classifier", description="The label the page shows for this source.")
    for_: int = Field(0, alias="for")
    against: int = 0
    concerns_only: int = Field(0, description="Raised concerns or asked questions without taking a side.")
    no_position: int = Field(0, description="Spoke on the topic but took no side and raised no concern.")
    meetings: int = Field(0, description="Distinct meetings those speakers spoke at.")

    model_config = {"populate_by_name": True}


class CaptionV1Basis(BaseModel):
    """#2077: data centers only. The counted speakers, recorded votes, comments and classifier speakers still come from the
    data-center marts (``data_center_meeting_mention`` / ``_position`` / ``_decision`` / ``_comment``), which cover a wider set
    of meetings than the topic's readings (every meeting whose records mention data centers, not only those read for a
    proposition). ``meetings`` is that set's size in scope, so a page can say which set those figures count and never put one
    under a headline about the other. Null for every other topic."""

    source: str = Field(
        "meetings whose records mention data centers",
        description="Which set ``speakers``, ``votes``, ``caption_comments`` and ``classifier_speakers`` count.",
    )
    meetings: int | None = Field(None, description="Distinct meetings in that set, in scope; null when it could not be read.")
    covers: list[str] = Field(
        default_factory=lambda: ["speakers", "votes", "caption_comments", "classifier_speakers"],
        description="The response fields that count this set rather than the topic's readings.",
    )


class CaptionWiderLean(BaseModel):
    """One broader scope's AI reading (#1182), so a place too thin for its own reading can name the scope the map colours."""

    level: str = Field(..., description="state or national.")
    state_code: str | None = None
    state: str | None = None
    lean_meetings: int
    public_against_meetings: int
    public_against_states: int
    public_for_meetings: int = 0
    public_split_meetings: int = 0
    public_silent_meetings: int = 0
    disagreement_meetings: int
    votes: CaptionVotes | None = Field(
        None,
        description="#1807: this scope's recorded votes, the same meaning and query as the top-level votes, so a place "
        "shown this scope's title can run the same check against the record. Null when not read or no meeting reviewed.",
    )


class TopicCaptionFacts(BaseModel):
    topic: str = Field(..., description="The topic's query slug.")
    topic_id: int
    scope: CaptionScope
    meetings: int | None = Field(None, description="Distinct meetings in scope; null when the count could not be read.")
    meetings_listed: bool = Field(
        False,
        description=(
            "#1292: true when `meetings` is the nation's or a state's sum of topic_meeting_year, so "
            "GET /api/topics/{topic}/counted-meetings lists exactly those meetings. False under a city, for data "
            "centers without v4 readings, and when the count fell back to another source."
        ),
    )
    phrases: list[str] | None = Field(
        None,
        description=(
            "#1776: the phrases a meeting's transcript must use to count for the topic (civicsearch_topic.keyword_stats, "
            "one hit links it). Curated topics only, data centers excepted (they count data_center_meeting_mention); "
            "null otherwise."
        ),
    )
    states: list[CaptionStateCount] = Field(
        default_factory=list, description="Meetings per state for the whole country, largest first (never narrowed)."
    )
    top_state: str | None = Field(None, description="The state code with the most meetings nationally.")
    this_year: str | None = Field(
        None, description="#2464: the calendar year (as a string) the states' *_this_year counts are for; null when unread."
    )
    last_year: str | None = Field(
        None, description="#2464: the calendar year (as a string) the states' *_last_year counts are for; null when unread."
    )
    ratio_to_next: float | None = Field(
        None, description="The top state's meetings over the second state's; null with fewer than two states."
    )
    place: str | None = Field(None, description="City scope: the place name the city matched.")
    places: list[CaptionPlaceCount] | None = Field(
        None, description="City scope: meetings per place in the state, largest first; null otherwise."
    )
    speakers: CaptionSpeakers | None = Field(
        None, description="Counted speakers in scope (data centers only); null when not on record."
    )
    votes: CaptionVotes | None = Field(
        None, description="Recorded votes in scope (data centers only, #1289); null when no meeting in scope was reviewed."
    )
    caption_comments: CaptionComments | None = Field(
        None, description="#1290, #2980: public comments in our meeting records in scope (YouTube captions and Open Publica; data centers only); null when not available."
    )
    classifier_speakers: CaptionClassifierSpeakers | None = Field(
        None, description="#1391: speakers' own words read by a classifier, in scope; null when not available or none read."
    )
    lean_meetings: int | None = Field(None, description="Meetings in scope with an AI reading (Jev); null when none loaded.")
    public_against_meetings: int | None = Field(
        None, description="AI reading: meetings where the public mostly opposed. Null when not loaded."
    )
    public_against_states: int | None = Field(
        None, description="AI reading: states with at least one public-against meeting in scope (#1134). Null when not loaded."
    )
    public_for_meetings: int | None = Field(
        None, description="AI reading: meetings where the public mostly supported (P >= 0.7). Null when not loaded."
    )
    public_split_meetings: int | None = Field(
        None,
        description=(
            "AI reading (#1200): meetings where the public spoke but was split, or the reading was not sure which way "
            "(mixed, or a lean under P 0.7). Null when not loaded."
        ),
    )
    public_silent_meetings: int | None = Field(
        None, description="AI reading (#1200): meetings read where the public didn't speak on the topic. Null when not loaded."
    )
    disagreement_meetings: int | None = Field(
        None, description="AI reading: meetings where officials sided against the public. Null when not loaded."
    )
    disagreement_states: int | None = Field(None, description="States with at least one disagreement meeting in scope.")
    official_against_meetings: int | None = Field(
        None, description="#1330 reading: meetings where officials mostly opposed (P >= 0.7). Null when not loaded."
    )
    official_for_meetings: int | None = Field(
        None, description="#1330 reading: meetings where officials mostly supported (P >= 0.7). Null when not loaded."
    )
    official_divided_meetings: int | None = Field(
        None, description="#1330 reading: meetings where officials were divided or mixed, or leaned under P 0.7."
    )
    position_meetings: int | None = Field(
        None,
        description="#1330: meetings with any recorded position, public (against, for or split) or official. Null when "
        "not loaded.",
    )
    both_position_meetings: int | None = Field(
        None, description="#1330: meetings where both the public and officials took a position. Null when not loaded."
    )
    v1_basis: CaptionV1Basis | None = Field(
        None,
        description="#2077: data centers only. Names the wider data-center mention set the speaker, vote, comment and "
        "classifier fields count (they are not the topic's readings); null for other topics.",
    )
    reading: Literal["v1", "v4"] = Field(
        "v1", description="#2016: which reading the lean fields come from (v4 = proposition readings, see side/proposition)."
    )
    side: TopicSide = Field(TopicSide.public, description="#2016: whose position the public_* counts are (v4 only).")
    proposition: str | None = Field(None, description="#2016: the one proposition the v4 counts are read on (full slug).")
    default_reason: str | None = Field(None, description="#2101: 'most_coloured' | 'most_contested' | 'fallback_p1' | 'explicit' | 'unavailable'; null for v1.")
    contested: bool = Field(False, description="#2101: true when the default is a contested proposition in this scope.")
    contested_counts: dict[str, int] | None = Field(None, description="#2101/#2123: the pick's {for, against}, in count_unit.")
    count_unit: str | None = Field(None, description="#2123: 'areas' (states or places leaning each way) or 'meetings'.")
    wider: list[CaptionWiderLean] | None = Field(
        None,
        description=(
            "AI readings for the broader scopes (#1182): city scope [state, national], state scope [national], national "
            "null. A scope with no reading loaded is left out."
        ),
    )


RESOLVE_SQL = (
    "SELECT t.topic_id, t.query_id, t.keyword_stats, t.source FROM civicsearch_topic t "
    "WHERE t.query_id = $1 OR t.topic_id::text = $1 ORDER BY t.topic_id LIMIT 1"
)

STATE_POP_SQL = (
    "SELECT j.state_code, max(j.state_name) AS state, max(j.population)::bigint AS population "
    "FROM jurisdictions j WHERE j.jurisdiction_type = 'state' AND j.state_code IS NOT NULL GROUP BY j.state_code"
)

# #2464: per state, the topic's meetings and all recorded meetings in this calendar year and last, for the "rising
# fastest" headline. Same sources and dating as /api/topics/yoy (topic_meeting_year over recorded_meeting_year, #1361):
# both leave out undated and future-dated meetings. One grouped statement; a state with no recorded meetings in either
# year has no row.
STATE_YEARS_SQL = (
    "WITH t AS ("
    " SELECT m.state_code,"
    " sum(m.meetings) FILTER (WHERE m.meeting_year = $2)::int AS meetings_this_year,"
    " sum(m.meetings) FILTER (WHERE m.meeting_year = $3)::int AS meetings_last_year"
    " FROM topic_meeting_year m"
    " WHERE m.topic_id = $1 AND m.meeting_year IN ($2, $3) AND m.state_code IS NOT NULL"
    " GROUP BY m.state_code"
    "), r AS ("
    " SELECT r.state_code,"
    " sum(r.recorded_meetings) FILTER (WHERE r.meeting_year = $2)::int AS recorded_this_year,"
    " sum(r.recorded_meetings) FILTER (WHERE r.meeting_year = $3)::int AS recorded_last_year"
    " FROM recorded_meeting_year r"
    " WHERE r.meeting_year IN ($2, $3) AND r.state_code IS NOT NULL"
    " GROUP BY r.state_code"
    ") "
    "SELECT r.state_code, t.meetings_this_year, t.meetings_last_year, r.recorded_this_year, r.recorded_last_year "
    "FROM r LEFT JOIN t ON t.state_code = r.state_code"
)


def state_year_counts(rows: list[Any] | None) -> dict[str, dict[str, int | None]]:
    """Per state code, the four #2464 year counts. A year with no recorded meetings in the state is null on both sides
    (not on record); with recorded meetings, a topic count that isn't there is a real 0. A topic count above the
    recorded count is a broken join, never a share to show: that year is null too."""
    out: dict[str, dict[str, int | None]] = {}
    for row in rows or []:
        r = dict(row)
        code = r.get("state_code")
        if not code:
            continue
        counts: dict[str, int | None] = {}
        for y in ("this_year", "last_year"):
            rec = r.get(f"recorded_{y}")
            rec_n = int(rec) if rec is not None and int(rec) > 0 else None
            m_n = int(r.get(f"meetings_{y}") or 0) if rec_n is not None else None
            if rec_n is not None and m_n is not None and m_n > rec_n:
                rec_n, m_n = None, None
            counts[f"meetings_{y}"] = m_n
            counts[f"recorded_{y}"] = rec_n
        out[str(code)] = counts
    return out


# --- data centers: the Data Center Story's own meeting marts ---------------------------------------------------------
DC_NATIONAL_SQL = "SELECT count(DISTINCT m.video_id)::int AS n FROM data_center_meeting_mention m"
DC_STATES_SQL = (
    "SELECT m.state_code, max(m.state) AS state, count(DISTINCT m.video_id)::int AS meetings "
    "FROM data_center_meeting_mention m WHERE m.state_code IS NOT NULL "
    "GROUP BY m.state_code ORDER BY meetings DESC, m.state_code"
)
DC_PLACES_SQL = (
    "SELECT m.jurisdiction_name AS name, count(DISTINCT m.video_id)::int AS meetings "
    "FROM data_center_meeting_mention m WHERE m.state_code = $1 AND m.jurisdiction_name IS NOT NULL "
    "GROUP BY m.jurisdiction_name ORDER BY meetings DESC, m.jurisdiction_name"
)
DC_CITY_SQL = (
    "SELECT count(DISTINCT m.video_id)::int AS n FROM data_center_meeting_mention m "
    "WHERE m.state_code = $1 AND " + place_name_sql("m.jurisdiction_name", "$2")
)
DC_COUNTY_SQL = (
    "SELECT count(DISTINCT m.video_id)::int AS n FROM data_center_meeting_mention m "
    "WHERE m.state_code = $1 AND m.jurisdiction_id IN ("
    "SELECT jurisdiction_id FROM jurisdiction_county WHERE county_geoid = $2)"
)

COUNTY_NAME_SQL = (
    "SELECT coalesce(j.display_name, j.name) AS county FROM jurisdictions j "
    "WHERE j.jurisdiction_type = 'county' AND j.geoid = $1 LIMIT 1"
)

# --- every other topic: the browse transcript-count marts -----------------------------------------------------------
TOPIC_NATIONAL_SQL = (
    "SELECT n.transcript_count::int AS n FROM browse_transcript_count n "
    "WHERE n.entity_type = 'topic' AND n.entity_id = $1"
)
TOPIC_STATES_SQL = (
    "SELECT s.state_code, NULL::text AS state, s.transcript_count::int AS meetings "
    "FROM browse_entity_state_transcript_count s "
    "WHERE s.entity_type = 'topic' AND s.entity_id = $1 AND s.state_code IS NOT NULL AND s.transcript_count > 0 "
    "ORDER BY meetings DESC, s.state_code"
)
TOPIC_PLACES_SQL = (
    "SELECT p.jurisdiction_name AS name, max(p.transcript_count)::int AS meetings "
    "FROM browse_entity_place_transcript_count p "
    "WHERE p.entity_type = 'topic' AND p.entity_id = $1 AND p.state_code = $2 AND p.jurisdiction_name IS NOT NULL "
    "GROUP BY p.jurisdiction_name ORDER BY meetings DESC, p.jurisdiction_name"
)

SPEAKERS_SQL = (
    "SELECT coalesce(sum(p.speakers_for), 0)::int AS for_, coalesce(sum(p.speakers_against), 0)::int AS against, "
    "coalesce(sum(p.speakers_question), 0)::int AS question, coalesce(sum(p.speakers_neutral), 0)::int AS neutral, "
    "count(*)::int AS meetings_reviewed, "
    "count(DISTINCT p.state_code) FILTER (WHERE p.speakers_for + p.speakers_against + p.speakers_question "
    "+ p.speakers_neutral > 0)::int AS states, "
    "coalesce(sum(p.decisions_with_tally), 0)::int AS decisions_with_tally, "
    "coalesce(sum(p.votes_for), 0)::int AS votes_for, coalesce(sum(p.votes_against), 0)::int AS votes_against "
    "FROM data_center_meeting_position p "
    "WHERE ($1::text IS NULL OR p.state_code = $1::text) AND ($2::text IS NULL OR " + place_name_sql("p.jurisdiction_name", "$2::text") + ")"
)


# #1290: which way each tallied vote went (data_center_decision.vote_side, dbt), read defensively so a serving copy
# without the column still answers (has_side false: sides null).
VOTE_SIDES_SQL = (
    "SELECT count(*)::int AS decisions_tallied, sum(d.votes_for)::int AS yes_votes, sum(d.votes_against)::int AS no_votes, "
    "count(*) FILTER (WHERE to_jsonb(d) ->> 'vote_side' = 'for')::int AS decisions_for, "
    "count(*) FILTER (WHERE to_jsonb(d) ->> 'vote_side' = 'against')::int AS decisions_against, "
    "coalesce(bool_or(to_jsonb(d) ? 'vote_side'), false) AS has_side "
    "FROM data_center_decision d WHERE d.votes_for IS NOT NULL AND d.votes_against IS NOT NULL "
    "AND ($1::text IS NULL OR d.state_code = $1::text) AND ($2::text IS NULL OR " + place_name_sql("d.jurisdiction_name", "$2::text") + ")"
)
CAPTION_COMMENTS_SQL = (
    "SELECT count(*)::int AS comments, count(DISTINCT c.jurisdiction_id)::int AS governments, count(*)::int AS youtube "
    "FROM data_center_comment c "
    "WHERE ($1::text IS NULL OR c.state_code = $1::text) AND ($2::text IS NULL OR " + place_name_sql("c.jurisdiction_name", "$2::text") + ")"
)
# #2980: both sources. Open Publica's table is local only, so this falls back to CAPTION_COMMENTS_SQL where it's absent.
CAPTION_COMMENTS_BOTH_SQL = (
    "SELECT count(*)::int AS comments, count(DISTINCT c.jurisdiction_id)::int AS governments, "
    "count(*) FILTER (WHERE c.src = 'youtube')::int AS youtube, count(*) FILTER (WHERE c.src = 'openpublica')::int AS openpublica "
    "FROM (SELECT y.jurisdiction_id::text AS jurisdiction_id, y.state_code, y.jurisdiction_name, 'youtube' AS src "
    "FROM data_center_comment y UNION ALL "
    "SELECT o.jurisdiction_id::text, o.state_code, o.jurisdiction_name, 'openpublica' FROM data_center_openpublica_comment o) c "
    "WHERE ($1::text IS NULL OR c.state_code = $1::text) AND ($2::text IS NULL OR " + place_name_sql("c.jurisdiction_name", "$2::text") + ")"
)

CLASSIFIER_SPEAKERS_SQL = (
    "SELECT count(*) FILTER (WHERE s.side = 'for')::int AS for_, count(*) FILTER (WHERE s.side = 'against')::int AS against, "
    "count(*) FILTER (WHERE s.side = 'concerns_only')::int AS concerns_only, "
    "count(*) FILTER (WHERE s.side = 'no_position')::int AS no_position, count(DISTINCT s.video_id)::int AS meetings "
    "FROM meeting_speaker_topic_side s WHERE s.topic_id = $1::int AND s.side <> 'not_sure' "
    "AND ($2::text IS NULL OR s.state_code = $2::text) AND ($3::text IS NULL OR " + place_name_sql("s.jurisdiction_name", "$3::text") + ")"
)


def classifier_speakers(rows: list[Any] | None) -> CaptionClassifierSpeakers | None:
    """The classifier speaker counts, or None when the mart isn't there or no speaker in scope was read."""
    if not rows:
        return None
    r = dict(rows[0])
    c = CaptionClassifierSpeakers(
        for_=int(r.get("for_") or 0), against=int(r.get("against") or 0),
        concerns_only=int(r.get("concerns_only") or 0), no_position=int(r.get("no_position") or 0),
        meetings=int(r.get("meetings") or 0),
    )
    return c if (c.for_ + c.against + c.concerns_only + c.no_position) > 0 else None


def vote_sides(rows: list[Any] | None, decisions: int) -> tuple[int | None, int | None]:
    """(for, against) decisions by vote_side; (None, None) when the read failed or the column isn't there (unless there
    is no tallied decision at all, which is a real 0 each)."""
    if rows is None:
        return None, None
    r = dict(rows[0]) if rows else {}
    if not r.get("has_side"):
        return (0, 0) if decisions == 0 else (None, None)
    return int(r.get("decisions_for") or 0), int(r.get("decisions_against") or 0)


# The four positions of one meeting's AI reading (#1200), the same for both lean marts (their ``public_lean`` labels
# differ only in spelling): against = ``public_against`` (mostly opposed, P >= 0.7); for = mostly supportive, P >= 0.7;
# silent = the public didn't speak on the topic; split = mixed, or a for/against lean under P 0.7. A label outside the
# question's choices (an older or broken writer, #1201) is in none of the four: never shown as a position.
PUBLIC_FOR_SQL = (
    "l.public_lean IN ('mostly_supportive', 'mostly_supported') AND coalesce(l.public_lean_p, 0) >= 0.7"
)
PUBLIC_SILENT_SQL = "l.public_lean IN ('did_not_speak', 'no_public_comment_on_data_center')"
PUBLIC_SPLIT_SQL = (
    "(l.public_lean = 'mixed' OR (l.public_lean IN ('mostly_opposed', 'mostly_supportive', 'mostly_supported') "
    "AND coalesce(l.public_lean_p, 0) < 0.7))"
)


# #1330: officials' position in the same reading (``official_lean`` / ``official_lean_p``), on the same P >= 0.7 rule as the
# public's. against = mostly opposed; for = mostly supportive; divided = divided or mixed, or a lean under P 0.7. "No
# official position", "no opinion" and "did not speak" are no position. A meeting has a position when the public took one
# (against, for or split) or the officials did.
OFFICIAL_AGAINST_SQL = "l.official_lean = 'mostly_opposed' AND coalesce(l.official_lean_p, 0) >= 0.7"
OFFICIAL_FOR_SQL = (
    "l.official_lean IN ('mostly_supportive', 'mostly_supported') AND coalesce(l.official_lean_p, 0) >= 0.7"
)
OFFICIAL_DIVIDED_SQL = (
    "(l.official_lean IN ('divided', 'mixed') OR (l.official_lean IN ('mostly_opposed', 'mostly_supportive', "
    "'mostly_supported') AND coalesce(l.official_lean_p, 0) < 0.7))"
)
OFFICIAL_ANY_SQL = f"(({OFFICIAL_AGAINST_SQL}) OR ({OFFICIAL_FOR_SQL}) OR {OFFICIAL_DIVIDED_SQL})"
PUBLIC_ANY_SQL = f"(l.public_against OR ({PUBLIC_FOR_SQL}) OR {PUBLIC_SPLIT_SQL})"
PUBLIC_STANCE_SQL = (
    f"CASE WHEN l.public_against THEN 'against' WHEN {PUBLIC_FOR_SQL} THEN 'for' "
    f"WHEN {PUBLIC_SPLIT_SQL} THEN 'split' WHEN {PUBLIC_SILENT_SQL} THEN 'silent' END"
)
"""One meeting's public position as a single label (against, for, split, silent; NULL for a label outside the question's
choices), built from the same four fragments the caption-facts counts use. ``/outcomes`` reads this so the two cannot
count the public's lean two ways (#1705)."""


LEAN_COUNTED_SQL = "NOT coalesce(l.excluded_no_item, false)"
"""#1717: a keyword false hit (``excluded_no_item``: the reading found no item on the topic, #1136) is never counted as a
meeting read or as a position. ``caption-facts`` (``build_lean_sql``), the public step of ``/outcomes`` and the meeting
list (``LEAN_NOT_EXCLUDED_SQL``, api/routes/data_centers.py) all leave those meetings out, so their counts agree."""


def split_count(row: dict[str, Any]) -> int:
    """Meetings read as split (counted in SQL; 0 when absent)."""
    return int(row.get("public_split_meetings") or 0)


def build_lean_sql(
    topic_id: int, state_code: str | None, city_like: str | None, county_geoid: str | None = None
) -> tuple[str, list[Any]]:
    """AI-reading counts in scope. Data centers read ``data_center_meeting_lean``; other topics ``topic_meeting_lean``
    (#1126, one row per meeting x topic). Both carry ``public_lean`` and ``public_lean_p``, which the for and silent
    counts read (#1200)."""
    params: list[Any] = []
    # #1772: only meetings in a state, as on the maps, so the nation's counts are the states' sum.
    # #1717: keyword false hits are not meetings read, and carry no position.
    where: list[str] = ["l.state_code IS NOT NULL", LEAN_COUNTED_SQL]
    if topic_id == DATA_CENTERS_TOPIC_ID:
        table = "data_center_meeting_lean"
    else:
        table = "topic_meeting_lean"
        params.append(topic_id)
        where.append(f"l.topic_id = ${len(params)}")
    if state_code:
        params.append(state_code)
        where.append(f"l.state_code = ${len(params)}")
    if county_geoid:
        params.append(county_geoid)
        where.append(
            f"l.jurisdiction_id IN (SELECT jurisdiction_id FROM jurisdiction_county WHERE county_geoid = ${len(params)})"
        )
    elif city_like:
        params.append(city_like)
        where.append(place_name_sql("l.jurisdiction_name", f"${len(params)}"))
    sql = (
        "SELECT count(*)::int AS lean_meetings, "
        "count(*) FILTER (WHERE l.public_against)::int AS public_against_meetings, "
        "count(DISTINCT l.state_code) FILTER (WHERE l.public_against)::int AS public_against_states, "
        f"count(*) FILTER (WHERE {PUBLIC_FOR_SQL})::int AS public_for_meetings, "
        f"count(*) FILTER (WHERE {PUBLIC_SILENT_SQL})::int AS public_silent_meetings, "
        f"count(*) FILTER (WHERE {PUBLIC_SPLIT_SQL})::int AS public_split_meetings, "
        "count(*) FILTER (WHERE l.officials_sided_against_public)::int AS disagreement_meetings, "
        "count(DISTINCT l.state_code) FILTER (WHERE l.officials_sided_against_public)::int AS disagreement_states, "
        f"count(*) FILTER (WHERE {OFFICIAL_AGAINST_SQL})::int AS official_against_meetings, "
        f"count(*) FILTER (WHERE {OFFICIAL_FOR_SQL})::int AS official_for_meetings, "
        f"count(*) FILTER (WHERE {OFFICIAL_DIVIDED_SQL})::int AS official_divided_meetings, "
        f"count(*) FILTER (WHERE {PUBLIC_ANY_SQL} OR {OFFICIAL_ANY_SQL})::int AS position_meetings, "
        f"count(*) FILTER (WHERE {PUBLIC_ANY_SQL} AND {OFFICIAL_ANY_SQL})::int AS both_position_meetings "
        f"FROM {table} l WHERE {' AND '.join(where) or 'TRUE'}"
    )
    return sql, params


def build_v4_lean_sql(
    topic_id: int,
    state_code: str | None,
    city_like: str | None,
    side: TopicSide,
    proposition: str,
    county_geoid: str | None = None,
) -> tuple[str, list[Any]]:
    """The same counts as ``build_lean_sql`` (same column names) from the v4 proposition readings (#2016), per meeting
    for ONE proposition. ``public_*`` are the chosen side's stance (public, council or all, api/topic_readings.py);
    ``official_*`` are the officials axis; a disagreement is a meeting where the public and officials each took a side
    and differ. Only meetings in a state, as on the maps."""
    params: list[Any] = [topic_id, proposition]
    where = ["s.state_code IS NOT NULL"]
    if state_code:
        params.append(state_code)
        where.append(f"s.state_code = ${len(params)}")
    if county_geoid:
        params.append(county_geoid)
        where.append(
            f"s.jurisdiction_id IN (SELECT jurisdiction_id FROM jurisdiction_county WHERE county_geoid = ${len(params)})"
        )
    elif city_like:
        params.append(city_like)
        where.append(place_name_sql("s.jurisdiction_name", f"${len(params)}"))
    st = readings.SIDE_STANCE_COLUMN[side]
    taken = "('for', 'against', 'split')"
    sided = "('for', 'against')"
    disagree = f"s.pub IN {sided} AND s.cou IN {sided} AND s.pub <> s.cou"
    sql = (
        f"WITH {readings.v4_stance_ctes(TopicSide.all, '$2')} "
        f"SELECT count(*) FILTER (WHERE {st} IS NOT NULL)::int AS lean_meetings, "
        f"count(*) FILTER (WHERE {st} = 'against')::int AS public_against_meetings, "
        f"count(DISTINCT s.state_code) FILTER (WHERE {st} = 'against')::int AS public_against_states, "
        f"count(*) FILTER (WHERE {st} = 'for')::int AS public_for_meetings, "
        f"count(*) FILTER (WHERE {st} = 'silent')::int AS public_silent_meetings, "
        f"count(*) FILTER (WHERE {st} = 'split')::int AS public_split_meetings, "
        f"count(*) FILTER (WHERE {disagree})::int AS disagreement_meetings, "
        f"count(DISTINCT s.state_code) FILTER (WHERE {disagree})::int AS disagreement_states, "
        "count(*) FILTER (WHERE s.cou = 'against')::int AS official_against_meetings, "
        "count(*) FILTER (WHERE s.cou = 'for')::int AS official_for_meetings, "
        "count(*) FILTER (WHERE s.cou = 'split')::int AS official_divided_meetings, "
        f"count(*) FILTER (WHERE {st} IN {taken} OR s.cou IN {taken})::int AS position_meetings, "
        f"count(*) FILTER (WHERE {st} IN {taken} AND s.cou IN {taken})::int AS both_position_meetings "
        f"FROM v4_stance s WHERE {' AND '.join(where)}"
    )
    return sql, params


async def _optional(conn: Any, what: str, sql: str, *params: Any) -> list[Any] | None:
    """Rows, or None when the relation or a column isn't in this database (logged, never raised)."""
    try:
        return list(await conn.fetch(sql, *params))
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("caption-facts: {} unavailable ({}); null", what, e)
        return None


def wider_scopes(state_code: str | None, city_like: str | None) -> list[tuple[str, str | None]]:
    """The broader scopes to read for a fallback, nearest first: (level, state_code)."""
    if not state_code:
        return []
    out: list[tuple[str, str | None]] = []
    if city_like:
        out.append(("state", state_code))
    out.append(("national", None))
    return out


def build_votes(speaker_rows: list[Any] | None, side_rows: list[Any] | None) -> CaptionVotes | None:
    """Recorded votes from the speaker-count and vote-side rows (#1289, #1290); None when no meeting was reviewed."""
    if not speaker_rows:
        return None
    r = dict(speaker_rows[0])
    if int(r.get("meetings_reviewed") or 0) <= 0:
        return None
    n_dec = int(r.get("decisions_with_tally") or 0)
    yes, no = int(r.get("votes_for") or 0), int(r.get("votes_against") or 0)
    d_for, d_against = vote_sides(side_rows, n_dec)
    if d_for is not None and side_rows:
        # #1290: with the sides, every vote count comes from data_center_decision (the preferred analysis), so
        # "N decisions" and "k of N went for" never count from two marts.
        sr = dict(side_rows[0])
        n_dec = int(sr.get("decisions_tallied") or 0)
        yes, no = int(sr.get("yes_votes") or 0), int(sr.get("no_votes") or 0)
    return CaptionVotes(decisions=n_dec, for_=yes, against=no, decisions_for=d_for, decisions_against=d_against)


def wider_lean(
    level: str, state_code: str | None, state: str | None, row: Any, votes: CaptionVotes | None = None
) -> CaptionWiderLean | None:
    """A broader scope's reading from one lean-count row, or None when no meeting there has a reading."""
    if not row:
        return None
    r = dict(row)
    if int(r.get("lean_meetings") or 0) <= 0:
        return None
    return CaptionWiderLean(
        level=level,
        state_code=state_code,
        state=state,
        lean_meetings=int(r["lean_meetings"]),
        public_against_meetings=int(r.get("public_against_meetings") or 0),
        public_against_states=int(r.get("public_against_states") or 0),
        public_for_meetings=int(r.get("public_for_meetings") or 0),
        public_split_meetings=split_count(r),
        public_silent_meetings=int(r.get("public_silent_meetings") or 0),
        disagreement_meetings=int(r.get("disagreement_meetings") or 0),
        votes=votes,
    )


def pick_place(places: list[CaptionPlaceCount], city: str) -> CaptionPlaceCount | None:
    """The place a city names: an exact (case-insensitive) name first, else the busiest name containing it."""
    c = city.lower()
    exact = [p for p in places if p.name.lower() == c]
    if exact:
        return exact[0]
    loose = [p for p in places if c in p.name.lower()]
    return loose[0] if loose else None


class HeatYear(BaseModel):
    year: str = Field(..., description="Calendar year, as a string.")
    mean: float = Field(..., description="Mean heat (1-5) over the year's rated speakers.")
    speakers_rated: int
    share_heated: float | None = Field(None, description="Share (0-1) of rated speakers with heat 4 or 5.")
    speakers_heated: int | None = Field(None, description="Rated speakers with heat 4 or 5.")


class TopicHeatByYear(BaseModel):
    """#1418: per-year speaker heat for a topic and scope. Years below the minimum rated speakers are omitted."""

    topic: str
    scope: CaptionScope
    years: list[HeatYear] = Field(default_factory=list)


class TopicTopConcern(BaseModel):
    """#1418: the most-cited concern in the opposing (or, failing that, heated) speaker turns; null fields mean none."""

    topic: str
    scope: CaptionScope
    label: str | None = None
    count: int | None = Field(None, description="Turns that raise the concern.")
    of: int | None = Field(None, description="Opposing or heated turns read.")
    basis: str | None = Field(None, description="opposing or heated.")
    share: float | None = None


HEAT_BY_YEAR_SQL = (
    "WITH m AS (SELECT * FROM topic_heat_year WHERE topic_id = $1 AND scope_level = $2 "
    "AND ($2 = 'national' OR state_code = $3) AND ($2 <> 'city' OR lower(city) = lower($4))), "
    "best AS (SELECT scope_key FROM m GROUP BY scope_key ORDER BY sum(speakers_rated) DESC, scope_key LIMIT 1) "
    "SELECT year, mean_heat, speakers_rated, share_heated, speakers_heated FROM m "
    "WHERE scope_key = (SELECT scope_key FROM best) ORDER BY year"
)

TOP_CONCERN_SQL = (
    "WITH m AS (SELECT * FROM topic_top_concern WHERE topic_id = $1 AND scope_level = $2 "
    "AND ($2 = 'national' OR state_code = $3) AND ($2 <> 'city' OR lower(city) = lower($4))) "
    "SELECT concern_label, turns_with_concern, turns_read, basis, share FROM m "
    "ORDER BY (basis = 'opposing') DESC, turns_read DESC, scope_key LIMIT 1"
)


def _scope(state: str | None, city: str | None) -> tuple[CaptionScope, str | None, str | None]:
    """(scope, state_code, city) with city honoured only alongside a state."""
    state_code = state.strip().upper() if state and state.strip() else None
    city_clean = city.strip() if city and city.strip() and state_code else None
    level = "city" if city_clean else "state" if state_code else "national"
    return CaptionScope(level=level, state_code=state_code, city=city_clean), state_code, city_clean


async def _resolve_topic_id(conn: Any, topic: str) -> tuple[int, str]:
    slug = TOPIC_ALIASES.get(topic.strip().lower(), topic.strip().lower())
    found = await conn.fetch(RESOLVE_SQL, slug)
    if not found:
        raise HTTPException(status_code=404, detail="No such topic.")
    return int(found[0]["topic_id"]), slug


@router.get("/{topic}/heat-by-year", response_model=TopicHeatByYear)
async def topic_heat_by_year(
    topic: str = Path(..., description="Topic query slug or topic id."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    city: str | None = Query(None, description="Optional city (with a state)."),
) -> TopicHeatByYear:
    """Mean speaker heat per calendar year for the scope (#1418). A year under the minimum rated speakers is left out;
    an unavailable mart gives no years, never a zero."""
    scope, state_code, city_clean = _scope(state, city)
    with tracer.start_as_current_span("topics.heat-by-year"):
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                topic_id, slug = await _resolve_topic_id(conn, topic)
                rows = await _optional(conn, "topic_heat_year", HEAT_BY_YEAR_SQL, topic_id, scope.level, state_code, city_clean)
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("heat-by-year failed")
            raise HTTPException(status_code=503, detail="Heat by year is unavailable right now.") from exc
    years = [
        HeatYear(
            year=str(int(r["year"])),
            mean=float(r["mean_heat"]),
            speakers_rated=int(r["speakers_rated"]),
            share_heated=float(r["share_heated"]) if r["share_heated"] is not None else None,
            speakers_heated=int(r["speakers_heated"]) if r["speakers_heated"] is not None else None,
        )
        for r in (rows or [])
    ]
    return TopicHeatByYear(topic=slug, scope=scope, years=years)


@router.get("/{topic}/top-concern", response_model=TopicTopConcern)
async def topic_top_concern(
    topic: str = Path(..., description="Topic query slug or topic id."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    city: str | None = Query(None, description="Optional city (with a state)."),
) -> TopicTopConcern:
    """The most-cited concern in the opposing (else heated) speaker turns for the scope (#1418); null when fewer than the
    minimum turns were read or the topic has no concern list."""
    scope, state_code, city_clean = _scope(state, city)
    with tracer.start_as_current_span("topics.top-concern"):
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                topic_id, slug = await _resolve_topic_id(conn, topic)
                rows = await _optional(conn, "topic_top_concern", TOP_CONCERN_SQL, topic_id, scope.level, state_code, city_clean)
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("top-concern failed")
            raise HTTPException(status_code=503, detail="The top concern is unavailable right now.") from exc
    if not rows:
        return TopicTopConcern(topic=slug, scope=scope)
    r = dict(rows[0])
    return TopicTopConcern(
        topic=slug, scope=scope, label=r["concern_label"], count=int(r["turns_with_concern"]),
        of=int(r["turns_read"]), basis=r["basis"], share=float(r["share"]),
    )


def meetings_listed(place: str | None, meetings: int | None, map_count: bool, state_rows: list[Any]) -> bool:
    """#1292: whether ``meetings`` is ``sum(topic_meeting_year.meetings)`` for the nation or a state, the count
    ``/counted-meetings`` lists. Not under a city or county (it lists whole states), not for data centers without v4 readings (the
    mention set), and not when ``_fetch_topic_state_counts`` fell back to the transcript links or the browse marts."""
    if place or meetings is None or not map_count or not state_rows:
        return False
    return _from_topic_meeting_year(state_rows[0])


@router.get("/{topic}/caption-facts", response_model=TopicCaptionFacts, response_model_by_alias=True)
async def topic_caption_facts(
    topic: str = Path(..., description="Topic query slug (e.g. short-term-rentals) or topic id."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    city: str | None = Query(None, description="Optional city (with a state); case-insensitive name match."),
    county_geoid: str | None = Query(None, description="Optional 5-digit county GEOID (with a state) (#1323)."),
    side: TopicSide = Query(
        TopicSide.public,
        description="#2016: whose position the public_* counts are for topics with v4 proposition readings: 'public', "
        "'council' or 'all'. Ignored for v1 topics.",
    ),
    proposition: str | None = Query(
        None,
        description="#2016: the one proposition to read (full slug). Default: the most contested proposition for the scope (#2101), else p1; 422 if it is not one of the "
        "topic's propositions. Ignored for v1 topics.",
    ),
) -> TopicCaptionFacts:
    """The real counts behind a topic caption, for one scope. Missing optional data is null, never a guess. A topic with
    v4 proposition readings reads them (the same side, proposition and stance mapping as the map), so the caption and
    the map agree."""
    slug = TOPIC_ALIASES.get(topic.strip().lower(), topic.strip().lower())
    state_code = state.strip().upper() if state and state.strip() else None
    city_clean = city.strip() if city and city.strip() and state_code else None
    city_like = (normalize_place_name(city_clean) or None) if city_clean else None
    county_rows = None
    county_name = None
    county_clean = county_geoid.strip() if county_geoid and county_geoid.strip() and state_code else None
    if county_clean and (len(county_clean) != 5 or not county_clean.isdigit()):
        county_clean = None
    if county_clean:
        city_clean = None
        city_like = None
    with tracer.start_as_current_span("topics.caption-facts") as span:
        span.set_attribute("caption.topic", slug)
        span.set_attribute("caption.state", state_code or "")
        span.set_attribute("caption.city", city_clean or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                found = await conn.fetch(RESOLVE_SQL, slug)
                if not found:
                    raise HTTPException(status_code=404, detail="No such topic.")
                topic_id = int(found[0]["topic_id"])
                query_id = found[0]["query_id"] or slug
                is_dc = topic_id == DATA_CENTERS_TOPIC_ID
                # #1776: a curated topic counts a meeting when its transcript uses one of these phrases (int_topic_phrase).
                phrases = (
                    _parse_keywords(found[0].get("keyword_stats")) or None
                    if found[0].get("source") == "curated" and not is_dc
                    else None
                )
                tid = str(topic_id)
                # #2077: data centers read the v4 proposition readings too (the maps' source); only a topic with none keeps v1.
                choice = await readings.resolve_proposition(
                    conn, topic_id, proposition, state_code=state_code, city_like=city_like
                )
                dc_v4 = is_dc and choice is not None
                span.set_attribute("caption.reading", "v4" if choice else "v1")
                v1_rows: list[Any] | None = None
                if dc_v4:
                    # The map's own counts (topic_meeting_year, as /api/topics/{id}/states): the headline and the map agree.
                    national_rows = []
                    state_rows = list(await _fetch_topic_state_counts(conn, topic_id, None))
                    v1_nat = await _optional(conn, "data_center_meeting_mention", DC_NATIONAL_SQL)
                    v1_states = await _optional(conn, "data_center_meeting_mention", DC_STATES_SQL)
                    v1_rows = [
                        {"national": v1_nat, "states": v1_states, "city": None}
                    ]
                elif is_dc:
                    national_rows = await conn.fetch(DC_NATIONAL_SQL)
                    state_rows = await conn.fetch(DC_STATES_SQL)
                elif choice is not None:
                    # #2592: every v4 topic counts its meetings as its map does (topic_meeting_year), so the map title's
                    # count and the panel's Meetings row are the same number.
                    national_rows = []
                    state_rows = list(await _fetch_topic_state_counts(conn, topic_id, None))
                else:
                    # #2960: a topic with no v4 reading counts as its map does too (topic_meeting_year, which falls back to
                    # the browse marts for a CivicSearch theme). The browse mart counts every linked transcript, dated or
                    # not, and read 14,627 for health care where the map said 10,075.
                    national_rows = []
                    state_rows = list(await _fetch_topic_state_counts(conn, topic_id, None))
                pop_rows = await _optional(conn, "state population", STATE_POP_SQL)
                # #2464: "this year" is the calendar year, as /api/topics/yoy (a partial year; the share base keeps the
                # comparison fair). Null on a failed read, never a 0.
                this_year = datetime.now(tz=UTC).year
                year_rows = await _optional(
                    conn, "state year counts", STATE_YEARS_SQL, topic_id, this_year, this_year - 1
                )
                place_rows: list[Any] | None = None
                city_rows: list[Any] | None = None
                # #5103: a city or county counts its meetings from the map's own rows (/api/topics/{id}/places).
                map_rows: list[Any] = []
                if (city_clean or county_clean) and (dc_v4 or not is_dc):
                    _total, fetched = await _fetch_topic_places(conn, topic_id, state_code)
                    map_rows = [r for r in (fetched or []) if int(r["meetings"] or 0) > 0]
                if city_clean:
                    if map_rows:
                        place_rows = [
                            {"name": r["jurisdiction_name"], "meetings": r["meetings"]}
                            for r in map_rows
                            if r["jurisdiction_name"]
                        ]
                    if dc_v4:
                        city_rows = await _optional(conn, "data_center_meeting_mention", DC_CITY_SQL, state_code, city_like)
                        if v1_rows is not None:
                            v1_rows[0]["city"] = city_rows
                    elif is_dc:
                        place_rows = await conn.fetch(DC_PLACES_SQL, state_code)
                        city_rows = await conn.fetch(DC_CITY_SQL, state_code, city_like)
                    elif not map_rows:
                        # A theme with no map rows keeps the browse mart.
                        place_rows = await conn.fetch(TOPIC_PLACES_SQL, tid, state_code)
                speaker_rows = (
                    await _optional(conn, "data_center_meeting_position", SPEAKERS_SQL, state_code, city_like)
                    if is_dc
                    else None
                )
                side_rows = (
                    await _optional(conn, "data_center_decision", VOTE_SIDES_SQL, state_code, city_like) if is_dc else None
                )
                comment_rows = (
                    (await _optional(conn, "data_center_openpublica_comment", CAPTION_COMMENTS_BOTH_SQL, state_code, city_like))
                    or await _optional(conn, "data_center_comment", CAPTION_COMMENTS_SQL, state_code, city_like)
                    if is_dc
                    else None
                )
                clf_rows = await _optional(
                    conn, "meeting_speaker_topic_side", CLASSIFIER_SPEAKERS_SQL, topic_id, state_code, city_like
                )
                if choice:
                    lean_sql, lean_params = build_v4_lean_sql(
                        topic_id, state_code, city_like, side, choice.slug, county_clean
                    )
                else:
                    lean_sql, lean_params = build_lean_sql(topic_id, state_code, city_like, county_clean)
                county_rows = None
                county_name = None
                county_meetings: int | None = None
                if county_clean:
                    if is_dc:
                        county_rows = await _optional(
                            conn, "data_center_meeting_mention", DC_COUNTY_SQL, state_code, county_clean
                        )
                    if dc_v4 or not is_dc:
                        county_of = await fetch_county_of(conn, state_code)
                        county_meetings = sum(
                            int(r["meetings"])
                            for r in map_rows
                            if county_geoid_of(r["jurisdiction_type"], r["geoid"], county_of) == county_clean
                        )
                    elif county_rows:
                        county_meetings = int(county_rows[0]["n"] or 0)
                    name_rows = await _optional(conn, "county name", COUNTY_NAME_SQL, county_clean)
                    county_name = name_rows[0]["county"] if name_rows else None
                lean_rows = await _optional(conn, "meeting lean", lean_sql, *lean_params)
                wider_rows: list[tuple[str, str | None, list[Any] | None, CaptionVotes | None]] = []
                for w_level, w_state in wider_scopes(state_code, city_like):
                    if choice:
                        w_sql, w_params = build_v4_lean_sql(topic_id, w_state, None, side, choice.slug)
                    else:
                        w_sql, w_params = build_lean_sql(topic_id, w_state, None)
                    w_lean = await _optional(conn, f"{w_level} lean", w_sql, *w_params)
                    w_votes: CaptionVotes | None = None
                    if is_dc:
                        # #1807: the same votes queries, scoped to the broader scope (state, or national for a null state).
                        w_speakers = await _optional(conn, "data_center_meeting_position", SPEAKERS_SQL, w_state, None)
                        w_sides = await _optional(conn, "data_center_decision", VOTE_SIDES_SQL, w_state, None)
                        w_votes = build_votes(w_speakers, w_sides)
                    wider_rows.append((w_level, w_state, w_lean, w_votes))
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("caption facts failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="This topic's caption facts are unavailable right now.") from exc

    pops = {r["state_code"]: dict(r) for r in (pop_rows or [])}
    years = state_year_counts(year_rows)
    states = [
        CaptionStateCount(
            state_code=r["state_code"],
            state=r["state"] or (pops.get(r["state_code"]) or {}).get("state"),
            meetings=int(r["meetings"]),
            population=(int(p) if (p := (pops.get(r["state_code"]) or {}).get("population")) else None),
            **years.get(r["state_code"], {}),
        )
        for r in state_rows
        if int(r["meetings"] or 0) > 0
    ]
    states.sort(key=lambda s: (-s.meetings, s.state_code))
    top_state = states[0].state_code if states else None
    ratio = round(states[0].meetings / states[1].meetings, 2) if len(states) >= 2 and states[1].meetings > 0 else None

    state_name = (pops.get(state_code) or {}).get("state") if state_code else None
    if state_code and not state_name:
        state_name = next((s.state for s in states if s.state_code == state_code), None)

    places: list[CaptionPlaceCount] | None = None
    place: str | None = None
    if county_clean:
        meetings = county_meetings
        place = county_name
    elif city_clean:
        places = [CaptionPlaceCount(name=r["name"], meetings=int(r["meetings"])) for r in (place_rows or [])]
        matched = pick_place(places, city_clean)
        place = matched.name if matched else None
        if is_dc and not dc_v4:
            meetings = int(city_rows[0]["n"] or 0) if city_rows else 0
        else:
            meetings = matched.meetings if matched else 0
    elif state_code:
        meetings = next((s.meetings for s in states if s.state_code == state_code), 0)
    elif choice is not None or not is_dc:
        # The nation's count is the states' sum, as the map's title states it (#2077; every v4 topic since #2592; every topic since #2960).
        meetings = sum(s.meetings for s in states)
    else:
        meetings = int(national_rows[0]["n"] or 0) if national_rows and national_rows[0]["n"] is not None else None

    speakers: CaptionSpeakers | None = None
    votes: CaptionVotes | None = None
    if speaker_rows:
        r = dict(speaker_rows[0])
        if int(r.get("meetings_reviewed") or 0) > 0:
            speakers = CaptionSpeakers(
                for_=int(r["for_"] or 0), against=int(r["against"] or 0),
                question=int(r["question"] or 0), neutral=int(r["neutral"] or 0),
                states=int(r.get("states") or 0),
                meetings_reviewed=int(r.get("meetings_reviewed") or 0),
            )
            votes = build_votes(speaker_rows, side_rows)

    caption_comments: CaptionComments | None = None
    if comment_rows is not None:
        r = dict(comment_rows[0]) if comment_rows else {}
        caption_comments = CaptionComments(
            comments=int(r.get("comments") or 0),
            governments=int(r.get("governments") or 0),
            youtube=int(r.get("youtube") or 0),
            openpublica=int(r["openpublica"]) if r.get("openpublica") is not None else None,
        )

    lean: dict[str, Any] = {}
    if lean_rows:
        r = dict(lean_rows[0])
        if int(r.get("lean_meetings") or 0) == 0:
            # Read fine, nothing read yet (#1200): 0, so the page can say "no reading yet". A failed read stays null.
            lean = {"lean_meetings": 0}
        if int(r.get("lean_meetings") or 0) > 0:
            lean = {
                "lean_meetings": int(r["lean_meetings"]),
                "public_against_meetings": int(r["public_against_meetings"] or 0),
                "public_against_states": int(r.get("public_against_states") or 0),
                "public_for_meetings": int(r.get("public_for_meetings") or 0),
                "public_split_meetings": split_count(r),
                "public_silent_meetings": int(r.get("public_silent_meetings") or 0),
                "disagreement_meetings": int(r["disagreement_meetings"] or 0),
                "disagreement_states": int(r["disagreement_states"] or 0),
            }
            # #1330: officials' position and the meetings with any position, copied when the row has them. Both lean
            # marts carry official_lean / official_lean_p; a copy without them fails the whole read in _optional, which
            # leaves every lean field null (never a 0 that would read as "none").
            for k in ("official_against_meetings", "official_for_meetings", "official_divided_meetings",
                      "position_meetings", "both_position_meetings"):
                if r.get(k) is not None:
                    lean[k] = int(r[k])

    wider: list[CaptionWiderLean] | None = None
    if wider_rows:
        wider = [
            w
            for lvl, code, rows, w_votes in wider_rows
            if (w := wider_lean(lvl, code, state_name if code else None, rows[0] if rows else None, w_votes))
        ]

    v1_basis: CaptionV1Basis | None = None
    if dc_v4 and v1_rows is not None:
        v1 = v1_rows[0]
        v1_meetings: int | None
        if county_clean:
            v1_meetings = int(county_rows[0]["n"] or 0) if county_rows else None
        elif city_clean:
            v1_meetings = int(v1["city"][0]["n"] or 0) if v1["city"] else None
        elif state_code:
            v1_meetings = (
                next((int(r["meetings"] or 0) for r in v1["states"] if r["state_code"] == state_code), 0)
                if v1["states"] is not None
                else None
            )
        else:
            v1_meetings = int(v1["national"][0]["n"] or 0) if v1["national"] and v1["national"][0]["n"] is not None else None
        v1_basis = CaptionV1Basis(meetings=v1_meetings)
        # Never `meetings`: that is the map's count, so the same figure shows everywhere (#5103, replacing #4750).

    return TopicCaptionFacts(
        topic=query_id,
        topic_id=topic_id,
        scope=CaptionScope(
            level="county" if county_clean else ("city" if city_clean else ("state" if state_code else "national")),
            state_code=state_code,
            state=state_name,
            city=city_clean,
            county_geoid=county_clean,
            county=county_name if county_clean else None,
        ),
        meetings=meetings,
        meetings_listed=meetings_listed(
            city_clean or county_clean, meetings, choice is not None or not is_dc, state_rows
        ),
        phrases=phrases,
        states=states,
        top_state=top_state,
        this_year=str(this_year) if year_rows is not None else None,
        last_year=str(this_year - 1) if year_rows is not None else None,
        ratio_to_next=ratio,
        place=place,
        places=places,
        speakers=speakers,
        votes=votes,
        caption_comments=caption_comments,
        classifier_speakers=classifier_speakers(clf_rows),
        v1_basis=v1_basis,
        wider=wider,
        reading="v4" if choice else "v1",
        side=side,
        proposition=choice.slug if choice else None,
        **(choice.response_fields() if choice else {}),
        **lean,
    )
