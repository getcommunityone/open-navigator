"""
What the checked Claude meeting reads found on a topic's questions, per county or per state (#3077).

``GET /api/topics/{topic}/question-readings?state=&question=``
    The home topic map's Comments layer and Question menu. Read from the Pass 2 marts (#3076):
    ``public.topic_question`` (the topic's sub-questions, in order), ``public.topic_place_reading`` (counts per
    government) and ``public.meeting_reading_side`` (the quotes behind them, name-filtered in dbt, #3085), with
    ``public.topic_meeting`` for the meetings our transcripts found on the topic and
    ``public.jurisdiction_county_crosswalk`` to place a city or town in its county.

    - ``state`` given: one area per county of the state (a county government under its own geoid, a city or town under
      the county the crosswalk puts it in); a government with no county is counted in ``unplaced``.
    - no ``state``: one area per state.
    - ``question``: a sub-question slug of the topic, or ``all``. Absent: the topic's question on which the public was most
      divided in the scope (``default_reason`` ``most_divided``, #3346), else the one where it took a side in the most
      meetings (``most_sides``), else ``all`` (``no_sides``). Each question carries ``for_label`` and ``against_label``.

    Counts are MEETINGS (``public_for`` = meetings where the public took only the for side, ``public_against`` only the
    against side, ``public_both`` both), except ``*_speakers_*``, which count (meeting, speaker) pairs. ``meetings_read``
    is the meetings read at the area's governments that are ON the topic (tied to it by our transcripts, or with a Pass 2
    side or vote on it; #3157); ``meetings_found`` is every meeting found on the topic at all of the area's governments
    (our transcripts' ties plus the read meetings only Pass 2 found), so read is never more than found. The home map
    does not print ``meetings_found`` (#3176): its one count of meetings on the topic is ``topic_meeting_year``, the
    card's and the map's (``/caption-facts``, ``/places``), so the screen never shows two totals. Under ``all`` the
    questions point different ways (for one can be against another), so ``sides_comparable`` is false and a map must
    not colour for or against from it.

    Compare layers (#3195), from the same checked reads:

    - ``votes_passed`` / ``votes_failed``: votes on agenda items Pass 2 filed under the topic (``meeting_reading_vote``
      derived outcome, as ``topic_place_reading`` counts them). A vote is on an item, not on a question (Pass 2 ties
      almost no item to a question), so the counts are the same whatever ``question`` is, and "passed" is never "for".
      Each area carries its ``votes`` (item title, tally, result, the second it was taken), at most
      ``VOTES_PER_AREA``. Movers are given only as a heard name (a bare speaker label such as ``S4`` is dropped).
    - ``votes`` also carry, for the data-centers topic (#3285), Open Publica's recorded votes (``source`` ``openpublica``,
      tied to the topic by ``data_center_decision``): yes/no counts map into ``ayes``/``nays``, ``members_opposed``
      names the officials who voted no (public role, as given), ``meeting_url`` links the meeting. Other topics have no
      item-level tie (``topic_summary_link`` ties whole meetings), so they carry reads only. ``votes_split`` (a tally
      with at least one no) and ``votes_unanimous`` (a tally, no no) count every vote of the area; a vote with no tally
      is in neither and its numbers stay null.
    - #3311: each read vote is matched to the rule vote extracted from the transcript (``meeting_vote``) at the same
      video within ``RULE_VOTE_WINDOW_SECONDS``; a spoken tally wins (``tally_source`` ``transcript``, the read's own
      kept in ``read_ayes`` / ``read_nays`` where they differ), and a voice vote nobody opposed is
      ``voice_vote_no_opposition`` (unanimous in the counts, no numbers made up).
    - ``divergent_meetings``: meetings where the officials took only one side of the question shown and the public
      only the other; ``same_side_meetings``: both took the same one side (and none diverged); ``both_sided_meetings``:
      both took a side at all. Under ``all``, a meeting counts once, divergent on any question first. The officials'
      sides are what they said (``meeting_reading_side``), never a vote. Each area carries ``divergence_quotes``: the
      public's and the officials' quotes from its divergent meetings.

    Why people were for or against (#3566), from ``public.topic_place_reason`` (the side-reason tags, rolled up per
    place) and ``public.topic_question_reason`` (the reason list's words): per area and for the whole scope, ``reasons``
    (the listed reasons residents, and separately applicants and their agents, gave on each side, most speakers first,
    at most ``REASONS_PER_SIDE`` per side and voice, each with one served quote), ``no_reason_speakers`` and
    ``other_reason_speakers`` (residents who took the side without a reason, or with one not on the list) and
    ``reason_list_version``. Empty under ``all`` and until the tags are published. Plain counts, never a trend.

    For / Against cards (#3595, ``web_docs/docs/development/frame-analysis.md``): ``problem_statement`` is the topic's
    neutral problem statement (step 1 of a frame, ``topic_question.problem_statement``; null where none is written).
    Each reason is one card: ``moral_evaluation`` (the group's judgment, step 3, picked in dbt by a fixed rule with no
    model call), ``cause`` (step 2), ``everyday_frame`` (the reason's frame in plain words), ``people_count`` (the
    speakers who gave it) and ``people`` (``public.topic_place_reason_person``, at most ``PEOPLE_PER_REASON``: "First L."
    or null for a resident, the place, their own served quote and the second to start the video at). A serving copy
    without these columns or the person table still serves the reasons without them.

    ``includes_openpublica`` (#3933) is true where some of an area's counts come from Open Publica's meeting summaries
    (``topic_place_reading.speakers_source``), so the page can credit them. Those sides have no quote to show.

    Never Jev: nothing here reads the Jev readings (#3044). Built only from our own meetings. Counts belong to one load
    of the reads, not a period (CLAUDE.md, "Trends Are Shares"): they are never compared across places as a trend.
"""

from __future__ import annotations

from datetime import date, timedelta
import json
from typing import Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict, Field

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _iso, _state_code, _state_name, _topic_key
from api.town_governments import TOWN_ID_HELP, TownGovernments, town_governments
from api.ttl_cache import cached_call

router = APIRouter(prefix="/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

ALL = "all"
#: #3036: default and available time windows for question-readings (same day spans as /api/lenses).
ReadWindow = Literal["quarter", "year", "all"]
WINDOW_DAYS: dict[str, int] = {"quarter": 92, "year": 366}


def window_since(window: ReadWindow, today: date | None = None) -> date | None:
    """First calendar date included in ``window`` (None for ``all``)."""
    days = WINDOW_DAYS.get(window)
    if days is None:
        return None
    return (today or date.today()) - timedelta(days=days)


#: Quotes returned per area: the hover card steps through them.
QUOTES_PER_AREA = 5
#: Votes returned per area (#3195): the votes layer's hover card steps through them.
VOTES_PER_AREA = 10
#: Reasons returned per side and voice (#3566); the block shows the top 4 with 2 or more speakers.
REASONS_PER_SIDE = 8
#: People returned per reason card (#3595); the card says "and N others" for the rest.
PEOPLE_PER_REASON = 12

_COUNT_FIELDS = (
    "meetings_read", "meetings_found", "public_for", "public_against", "public_both", "public_speakers_for",
    "public_speakers_against", "official_speakers_for", "official_speakers_against", "divergent_meetings",
    "same_side_meetings", "both_sided_meetings",
)  # fmt: skip


class QuestionRef(BaseModel):
    slug: str
    label: str
    #: The question's two sides in plain words (#3346), e.g. "Wants it here" / "Not here". Shown instead of For and Against.
    for_label: str | None = None
    against_label: str | None = None
    #: Whether this is a general topic question or a specific project/permit decision (#5967).
    question_kind: Literal["general", "decision"] | None = None


class ReadQuote(BaseModel):
    """One side a speaker took, as the read found it: the served quote (name-filtered in dbt, #3085) and the second it
    starts at, so the meeting can be opened there."""

    video_id: str
    video_url: str | None = None
    start_seconds: int | None = None
    proposition_slug: str
    side: Literal["for", "against"]
    speaker_group: str
    speaker_display: str | None = None
    quote: str
    jurisdiction_name: str | None = None


class ReasonPerson(BaseModel):
    """One person behind a For / Against card (#3595): how they are shown, their own served quote and where to watch it."""

    display: str | None = Field(
        None,
        description='"First L." for a resident as heard; null when no name was heard (the site says "A resident").',
    )
    role: Literal["resident", "applicant", "official"] = Field(
        "resident",
        description="resident, applicant (the applicant, developer or someone speaking for them), or official (sitting official in their public role, #5967).",
    )
    place: str | None = Field(None, description="The government whose meeting it was.")
    quote: str | None = Field(
        None, description="Their own words, checked word for word, or null."
    )
    video_id: str | None = None
    video_url: str | None = None
    start_seconds: int | None = None
    person_id: str | None = Field(
        None,
        description="Unique roster-confirmed sitting official ID for /person/{person_id}; null unless uniquely matched official (#6027).",
    )
    representing_organization: str | None = Field(
        None,
        description="Business, local business, company, or organization the speaker explicitly stated on the record they own or speak on behalf of (#6027).",
    )
    representative_role: str | None = Field(
        None,
        description="Short stated role for representing_organization (e.g. owner, attorney, representative).",
    )
    master_org_id: str | None = Field(
        None,
        description="Deterministic mdm_organization.master_org_id match for /organizations/{master_org_id}; null if not uniquely matched.",
    )


class ReadReason(BaseModel):
    """One reason people gave on one side of the question (#3566), from the side-reason tags: the reason list's words,
    how many speakers gave it (a (meeting, speaker) pair, so a regular counts once per meeting) at how many meetings, and
    one served quote with the second its turn starts at."""

    side: Literal["for", "against"]
    voice: Literal["resident", "applicant", "official"] = Field(
        "resident",
        description="resident, applicant (the applicant, developer or someone speaking for them), or official (a sitting official speaking in their public role, #5967).",
    )
    decision_context: Literal["vote", "discussion"] | None = Field(
        None,
        description="Whether speakers spoke in a meeting with a recorded vote on the topic ('vote') or general discussion without a vote ('discussion') (#5982).",
    )
    reason_id: str
    label: str
    family: str | None = None
    speakers: int = 0
    meetings: int = 0
    quote: str | None = None
    speaker_display: str | None = Field(
        None, description='The speaker as shown: "First L." for a resident, or null.'
    )
    video_id: str | None = None
    video_url: str | None = None
    start_seconds: int | None = None
    person_id: str | None = Field(
        None,
        description="Unique roster-confirmed sitting official ID for /person/{person_id}; null unless uniquely matched official (#6027).",
    )
    representing_organization: str | None = Field(
        None,
        description="Business, local business, company, or organization the speaker explicitly stated on the record they own or speak on behalf of (#6027).",
    )
    representative_role: str | None = Field(
        None,
        description="Short stated role for representing_organization (e.g. owner, attorney, representative).",
    )
    master_org_id: str | None = Field(
        None,
        description="Deterministic mdm_organization.master_org_id match for /organizations/{master_org_id}; null if not uniquely matched.",
    )
    moral_evaluation: str | None = Field(
        None,
        description="The card's text (#3595): the group's moral judgment in one plain sentence, in the speakers' direction; null when none is served.",
    )
    cause: str | None = Field(
        None,
        description="What the same speaker said causes the problem, or what the policy will cause; null when none.",
    )
    everyday_frame: str | None = Field(
        None,
        description="The reason's frame in everyday words (policy_frame.everyday_label).",
    )
    people_count: int = Field(
        0, description="People who gave this reason (= speakers), for 'and N others'."
    )
    people: list[ReasonPerson] = Field(
        default_factory=list,
        description="The people behind the card, the card's own speaker first, at most PEOPLE_PER_REASON.",
    )


class SideCounts(BaseModel):
    """A count per side. Serialised as ``{"for": n, "against": n}``."""

    model_config = ConfigDict(populate_by_name=True)

    for_: int = Field(0, alias="for")
    against: int = 0


class ReadReasons(BaseModel):
    reasons: list[ReadReason] = Field(default_factory=list)
    no_reason_speakers: SideCounts = Field(
        default_factory=SideCounts,
        description="Residents who took the side and gave no reason, per side (#3566).",
    )
    other_reason_speakers: SideCounts = Field(
        default_factory=SideCounts,
        description="Residents whose reason is not on the question's list, per side.",
    )
    reason_list_version: int | None = Field(
        None, description="The reason list version the tags used (null: no tags)."
    )


class ReadVote(BaseModel):
    """One vote on an item of the topic (#3195), as the read heard it: the item, the tally (null when none was said),
    the outcome and the second the vote was taken, so the meeting can be opened there."""

    video_id: str
    video_url: str | None = None
    start_seconds: int | None = None
    item_title: str | None = None
    citation: str | None = None
    ayes: int | None = None
    nays: int | None = None
    abstain: int | None = None
    result: str | None = Field(
        None,
        description="The derived outcome: passed, failed, continued, tabled, withdrawn, no_vote or unclear.",
    )
    motion_by: str | None = Field(
        None,
        description="The mover as heard (officials in their role); a bare speaker label is left out.",
    )
    second_by: str | None = None
    jurisdiction_name: str | None = None
    members_opposed: list[str] | None = Field(
        None,
        description=(
            "The officials the source names as voting no (public role, served as given). Null when the source "
            "names none (our reads never do); an empty list means the source names nobody opposed."
        ),
    )
    source: Literal["reading", "openpublica"] = Field(
        "reading",
        description="Where the vote comes from: our checked Claude read, or Open Publica's recorded vote (#3285).",
    )
    read_ayes: int | None = Field(
        None,
        description="The read's own yes count, kept for audit when the roll call heard in the transcript gave another (#3311).",
    )
    read_nays: int | None = Field(
        None, description="The read's own no count, set only where it differs (#3311)."
    )
    tally_source: Literal["transcript", "reading", "openpublica"] | None = Field(
        None,
        description=(
            "Where ayes/nays come from: 'transcript' (the tally spoken in the meeting video, which wins over the read), "
            "'reading' (the read's own), 'openpublica', or null when no tally was said (#3311)."
        ),
    )
    voice_vote_no_opposition: bool | None = Field(
        None,
        description="True for a voice vote where no one opposed and no tally was said. It counts as unanimous; no counts are made up (#3311).",
    )
    meeting_url: str | None = Field(
        None,
        description="The meeting's page at its source (Open Publica votes), else null.",
    )


class ReadCounts(BaseModel):
    meetings_read: int = Field(
        0,
        description="Meetings read at the area's governments that are on the topic (never more than meetings_found).",
    )
    meetings_found: int = Field(
        0,
        description="Meetings found on the topic (transcript ties plus Pass 2 finds), at all of the area's governments.",
    )
    public_for: int = Field(
        0,
        description="Meetings where the public took only the for side of the question.",
    )
    public_against: int = Field(
        0, description="Meetings where the public took only the against side."
    )
    public_both: int = Field(
        0, description="Meetings where the public took both sides."
    )
    public_speakers_for: int = 0
    public_speakers_against: int = 0
    official_speakers_for: int = 0
    official_speakers_against: int = 0
    votes_passed: int | None = Field(
        None,
        description="Votes on items of the topic that passed (the same for every question: a vote is on an item).",
    )
    votes_failed: int | None = Field(
        None, description="Votes on items of the topic that failed."
    )
    votes_split: int = Field(
        0,
        description="Votes with a recorded tally and at least one no (reads and Open Publica). A vote with no tally is in neither split nor unanimous.",
    )
    votes_unanimous: int = Field(
        0, description="Votes with a recorded tally and no no votes."
    )
    divergent_meetings: int = Field(
        0,
        description="Meetings where the officials took only one side of the question and the public only the other.",
    )
    same_side_meetings: int = Field(
        0,
        description="Meetings where the officials and the public took the same one side (none diverged).",
    )
    both_sided_meetings: int = Field(
        0,
        description="Meetings where the officials and the public both took a side on the question.",
    )
    includes_openpublica: bool = Field(
        False,
        description="True where some of these counts come from Open Publica's meeting summaries, not only our own reads (#3933).",
    )


class ReadArea(ReadCounts, ReadReasons):
    area_id: str = Field(
        ...,
        description="County geoid (5 digits) with a state, else the 2-letter state code.",
    )
    name: str | None = None
    governments: list[str] = Field(
        default_factory=list,
        description="Governments read here, most meetings read first.",
    )
    quotes: list[ReadQuote] = Field(default_factory=list)
    votes: list[ReadVote] = Field(
        default_factory=list,
        description="The votes behind votes_passed / votes_failed (and any not decided), at most VOTES_PER_AREA.",
    )
    divergence_quotes: list[ReadQuote] = Field(
        default_factory=list,
        description="The public's and the officials' quotes from the area's divergent meetings.",
    )


class QuestionSides(BaseModel):
    """#5567: one question's meetings by which side the residents who spoke took. The three add up to
    ``sided_by_question``, and for the question asked they are the totals' own numbers."""

    public_for: int = Field(0, description="Meetings where the public took only the for side.")
    public_against: int = Field(0, description="Meetings where the public took only the against side.")
    public_both: int = Field(0, description="Meetings where the public took both sides.")
    governments: int = Field(0, description="Local governments with at least one of these meetings.")


class TopicQuestionReadings(ReadReasons):
    topic_id: int | None = None
    topic_slug: str
    state_code: str | None = None
    state: str | None = None
    area_level: Literal["county", "state"]
    available: bool = False
    question: str = ALL
    question_label: str | None = None
    question_kind: Literal["general", "decision"] | None = Field(
        None,
        description="Whether this is a general topic question ('general') or a specific project, site, permit, or tax-break decision ('decision') (#5967).",
    )
    problem_statement: str | None = Field(
        None,
        description="The topic's neutral problem statement (step 1 of a frame, #3595); null where none is written.",
    )
    default_reason: Literal["explicit", "most_divided", "most_sides", "no_sides"] = (
        "explicit"
    )
    sides_comparable: bool = False
    questions: list[QuestionRef] = []
    sided_by_question: dict[str, int] = Field(
        default_factory=dict,
        description="#3400: per question slug, the meetings in scope where residents took a side (for, against or both). "
        "A question with none leaves the home map's Question menu.",
    )
    sides_by_question: dict[str, QuestionSides] = Field(
        default_factory=dict,
        description="#5567: sided_by_question split by side, with the governments it comes from.",
    )
    totals: ReadCounts = ReadCounts()
    unplaced: ReadCounts = ReadCounts()
    areas: list[ReadArea] = []
    window: ReadWindow = "quarter"
    since: str | None = Field(
        None,
        description="First date (YYYY-MM-DD) counted in the window; null when window is 'all' (#3036).",
    )
    loaded_at: str | None = None


class TownSideTotals(BaseModel):
    """The totals of a town's own governments. ``ReadCounts``' other figures aren't worked out for a town, so none is here."""

    meetings_read: int = Field(0, description="Meetings read at these governments that are on the topic.")
    public_speakers_for: int = Field(0, description="Public speakers for, on the question.")
    public_speakers_against: int = Field(0, description="Public speakers against, on the question.")
    includes_openpublica: bool = Field(False, description="True where some of the counts come from Open Publica.")


class TopicTownSides(BaseModel):
    """#5831: the counts of ``TopicQuestionReadings`` for one town, its county and its school boards, every year."""

    town: TownGovernments | None = None
    topic_id: int | None = None
    topic_slug: str
    available: bool = Field(False, description="False when the reads aren't in this database: nothing is known, not none.")
    question: str = ALL
    question_label: str | None = None
    questions: list[QuestionRef] = []
    sided_by_question: dict[str, int] = Field(default_factory=dict)
    sides_by_question: dict[str, QuestionSides] = Field(default_factory=dict)
    totals: TownSideTotals = TownSideTotals()


_TOPIC_SQL = "SELECT topic_id, query_id FROM civicsearch_topic WHERE query_id = $1::text OR topic_id::text = $1::text LIMIT 1"

_QUESTIONS_SQL = """
    SELECT proposition_slug, label, for_label, against_label, question_kind FROM topic_question WHERE topic_id = $1
    ORDER BY display_order, proposition_slug
"""

_QUESTIONS_SQL_LEGACY = """
    SELECT proposition_slug, label, for_label, against_label FROM topic_question WHERE topic_id = $1
    ORDER BY display_order, proposition_slug
"""

# $1 topic_id, $2 state (or null). Meetings where the public took a side, per question, in the scope.
_SIDED_SQL = """
    SELECT proposition_slug,
           sum(meetings_public_for + meetings_public_against + meetings_public_mixed)::int AS sided,
           -- #3346: how divided the public is on the question: meetings where both sides spoke, plus the smaller of the
           -- one-sided counts (15 for and 0 against is not divided at all).
           (sum(meetings_public_mixed) + least(sum(meetings_public_for), sum(meetings_public_against)))::int AS divided,
           sum(meetings_public_for)::int AS public_for,
           sum(meetings_public_against)::int AS public_against,
           sum(meetings_public_mixed)::int AS public_both,
           count(DISTINCT jurisdiction_id) FILTER (
               WHERE meetings_public_for + meetings_public_against + meetings_public_mixed > 0
           )::int AS governments
    FROM topic_place_reading
    WHERE topic_id = $1 AND proposition_slug <> 'all' AND ($2::text IS NULL OR state_code = $2::text)
    GROUP BY proposition_slug
"""

# #5831: the same counts for a list of governments ($2), and their totals on the question ($3).
_TOWN_SIDED_SQL = _SIDED_SQL.replace("($2::text IS NULL OR state_code = $2::text)", "jurisdiction_id = ANY($2::text[])")
_TOWN_TOTALS_SQL = """
    SELECT coalesce(sum(meetings_read) FILTER (WHERE proposition_slug = 'all'), 0)::int AS meetings_read,
           coalesce(sum(speakers_public_for) FILTER (WHERE proposition_slug = $3), 0)::int AS public_speakers_for,
           coalesce(sum(speakers_public_against) FILTER (WHERE proposition_slug = $3), 0)::int AS public_speakers_against,
           -- #3933: through jsonb, so a serving copy without the column gives null instead of an error.
           coalesce(bool_or(to_jsonb(topic_place_reading) ->> 'speakers_source' IN ('openpublica', 'both'))
                    FILTER (WHERE proposition_slug = $3), false) AS includes_openpublica
    FROM topic_place_reading
    WHERE topic_id = $1 AND jurisdiction_id = ANY($2::text[])
"""

# #3036: windowed counterpart from topic_meeting_reading ($3 = since_date).
_SIDED_WINDOW_SQL = """
    SELECT proposition_slug,
           count(*) FILTER (WHERE public_side IN ('for', 'against', 'mixed'))::int AS sided,
           (count(*) FILTER (WHERE public_side = 'mixed')
            + least(count(*) FILTER (WHERE public_side = 'for'),
                    count(*) FILTER (WHERE public_side = 'against')))::int AS divided,
           count(*) FILTER (WHERE public_side = 'for')::int AS public_for,
           count(*) FILTER (WHERE public_side = 'against')::int AS public_against,
           count(*) FILTER (WHERE public_side = 'mixed')::int AS public_both,
           count(DISTINCT jurisdiction_id) FILTER (
               WHERE public_side IN ('for', 'against', 'mixed')
           )::int AS governments
    FROM topic_meeting_reading
    WHERE topic_id = $1 AND proposition_slug <> 'all'
      AND ($2::text IS NULL OR state_code = $2::text)
      AND meeting_date >= $3::date
    GROUP BY proposition_slug
"""

# The area a government counts toward: its county (a county under its own geoid, a city or town by the crosswalk) when
# $2 names a state, else its state. $1 topic_id, $2 state (or null), $3 question slug.
_AREA = """
    CASE WHEN $2::text IS NULL THEN {a}.state_code
         WHEN {a}.jurisdiction_type = 'county' THEN {a}.geoid
         WHEN {a}.jurisdiction_type IN ('city', 'town', 'municipality') THEN x.county_fips
    END
"""

# Meetings found on the topic per government (#3157). #5155: counted from topic_meeting, the meetings the state and
# national totals count (rebuilt every morning), not from topic_place_meeting, which no scheduled job rebuilds. Placed
# by topic_place_meeting's rule: the government meeting_video_jurisdiction gives the meeting, in the meeting's own
# state, that a map can draw. Where the meetings were read, topic_place_reading's meetings_discussed also counts the
# meetings only Pass 2 found; the larger of the two is used, so read <= found. $1 topic_id, $2 state (or null).
_FOUND_PLACES = """(
    SELECT coalesce(r.jurisdiction_id, m.jurisdiction_id) AS jurisdiction_id,
           coalesce(r.state_code, m.state_code) AS state_code,
           coalesce(r.jurisdiction_type, m.jurisdiction_type) AS jurisdiction_type,
           coalesce(r.geoid, m.geoid) AS geoid,
           greatest(r.meetings_discussed, m.meetings) AS meetings
    FROM (
        SELECT j.jurisdiction_id, j.state_code, j.jurisdiction_type, j.geoid, count(*)::int AS meetings
        FROM topic_meeting t
        JOIN meeting_video_jurisdiction v ON v.video_id = t.meeting_key
        JOIN jurisdictions j ON j.jurisdiction_id = v.jurisdiction_id AND j.state_code = t.state_code
        WHERE t.topic_id = $1 AND ($2::text IS NULL OR t.state_code = $2::text)
          AND ((j.jurisdiction_type = 'county' AND j.geoid IS NOT NULL)
               OR (j.latitude IS NOT NULL AND j.longitude IS NOT NULL))
        GROUP BY j.jurisdiction_id, j.state_code, j.jurisdiction_type, j.geoid
    ) m
    FULL JOIN (
        SELECT * FROM topic_place_reading
        WHERE topic_id = $1 AND proposition_slug = 'all' AND ($2::text IS NULL OR state_code = $2::text)
    ) r ON r.jurisdiction_id = m.jurisdiction_id
)"""

_AREAS_SQL = (
    """
    WITH base AS (
        SELECT r.jurisdiction_id, r.jurisdiction_name, r.meetings_read, r.votes_passed, r.votes_failed, r.loaded_at,
               """
    + _AREA.format(a="r")
    + """ AS area_id
        FROM topic_place_reading r
        LEFT JOIN jurisdiction_county_crosswalk x ON x.geoid = r.geoid AND x.state_code = r.state_code
        WHERE r.topic_id = $1 AND r.proposition_slug = 'all' AND ($2::text IS NULL OR r.state_code = $2::text)
    ),
    q AS (
        SELECT jurisdiction_id, meetings_public_for, meetings_public_against, meetings_public_mixed,
               speakers_public_for, speakers_public_against, speakers_official_for, speakers_official_against,
               -- #3933: through jsonb, so a serving copy without the column gives null instead of an error.
               coalesce(to_jsonb(topic_place_reading) ->> 'speakers_source', 'reads') IN ('openpublica', 'both')
                   AS from_openpublica
        FROM topic_place_reading
        WHERE topic_id = $1 AND proposition_slug = $3 AND ($2::text IS NULL OR state_code = $2::text)
    ),
    read AS (
        SELECT b.area_id,
               sum(b.meetings_read)::int AS meetings_read,
               coalesce(sum(q.meetings_public_for), 0)::int AS public_for,
               coalesce(sum(q.meetings_public_against), 0)::int AS public_against,
               coalesce(sum(q.meetings_public_mixed), 0)::int AS public_both,
               coalesce(sum(q.speakers_public_for), 0)::int AS public_speakers_for,
               coalesce(sum(q.speakers_public_against), 0)::int AS public_speakers_against,
               coalesce(sum(q.speakers_official_for), 0)::int AS official_speakers_for,
               coalesce(sum(q.speakers_official_against), 0)::int AS official_speakers_against,
               coalesce(bool_or(q.from_openpublica), false) AS includes_openpublica,
               sum(b.votes_passed)::int AS votes_passed,
               sum(b.votes_failed)::int AS votes_failed,
               array_agg(b.jurisdiction_name ORDER BY b.meetings_read DESC, b.jurisdiction_name) AS governments,
               max(b.loaded_at) AS loaded_at
        FROM base b
        LEFT JOIN q ON q.jurisdiction_id = b.jurisdiction_id
        GROUP BY b.area_id
    ),
    found AS (
        SELECT """
    + _AREA.format(a="p")
    + """ AS area_id, sum(p.meetings)::int AS meetings_found
        FROM """
    + _FOUND_PLACES
    + """ p
        LEFT JOIN jurisdiction_county_crosswalk x ON x.geoid = p.geoid AND x.state_code = p.state_code
        GROUP BY 1
    )
    SELECT r.*, coalesce(f.meetings_found, 0)::int AS meetings_found
    FROM read r
    LEFT JOIN found f ON f.area_id IS NOT DISTINCT FROM r.area_id
"""
)

# Meetings found on the topic in the whole scope (every government, read or not).
_FOUND_SQL = (
    """
    SELECT coalesce(sum(meetings), 0)::int FROM """
    + _FOUND_PLACES
    + """ p
"""
)

# #3036: windowed areas + counts from topic_meeting_reading ($1 topic_id, $2 state, $3 chosen, $4 since_date).
_AREAS_WINDOW_SQL = (
    """
    WITH base AS (
        SELECT r.jurisdiction_id, r.jurisdiction_name,
               """
    + _AREA.format(a="r")
    + """ AS area_id,
               count(*) FILTER (WHERE r.is_read_on_topic)::int AS meetings_read,
               coalesce(sum(r.votes_passed), 0)::int AS votes_passed,
               coalesce(sum(r.votes_failed), 0)::int AS votes_failed,
               bool_or(r.source = 'openpublica' AND r.has_sides) AS has_op_sides,
               max(r.loaded_at) AS loaded_at
        FROM topic_meeting_reading r
        LEFT JOIN jurisdiction_county_crosswalk x ON x.geoid = r.geoid AND x.state_code = r.state_code
        WHERE r.topic_id = $1 AND r.proposition_slug = 'all'
          AND ($2::text IS NULL OR r.state_code = $2::text)
          AND r.meeting_date >= $4::date
        GROUP BY r.jurisdiction_id, r.jurisdiction_name, area_id
    ),
    q AS (
        SELECT jurisdiction_id,
               count(*) FILTER (WHERE public_side = 'for')::int AS meetings_public_for,
               count(*) FILTER (WHERE public_side = 'against')::int AS meetings_public_against,
               count(*) FILTER (WHERE public_side = 'mixed')::int AS meetings_public_mixed,
               coalesce(sum(speakers_public_for), 0)::int AS speakers_public_for,
               coalesce(sum(speakers_public_against), 0)::int AS speakers_public_against,
               coalesce(sum(speakers_official_for), 0)::int AS speakers_official_for,
               coalesce(sum(speakers_official_against), 0)::int AS speakers_official_against,
               bool_or(source = 'openpublica' AND has_sides) AS from_openpublica
        FROM topic_meeting_reading
        WHERE topic_id = $1 AND proposition_slug = $3
          AND ($2::text IS NULL OR state_code = $2::text)
          AND meeting_date >= $4::date
        GROUP BY jurisdiction_id
    )
    SELECT b.area_id,
           sum(b.meetings_read)::int AS meetings_read,
           coalesce(sum(q.meetings_public_for), 0)::int AS public_for,
           coalesce(sum(q.meetings_public_against), 0)::int AS public_against,
           coalesce(sum(q.meetings_public_mixed), 0)::int AS public_both,
           coalesce(sum(q.speakers_public_for), 0)::int AS public_speakers_for,
           coalesce(sum(q.speakers_public_against), 0)::int AS public_speakers_against,
           coalesce(sum(q.speakers_official_for), 0)::int AS official_speakers_for,
           coalesce(sum(q.speakers_official_against), 0)::int AS official_speakers_against,
           coalesce(bool_or(coalesce(q.from_openpublica, false) OR b.has_op_sides), false) AS includes_openpublica,
           sum(b.votes_passed)::int AS votes_passed,
           sum(b.votes_failed)::int AS votes_failed,
           array_agg(b.jurisdiction_name ORDER BY b.meetings_read DESC, b.jurisdiction_name) AS governments,
           max(b.loaded_at) AS loaded_at,
           sum(b.meetings_read)::int AS meetings_found
    FROM base b
    LEFT JOIN q ON q.jurisdiction_id = b.jurisdiction_id
    GROUP BY b.area_id
"""
)

# #3036: meetings found on the topic in the window ($1 topic_id, $2 state, $3 since_date).
_FOUND_WINDOW_SQL = """
    SELECT count(*)::int
    FROM topic_meeting
    WHERE topic_id = $1
      AND state_code IS NOT NULL
      AND ($2::text IS NULL OR state_code = $2::text)
      AND meeting_date >= $3::date
"""


def _video_window_sql(param: str, video_col: str) -> str:
    return (
        f" AND {video_col} IN ("
        "SELECT video_id FROM topic_meeting_reading "
        f"WHERE topic_id = $1 AND proposition_slug = 'all' AND meeting_date >= {param}::date)"
    )

# The quotes behind the counts: public speakers' for and against sides on the question ($3; under all, on any of the
# topic's questions, $4), served text only, at most QUOTES_PER_AREA per area, ordered by meeting and second.
_QUOTES_SQL = (
    """
    WITH s AS (
        SELECT s.video_id, s.video_url, s.start_seconds, s.proposition_slug, s.side, s.speaker_group,
               s.speaker_display, s.quote_served AS quote, r.jurisdiction_name, s.loaded_at,
               """
    + _AREA.format(a="r")
    + """ AS area_id
        FROM meeting_reading_side s
        JOIN (SELECT DISTINCT jurisdiction_id, jurisdiction_name, jurisdiction_type, geoid, state_code
              FROM topic_place_reading WHERE topic_id = $1) r ON r.jurisdiction_id = s.jurisdiction_id
        LEFT JOIN jurisdiction_county_crosswalk x ON x.geoid = r.geoid AND x.state_code = r.state_code
        WHERE s.side IN ('for', 'against') AND s.speaker_group = 'public' AND s.quote_served IS NOT NULL
          AND ($2::text IS NULL OR s.state_code = $2::text)
          AND (s.proposition_slug = $3 OR ($3 = 'all' AND s.proposition_slug = ANY($4::text[])))
    )
    SELECT * FROM (
        SELECT s.*, row_number() OVER (PARTITION BY s.area_id ORDER BY s.video_id, s.start_seconds NULLS LAST) AS n
        FROM s
    ) t WHERE n <= """
    + str(QUOTES_PER_AREA)
    + """
"""
)


_QUOTES_WINDOW_SQL = _QUOTES_SQL.replace(
    "AND (s.proposition_slug = $3 OR ($3 = 'all' AND s.proposition_slug = ANY($4::text[])))",
    "AND (s.proposition_slug = $3 OR ($3 = 'all' AND s.proposition_slug = ANY($4::text[])))"
    + _video_window_sql("$5", "s.video_id"),
)


# #3566: why people were for or against the question ($1), from the side-reason tags rolled up per place: nationally the
# national row (the scope) and each state's (the areas); with a state ($2), the state's row and its counties'.
_REASONS_COLUMNS_V1 = """p.place_level, p.place_key, p.side, p.voice, p.reason_key, p.reason_kind, p.reason_id,
           p.speakers, p.meetings, p.example_quote, p.example_speaker_display, p.example_video_id, p.example_video_url,
           p.example_start_seconds, p.list_version, r.label, r.family_label, r.display_order"""
# #3595: the card's text and frame, added to the same rows.
_REASONS_COLUMNS = (
    _REASONS_COLUMNS_V1
    + ", p.topic_place_reason_id, p.moral_evaluation, p.cause, p.everyday_frame"
)
# #5982: vote (decision) vs general discussion split, added to the same rows.
_REASONS_COLUMNS_V2 = _REASONS_COLUMNS + ", p.decision_context"
_REASONS_SQL_TEMPLATE = """
    SELECT {columns}
    FROM topic_place_reason p
    LEFT JOIN topic_question_reason r ON r.reason_id = p.reason_id
    WHERE p.proposition_slug = $1
      AND (($2::text IS NULL AND p.place_level IN ('national', 'state'))
           OR ($2::text IS NOT NULL AND ((p.place_level = 'state' AND p.place_key = $2::text)
                                         OR (p.place_level = 'county' AND p.state_code = $2::text))))
"""
_REASONS_SQL = _REASONS_SQL_TEMPLATE.format(columns=_REASONS_COLUMNS_V2)
#: A serving copy published before #5982 has no decision_context column.
_REASONS_SQL_NO_CONTEXT = _REASONS_SQL_TEMPLATE.format(columns=_REASONS_COLUMNS)
#: A serving copy published before #3595 has no card columns: the reasons still show, without cards.
_REASONS_SQL_V1 = _REASONS_SQL_TEMPLATE.format(columns=_REASONS_COLUMNS_V1)

# #3595: the people behind the cards ($1 card ids), the card's own speaker first, at most $2 per card.
_REASON_PEOPLE_SQL = """
    SELECT topic_place_reason_id, voice, person_rank, speaker_display, jurisdiction_name, quote, video_id, video_url,
           start_seconds, person_id, representing_organization, representative_role, master_org_id
    FROM topic_place_reason_person
    WHERE topic_place_reason_id = ANY($1::text[]) AND person_rank <= $2
    ORDER BY topic_place_reason_id, person_rank
"""
#: A serving copy published before #6027 has no person_id or representing_organization columns.
_REASON_PEOPLE_SQL_LEGACY = """
    SELECT topic_place_reason_id, voice, person_rank, speaker_display, jurisdiction_name, quote, video_id, video_url,
           start_seconds
    FROM topic_place_reason_person
    WHERE topic_place_reason_id = ANY($1::text[]) AND person_rank <= $2
    ORDER BY topic_place_reason_id, person_rank
"""

# #3595: the topic's problem statement (the same on each of its questions).
_PROBLEM_SQL = """
    SELECT problem_statement FROM topic_question
    WHERE topic_id = $1 AND problem_statement IS NOT NULL
    ORDER BY display_order LIMIT 1
"""


# The governments the topic's reads cover, with the fields _AREA places them by.
_READ_PLACES = """(
    SELECT DISTINCT jurisdiction_id, jurisdiction_name, jurisdiction_type, geoid, state_code
    FROM topic_place_reading WHERE topic_id = $1
)"""

# #3195: the votes on the topic's items in the scope, as topic_place_reading counts them (the latest read of a public
# meeting at a placed government), at most VOTES_PER_AREA per area: decided votes first, then by meeting and second.
# $1 topic_id, $2 state (or null).
# #3311: a read vote is matched to the rule vote the transcript's own words gave (meeting_vote) at the same video, the
# nearest one within RULE_VOTE_WINDOW_SECONDS. A spoken tally (ayes AND nays) wins over the read's; the read's own counts
# are kept in read_ayes / read_nays where they differ. A voice vote with no opposition and no tally is served as that,
# never as invented counts. Both feed the area's split / unanimous counts through the effective columns below.
RULE_VOTE_WINDOW_SECONDS = 120

# The transcript tally wins only when it counts at least as many voters as the read's: a roll call whose captions
# caught 3 of 4 answers, or the rule-suspension roll call just before the item's own vote, never replaces a fuller
# tally (eNWbpVhnGDk: rule 3-0 at 6041 s vs read 4-0 at 6133 s keeps 4-0).
_RULE_COLUMNS = """rv.ayes AS rule_ayes, rv.nays AS rule_nays, rv.abstentions AS rule_abstain,
               coalesce(rv.no_opposition, false) AS rule_no_opposition,
               (rv.ayes IS NOT NULL AND rv.nays IS NOT NULL
                AND (v.ayes IS NULL OR v.nays IS NULL OR rv.ayes + rv.nays >= v.ayes + v.nays)) AS rule_wins,"""
_RULE_JOIN = (
    """
        LEFT JOIN LATERAL (
            SELECT mv.ayes, mv.nays, mv.abstentions, mv.no_opposition
            FROM meeting_vote mv
            WHERE mv.video_id = v.video_id AND v.start_seconds IS NOT NULL AND mv.start_seconds IS NOT NULL
              AND abs(mv.start_seconds - v.start_seconds) <= """
    + str(RULE_VOTE_WINDOW_SECONDS)
    + """
            ORDER BY abs(mv.start_seconds - v.start_seconds), mv.vote_no
            LIMIT 1
        ) rv ON true"""
)
_NO_RULE_COLUMNS = """NULL::int AS rule_ayes, NULL::int AS rule_nays, NULL::int AS rule_abstain,
               false AS rule_no_opposition, false AS rule_wins,"""


def _votes_sql(with_rule: bool) -> str:
    return (
        """
    WITH v AS (
        SELECT v.video_id, v.video_url, v.start_seconds, v.item_title, v.citation, v.ayes, v.nays, v.abstain,
               v.derived_outcome AS result,
               CASE WHEN v.motion_by ~* '^(s|speaker[ _]?)[0-9]+$' THEN NULL ELSE v.motion_by END AS motion_by,
               CASE WHEN v.second_by ~* '^(s|speaker[ _]?)[0-9]+$' THEN NULL ELSE v.second_by END AS second_by,
               r.jurisdiction_name,
               """
        + (_RULE_COLUMNS if with_rule else _NO_RULE_COLUMNS)
        + """
               """
        + _AREA.format(a="r")
        + """ AS area_id
        FROM meeting_reading_vote v
        JOIN meeting_reading m
          ON m.video_id = v.video_id AND m.prompt_version = v.prompt_version AND m.is_public_meeting IS NOT FALSE
        JOIN """
        + _READ_PLACES
        + """ r ON r.jurisdiction_id = v.jurisdiction_id
        LEFT JOIN jurisdiction_county_crosswalk x ON x.geoid = r.geoid AND x.state_code = r.state_code"""
        + (_RULE_JOIN if with_rule else "")
        + """
        WHERE v.topic_id = $1 AND ($2::text IS NULL OR r.state_code = $2::text)
          -- #3167: only topics Pass 2 asks questions about, as topic_place_reading counts votes
          AND v.topic_id IN (SELECT topic_id FROM topic_question)
    ), e AS (
        SELECT v.video_id, v.video_url, v.start_seconds, v.item_title, v.citation, v.result, v.motion_by, v.second_by,
               v.jurisdiction_name, v.area_id,
               CASE WHEN v.rule_wins THEN v.rule_ayes ELSE v.ayes END AS ayes,
               CASE WHEN v.rule_wins THEN v.rule_nays ELSE v.nays END AS nays,
               CASE WHEN v.rule_wins THEN v.rule_abstain ELSE v.abstain END AS abstain,
               CASE WHEN v.rule_wins
                         AND (v.ayes IS DISTINCT FROM v.rule_ayes OR v.nays IS DISTINCT FROM v.rule_nays) THEN v.ayes END AS read_ayes,
               CASE WHEN v.rule_wins
                         AND (v.ayes IS DISTINCT FROM v.rule_ayes OR v.nays IS DISTINCT FROM v.rule_nays) THEN v.nays END AS read_nays,
               CASE WHEN v.rule_wins THEN 'transcript'
                    WHEN v.ayes IS NOT NULL AND v.nays IS NOT NULL THEN 'reading' END AS tally_source,
               (v.rule_no_opposition AND NOT v.rule_wins
                    AND NOT (v.ayes IS NOT NULL AND v.nays IS NOT NULL)) AS voice_vote_no_opposition
        FROM v
    )
    SELECT * FROM (
        SELECT e.*,
            -- #3285: counted over every vote of the area, not only the VOTES_PER_AREA shown; a tally is ayes AND nays
            count(*) FILTER (WHERE e.ayes IS NOT NULL AND e.nays > 0) OVER (PARTITION BY e.area_id) AS area_votes_split,
            -- #3311: a voice vote with no opposition counts as unanimous, never as split
            count(*) FILTER (WHERE (e.ayes IS NOT NULL AND e.nays = 0) OR e.voice_vote_no_opposition)
                OVER (PARTITION BY e.area_id) AS area_votes_unanimous,
            row_number() OVER (
            PARTITION BY e.area_id
            ORDER BY (e.result IN ('passed', 'failed')) DESC, e.video_id, e.start_seconds NULLS LAST
        ) AS n
        FROM e
    ) t WHERE n <= """
        + str(VOTES_PER_AREA)
        + """
"""
    )


_VOTES_SQL = _votes_sql(True)
# A serving copy without public.meeting_vote: the reads' own tallies, as before #3311.
_VOTES_SQL_READ_ONLY = _votes_sql(False)
# #3036: windowed vote queries ($3 = since_date).
_VOTES_WINDOW_SQL = _VOTES_SQL.replace(
    "AND v.topic_id IN (SELECT topic_id FROM topic_question)",
    "AND v.topic_id IN (SELECT topic_id FROM topic_question)"
    + _video_window_sql("$3", "v.video_id"),
)
_VOTES_WINDOW_READ_ONLY_SQL = _VOTES_SQL_READ_ONLY.replace(
    "AND v.topic_id IN (SELECT topic_id FROM topic_question)",
    "AND v.topic_id IN (SELECT topic_id FROM topic_question)"
    + _video_window_sql("$3", "v.video_id"),
)

# #3285: Open Publica's recorded votes on the topic's items (tally and the officials who voted no), in the scope. Only
# the data-centers topic ties votes to items (data_center_decision.item_id = openpublica_meeting_vote_id, source
# 'openpublica'); #3265's topic_summary_link ties a whole meeting to a topic, not an item, so it can't place a vote.
# $1 topic_id (not read), $2 state (or null). Read from the public views, never gold.
_OPENPUBLICA_TOPICS = frozenset({"data-centers"})
_OPENPUBLICA_VOTES_SQL = (
    """
    SELECT r.openpublica_meeting_vote_id, r.video_id, r.video_url, r.meeting_url, r.item_title, r.ayes, r.nays,
           r.result, r.members_opposed, r.jurisdiction_name, r.meeting_date,
           """
    + _AREA.format(a="r")
    + """ AS area_id
    FROM (
        SELECT v.openpublica_meeting_vote_id, 'openpublica:' || m.meeting_id AS video_id, m.video_url,
               m.openpublica_url AS meeting_url, v.item_label AS item_title, v.yes_count AS ayes,
               v.no_count AS nays, v.outcome AS result, v.members_opposed, m.jurisdiction_name, m.meeting_date,
               m.state_code, j.jurisdiction_type, j.geoid
        FROM data_center_decision d
        JOIN openpublica_meeting_vote v ON v.openpublica_meeting_vote_id = d.item_id
        JOIN meeting_openpublica m ON m.meeting_id = v.meeting_id
        LEFT JOIN jurisdictions j ON j.jurisdiction_id = m.jurisdiction_id
        WHERE d.source = 'openpublica' AND $1::int IS NOT NULL AND ($2::text IS NULL OR m.state_code = $2::text)
    ) r
    LEFT JOIN jurisdiction_county_crosswalk x ON x.geoid = r.geoid AND x.state_code = r.state_code
"""
)
_OPENPUBLICA_VOTES_WINDOW_SQL = _OPENPUBLICA_VOTES_SQL.replace(
    "AND ($2::text IS NULL OR m.state_code = $2::text)",
    "AND ($2::text IS NULL OR m.state_code = $2::text) AND m.meeting_date >= $3::date",
)

# #3195: per meeting and question, the sides the public and the officials took (said, not voted), on the question $3
# (under all, any of the topic's questions, $4). Same read meetings as topic_place_reading counts.
_MEETING_SIDES = (
    """
    WITH s AS (
        SELECT s.video_id, s.prompt_version, s.proposition_slug, s.jurisdiction_id,
               bool_or(s.speaker_group = 'public' AND s.side = 'for')       AS pf,
               bool_or(s.speaker_group = 'public' AND s.side = 'against')   AS pa,
               bool_or(s.speaker_group = 'official' AND s.side = 'for')     AS ofr,
               bool_or(s.speaker_group = 'official' AND s.side = 'against') AS oa
        FROM meeting_reading_side s
        JOIN meeting_reading m
          ON m.video_id = s.video_id AND m.prompt_version = s.prompt_version AND m.is_public_meeting IS NOT FALSE
        WHERE s.side IN ('for', 'against') AND s.speaker_group IN ('public', 'official')
          AND ($2::text IS NULL OR s.state_code = $2::text)
          AND (s.proposition_slug = $3 OR ($3 = 'all' AND s.proposition_slug = ANY($4::text[])))
        GROUP BY 1, 2, 3, 4
    ),
    q AS (
        SELECT s.*,
               (pf AND NOT pa AND oa AND NOT ofr) OR (pa AND NOT pf AND ofr AND NOT oa) AS divergent,
               (pf AND NOT pa AND ofr AND NOT oa) OR (pa AND NOT pf AND oa AND NOT ofr) AS same,
               (pf OR pa) AND (ofr OR oa)                                                 AS both_sided
        FROM s
    ),
    placed AS (
        SELECT q.*, r.jurisdiction_name, """
    + _AREA.format(a="r")
    + """ AS area_id
        FROM q
        JOIN """
    + _READ_PLACES
    + """ r ON r.jurisdiction_id = q.jurisdiction_id
        LEFT JOIN jurisdiction_county_crosswalk x ON x.geoid = r.geoid AND x.state_code = r.state_code
    )
"""
)

_DIVERGENCE_SQL = (
    _MEETING_SIDES
    + """
    , meeting AS (
        SELECT area_id, video_id, bool_or(divergent) AS divergent, bool_or(same) AS same, bool_or(both_sided) AS both_sided
        FROM placed GROUP BY 1, 2
    )
    SELECT area_id,
           count(*) FILTER (WHERE divergent)::int                AS divergent_meetings,
           count(*) FILTER (WHERE same AND NOT divergent)::int   AS same_side_meetings,
           count(*) FILTER (WHERE both_sided)::int               AS both_sided_meetings
    FROM meeting
    GROUP BY 1
"""
)

# The quotes behind divergent_meetings: the public's and the officials' sides on each divergent (meeting, question),
# served text only, at most QUOTES_PER_AREA per area, ordered by meeting and second.
_DIVERGENCE_QUOTES_SQL = (
    _MEETING_SIDES
    + """
    SELECT * FROM (
        SELECT s.video_id, s.video_url, s.start_seconds, s.proposition_slug, s.side, s.speaker_group,
               s.speaker_display, s.quote_served AS quote, p.jurisdiction_name, p.area_id,
               row_number() OVER (PARTITION BY p.area_id ORDER BY s.video_id, s.start_seconds NULLS LAST) AS n
        FROM placed p
        JOIN meeting_reading_side s
          ON s.video_id = p.video_id AND s.prompt_version = p.prompt_version AND s.proposition_slug = p.proposition_slug
        WHERE p.divergent AND s.side IN ('for', 'against') AND s.speaker_group IN ('public', 'official')
          AND s.quote_served IS NOT NULL
    ) t WHERE n <= """
    + str(QUOTES_PER_AREA)
    + """
"""
)
_DIVERGENCE_WINDOW_SQL = _DIVERGENCE_SQL.replace(
    "AND (s.proposition_slug = $3 OR ($3 = 'all' AND s.proposition_slug = ANY($4::text[])))",
    "AND (s.proposition_slug = $3 OR ($3 = 'all' AND s.proposition_slug = ANY($4::text[])))"
    + _video_window_sql("$5", "s.video_id"),
)
_DIVERGENCE_QUOTES_WINDOW_SQL = _DIVERGENCE_QUOTES_SQL.replace(
    "AND (s.proposition_slug = $3 OR ($3 = 'all' AND s.proposition_slug = ANY($4::text[])))",
    "AND (s.proposition_slug = $3 OR ($3 = 'all' AND s.proposition_slug = ANY($4::text[])))"
    + _video_window_sql("$5", "s.video_id"),
)


def pick_question(
    asked: str | None,
    slugs: list[str],
    sided: dict[str, int],
    divided: dict[str, int] | None = None,
) -> tuple[str, str]:
    """(question, default_reason). An asked slug must be the topic's own (or ``all``); with none asked, the question on
    which the public was most divided in scope (#3346: we look for disagreement), ties to the most sided, then the
    menu's order; where no question divides the public, the one with the most sided meetings; else ``all``."""
    if asked:
        if asked != ALL and asked not in slugs:
            raise HTTPException(
                status_code=422, detail="question is not one of this topic's questions."
            )
        return asked, "explicit"
    divided = divided or {}
    split = max(
        slugs,
        key=lambda s: (divided.get(s, 0), sided.get(s, 0), -slugs.index(s)),
        default=None,
    )
    if split is not None and divided.get(split, 0) > 0:
        return split, "most_divided"
    best = max(slugs, key=lambda s: (sided.get(s, 0), -slugs.index(s)), default=None)
    if best is not None and sided.get(best, 0) > 0:
        return best, "most_sides"
    return ALL, "no_sides"


def _quote(q: dict[str, Any]) -> ReadQuote:
    return ReadQuote(**{k: q.get(k) for k in ReadQuote.model_fields})


def shape_area(
    row: dict[str, Any],
    quotes: list[dict[str, Any]],
    votes: list[dict[str, Any]] | None = None,
    divergence_quotes: list[dict[str, Any]] | None = None,
    reasons: list[dict[str, Any]] | None = None,
) -> ReadArea:
    counts = {f: int(row.get(f) or 0) for f in _COUNT_FIELDS}
    # #3195: votes are on the topic's items, the same for every question.
    return ReadArea(
        area_id=str(row["area_id"]),
        name=row.get("name"),
        governments=[g for g in (row.get("governments") or []) if g],
        quotes=[_quote(q) for q in quotes],
        votes=[
            ReadVote(
                **{k: v.get(k) for k in ReadVote.model_fields if k != "source"},
                source=v.get("source") or "reading",
            )
            for v in votes or []
        ],
        divergence_quotes=[_quote(q) for q in divergence_quotes or []],
        votes_passed=int(row.get("votes_passed") or 0),
        votes_failed=int(row.get("votes_failed") or 0),
        votes_split=int(row.get("votes_split") or 0),
        votes_unanimous=int(row.get("votes_unanimous") or 0),
        includes_openpublica=bool(row.get("includes_openpublica")),
        **counts,
        **shape_reasons(reasons or []),
    )


def _person(p: dict[str, Any]) -> ReasonPerson:
    voice = p.get("voice")
    role: Literal["resident", "applicant", "official"] = (
        "applicant" if voice == "applicant" else "official" if voice == "official" else "resident"
    )
    rep_org = None if role == "official" else p.get("representing_organization")
    return ReasonPerson(
        display=p.get("speaker_display"),
        role=role,
        place=p.get("jurisdiction_name"),
        quote=p.get("quote"),
        video_id=p.get("video_id"),
        video_url=p.get("video_url"),
        start_seconds=p.get("start_seconds"),
        person_id=p.get("person_id") if role == "official" else None,
        representing_organization=rep_org,
        representative_role=p.get("representative_role") if rep_org else None,
        master_org_id=p.get("master_org_id") if rep_org else None,
    )


def shape_reasons(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """One place's reason rows as the ReadReasons fields: listed reasons most speakers first (then the list's order), at
    most REASONS_PER_SIDE per side and voice, each with its one served quote; the residents who gave no reason or one off
    the list, per side; the list version. Each listed reason carries its card (#3595): moral_evaluation, cause,
    everyday_frame, people_count and the ``people`` rows attached to it. Nothing here is made up: no rows gives empty
    lists and null."""
    reasons: list[ReadReason] = []
    none = {"for": 0, "against": 0}
    other = {"for": 0, "against": 0}
    listed = [
        r
        for r in rows
        if r.get("reason_kind") == "reason" and r.get("reason_id") and r.get("label")
    ]
    listed.sort(
        key=lambda r: (
            r.get("decision_context") or "",
            r["side"],
            r.get("voice") or "resident",
            -int(r.get("speakers") or 0),
            r.get("display_order") or 99,
            r["reason_id"],
        )
    )
    taken: dict[tuple[str, str, str], int] = {}
    for r in listed:
        ctx = r.get("decision_context") or ""
        voice = r.get("voice") or "resident"
        key = (ctx, r["side"], voice)
        if taken.get(key, 0) >= REASONS_PER_SIDE:
            continue
        taken[key] = taken.get(key, 0) + 1
        speakers = int(r.get("speakers") or 0)
        reasons.append(
            ReadReason(
                side=r["side"],
                voice=voice,
                decision_context=r.get("decision_context"),
                reason_id=r["reason_id"],
                label=r["label"],
                family=r.get("family_label"),
                speakers=speakers,
                meetings=int(r.get("meetings") or 0),
                quote=r.get("example_quote"),
                speaker_display=r.get("example_speaker_display"),
                video_id=r.get("example_video_id"),
                video_url=r.get("example_video_url"),
                start_seconds=r.get("example_start_seconds"),
                moral_evaluation=r.get("moral_evaluation"),
                cause=r.get("cause"),
                everyday_frame=r.get("everyday_frame"),
                people_count=speakers,
                people=[_person(p) for p in (r.get("people") or [])][
                    :PEOPLE_PER_REASON
                ],
            )
        )
    for r in rows:
        if (r.get("voice") or "resident") != "resident" or r.get("side") not in none:
            continue
        if r.get("reason_kind") == "no_reason_given":
            none[r["side"]] += int(r.get("speakers") or 0)
        elif r.get("reason_kind") == "other":
            other[r["side"]] += int(r.get("speakers") or 0)
    versions = [
        int(r["list_version"]) for r in rows if r.get("list_version") is not None
    ]
    return {
        "reasons": reasons,
        "no_reason_speakers": SideCounts(**none),
        "other_reason_speakers": SideCounts(**other),
        "reason_list_version": max(versions) if versions else None,
    }


def sum_counts(rows: list[dict[str, Any]]) -> ReadCounts:
    out = {f: sum(int(r.get(f) or 0) for r in rows) for f in _COUNT_FIELDS}
    out["votes_passed"] = sum(int(r.get("votes_passed") or 0) for r in rows)
    out["votes_failed"] = sum(int(r.get("votes_failed") or 0) for r in rows)
    out["votes_split"] = sum(int(r.get("votes_split") or 0) for r in rows)
    out["votes_unanimous"] = sum(int(r.get("votes_unanimous") or 0) for r in rows)
    return ReadCounts(
        **out, includes_openpublica=any(r.get("includes_openpublica") for r in rows)
    )


def _names(value: Any) -> list[str] | None:
    """members_opposed as a list of names: jsonb arrives as text unless a codec is set. None stays None."""
    if value is None:
        return None
    if isinstance(value, (str, bytes)):
        try:
            value = json.loads(value)
        except ValueError:
            return None
    if not isinstance(value, list):
        return None
    return [str(n).strip() for n in value if n and str(n).strip()]


def _tally_kind(v: dict[str, Any]) -> str | None:
    """'split' / 'unanimous' for a vote with a recorded tally (both counts), else None: no tally is in neither."""
    ayes, nays = v.get("ayes"), v.get("nays")
    if ayes is None or nays is None:
        return "unanimous" if v.get("voice_vote_no_opposition") else None
    return "split" if nays > 0 else "unanimous"


def merge_votes(
    reads: list[dict[str, Any]], openpublica: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """One area's shown votes: decided first, then those with a tally, then reads before Open Publica, by meeting
    and second; at most VOTES_PER_AREA. Open Publica's yes/no counts are the ayes/nays."""
    merged = [{**v, "source": "reading"} for v in reads] + [
        {
            **v,
            "source": "openpublica",
            "tally_source": "openpublica"
            if v.get("ayes") is not None and v.get("nays") is not None
            else None,
            "members_opposed": _names(v.get("members_opposed")),
        }
        for v in openpublica
    ]
    merged.sort(
        key=lambda v: (
            v.get("result") not in ("passed", "failed", "approved"),
            _tally_kind(v) is None,
            v["source"] != "reading",
            str(v.get("video_id") or ""),
            v.get("start_seconds") if v.get("start_seconds") is not None else 10**9,
        )
    )
    return merged[:VOTES_PER_AREA]


def _by_area(rows: list[dict[str, Any]]) -> dict[str | None, list[dict[str, Any]]]:
    out: dict[str | None, list[dict[str, Any]]] = {}
    for r in rows:
        out.setdefault(r.get("area_id"), []).append(r)
    return out


READINGS_CACHE_TTL_S = 60.0


_NOT_PUBLISHED = (
    asyncpg.exceptions.UndefinedTableError,
    asyncpg.exceptions.UndefinedColumnError,
)


async def _problem_statement(conn: Any, topic_id: int) -> str | None:
    """The topic's problem statement (#3595), or null when none is written or the serving copy predates it."""
    try:
        value = await conn.fetchval(_PROBLEM_SQL, topic_id)
    except _NOT_PUBLISHED as e:
        logger.warning(
            "topic question readings: problem statement not published ({})", e
        )
        return None
    text = str(value or "").strip()
    return text or None


async def _question_rows(conn: Any, topic_id: int) -> list[dict[str, Any]]:
    """Fetch topic questions with question_kind (#5967), falling back cleanly on older serving schemas."""
    try:
        return [dict(r) for r in await conn.fetch(_QUESTIONS_SQL, topic_id)]
    except asyncpg.exceptions.UndefinedColumnError as e:
        logger.warning("topic question readings: question_kind not published ({})", e)
        return [dict(r) for r in await conn.fetch(_QUESTIONS_SQL_LEGACY, topic_id)]


async def _reason_rows(
    conn: Any, chosen: str, state_code: str | None
) -> list[dict[str, Any]]:
    """The question's reason rows in scope (#3566), each listed reason with its card's people attached (#3595). A
    serving copy without the card columns falls back to the plain reasons; one without the tags gives none."""
    try:
        rows = [dict(r) for r in await conn.fetch(_REASONS_SQL, chosen, state_code)]
    except asyncpg.exceptions.UndefinedColumnError as e:
        logger.warning(
            "topic question readings: decision_context not published ({})", e
        )
        try:
            rows = [
                dict(r)
                for r in await conn.fetch(_REASONS_SQL_NO_CONTEXT, chosen, state_code)
            ]
        except asyncpg.exceptions.UndefinedColumnError as e2:
            logger.warning(
                "topic question readings: reason cards not published ({})", e2
            )
            try:
                return [
                    dict(r)
                    for r in await conn.fetch(_REASONS_SQL_V1, chosen, state_code)
                ]
            except _NOT_PUBLISHED as e3:
                logger.warning(
                    "topic question readings: side reasons not published ({})", e3
                )
                return []
    except asyncpg.exceptions.UndefinedTableError as e:
        # #3566: the side-reason tags are not in this serving copy yet; the counts and quotes stand.
        logger.warning("topic question readings: side reasons not published ({})", e)
        return []
    ids = [
        r["topic_place_reason_id"]
        for r in rows
        if r.get("reason_kind") == "reason" and r.get("topic_place_reason_id")
    ]
    if not ids:
        return rows
    try:
        people = await conn.fetch(_REASON_PEOPLE_SQL, ids, PEOPLE_PER_REASON)
    except asyncpg.exceptions.UndefinedColumnError as e:
        logger.warning("topic question readings: reason person org/id columns not published ({})", e)
        try:
            people = await conn.fetch(_REASON_PEOPLE_SQL_LEGACY, ids, PEOPLE_PER_REASON)
        except _NOT_PUBLISHED as e2:
            logger.warning("topic question readings: reason people not published ({})", e2)
            return rows
    except _NOT_PUBLISHED as e:
        logger.warning("topic question readings: reason people not published ({})", e)
        return rows
    by_card: dict[str, list[dict[str, Any]]] = {}
    for p in people:
        by_card.setdefault(p["topic_place_reason_id"], []).append(dict(p))
    for r in rows:
        r["people"] = by_card.get(r.get("topic_place_reason_id") or "", [])
    return rows


# The same table the panel lists its questions from, so the explorer tile's count matches it (#5103).
_QUESTION_COUNTS_SQL = """
    SELECT c.query_id AS topic_slug, count(*) AS questions
    FROM topic_question q JOIN civicsearch_topic c ON c.topic_id = q.topic_id
    GROUP BY c.query_id
"""


@router.get("/question-counts", response_model=dict[str, int])
async def topic_question_counts() -> dict[str, int]:
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        return {r["topic_slug"]: r["questions"] for r in await conn.fetch(_QUESTION_COUNTS_SQL)}


@router.get("/{topic}/town-sides", response_model=TopicTownSides)
async def topic_town_sides(
    topic: str = Path(..., description="Topic slug or numeric id."),
    town_id: str = Query(..., description=TOWN_ID_HELP),
) -> TopicTownSides:
    """Which side public speakers took on a topic's questions, in one town, its county and its school boards (#5831), from
    the rows and the pick of ``question-readings?window=all``. Counts only."""
    key = _topic_key(topic)
    with tracer.start_as_current_span("topic-town-sides") as span:
        span.set_attribute("topics.topic", key)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                t = await conn.fetchrow(_TOPIC_SQL, key)
                if t is None:
                    raise HTTPException(status_code=404, detail="Unknown topic.")
                topic_id, slug = int(t["topic_id"]), str(t["query_id"] or key)
                town = await town_governments(conn, town_id)
                empty = TopicTownSides(town=town.served, topic_id=topic_id, topic_slug=slug)
                try:
                    questions = [
                        QuestionRef(
                            slug=r["proposition_slug"],
                            **{k: r.get(k) for k in ("label", "for_label", "against_label", "question_kind")},
                        )
                        for r in await _question_rows(conn, topic_id)
                    ]
                    if not questions:
                        return empty
                    rows = {r["proposition_slug"]: r for r in await conn.fetch(_TOWN_SIDED_SQL, topic_id, town.ids)}
                    sided = {k: int(r["sided"] or 0) for k, r in rows.items()}
                    divided = {k: int(r["divided"] or 0) for k, r in rows.items()}
                    chosen, _ = pick_question(None, [q.slug for q in questions], sided, divided)
                    totals = await conn.fetchrow(_TOWN_TOTALS_SQL, topic_id, town.ids, chosen)
                except _NOT_PUBLISHED as e:
                    logger.warning("topic town sides: relation not published yet ({})", e)
                    return empty
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("topic town sides failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="The meeting reads are unavailable right now.") from exc
    return TopicTownSides(
        town=town.served,
        topic_id=topic_id,
        topic_slug=slug,
        available=True,
        question=chosen,
        question_label=next((q.label for q in questions if q.slug == chosen), None),
        questions=questions,
        sided_by_question={q.slug: sided.get(q.slug, 0) for q in questions},
        sides_by_question={
            q.slug: QuestionSides(**{f: int(rows[q.slug][f] or 0) for f in QuestionSides.model_fields}) if q.slug in rows else QuestionSides()
            for q in questions
        },
        totals=TownSideTotals(**dict(totals)) if totals else TownSideTotals(),
    )


@router.get("/{topic}/question-readings", response_model=TopicQuestionReadings)
async def topic_question_readings(
    topic: str = Path(..., description="Topic slug or numeric id."),
    state: str | None = Query(
        None, description="2-letter state code: counties of the state. Absent: states."
    ),
    question: str | None = Query(
        None,
        description="A sub-question slug of the topic, or 'all'. Absent: the default.",
    ),
    window: ReadWindow = Query(
        "quarter",
        description="Time window: 'quarter' (past 92 days, default), 'year' (past 366 days), or 'all' (#3036).",
    ),
) -> TopicQuestionReadings:
    # #3406: the marts change on a pipeline run, so a minute's reuse (shared by concurrent callers) never shows stale reads.
    return await cached_call(
        ("question-readings", topic, state, question, window),
        READINGS_CACHE_TTL_S,
        lambda: _topic_question_readings_uncached(topic, state, question, window),
    )


async def _topic_question_readings_uncached(
    topic: str, state: str | None, question: str | None, window: ReadWindow = "quarter"
) -> TopicQuestionReadings:
    key = _topic_key(topic)
    state_code = _state_code(state)
    asked = question.strip() if question and question.strip() else None
    level: Literal["county", "state"] = "county" if state_code else "state"
    active_window: ReadWindow = window
    since_date: date | None = window_since(window)
    with tracer.start_as_current_span("topic-question-readings") as span:
        span.set_attribute("topics.topic", key)
        span.set_attribute("topics.state", state_code or "")
        span.set_attribute("topics.window", window)
        empty = TopicQuestionReadings(
            topic_slug=key,
            state_code=state_code,
            state=_state_name(None, state_code),
            area_level=level,
            window=active_window,
            since=since_date.isoformat() if since_date else None,
        )
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                t = await conn.fetchrow(_TOPIC_SQL, key)
                if t is None:
                    raise HTTPException(status_code=404, detail="Unknown topic.")
                topic_id = int(t["topic_id"])
                empty.topic_id = topic_id
                questions = [
                    QuestionRef(
                        slug=r["proposition_slug"],
                        label=r["label"],
                        for_label=r.get("for_label"),
                        against_label=r.get("against_label"),
                        question_kind=r.get("question_kind"),
                    )
                    for r in await _question_rows(conn, topic_id)
                ]
                slugs = [q.slug for q in questions]
                if not questions:
                    if asked and asked != ALL:
                        raise HTTPException(
                            status_code=422, detail="This topic has no read questions."
                        )
                    return empty
                if since_date is not None:
                    try:
                        sided_rows = await conn.fetch(
                            _SIDED_WINDOW_SQL, topic_id, state_code, since_date
                        )
                    except (
                        asyncpg.exceptions.UndefinedTableError,
                        asyncpg.exceptions.UndefinedColumnError,
                    ) as e:
                        # #3036: never mislabel all-time counts as a recent window when topic_meeting_reading is absent.
                        logger.warning(
                            "topic question readings: topic_meeting_reading not published yet ({}); serving window='all'",
                            e,
                        )
                        active_window = "all"
                        since_date = None
                        sided_rows = await conn.fetch(_SIDED_SQL, topic_id, state_code)
                else:
                    sided_rows = await conn.fetch(_SIDED_SQL, topic_id, state_code)
                sided = {
                    r["proposition_slug"]: int(r["sided"] or 0) for r in sided_rows
                }
                divided = {
                    r["proposition_slug"]: int(r.get("divided") or 0)
                    for r in sided_rows
                }
                sides = {
                    r["proposition_slug"]: QuestionSides(
                        **{f: int(r.get(f) or 0) for f in QuestionSides.model_fields}
                    )
                    for r in sided_rows
                }
                chosen, reason = pick_question(asked, slugs, sided, divided)
                if since_date is not None:
                    rows = [
                        dict(r)
                        for r in await conn.fetch(
                            _AREAS_WINDOW_SQL, topic_id, state_code, chosen, since_date
                        )
                    ]
                    found_total = int(
                        await conn.fetchval(
                            _FOUND_WINDOW_SQL, topic_id, state_code, since_date
                        )
                        or 0
                    )
                    quote_rows = [
                        dict(r)
                        for r in await conn.fetch(
                            _QUOTES_WINDOW_SQL,
                            topic_id,
                            state_code,
                            chosen,
                            slugs,
                            since_date,
                        )
                    ]
                    try:
                        vote_rows = [
                            dict(r)
                            for r in await conn.fetch(
                                _VOTES_WINDOW_SQL, topic_id, state_code, since_date
                            )
                        ]
                    except (
                        asyncpg.exceptions.UndefinedTableError,
                        asyncpg.exceptions.UndefinedColumnError,
                    ) as e:
                        logger.warning(
                            "topic question readings: rule votes not published ({})", e
                        )
                        vote_rows = [
                            dict(r)
                            for r in await conn.fetch(
                                _VOTES_WINDOW_READ_ONLY_SQL,
                                topic_id,
                                state_code,
                                since_date,
                            )
                        ]
                    op_rows: list[dict[str, Any]] = []
                    if str(t["query_id"] or key) in _OPENPUBLICA_TOPICS:
                        with tracer.start_as_current_span(
                            "topic-question-readings.openpublica-votes"
                        ):
                            op_rows = [
                                dict(r)
                                for r in await conn.fetch(
                                    _OPENPUBLICA_VOTES_WINDOW_SQL,
                                    topic_id,
                                    state_code,
                                    since_date,
                                )
                            ]
                    divergence = {
                        r["area_id"]: dict(r)
                        for r in await conn.fetch(
                            _DIVERGENCE_WINDOW_SQL,
                            topic_id,
                            state_code,
                            chosen,
                            slugs,
                            since_date,
                        )
                    }
                    divergence_quote_rows = [
                        dict(r)
                        for r in await conn.fetch(
                            _DIVERGENCE_QUOTES_WINDOW_SQL,
                            topic_id,
                            state_code,
                            chosen,
                            slugs,
                            since_date,
                        )
                    ]
                else:
                    rows = [
                        dict(r)
                        for r in await conn.fetch(
                            _AREAS_SQL, topic_id, state_code, chosen
                        )
                    ]
                    found_total = int(
                        await conn.fetchval(_FOUND_SQL, topic_id, state_code) or 0
                    )
                    quote_rows = [
                        dict(r)
                        for r in await conn.fetch(
                            _QUOTES_SQL, topic_id, state_code, chosen, slugs
                        )
                    ]
                    try:
                        vote_rows = [
                            dict(r)
                            for r in await conn.fetch(
                                _VOTES_SQL, topic_id, state_code
                            )
                        ]
                    except (
                        asyncpg.exceptions.UndefinedTableError,
                        asyncpg.exceptions.UndefinedColumnError,
                    ) as e:
                        # #3311: no rule votes in this serving copy; the reads' own tallies stand.
                        logger.warning(
                            "topic question readings: rule votes not published ({})", e
                        )
                        vote_rows = [
                            dict(r)
                            for r in await conn.fetch(
                                _VOTES_SQL_READ_ONLY, topic_id, state_code
                            )
                        ]
                    op_rows = []
                    if str(t["query_id"] or key) in _OPENPUBLICA_TOPICS:
                        with tracer.start_as_current_span(
                            "topic-question-readings.openpublica-votes"
                        ):
                            op_rows = [
                                dict(r)
                                for r in await conn.fetch(
                                    _OPENPUBLICA_VOTES_SQL, topic_id, state_code
                                )
                            ]
                    divergence = {
                        r["area_id"]: dict(r)
                        for r in await conn.fetch(
                            _DIVERGENCE_SQL, topic_id, state_code, chosen, slugs
                        )
                    }
                    divergence_quote_rows = [
                        dict(r)
                        for r in await conn.fetch(
                            _DIVERGENCE_QUOTES_SQL, topic_id, state_code, chosen, slugs
                        )
                    ]
                problem_statement = await _problem_statement(conn, topic_id)
                reason_rows: list[dict[str, Any]] = []
                # #3036: topic_place_reason is all-time (no meeting_date), so never mix it into a narrowed window.
                if chosen != ALL and active_window == "all":
                    reason_rows = await _reason_rows(conn, chosen, state_code)
        except HTTPException:
            raise
        except (
            asyncpg.exceptions.UndefinedTableError,
            asyncpg.exceptions.UndefinedColumnError,
        ) as e:
            # The reads are local until the owner publishes them: a serving copy without them shows the meetings only.
            logger.warning(
                "topic question readings: relation not published yet ({})", e
            )
            return empty
        except Exception as exc:
            logger.exception("topic question readings failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="The meeting reads are unavailable right now."
            ) from exc

        by_area = _by_area(quote_rows)
        # #3566: the scope's own reason rows (national, or the state) and each area's (a state, or a county).
        scope_level = "state" if state_code else "national"
        area_level = "county" if state_code else "state"
        scope_reasons = [r for r in reason_rows if r.get("place_level") == scope_level]
        reasons_by_area: dict[str | None, list[dict[str, Any]]] = {}
        for r in reason_rows:
            if r.get("place_level") == area_level:
                reasons_by_area.setdefault(r.get("place_key"), []).append(r)
        read_votes_by_area = _by_area(vote_rows)
        op_votes_by_area = _by_area(op_rows)
        votes_by_area: dict[str | None, list[dict[str, Any]]] = {}
        known = {r.get("area_id") for r in rows}
        for area_id in set(read_votes_by_area) | set(op_votes_by_area):
            reads = read_votes_by_area.get(area_id, [])
            ops = op_votes_by_area.get(area_id, [])
            votes_by_area[area_id] = merge_votes(reads, ops)
            # Tally counts cover every vote of the area, not only the ones shown.
            first = reads[0] if reads else {}
            if "area_votes_split" in first:
                split = int(first["area_votes_split"] or 0)
                unanimous = int(first["area_votes_unanimous"] or 0)
            else:
                split = sum(_tally_kind(v) == "split" for v in reads)
                unanimous = sum(_tally_kind(v) == "unanimous" for v in reads)
            split += sum(_tally_kind(v) == "split" for v in ops)
            unanimous += sum(_tally_kind(v) == "unanimous" for v in ops)
            if area_id in known:
                row = next(r for r in rows if r.get("area_id") == area_id)
            else:
                # An area with Open Publica votes and no read: it still shows its votes.
                row = {
                    "area_id": area_id,
                    "governments": sorted(
                        {
                            v["jurisdiction_name"]
                            for v in ops
                            if v.get("jurisdiction_name")
                        }
                    ),
                }
                rows.append(row)
                known.add(area_id)
            row["votes_split"], row["votes_unanimous"] = split, unanimous
        divergence_quotes_by_area = _by_area(divergence_quote_rows)
        for r in rows:
            for f in (
                "divergent_meetings",
                "same_side_meetings",
                "both_sided_meetings",
            ):
                r[f] = (divergence.get(r.get("area_id")) or {}).get(f, 0)
        placed = [r for r in rows if r.get("area_id")]
        unplaced = [r for r in rows if not r.get("area_id")]
        for r in placed:
            if level == "state":
                r["name"] = _state_name(None, r["area_id"])
        areas = sorted(
            (
                shape_area(
                    r,
                    by_area.get(r["area_id"], []),
                    votes_by_area.get(r["area_id"], []),
                    divergence_quotes_by_area.get(r["area_id"], []),
                    reasons_by_area.get(str(r["area_id"]), []),
                )
                for r in placed
            ),
            key=lambda a: (-a.meetings_read, a.area_id),
        )
        totals = sum_counts(rows)
        # meetings_found in the totals is the whole scope's, every government included (an area row has only the
        # areas where something was read).
        totals.meetings_found = found_total
        span.set_attribute("topics.read_areas", len(areas))
        loaded = max((r["loaded_at"] for r in rows if r.get("loaded_at")), default=None)
        return TopicQuestionReadings(
            topic_id=topic_id,
            topic_slug=str(t["query_id"] or key),
            state_code=state_code,
            state=_state_name(None, state_code),
            area_level=level,
            available=True,
            question=chosen,
            question_label=next((q.label for q in questions if q.slug == chosen), None),
            question_kind=next((q.question_kind for q in questions if q.slug == chosen), None),
            problem_statement=problem_statement,
            default_reason=reason,  # type: ignore[arg-type]
            sides_comparable=chosen != ALL,
            questions=questions,
            sided_by_question={q.slug: sided.get(q.slug, 0) for q in questions},
            sides_by_question={q.slug: sides.get(q.slug, QuestionSides()) for q in questions},
            totals=totals,
            unplaced=sum_counts(unplaced),
            areas=areas,
            window=active_window,
            since=since_date.isoformat() if since_date else None,
            loaded_at=_iso(loaded),
            **shape_reasons(scope_reasons),
        )
