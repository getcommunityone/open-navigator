"""
Civic-topic catalog API — GET /api/topics.

Serves the topic taxonomy (public.civicsearch_topic): a small, fixed list of
named topics, each with its query slug and the keyword set used to recall it.
Most are CivicSearch's (~75); a few are hand-curated (source = 'curated',
topic_id >= 100000, e.g. "Data centers", issue #500).

GET /api/topics/{topic_id}/meetings lists the meetings a curated topic's
keywords matched, each with a stored, highlighted verbatim passage
(public.topic_transcript_link, cut in dbt because production event_documents
carries no transcript content, #496). Reads the published serving view over gold
(resolves as public.civicsearch_topic / gold.civicsearch_topic via the
connection search_path, matching the other routes).

asyncpg gotcha: the pool has no JSONB codec, so `keyword_stats` arrives as a
TEXT blob and must be json.loads()'d before it is a real list.
"""
from __future__ import annotations

import asyncio
import functools
import json
import os
import re
import time
from datetime import date
from typing import Any, Dict, List, Literal, Mapping, Optional, Sequence
from urllib.parse import parse_qs, quote, urlsplit

import asyncpg
from core_lib.text import normalize_place_name, place_name_sql
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api import topic_readings as readings
from api.attribution_tier import TIER_FILTER, fetch_tier_aware
from api.content_safety import is_unsafe, safe_sql
from api.headline import HEADLINE_COLS, HeadlineFields, headline_fields, headline_join
from api.privacy_redaction import (
    DECISION_JSON_FIELDS,
    SNIPPET_FIELDS,
    TEXT_FIELDS,
    redact_response,
)
from api.routes.decision_people import DecisionPeople
from api.routes.jurisdiction_match import fetch_matched_places, jurisdiction_match_ctes
from api.routes.search_postgres import get_db_pool
from api.speaker_hide import (
    blank_hidden_speaker,
    hidden_passage_speaker_ids,
    passage_speaker_keys,
    without_hidden_speakers,
)
from api.student_events import not_student_event
from api.topic_actions import (
    DATA_CENTERS_TOPIC_ID,
    VOTE_SQL,
    meeting_labels_sql,
    topic_action_ctes,
)
from api.topic_readings import NeutralMode, TopicSide
from api.topic_registry import TOPIC_GROUPS, resolve_slug, topic_status

router = APIRouter(prefix="/api/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)


class TopicSummary(BaseModel):
    topic_id: int
    name: str
    query_id: Optional[str] = None
    keywords: List[str] = []
    # How many CivicSearch transcript snippets are tagged with this topic — the
    # "how often it comes up" signal the catalog is sorted by (desc).
    transcript_occurrences: int = 0
    # 'civicsearch' (CivicSearch taxonomy) or 'curated' (hand-authored, #500).
    source: str = "civicsearch"
    # Meetings (transcripts) whose text matched the topic, in the requested scope:
    # national / state / city (state+city → place grain). None = no count row.
    meeting_count: Optional[int] = None
    # One topic system (#1851): 'active' | 'merged' | 'retired' | 'inactive' (curated, not yet published, #2100). The default listing carries only active topics;
    # include_inactive=true adds merged and retired themes and inactive curated topics, with merged_into = the curated slug a merged theme maps to.
    status: Literal["active", "merged", "retired", "inactive"] = "active"
    merged_into: Optional[str] = None
    # Topic groups the topic sits in (#3131, seeds topic_group / topic_group_member), in group order; a topic can be in
    # several (public libraries: entertainment and education). Empty when it is in none.
    groups: List[str] = []


# Sorted by transcript occurrences (most-discussed first) so the browse flyout's
# top-N is the topics that actually come up most in the record; name breaks ties.
# keyword_stats is JSONB (returned as TEXT by this pool) — parsed below.
#
# $2 = optional 2-letter state code. $3 = optional city, normalized (core_lib.text.normalize_place_name) and
# compared whole to the normalized jurisdiction name (#1171); $4 = the bare city, to prefer an exact name match. When $3 is set, meeting_count and the existence
# filter come from browse_entity_place_transcript_count (city grain, #590).
# Otherwise (#4567) meeting_count is the dated meetings with a state in topic_meeting_year (national, or $2's state):
# the same count caption-facts and the topic maps use, so a topic shows one number everywhere. It is summed in one
# grouped pass (tmy), never a per-topic correlated subquery (7.6 s live: the view has no topic_id index). The browse
# marts (browse_transcript_count, browse_entity_state_…) are only the fallback for themes with no topic_meeting_year
# rows. The city branch stays on the place mart: it picks one exact place (#1026).
def _city_param(city: Optional[str]) -> Optional[str]:
    """The bound value for a city scope: the normalized place name, or None when blank (#1171)."""
    return (normalize_place_name(city) or None) if city else None


_TMY_CTE = """
    WITH tmy AS (
        SELECT m.topic_id, sum(m.meetings)::int AS meetings
        FROM topic_meeting_year m
        WHERE m.state_code IS NOT NULL
          AND $3::text IS NULL
          AND ($2::text IS NULL OR m.state_code = $2::text)
        GROUP BY m.topic_id
    )"""
# When topic_meeting_year can't be read, every count comes from the browse marts, as before #4567 (the topic maps fall
# back the same way, _fetch_topic_state_counts). Same parameters, so the caller binds both alike.
_NO_TMY_CTE = """
    WITH tmy AS (
        SELECT NULL::int AS topic_id, NULL::int AS meetings
        WHERE $3::text IS NULL AND $2::text IS NULL AND false
    )"""

_TOPICS_BODY = """
    SELECT t.topic_id, t.name, t.query_id, t.keyword_stats, t.transcript_occurrences,
           -- Defensive read: works before the `source` column reaches Neon.
           to_jsonb(t) ->> 'source' AS source,
           CASE
                WHEN $3::text IS NOT NULL THEN (
                    -- One place (#1026): "%Tuscaloosa%" also matches "Tuscaloosa City School District", and a
                    -- scalar subquery with two rows errors. Prefer the exact city name ($4), then the most meetings.
                    SELECT p.transcript_count FROM browse_entity_place_transcript_count p
                    WHERE p.entity_type = 'topic' AND p.entity_id = t.topic_id::text
                      AND p.state_code = $2::text
                      AND """ + place_name_sql("p.jurisdiction_name", "$3::text") + """
                    ORDER BY (lower(p.jurisdiction_name) = lower($4::text)) DESC, p.transcript_count DESC
                    LIMIT 1
                )
                WHEN $2::text IS NULL THEN COALESCE(tmy.meetings, (
                    SELECT n.transcript_count FROM browse_transcript_count n
                    WHERE n.entity_type = 'topic' AND n.entity_id = t.topic_id::text
                )) ELSE COALESCE(tmy.meetings, (
                    SELECT s.transcript_count FROM browse_entity_state_transcript_count s
                    WHERE s.entity_type = 'topic' AND s.entity_id = t.topic_id::text
                      AND s.state_code = $2::text
                )) END AS meeting_count
    FROM civicsearch_topic t
    LEFT JOIN tmy ON tmy.topic_id = t.topic_id
    WHERE ($1::text IS NULL OR t.name ILIKE $1)
      AND ($2::text IS NULL OR $3::text IS NOT NULL OR EXISTS (
            SELECT 1 FROM browse_entity_state_transcript_count b
            WHERE b.entity_type = 'topic'
              AND b.entity_id = t.topic_id::text
              AND b.state_code = $2::text
      ))
      AND ($3::text IS NULL OR EXISTS (
            SELECT 1 FROM browse_entity_place_transcript_count bp
            WHERE bp.entity_type = 'topic'
              AND bp.entity_id = t.topic_id::text
              AND bp.state_code = $2::text
              AND """ + place_name_sql("bp.jurisdiction_name", "$3::text") + """
      ))
    ORDER BY t.transcript_occurrences DESC NULLS LAST, t.name ASC
"""
_TOPICS_SQL = _TMY_CTE + _TOPICS_BODY
_TOPICS_SQL_BROWSE_ONLY = _NO_TMY_CTE + _TOPICS_BODY


def _parse_keywords(raw) -> List[str]:
    """Coerce the JSONB keyword_stats column into a clean list[str].

    The pool hands JSONB back as a TEXT string, so json.loads it; tolerate an
    already-parsed list, a null, or malformed JSON (-> empty list) rather than
    500-ing the whole catalog over one bad row.
    """
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(k) for k in raw]
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if isinstance(parsed, list):
        return [str(k) for k in parsed]
    return []


@router.get("", response_model=List[TopicSummary])
async def list_topics(
    q: Optional[str] = Query(None, description="Optional case-insensitive substring filter on topic name."),
    state: Optional[str] = Query(None, description="Optional 2-letter state code; restricts to topics discussed in that state."),
    city: Optional[str] = Query(
        None,
        description="Optional city / jurisdiction name; with state, meeting_count is city grain (#590).",
    ),
    include_inactive: bool = Query(
        False,
        description="Also list merged and retired CivicSearch themes and inactive curated topics (default: only active topics, for pills and browse).",
    ),
) -> List[TopicSummary]:
    """Civic topics (most-discussed first), optionally narrowed by name, state,
    and/or city (city grain uses browse_entity_place_transcript_count).

    Merged and retired CivicSearch themes are omitted (#1851) so pills and browse show one topic system; each
    returned topic carries ``status`` and ``merged_into``. Search is unchanged."""
    with tracer.start_as_current_span("topics-list") as span:
        span.set_attribute("topics.q", (q or "").strip())
        like = f"%{q.strip()}%" if q and q.strip() else None
        # Normalize to the 2-letter upper-case form the bridge stores; blank -> None.
        state_code = state.strip().upper() if state and state.strip() else None
        city_like = _city_param(city)
        # City grain needs a state; ignore a lone city rather than invent a scope.
        if city_like and not state_code:
            city_like = None
        span.set_attribute("topics.state", state_code or "")
        span.set_attribute("topics.city", (city or "").strip())
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                args = (like, state_code, city_like, (city or '').strip() if city_like else None)
                with tracer.start_as_current_span("topics-query"):
                    try:
                        rows = await conn.fetch(_TOPICS_SQL, *args)
                    except asyncpg.exceptions.PostgresError as e:
                        # A database without topic_meeting_year still lists topics, on the browse-mart counts.
                        logger.warning("topics list: topic_meeting_year unavailable ({}); falling back", e)
                        span.set_attribute("topics.fallback", "browse_marts")
                        rows = await conn.fetch(_TOPICS_SQL_BROWSE_ONLY, *args)
        except Exception as exc:  # noqa: BLE001
            logger.exception("topics list failed")
            span.record_exception(exc)
            # A failed query is not "no topics": say so, so Browse Topics shows
            # "Couldn't load topics" instead of a blank row and a dead dropdown.
            raise HTTPException(status_code=503, detail="Topics are unavailable right now.") from exc

        if not include_inactive:
            rows = [r for r in rows if topic_status(r["topic_id"]).status == "active"]
        span.set_attribute("topics.count", len(rows))
        return [
            TopicSummary(
                topic_id=r["topic_id"],
                name=r["name"],
                query_id=r["query_id"],
                keywords=_parse_keywords(r["keyword_stats"]),
                transcript_occurrences=r["transcript_occurrences"] or 0,
                source=r["source"] or "civicsearch",
                meeting_count=r["meeting_count"],
                status=topic_status(r["topic_id"]).status,
                merged_into=topic_status(r["topic_id"]).merged_into,
                groups=list(TOPIC_GROUPS.get(r["query_id"] or "", [])),
            )
            for r in rows
        ]


class TopicDetail(BaseModel):
    """Identity and status of one topic. Carries no counts: a retired or merged theme has nothing to count."""

    topic_id: Optional[int] = None
    name: Optional[str] = None
    query_id: Optional[str] = None
    source: Optional[str] = None
    status: Literal["active", "merged", "retired", "inactive"]
    # merged: the curated slug to redirect to (keep ?state=&city=); null otherwise.
    merged_into: Optional[str] = None


_DETAIL_SQL = """
    SELECT t.topic_id, t.name, t.query_id, to_jsonb(t) ->> 'source' AS source
    FROM civicsearch_topic t
    WHERE t.query_id = $1::text OR t.topic_id::text = $1::text
    ORDER BY t.topic_id DESC  -- a curated topic (id >= 100000) before the old theme that shares its slug (#4361)
    LIMIT 1
"""


@router.get("/{topic_ref}/status", response_model=TopicDetail)
async def topic_status_detail(topic_ref: str = Path(..., description="Topic id or slug (query_id).")) -> TopicDetail:
    """One topic's identity and status (#1851): GET /api/topics/{ref}/status. Always 200 for a known topic.

    Merged CivicSearch theme (by id or slug): returns ``status='merged'`` and ``merged_into`` (the curated slug);
    the frontend redirects to that topic and keeps ``?state=&city=``. The data routes are not remapped.
    Retired theme: ``status='retired'``, no counts; the page shows a plain "retired" message with a link to search.
    Active/curated topic: its row from civicsearch_topic. Unknown ref: 404.
    """
    slug, st = resolve_slug(topic_ref)
    if st.status != "active":
        tid = int(topic_ref) if topic_ref.lstrip("-").isdigit() else None
        return TopicDetail(topic_id=tid, query_id=slug, status=st.status, merged_into=st.merged_into, source="civicsearch")
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(_DETAIL_SQL, topic_ref.strip())
    except Exception as exc:  # noqa: BLE001
        logger.exception("topic detail failed")
        raise HTTPException(status_code=503, detail="Topics are unavailable right now.") from exc
    if row is None:
        raise HTTPException(status_code=404, detail="Unknown topic.")
    return TopicDetail(
        topic_id=row["topic_id"], name=row["name"], query_id=row["query_id"], source=row["source"] or "civicsearch",
        status=topic_status(row["topic_id"]).status,  # 'inactive' for a curated topic not yet published (#2100)
    )


class TopicMeeting(HeadlineFields):
    video_id: str
    title: Optional[str] = None
    # Bare ISO date string (YYYY-MM-DD) or None.
    date: Optional[str] = None
    state_code: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    jurisdiction_name: Optional[str] = None
    video_url: Optional[str] = None
    # Verbatim transcript passage with the matched words wrapped in <mark>…</mark>
    # (render with highlightSnippet, never as raw HTML).
    excerpt: Optional[str] = None
    # Where the excerpt comes from (#3265): 'openpublica_summary' is a passage of Open Publica's AI meeting summary,
    # not the recording's words, and has no moment in the video. Null on the transcript lists.
    excerpt_source: Optional[Literal["transcript", "openpublica_summary"]] = None
    n_keyword_hits: int = 0
    # Who said the passage, from their self-introduction in the recording (#1231): an official's name, a resident's
    # "First L.", or null (unknown, or withheld for a student, a minor or a school board resident). Filled on
    # /states `newest` only.
    speaker_display_name: Optional[str] = None
    speaker_role: Optional[str] = None
    # How the public leaned at this meeting in the AI reading (#1230; on /meetings since #1293): 'against', 'for', 'split',
    # 'silent' (read; the public took no side) or None (not read). The count every screen shares
    # (api/topic_readings.py, v4_stance_ctes). Never a count of speakers.
    public_stance: Optional[str] = None
    # /meetings only (#1293). The meeting's five-position public reading (water fluoridation: 'oppose_local_choice', ...),
    # served only when it agrees with `public_stance`'s side; None otherwise.
    public_position: Optional[str] = None
    # What the council or board did on the topic at this meeting, from the rows What happened and the Votes screen count
    # (api/topic_actions.py): 'advanced' | 'blocked' | 'tabled_or_deferred', or None. For data centers an approval is
    # 'advanced'; a denial or a moratorium is 'blocked'.
    vote: Optional[str] = None
    # The card's position chip, from the most specific real source: 'speaker' (the quoted speaker's own stance; no
    # per-passage stance is published yet, so never set today), 'meeting' (the meeting's overall public position: a
    # `public_stance` of against/for/split, or the matching `public_position`), 'vote' (the body's action, `vote`).
    # Both None when there is no source: no chip.
    position: Optional[str] = None
    position_source: Optional[Literal["speaker", "meeting", "vote"]] = None
    # Named public commenters whose own words in this meeting matched the topic (meeting_comment.topic_ids): "First L."
    # at most, never a possible minor, never at a school-board meeting. Up to 3 names; `commenter_count` is all of them.
    commenters: List[str] = []
    commenter_count: int = 0
    # Read, with no person, no public position and no vote on record: the card goes under "Mentioned in passing". False for
    # a meeting not read yet (#5615).
    in_passing: bool = False
    # The meeting's page in the app (/meetings/{event_meeting_id}) when the recording has one; None otherwise.
    meeting_url: Optional[str] = None
    # Viral signal fields (#1887; populated for topic_id = 100902 from public.viral_meeting_signal).
    viral_level: Optional[int] = None
    viral_stars: Optional[str] = None
    view_z_score: Optional[float] = None
    view_count: Optional[int] = None
    channel_mean_views: Optional[float] = None
    view_delta: Optional[int] = None
    peak_timestamp_seconds: Optional[int] = None
    peak_timestamp_label: Optional[str] = None
    peak_timestamp_mentions: Optional[int] = None
    peak_timestamp_url: Optional[str] = None
    # Seconds into the recording where the topic first comes up, from timed captions (#2547); None without timings.
    start_seconds: Optional[float] = None
    # The recording's 11-character YouTube id when `video_id` is not one (#2725): an Open Publica transcript's video_id is
    # 'openpublica:<id>' and its video_url is the openpublica.com citation page, so the card plays this recording and
    # still links the citation. None when the video_id is a YouTube id or Open Publica gives no YouTube recording.
    youtube_id: Optional[str] = None
    # Direct playable https://archive.org/ media URL for an Open Publica meeting (#3064), keeping video_url as the
    # openpublica.com citation page. None when there is no archive.org recording.
    audio_url: Optional[str] = None
    # A still of a recording that is not on YouTube (#3500): the https thumbnail Open Publica gives the meeting. None when
    # the meeting has none; the map popup then shows no image box (never a stand-in).
    thumbnail_url: Optional[str] = None


class TopicSaidCounts(BaseModel):
    """Distinct meetings in scope by what the record says about people and positions (#1293). Never speakers."""

    # The meeting's public position in the AI reading (same thresholds as the map).
    against: int = 0
    for_: int = Field(0, alias="for")
    split: int = 0
    silent: int = 0
    # No AI reading of the meeting yet.
    unread: int = 0
    # What the body did, where the reading says it acted.
    vote_advanced: int = 0
    vote_blocked: int = 0
    vote_tabled: int = 0
    # Meetings whose card names a person (the quoted speaker or a named commenter).
    with_person: int = 0
    # against + for + split.
    public_position_meetings: int = 0
    # Read, with no person, no public position and no vote. A meeting nobody has read is `unread`, never in passing.
    in_passing: int = 0

    model_config = {"populate_by_name": True}


class TopicMeetingList(BaseModel):
    topic_id: int
    total: int
    items: List[TopicMeeting]
    # /meetings: the scope's meetings by people and position (#1293). None when the serving copy lacks the tables.
    position_counts: Optional[TopicSaidCounts] = None
    # /meetings, first page: how many of `total` were read for the public's position (against + for + split + silent).
    # The rest are `position_counts.unread` (#5615).
    read_total: Optional[int] = None
    # v4 topics: the proposition the chips are read on and why (#2101); null for v1.
    proposition: Optional[str] = None
    # #2101: how the proposition was chosen. "explicit" (?proposition=), "most_contested" (the scope's pick) or
    # "fallback_p1" (nothing contested in this scope yet). contested_counts = the pick's {for, against} public meetings.
    default_reason: Optional[Literal["all_questions", "most_coloured", "most_contested", "fallback_p1", "explicit", "unavailable"]] = None
    contested: bool = False
    contested_counts: Optional[Dict[str, int]] = None
    count_unit: Optional[Literal["areas", "meetings"]] = None


_TOPIC_MEETINGS_WHERE = """
    WHERE l.topic_id = $1
      AND ($2::text IS NULL OR l.state_code = $2::text)
      AND ($3::text IS NULL OR """ + place_name_sql("l.city", "$3::text") + """ OR """ + place_name_sql("l.jurisdiction_name", "$3::text") + """)
      AND """ + not_student_event("l") + """
"""

_TOPIC_MEETINGS_SQL = f"""
    SELECT l.video_id, l.event_title, l.event_date, l.state_code, l.state, l.city,
           l.jurisdiction_name, l.video_url, l.evidence_passage, l.n_keyword_hits, l.start_seconds,
           {HEADLINE_COLS}
    FROM topic_transcript_link l
    {headline_join("l.video_id")}
    {_TOPIC_MEETINGS_WHERE}
    ORDER BY l.event_date DESC NULLS LAST, l.n_keyword_hits DESC, l.video_id
    LIMIT $4 OFFSET $5
"""

_TOPIC_MEETINGS_COUNT_SQL = f"""
    SELECT count(*) FROM topic_transcript_link l
    {_TOPIC_MEETINGS_WHERE}
"""

VIRAL_TOPIC_ID = 100902

_VIRAL_MEETINGS_WHERE = """
    WHERE ($1::text IS NULL OR v.state_code = $1::text)
      AND ($2::text IS NULL OR """ + place_name_sql("v.city", "$2::text") + """ OR """ + place_name_sql("v.jurisdiction_name", "$2::text") + """)
"""

_VIRAL_MEETINGS_SQL = f"""
    SELECT v.video_id, v.event_title, v.event_date, v.state_code, v.state, v.city,
           v.jurisdiction_name, v.video_url, v.evidence_summary,
           v.viral_level, v.viral_stars, v.view_z_score, v.view_count,
           v.channel_mean_views, v.view_delta, v.peak_timestamp_seconds,
           v.peak_timestamp_label, v.peak_timestamp_mentions, v.peak_timestamp_url,
           {HEADLINE_COLS}
    FROM viral_meeting_signal v
    {headline_join("v.video_id")}
    {_VIRAL_MEETINGS_WHERE}
    ORDER BY v.viral_level DESC, v.view_z_score DESC, v.event_date DESC NULLS LAST, v.video_id
    LIMIT $3 OFFSET $4
"""

_VIRAL_MEETINGS_COUNT_SQL = f"""
    SELECT count(*) FROM viral_meeting_signal v
    {_VIRAL_MEETINGS_WHERE}
"""


# --- people and position on "What was said" (#1293) ---------------------------------------------------------------------
#
# The topic's own meetings in scope, each joined to what the record says about who spoke and where people stood:
#   lean  the public's side in the meeting's AI reading, from the count every screen shares (api/topic_readings.py), and
#         its five-position reading where one exists;
#   act   what the body did, from the rows What happened and the Votes screen count (api/topic_actions.py);
#   spk   the quoted passage's speaker from their self-introduction (meeting_passage_speaker, #1231/#1245; suppressed and
#         unrecognized introductions carry no name, so they never show);
#   com   named public commenters whose own words matched the topic (meeting_comment.topic_ids): never a possible minor,
#         never staff or an applicant (is_public_comment), never at a school-board meeting (the meeting_speaker_intro rule:
#         a school_district jurisdiction, or a jurisdiction or title naming a school board).
_SCHOOL_JURIS_RE = r"(school|\misd\M|\musd\M|board\s+of\s+ed)"
_SCHOOL_TITLE_RE = (
    r"(schools?\s+board|school\s+district|school\s+committee|board\s+of\s+ed|\mboe\M|\musd\M|\misd\M"
    r"|board\s+of\s+trustees.*school|student)"
)

_SPEAKER_LABEL_SQL = (
    "c.speaker_display_name || CASE WHEN c.same_name_number > 1 THEN ' (' || c.same_name_number"
    " || CASE WHEN c.same_name_number % 100 IN (11, 12, 13) THEN 'th' WHEN c.same_name_number % 10 = 1 THEN 'st'"
    " WHEN c.same_name_number % 10 = 2 THEN 'nd' WHEN c.same_name_number % 10 = 3 THEN 'rd' ELSE 'th' END"
    " || ' speaker)' ELSE '' END"
)
"""A commenter's name as shown (#3002): "First L.", and where a second person in the same meeting has the same "First L.",
"John S. (2nd speaker)", so two people stay two without showing more of the surname. People are counted by speaker_key."""

# The topic's own meetings in scope (#5615): the list the headline's "N meetings" counts, each once however many recordings
# it has, with its passage where one is stored. Data centers keep their passages in their own table. A topic without
# transcript links (the CivicSearch topics) has no list here.
_SAID_SCOPED_CTE = f"""
    WITH own AS (
        {readings.OWN_MEETINGS_SQL.format(topic="$1")}
          AND ($2::text IS NULL OR m.state_code = $2::text)
          AND ($3::text IS NULL OR {place_name_sql("m.jurisdiction_name", "$3::text")})
          AND EXISTS (SELECT 1 FROM topic_transcript_link x WHERE x.topic_id = $1)
    ),
    scoped AS (
        SELECT o.meeting_key, o.video_id, o.meeting_date, o.meeting_date AS event_date, o.state_code, o.state,
               o.jurisdiction_name, l.topic_transcript_link_id, l.city, coalesce(l.n_keyword_hits, 0) AS n_keyword_hits,
               coalesce(l.event_title, d.meeting_title) AS event_title,
               coalesce(l.video_url, d.video_url) AS video_url,
               coalesce(l.evidence_passage, d.evidence) AS evidence_passage,
               CASE WHEN l.video_id IS NULL THEN d.start_seconds ELSE l.start_seconds END AS start_seconds
        FROM own o
        LEFT JOIN topic_transcript_link l ON l.topic_id = $1 AND l.video_id = o.video_id
        LEFT JOIN LATERAL (
            SELECT p.meeting_title, p.video_url, p.evidence, p.start_seconds FROM data_center_meeting_mention p
            WHERE $1::int = {DATA_CENTERS_TOPIC_ID} AND l.video_id IS NULL AND p.video_id = o.video_id
            ORDER BY p.passage_index LIMIT 1
        ) d ON TRUE
        WHERE {not_student_event("l")} AND {not_student_event("d", "meeting_title")}
    )"""

_SAID_TOTAL_SQL = _SAID_SCOPED_CTE + """
    SELECT count(*) FROM scoped
"""

_SAID_CTE_TMPL = f"""{_SAID_SCOPED_CTE},
@@LEAN@@@@ACTION@@    spk AS (
        SELECT DISTINCT ON (s.topic_transcript_link_id)
               s.topic_transcript_link_id, s.speaker_kind, s.speaker_display_name, s.speaker_role,
               s.meeting_passage_speaker_id, s.meeting_speaker_intro_id
        FROM meeting_passage_speaker s
        WHERE s.topic_transcript_link_id IN (SELECT topic_transcript_link_id FROM scoped)
          AND s.speaker_kind IS DISTINCT FROM 'suppressed'
          AND s.speaker_display_name IS NOT NULL {TIER_FILTER}
        ORDER BY s.topic_transcript_link_id, s.meeting_passage_speaker_id
    ),
    -- The scope's meetings that have a comment on the topic, then those of them that aren't school-board meetings, each
    -- found once (#4526, #5615). Joined to meeting_comment directly, the planner expected one comment row and re-ran both
    -- regexes over every link once per comment: 5 M checks, 30 s. Run on the whole scope, they cost 0.3 s for no reader.
    com_met AS MATERIALIZED (
        SELECT sc.video_id, sc.jurisdiction_name, sc.event_title FROM scoped sc
        WHERE sc.video_id IN (SELECT c.video_id FROM meeting_comment c WHERE $1 = ANY(c.topic_ids))
    ),
    com_scope AS MATERIALIZED (
        SELECT sc.video_id FROM com_met sc
        WHERE coalesce(sc.jurisdiction_name, '') !~* '{_SCHOOL_JURIS_RE}'
          AND coalesce(sc.event_title, '') !~* '{_SCHOOL_TITLE_RE}'
    ),
    com AS (
        SELECT c.video_id,
               count(DISTINCT c.speaker_key)::int AS commenter_count,
               (array_agg({_SPEAKER_LABEL_SQL} ORDER BY c.comment_index, c.speaker_display_name))[1:12] AS commenters
        FROM meeting_comment c
        JOIN com_scope sc ON sc.video_id = c.video_id
        LEFT JOIN jurisdictions j ON j.jurisdiction_id = c.jurisdiction_id
        WHERE $1 = ANY(c.topic_ids)
          AND c.is_public_comment
          AND NOT coalesce(c.possible_minor, false)
          AND c.speaker_display_name IS NOT NULL
          AND coalesce(j.jurisdiction_type, '') <> 'school_district'
          AND coalesce(c.jurisdiction_name, '') !~* '{_SCHOOL_JURIS_RE}'
        GROUP BY c.video_id
    ),
    said AS MATERIALIZED (
        SELECT sc.*, lean.public_stance, lean.public_position, act.vote,
               spk.speaker_kind, spk.speaker_display_name, spk.speaker_role,
               spk.meeting_passage_speaker_id, spk.meeting_speaker_intro_id,
               coalesce(com.commenter_count, 0) AS commenter_count, com.commenters,
               (spk.speaker_display_name IS NOT NULL OR coalesce(com.commenter_count, 0) > 0) AS has_person,
               CASE
                   WHEN lean.public_stance IN ('against', 'for', 'split') THEN 0
                   WHEN act.vote IS NOT NULL OR spk.speaker_display_name IS NOT NULL
                        OR coalesce(com.commenter_count, 0) > 0 THEN 1
                   WHEN lean.public_stance IS NULL THEN 2
                   ELSE 3
               END AS said_rank
        FROM scoped sc
        LEFT JOIN lean ON lean.meeting_key = sc.meeting_key
        LEFT JOIN act ON act.meeting_key = sc.meeting_key
        LEFT JOIN spk ON spk.topic_transcript_link_id = sc.topic_transcript_link_id
        LEFT JOIN com ON com.video_id = sc.video_id
    )
"""

_LEAN_V1_CTE = """    lean AS (
        SELECT sc.meeting_key,
               CASE
                   WHEN t.public_lean IS NULL THEN NULL
                   WHEN coalesce(t.excluded_no_item, false) OR t.public_lean = 'did_not_speak' THEN 'silent'
                   WHEN t.public_against THEN 'against'
                   WHEN t.public_for THEN 'for'
                   WHEN t.public_lean IN ('mixed', 'mostly_opposed', 'mostly_supportive') THEN 'split'
               END AS public_stance,
               CASE WHEN NOT coalesce(t.excluded_no_item, false) THEN t.public_position END AS public_position
        FROM scoped sc
        JOIN topic_meeting_lean t ON t.topic_id = $1 AND t.video_id = sc.video_id
    ),
"""


def _lean_v4_cte(side: TopicSide, proposition: str) -> str:
    """The meeting's stance for ``side`` from the shared count (``readings.v4_stance_ctes``), read for the meetings in
    scope only: one place never aggregates every meeting in the country (#2625). No five-position reading there."""
    return f"""    {readings.v4_stance_ctes(side, readings.proposition_literal(proposition), own="scoped")},
    lean AS (
        SELECT s.meeting_key, s.stance AS public_stance, NULL::text AS public_position
        FROM v4_stance s
    ),
"""


def _said_action_cte(data_centers: bool) -> str:
    """What the body did (``act``: meeting_key, vote), from the same rows as What happened and the Votes screen."""
    return f"""    {topic_action_ctes(data_centers, own="scoped")},
    act AS (SELECT a.meeting_key, {VOTE_SQL} AS vote FROM topic_action a),
"""


# $6 = 'people' puts meetings where the public took a position first, then a vote or a named person, then the ones not read
# yet, then the ones read that only mention the topic (in passing); a named person first within each group; newest first after that. Anything else keeps the newest-first order.
_SAID_ORDER = """CASE WHEN $6::text = 'people' THEN said.said_rank ELSE 0 END,
             CASE WHEN $6::text = 'people' AND said.has_person THEN 0 ELSE 1 END,
             CASE WHEN $6::text = 'people' AND said.start_seconds IS NOT NULL THEN 0 ELSE 1 END,
             said.event_date DESC NULLS LAST, said.n_keyword_hits DESC, said.video_id"""

# The scope's counts, one row. Read with the first page only, from the same rows as the page: the two were separate
# queries, and each read every meeting on the topic again (#5615).
_SAID_TALLY_CTE = """,
    tally AS (
        SELECT count(*)::int AS tally_total,
               count(*) FILTER (WHERE public_stance = 'against')::int AS tally_against,
               count(*) FILTER (WHERE public_stance = 'for')::int AS tally_for_,
               count(*) FILTER (WHERE public_stance = 'split')::int AS tally_split,
               count(*) FILTER (WHERE public_stance = 'silent')::int AS tally_silent,
               count(*) FILTER (WHERE public_stance IS NULL)::int AS tally_unread,
               count(*) FILTER (WHERE vote = 'advanced')::int AS tally_vote_advanced,
               count(*) FILTER (WHERE vote = 'blocked')::int AS tally_vote_blocked,
               count(*) FILTER (WHERE vote = 'tabled_or_deferred')::int AS tally_vote_tabled,
               count(*) FILTER (WHERE has_person)::int AS tally_with_person,
               count(*) FILTER (WHERE said_rank = 0)::int AS tally_public_position_meetings,
               count(*) FILTER (WHERE said_rank = 3)::int AS tally_in_passing
        FROM said
    )"""


_TALLY_NAMES = tuple(re.findall(r"AS tally_(\w+)", _SAID_TALLY_CTE))


def _said_page_tail(tally: bool) -> str:
    """The page's rows. The headline is looked up for them alone, never for every meeting on the topic (#5615)."""
    return f"""{_SAID_TALLY_CTE if tally else ""},
    page AS (
        SELECT said.*, row_number() OVER (ORDER BY {_SAID_ORDER}) AS page_order
        FROM said
        ORDER BY page_order
        LIMIT $4 OFFSET $5
    )
    SELECT page.*{", tally.*" if tally else ""}, {HEADLINE_COLS}
    FROM page
    {"CROSS JOIN tally" if tally else ""}
    {headline_join("page.video_id")}
    ORDER BY page.page_order
"""


def said_sql(
    side: Optional[TopicSide] = None, proposition: Optional[str] = None, legacy: bool = False, data_centers: bool = False
) -> tuple[str, str]:
    """(first page SQL, later page SQL) for the "What was said" list; ``split_tally`` takes the first page's rows apart.
    ``side`` None = the v1 topic_meeting_lean reading; a side reads the v4 readings of ONE ``proposition`` (a slug already
    checked against the topic) for that side."""
    if side is not None and proposition is None:
        raise ValueError("a v4 reading needs the proposition")
    return _said_sql_cached(side, proposition, legacy, data_centers)


@functools.lru_cache(maxsize=256)
def _said_sql_cached(
    side: Optional[TopicSide], proposition: Optional[str], legacy: bool, data_centers: bool
) -> tuple[str, str]:
    lean = _LEAN_V1_CTE if side is None or proposition is None else _lean_v4_cte(side, proposition)
    cte = _SAID_CTE_TMPL.replace("@@LEAN@@", lean).replace("@@ACTION@@", _said_action_cte(data_centers))
    if legacy:
        # a serving copy published before #3002 has no speaker_key / same_name_number: count by name as before
        cte = cte.replace("c.speaker_key", "c.speaker_display_name").replace(_SPEAKER_LABEL_SQL, "c.speaker_display_name")
    return cte + _said_page_tail(True), cte + _said_page_tail(False)


def split_tally(rows: Sequence[Any]) -> tuple[dict[str, int], List[dict[str, Any]]]:
    """(the scope's counts, the page's rows) from a first page. No rows means no meetings in scope: every count is 0."""
    counts = {name: int(rows[0][f"tally_{name}"]) if rows else 0 for name in _TALLY_NAMES}
    return counts, [{k: v for k, v in dict(r).items() if not k.startswith("tally_")} for r in rows]


_SAID_FIRST_PAGE_SQL, _SAID_ITEMS_SQL = said_sql(None)

SAID_SORTS = ("newest", "people")

_SAID_MEETING_PAGE_SQL = """
    SELECT DISTINCT ON (e.video_id) e.video_id, e.event_meeting_id
    FROM event_meeting e WHERE e.video_id = ANY($1::text[])
    ORDER BY e.video_id, e.event_meeting_id
"""


async def said_meeting_urls(conn: Any, video_ids: List[str]) -> dict[str, str]:
    """The meeting page (/meetings/{event_meeting_id}) for each recording on the page, or {} without event_meeting."""
    if not video_ids:
        return {}
    try:
        rows = await conn.fetch(_SAID_MEETING_PAGE_SQL, video_ids)
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic meetings: event_meeting unavailable ({}); no meeting links", e)
        return {}
    return {str(r["video_id"]): f"/meetings/{r['event_meeting_id']}" for r in rows if r["event_meeting_id"] is not None}


_OPENPUBLICA_PREFIX = "openpublica:"
_OPENPUBLICA_RECORDING_SQL = """
    SELECT 'openpublica:' || o.meeting_id AS video_id, o.video_id AS youtube_id
    FROM meeting_openpublica o
    WHERE o.meeting_id = ANY($1::text[]) AND o.video_id IS NOT NULL
"""


async def openpublica_recordings(conn: Any, video_ids: List[str]) -> dict[str, str]:
    """video_id ('openpublica:<id>') -> the YouTube id of that meeting's recording, for the Open Publica meetings on
    the page whose recording is on YouTube (#2725). {} when none is, or without meeting_openpublica."""
    ids = list(dict.fromkeys(v[len(_OPENPUBLICA_PREFIX):] for v in video_ids if str(v).startswith(_OPENPUBLICA_PREFIX)))
    if not ids:
        return {}
    try:
        rows = await conn.fetch(_OPENPUBLICA_RECORDING_SQL, ids)
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic meetings: meeting_openpublica unavailable ({}); no Open Publica recordings", e)
        return {}
    return {str(r["video_id"]): str(r["youtube_id"]) for r in rows if _YOUTUBE_ID.fullmatch(str(r["youtube_id"]))}


_OPENPUBLICA_MEDIA_SQL = """
    SELECT 'openpublica:' || o.meeting_id AS video_id, o.video_url
    FROM meeting_openpublica o
    WHERE o.meeting_id = ANY($1::text[]) AND o.video_url ILIKE 'https://archive.org/%'
"""


async def openpublica_media(conn: Any, video_ids: List[str]) -> dict[str, str]:
    """video_id ('openpublica:<id>') -> https://archive.org/ media URL from meeting_openpublica (#3064).
    {} when none has one, or without meeting_openpublica."""
    ids = list(dict.fromkeys(v[len(_OPENPUBLICA_PREFIX):] for v in video_ids if str(v).startswith(_OPENPUBLICA_PREFIX)))
    if not ids:
        return {}
    try:
        rows = await conn.fetch(_OPENPUBLICA_MEDIA_SQL, ids)
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic meetings: meeting_openpublica unavailable ({}); no Open Publica media URLs", e)
        return {}
    return {
        str(r["video_id"]): str(r["video_url"]).strip()
        for r in rows
        if str(r["video_url"] or "").strip().startswith("https://archive.org/")
    }


_OPENPUBLICA_THUMBNAIL_SQL = """
    SELECT 'openpublica:' || o.meeting_id AS video_id, o.thumbnail_url
    FROM meeting_openpublica o
    WHERE o.meeting_id = ANY($1::text[]) AND o.video_id IS NULL AND o.thumbnail_url IS NOT NULL
"""


async def openpublica_thumbnails(conn: Any, video_ids: List[str]) -> dict[str, str]:
    """video_id ('openpublica:<id>') -> the https thumbnail of an Open Publica meeting whose recording is not on YouTube
    (#3500). {} when none has one, or without meeting_openpublica. YouTube recordings are not listed: the page builds
    their still from the id."""
    ids = list(dict.fromkeys(v[len(_OPENPUBLICA_PREFIX):] for v in video_ids if str(v).startswith(_OPENPUBLICA_PREFIX)))
    if not ids:
        return {}
    try:
        rows = await conn.fetch(_OPENPUBLICA_THUMBNAIL_SQL, ids)
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic meetings: meeting_openpublica unavailable ({}); no Open Publica thumbnails", e)
        return {}
    return {str(r["video_id"]): str(r["thumbnail_url"]) for r in rows if str(r["thumbnail_url"]).startswith("https://")}


def with_recordings(items: List[TopicMeeting], recordings: dict[str, str]) -> List[TopicMeeting]:
    """Set `youtube_id` on the items whose recording an Open Publica meeting gives (#2725)."""
    for it in items:
        if it.video_id in recordings:
            it.youtube_id = recordings[it.video_id]
    return items

# Which side each five-position key is on (water fluoridation, llm.typesafe.topic_lean).
_FIVE_SIDE = {
    "support_require_all": "for",
    "support_local_choice": "for",
    "oppose_local_choice": "against",
    "oppose_ban_all": "against",
}


def said_position(
    public_stance: Optional[str], public_position: Optional[str], vote: Optional[str]
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """(position, position_source, public_position) for one card (#1293), from the most specific real source.

    No per-passage speaker stance is published, so 'speaker' never comes from here. The meeting's public position comes
    next: against / for / split from the AI reading (the map's thresholds); for a five-position topic the finer reading is
    used only when it is on the same side, so the chip never contradicts the counts. Then what the body did (`vote`).
    Nothing else: no source, no chip."""
    five = public_position if public_position in _FIVE_SIDE and _FIVE_SIDE[public_position] == public_stance else None
    if public_stance in ("against", "for"):
        return (five or public_stance), "meeting", five
    if public_stance == "split":
        return "split", "meeting", None
    if vote in ("advanced", "blocked", "tabled_or_deferred"):
        return vote, "vote", None
    return None, None, None


_SAME_NAME_RE = re.compile(r"^(.*\S)\s+\((\d{1,3}(?:st|nd|rd|th)) speaker\)$")
"""The "(2nd speaker)" label _SPEAKER_LABEL_SQL adds to a second person with the same "First L." (#3002)."""


def commenter_names(raw: Optional[List[Any]], limit: int = 3, exclude: Optional[str] = None) -> List[str]:
    """Distinct commenter names in speaking order, each cut to "First L." at most again here (AGENTS.md, Privacy). The
    quoted passage's own speaker (`exclude`) is left out, as the card names them already."""
    out: List[str] = []
    for n in raw or []:
        m = _SAME_NAME_RE.match(n or "")
        base, nth = (m.group(1), m.group(2)) if m else (n, None)
        name, _ = speaker_fields({"speaker_display_name": base, "speaker_kind": "resident"})
        if name and nth:
            name = f"{name} ({nth} speaker)"
        if name and name != exclude and name not in out:
            out.append(name)
        if len(out) >= limit:
            break
    return out


def said_meeting(r: Any) -> "TopicMeeting":
    """One "What was said" card from a `_SAID_ITEMS_SQL` row."""
    position, source, five = said_position(r.get("public_stance"), r.get("public_position"), r.get("vote"))
    name, role = speaker_fields(
        {
            "speaker_display_name": r.get("speaker_display_name"),
            "speaker_kind": r.get("speaker_kind"),
            "speaker_role": r.get("speaker_role"),
        }
        if r.get("speaker_display_name")
        else None
    )
    commenters = commenter_names(r.get("commenters"), exclude=name)
    count = int(r.get("commenter_count") or 0) - (1 if name and name in commenter_names(r.get("commenters"), limit=99) else 0)
    return TopicMeeting(
        video_id=r["video_id"],
        title=r["event_title"],
        date=r["event_date"].isoformat() if r["event_date"] else None,
        state_code=r["state_code"],
        state=r["state"],
        city=r["city"],
        jurisdiction_name=r["jurisdiction_name"],
        video_url=r["video_url"],
        excerpt=r["evidence_passage"],
        n_keyword_hits=r["n_keyword_hits"] or 0,
        start_seconds=float(r["start_seconds"]) if r.get("start_seconds") is not None else None,
        speaker_display_name=name,
        speaker_role=role,
        public_stance=r.get("public_stance"),
        public_position=five,
        vote=r.get("vote"),
        position=position,
        position_source=source,  # type: ignore[arg-type]
        commenters=commenters,
        commenter_count=max(count, len(commenters)),
        meeting_url=r.get("meeting_url"),
        in_passing=r.get("said_rank") == 3,
        **headline_fields(r),
    )


def said_counts(row: Optional[Any]) -> Optional[TopicSaidCounts]:
    if not row:
        return None
    d = dict(row)
    d.pop("total", None)
    return TopicSaidCounts(**{k: int(v or 0) for k, v in d.items()})


def read_total(c: Optional[TopicSaidCounts]) -> Optional[int]:
    """How many of the meetings were read: each has one of the four public answers."""
    return c.against + c.for_ + c.split + c.silent if c else None


@router.get("/{topic_id}/meetings", response_model=TopicMeetingList)
async def list_topic_meetings(
    topic_id: int = Path(..., description="Topic id (curated topics have meeting links)."),
    state: Optional[str] = Query(None, description="Optional 2-letter state code."),
    city: Optional[str] = Query(None, description="Optional city; matches the government's whole name, ignoring case and a 'City of' style word."),
    limit: int = Query(12, ge=1, le=60, description="Page size (1..60)."),
    offset: int = Query(0, ge=0, description="Pagination offset."),
    sort: str = Query(
        "newest",
        description="'newest' (default) or 'people' (#1293): meetings where the public took a position first, then a "
        "vote or a named person, then meetings not read yet, then those read that mention it in passing; newest first within each.",
    ),
    side: TopicSide = Query(
        TopicSide.public,
        description="Whose position the card's stance chip shows (#2016): 'public', 'council' or 'all'. Read only for "
        "topics with v4 proposition readings; other topics keep the v1 reading and ignore it.",
    ),
    proposition: Optional[str] = Query(
        None,
        description="The one proposition the stance chip is read on (full slug, e.g. "
        "'homelessness-and-shelters.p2-add-new-capacity'; #2016). 'all' (#2592) reads every question merged by colour, and is the default where every question has a colour direction; else the default is the most contested proposition for the scope (#2101), else the topic's p1. 422 if it is not one of the "
        "topic's propositions. Propositions point in opposite directions: raw for/against is never merged; 'all' merges by colour.",
    ),
) -> TopicMeetingList:
    """Meetings whose transcript matched a curated topic's keywords, each with its highlighted verbatim passage, who said
    it where the record names them, and the card's position chip from the most specific real source (#1293). Empty
    (total 0) for a topic without stored links (the CivicSearch topics) or an empty scope."""
    with tracer.start_as_current_span("topic-meetings") as span:
        state_code = state.strip().upper() if state and state.strip() else None
        city_like = _city_param(city)
        order = sort if sort in SAID_SORTS else "newest"
        span.set_attribute("topics.topic_id", topic_id)
        span.set_attribute("topics.state", state_code or "")
        span.set_attribute("topics.city", (city or "").strip())
        span.set_attribute("topics.sort", order)
        span.set_attribute("topics.side", side.value)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                if topic_id == VIRAL_TOPIC_ID:
                    total = await conn.fetchval(_VIRAL_MEETINGS_COUNT_SQL, state_code, city_like)
                    vrows = await conn.fetch(_VIRAL_MEETINGS_SQL, state_code, city_like, limit, offset)
                    urls = await said_meeting_urls(conn, [r["video_id"] for r in vrows])
                    vitems = [
                        TopicMeeting(
                            video_id=r["video_id"],
                            title=r["event_title"],
                            date=r["event_date"].isoformat() if r["event_date"] else None,
                            state_code=r["state_code"],
                            state=r["state"],
                            city=r["city"],
                            jurisdiction_name=r["jurisdiction_name"],
                            video_url=r["video_url"],
                            excerpt=r["evidence_summary"],
                            n_keyword_hits=0,
                            meeting_url=urls.get(r["video_id"]),
                            viral_level=int(r["viral_level"]) if r["viral_level"] is not None else None,
                            viral_stars=r["viral_stars"],
                            view_z_score=float(r["view_z_score"]) if r["view_z_score"] is not None else None,
                            view_count=int(r["view_count"]) if r["view_count"] is not None else None,
                            channel_mean_views=float(r["channel_mean_views"]) if r["channel_mean_views"] is not None else None,
                            view_delta=int(r["view_delta"]) if r["view_delta"] is not None else None,
                            peak_timestamp_seconds=int(r["peak_timestamp_seconds"]) if r["peak_timestamp_seconds"] is not None else None,
                            peak_timestamp_label=r["peak_timestamp_label"],
                            peak_timestamp_mentions=int(r["peak_timestamp_mentions"]) if r["peak_timestamp_mentions"] is not None else None,
                            peak_timestamp_url=r["peak_timestamp_url"],
                            **headline_fields(r),
                        )
                        for r in vrows
                    ]
                    span.set_attribute("topics.meetings_total", int(total or 0))
                    return await redact_response(
                        TopicMeetingList(topic_id=topic_id, total=int(total or 0), items=vitems),
                        TEXT_FIELDS,
                        deep_fields=DECISION_JSON_FIELDS,
                    )
                try:
                    with tracer.start_as_current_span("topic-meetings.said"):
                        choice = None if topic_id == VIRAL_TOPIC_ID else await readings.resolve_proposition(
                            conn, topic_id, proposition, state_code=state_code, city_like=city_like
                        )
                        async def read_said(legacy: bool) -> tuple[dict[str, int], List[dict[str, Any]]]:
                            first_sql, later_sql = said_sql(
                                side if choice else None, choice.slug if choice else None, legacy,
                                topic_id == DATA_CENTERS_TOPIC_ID,
                            )
                            # The counts (and the total) are the scope's: read with the first page; later pages count.
                            rows = await fetch_tier_aware(
                                conn, later_sql if offset else first_sql, topic_id, state_code, city_like, limit, offset,
                                order, what="topic meetings",
                            )
                            if offset:
                                total = await conn.fetchval(_SAID_TOTAL_SQL, topic_id, state_code, city_like)
                                return {"total": int(total or 0)}, [dict(r) for r in rows]
                            return split_tally(rows)

                        try:
                            counts_row, said_rows = await read_said(False)
                        except asyncpg.exceptions.UndefinedColumnError as e:
                            logger.warning("topic meetings: serving copy lacks speaker_key ({}); counting by name", e)
                            counts_row, said_rows = await read_said(True)
                    urls = await said_meeting_urls(conn, [r["video_id"] for r in said_rows])
                    hidden = await hidden_passage_speaker_ids(
                        conn, [key for row in said_rows for key in passage_speaker_keys(row)]
                    )
                    items = [
                        said_meeting({**blank_hidden_speaker(row, hidden), "meeting_url": urls.get(row["video_id"])})
                        for row in said_rows
                    ]
                    with_recordings(items, await openpublica_recordings(conn, [i.video_id for i in items]))
                    counts = said_counts(counts_row) if offset == 0 else None
                    span.set_attribute("topics.meetings_with_person", sum(1 for i in items if i.speaker_display_name or i.commenters))
                    span.set_attribute("topics.meetings_with_position", sum(1 for i in items if i.position))
                    return await redact_response(TopicMeetingList(
                        topic_id=topic_id,
                        total=counts_row["total"],
                        items=items,
                        position_counts=counts,
                        read_total=read_total(counts),
                        proposition=choice.slug if choice else None,
                        **(choice.response_fields() if choice else {}),
                    ), TEXT_FIELDS, deep_fields=DECISION_JSON_FIELDS)
                except asyncpg.exceptions.PostgresError as e:
                    # A serving copy without the lean / speaker / comment tables (or a column): the plain list.
                    logger.warning("topic meetings: people/position tables unavailable ({}); plain list", e)
                total = await conn.fetchval(
                    _TOPIC_MEETINGS_COUNT_SQL, topic_id, state_code, city_like
                )
                rows = await conn.fetch(
                    _TOPIC_MEETINGS_SQL, topic_id, state_code, city_like, limit, offset
                )
                recordings = await openpublica_recordings(conn, [r["video_id"] for r in rows])
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("topic meetings failed")
            span.record_exception(exc)
            # A failed query is not "no meetings" (#816): the list component shows its error state.
            raise HTTPException(
                status_code=503, detail="Meetings for this topic are unavailable right now."
            ) from exc

        span.set_attribute("topics.meetings_total", int(total or 0))
        return await redact_response(TopicMeetingList(
            topic_id=topic_id,
            total=int(total or 0),
            items=[
                TopicMeeting(
                    video_id=r["video_id"],
                    title=r["event_title"],
                    date=r["event_date"].isoformat() if r["event_date"] else None,
                    state_code=r["state_code"],
                    state=r["state"],
                    city=r["city"],
                    jurisdiction_name=r["jurisdiction_name"],
                    video_url=r["video_url"],
                    excerpt=r["evidence_passage"],
                    n_keyword_hits=r["n_keyword_hits"] or 0,
                    start_seconds=float(r["start_seconds"]) if r.get("start_seconds") is not None else None,
                    youtube_id=recordings.get(r["video_id"]),
                    **headline_fields(r),
                )
                for r in rows
            ],
        ), TEXT_FIELDS, deep_fields=DECISION_JSON_FIELDS)


# #3265: meetings tied to a curated topic only through Open Publica's meeting summary (dbt topic_summary_link).
# Kept apart from topic_transcript_link: they never count in a topic's meeting totals, shares, trends or maps, which
# would otherwise rank Open Publica's coverage; they are only listed, with the summary passage as their evidence.
_SUMMARY_MEETINGS_WHERE = """
    WHERE s.topic_id = $1
      AND ($2::text IS NULL OR s.state_code = $2::text)
      AND ($3::text IS NULL OR """ + place_name_sql("s.city", "$3::text") + """ OR """ + place_name_sql("s.jurisdiction_name", "$3::text") + """)
      AND """ + not_student_event("s") + """
"""

_SUMMARY_MEETINGS_SQL = f"""
    SELECT s.video_id, s.event_title, s.event_date, s.state_code, s.state, s.city,
           s.jurisdiction_name, s.video_url, s.evidence_passage, s.n_keyword_hits
    FROM topic_summary_link s
    {_SUMMARY_MEETINGS_WHERE}
    ORDER BY s.event_date DESC NULLS LAST, s.n_keyword_hits DESC, s.video_id
    LIMIT $4 OFFSET $5
"""

_SUMMARY_MEETINGS_COUNT_SQL = f"""
    SELECT count(*) FROM topic_summary_link s
    {_SUMMARY_MEETINGS_WHERE}
"""


@router.get("/{topic_id}/summary-meetings", response_model=TopicMeetingList)
async def list_topic_summary_meetings(
    topic_id: int = Path(..., description="Curated topic id."),
    state: Optional[str] = Query(None, description="Optional 2-letter state code."),
    city: Optional[str] = Query(None, description="Optional city; matches the government's whole name, ignoring case and a 'City of' style word."),
    limit: int = Query(6, ge=1, le=60, description="Page size (1..60)."),
    offset: int = Query(0, ge=0, description="Pagination offset."),
) -> TopicMeetingList:
    """Open Publica meetings whose AI meeting summary names the topic but whose transcript matched none of its phrases
    (#3265). Each item quotes the summary passage (excerpt_source 'openpublica_summary'), never a public comment.
    These meetings are not in the topic's meeting count. Empty (total 0) where the serving copy has no
    topic_summary_link table yet."""
    with tracer.start_as_current_span("topic-summary-meetings") as span:
        state_code = state.strip().upper() if state and state.strip() else None
        city_like = _city_param(city)
        span.set_attribute("topics.topic_id", topic_id)
        span.set_attribute("topics.state", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                try:
                    total = await conn.fetchval(_SUMMARY_MEETINGS_COUNT_SQL, topic_id, state_code, city_like)
                    rows = await conn.fetch(_SUMMARY_MEETINGS_SQL, topic_id, state_code, city_like, limit, offset)
                except asyncpg.exceptions.UndefinedTableError as e:
                    logger.warning("topic summary meetings: topic_summary_link unavailable ({}); empty", e)
                    return TopicMeetingList(topic_id=topic_id, total=0, items=[])
                ids = [r["video_id"] for r in rows]
                urls = await said_meeting_urls(conn, ids)
                recordings = await openpublica_recordings(conn, ids)
        except Exception as exc:  # noqa: BLE001
            logger.exception("topic summary meetings failed")
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="Meetings for this topic are unavailable right now."
            ) from exc
        span.set_attribute("topics.summary_meetings_total", int(total or 0))
        return await redact_response(TopicMeetingList(
            topic_id=topic_id,
            total=int(total or 0),
            items=[
                TopicMeeting(
                    video_id=r["video_id"],
                    title=r["event_title"],
                    date=r["event_date"].isoformat() if r["event_date"] else None,
                    state_code=r["state_code"],
                    state=r["state"],
                    city=r["city"],
                    jurisdiction_name=r["jurisdiction_name"],
                    video_url=r["video_url"],
                    excerpt=r["evidence_passage"],
                    excerpt_source="openpublica_summary",
                    n_keyword_hits=r["n_keyword_hits"] or 0,
                    meeting_url=urls.get(r["video_id"]),
                    youtube_id=recordings.get(r["video_id"]),
                )
                for r in rows
            ],
        ), TEXT_FIELDS, deep_fields=DECISION_JSON_FIELDS)

class TopicStateCount(BaseModel):
    state_code: str
    state: Optional[str] = None
    # Distinct meetings (videos) in the state whose transcript matched the topic.
    meetings: int
    # #3202: the state's recorded (transcribed) meetings, all years (recorded_meeting_year), the denominator of the share
    # the map shades by. Null when it wasn't read, or when ``meetings`` didn't come from topic_meeting_year (a fallback
    # count from another catalog would not be a share of this one).
    recorded_meetings: Optional[int] = None


class TopicStates(BaseModel):
    topic_id: int
    # Distinct meetings in scope (all states, or the one state asked for).
    total_meetings: int
    states: List[TopicStateCount]
    # Each state's map quote with its verbatim passage (<mark>ed): a real public meeting, where the public took a side
    # when the state has one, newest first (#1230). Kept under its old name for the front end's contract.
    newest: List[TopicMeeting]


# Same source and dating as /api/topics/yoy (#1449): topic_meeting_year covers every topic in civicsearch_topic
# (curated + CivicSearch themes + data-centers) and drops undated/future-dated recordings.
_TOPIC_STATES_YOY_SQL = """
    SELECT m.state_code,
           COALESCE(
               max(CASE WHEN length(btrim(m.state)) > 2 THEN m.state END),
               (SELECT max(j.state_name) FROM jurisdictions j
                 WHERE j.state_code = m.state_code AND j.jurisdiction_type = 'state')
           ) AS state,
           sum(m.meetings)::int AS meetings,
           TRUE AS from_topic_meeting_year
    FROM topic_meeting_year m
    WHERE m.topic_id = $1 AND m.state_code IS NOT NULL
      AND ($2::text IS NULL OR m.state_code = $2::text)
    GROUP BY m.state_code
    HAVING sum(m.meetings) > 0
    ORDER BY meetings DESC, m.state_code
"""

_TOPIC_STATES_SQL = """
    SELECT l.state_code, max(l.state) AS state, count(DISTINCT l.video_id) AS meetings
    FROM topic_transcript_link l
    WHERE l.topic_id = $1 AND l.state_code IS NOT NULL
      AND ($2::text IS NULL OR l.state_code = $2::text)
      AND """ + not_student_event("l") + """
    GROUP BY l.state_code
    ORDER BY meetings DESC, l.state_code
"""

# CivicSearch themes (75 topics) have no topic_transcript_link rows; their meeting counts live in the browse marts the
# caption reads (topic_caption_facts.TOPIC_STATES_SQL), so the maps fall back to the same mart and the two agree (#1837).
_THEME_STATES_SQL = """
    SELECT s.state_code,
           (SELECT max(j.state_name) FROM jurisdictions j
             WHERE j.state_code = s.state_code AND j.jurisdiction_type = 'state') AS state,
           s.transcript_count::int AS meetings
    FROM browse_entity_state_transcript_count s
    WHERE s.entity_type = 'topic' AND s.entity_id = $1::text AND s.state_code IS NOT NULL AND s.transcript_count > 0
      AND ($2::text IS NULL OR s.state_code = $2::text)
    ORDER BY meetings DESC, s.state_code
"""


_STATE_RECORDED_SQL = """
    SELECT r.state_code, sum(r.recorded_meetings)::int AS recorded_meetings
    FROM recorded_meeting_year r
    WHERE r.state_code IS NOT NULL AND ($1::text IS NULL OR r.state_code = $1::text)
    GROUP BY r.state_code
"""


async def fetch_state_recorded(conn: Any, state_code: str | None) -> Dict[str, int]:
    """State code -> recorded meetings, all years (#3202). Empty when recorded_meeting_year can't be read."""
    try:
        return {str(r["state_code"]): int(r["recorded_meetings"]) for r in await conn.fetch(_STATE_RECORDED_SQL, state_code)}
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic states: recorded_meeting_year unavailable ({}); no shares", e)
        return {}


def _from_topic_meeting_year(row: Any) -> bool:
    try:
        return bool(row["from_topic_meeting_year"])
    except (KeyError, IndexError):
        return False


async def _fetch_topic_state_counts(
    conn: Any, topic_id: int, state_code: str | None
) -> list[Any]:
    """State meeting counts from topic_meeting_year (same source and dating as /api/topics/yoy, #1449),
    falling back to topic_transcript_link and browse_entity_state_transcript_count when absent or empty."""
    counts: list[Any] = []
    try:
        counts = list(await conn.fetch(_TOPIC_STATES_YOY_SQL, topic_id, state_code))
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic states: topic_meeting_year unavailable ({}); falling back", e)
    if not counts:
        counts = list(await conn.fetch(_TOPIC_STATES_SQL, topic_id, state_code))
    if not counts:
        counts = list(await conn.fetch(_THEME_STATES_SQL, str(topic_id), state_code))
    return counts

# Each state's map quote (#1230). Only real public meetings: a video Jev read as `government_other` (media briefing,
# ceremony, interview) or `not_government` (podcast, stream) is never quoted (meeting_video_kind); an unscreened video
# is kept. Then meetings where the public took a side, by the same reading as the map's colours and counts (#5615:
# `map_stance`, which `_map_stance_cte` puts in front), newest first; only when a state has none, its other meetings,
# screened meetings first, newest first. The passage is the stored verbatim excerpt with the matched words in <mark>.
_MAP_STANCE_JOIN = """
    LEFT JOIN meeting_source_map mk ON mk.source_id = l.video_id AND mk.meeting_key <> mk.source_id
    LEFT JOIN map_stance st ON st.meeting_key = coalesce(mk.meeting_key, l.video_id)"""

_MAP_STANCE_V1_CTE = """map_stance AS (
        SELECT t.video_id AS meeting_key,
               CASE
                   WHEN t.public_lean IS NULL THEN NULL
                   WHEN t.public_lean = 'did_not_speak' THEN 'silent'
                   WHEN t.public_against THEN 'against'
                   WHEN t.public_for THEN 'for'
                   ELSE 'split'
               END AS stance
        FROM topic_meeting_lean t WHERE t.topic_id = $1
    )"""


def _map_stance_cte(proposition: Optional[str]) -> str:
    """``map_stance(meeting_key, stance)`` for the map's quotes: the shared count's reading of the topic's question, or
    the older reading for a topic the newer one hasn't read (the map's own routing, ``resolve_proposition``)."""
    if proposition is None:
        return _MAP_STANCE_V1_CTE
    ctes = readings.v4_stance_ctes(TopicSide.public, readings.proposition_literal(proposition))
    return f"{ctes},\n    map_stance AS (SELECT s.meeting_key, s.stance FROM v4_stance s)"


_TOPIC_NEWEST_PER_STATE_SQL = """
    SELECT DISTINCT ON (l.state_code)
           l.topic_transcript_link_id, l.video_id, l.event_title, l.event_date, l.state_code, l.state, l.city,
           l.jurisdiction_name, l.video_url, l.evidence_passage, l.n_keyword_hits, l.start_seconds,
           st.stance AS public_stance
    FROM topic_transcript_link l""" + _MAP_STANCE_JOIN + """
    LEFT JOIN meeting_video_kind k ON k.video_id = l.video_id
    WHERE l.topic_id = $1 AND l.state_code IS NOT NULL AND l.evidence_passage IS NOT NULL
      AND """ + not_student_event("l") + """
      AND ($2::text IS NULL OR l.state_code = $2::text)
      AND k.is_public_meeting IS NOT FALSE
    ORDER BY l.state_code,
             CASE
                 WHEN st.stance IN ('against', 'for', 'split') THEN 0
                 WHEN k.is_public_meeting THEN 1
                 ELSE 2
             END,
             (l.start_seconds IS NULL),
             l.event_date DESC NULLS LAST, l.n_keyword_hits DESC, l.video_id
"""

# The pre-#1230 pick, for a serving copy that hasn't published meeting_video_kind or the readings yet: the newest
# passage per state. Never a 500 over a missing relation.
_TOPIC_NEWEST_PER_STATE_FALLBACK_SQL = """
    SELECT DISTINCT ON (l.state_code)
           l.topic_transcript_link_id, l.video_id, l.event_title, l.event_date, l.state_code, l.state, l.city,
           l.jurisdiction_name, l.video_url, l.evidence_passage, l.n_keyword_hits, l.start_seconds,
           NULL::text AS public_stance
    FROM topic_transcript_link l
    WHERE l.topic_id = $1 AND l.state_code IS NOT NULL AND l.evidence_passage IS NOT NULL
      AND """ + not_student_event("l") + """
      AND ($2::text IS NULL OR l.state_code = $2::text)
    ORDER BY l.state_code, (l.start_seconds IS NULL), l.event_date DESC NULLS LAST, l.n_keyword_hits DESC
"""


_PASSAGE_SPEAKER_SQL = f"""
    SELECT s.topic_transcript_link_id, s.speaker_kind, s.speaker_display_name, s.speaker_role,
           s.meeting_passage_speaker_id, s.meeting_speaker_intro_id
    FROM meeting_passage_speaker s
    WHERE s.topic_transcript_link_id = ANY($1::text[])
      AND s.speaker_kind IS DISTINCT FROM 'suppressed'
      AND (s.speaker_display_name IS NOT NULL OR s.speaker_role IS NOT NULL)
      {TIER_FILTER}
"""


def speaker_fields(row: Optional[Any]) -> tuple[Optional[str], Optional[str]]:
    """(speaker_display_name, speaker_role) from a meeting_passage_speaker row (#1231, #3064). A resident's name is cut
    to "First L." again here (AGENTS.md, Privacy), whatever the table holds; officials keep their name and title. When
    a role is known without a name (and the speaker is not suppressed), keep the role."""
    if not row:
        return None, None
    kind = row.get("speaker_kind")
    if kind == "suppressed":
        return None, None
    name = " ".join(str(row.get("speaker_display_name") or "").split()) or None
    if name and kind != "official":
        parts = name.split(" ")
        if len(parts) > 1 and not (len(parts) == 2 and len(parts[1]) == 2 and parts[1].endswith(".")):
            last = next((ch for ch in parts[-1] if ch.isalpha()), None)
            name = f"{parts[0]} {last.upper()}." if last else parts[0]
    role = " ".join(str(row.get("speaker_role") or "").split()) or None
    if not name and not role:
        return None, None
    return name, role


async def _passage_speakers(conn: Any, link_ids: List[str]) -> dict[str, dict[str, Any]]:
    """meeting_passage_speaker rows keyed by topic_transcript_link_id, or {} when the table isn't in this database."""
    if not link_ids:
        return {}
    try:
        rows = await fetch_tier_aware(conn, _PASSAGE_SPEAKER_SQL, link_ids, what="topic states")
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic states: meeting_passage_speaker unavailable ({}); speakers null", e)
        return {}
    kept = await without_hidden_speakers(conn, rows)
    return {str(r["topic_transcript_link_id"]): r for r in kept}


# Up to `quotes_per_state` distinct real public meetings per state (#1357): one passage per video, stance meetings first,
# round-robin across public_stance so a state with multiple stance bands supplies a matching passage for each band.
_TOPIC_QUOTES_PER_STATE_SQL = """per_video AS (
        SELECT DISTINCT ON (l.state_code, l.video_id)
               l.topic_transcript_link_id, l.video_id, l.event_title, l.event_date, l.state_code, l.state, l.city,
               l.jurisdiction_name, l.video_url, l.evidence_passage, l.n_keyword_hits, l.start_seconds,
               st.stance AS public_stance,
               CASE
                   WHEN st.stance IN ('against', 'for', 'split') THEN 0
                   WHEN k.is_public_meeting THEN 1
                   ELSE 2
               END AS tier
        FROM topic_transcript_link l""" + _MAP_STANCE_JOIN + """
        LEFT JOIN meeting_video_kind k ON k.video_id = l.video_id
        WHERE l.topic_id = $1 AND l.state_code IS NOT NULL AND l.evidence_passage IS NOT NULL
          AND """ + not_student_event("l") + """
          AND ($2::text IS NULL OR l.state_code = $2::text)
          AND k.is_public_meeting IS NOT FALSE
        ORDER BY l.state_code, l.video_id, l.n_keyword_hits DESC, l.topic_transcript_link_id
    ),
    by_stance AS (
        SELECT *,
               ROW_NUMBER() OVER (
                   PARTITION BY state_code, COALESCE(public_stance, '')
                   ORDER BY tier, (start_seconds IS NULL), event_date DESC NULLS LAST, n_keyword_hits DESC, video_id
               ) AS stance_rn
        FROM per_video
    ),
    ranked AS (
        SELECT *,
               ROW_NUMBER() OVER (
                   PARTITION BY state_code
                   ORDER BY tier, stance_rn, (start_seconds IS NULL), event_date DESC NULLS LAST, n_keyword_hits DESC, video_id
               ) AS state_rn
        FROM by_stance
    )
    SELECT topic_transcript_link_id, video_id, event_title, event_date, state_code, state, city,
           jurisdiction_name, video_url, evidence_passage, n_keyword_hits, start_seconds, public_stance
    FROM ranked
    WHERE state_rn <= $3
    ORDER BY state_code, state_rn
"""

_TOPIC_QUOTES_PER_STATE_FALLBACK_SQL = """
    WITH per_video AS (
        SELECT DISTINCT ON (l.state_code, l.video_id)
               l.topic_transcript_link_id, l.video_id, l.event_title, l.event_date, l.state_code, l.state, l.city,
               l.jurisdiction_name, l.video_url, l.evidence_passage, l.n_keyword_hits, l.start_seconds,
               NULL::text AS public_stance
        FROM topic_transcript_link l
        WHERE l.topic_id = $1 AND l.state_code IS NOT NULL AND l.evidence_passage IS NOT NULL
          AND """ + not_student_event("l") + """
          AND ($2::text IS NULL OR l.state_code = $2::text)
        ORDER BY l.state_code, l.video_id, l.n_keyword_hits DESC, l.topic_transcript_link_id
    ),
    ranked AS (
        SELECT *,
               ROW_NUMBER() OVER (
                   PARTITION BY state_code
                   ORDER BY (start_seconds IS NULL), event_date DESC NULLS LAST, n_keyword_hits DESC, video_id
               ) AS state_rn
        FROM per_video
    )
    SELECT topic_transcript_link_id, video_id, event_title, event_date, state_code, state, city,
           jurisdiction_name, video_url, evidence_passage, n_keyword_hits, start_seconds, public_stance
    FROM ranked
    WHERE state_rn <= $3
    ORDER BY state_code, state_rn
"""


async def fetch_newest_per_state(
    conn: Any, topic_id: int, state_code: Optional[str], quotes_per_state: int = 1
) -> List[Any]:
    """Each state's map quote(s): real meetings, stance meetings first (#1230, #1357); the plain newest where the
    serving copy lacks the tables that rule needs."""
    choice = await readings.resolve_proposition(conn, topic_id, None, state_code=state_code)
    stance = f"WITH {_map_stance_cte(choice.slug if choice else None)}"
    if quotes_per_state > 1:
        try:
            sql = f"{stance},\n    {_TOPIC_QUOTES_PER_STATE_SQL}"
            return list(await conn.fetch(sql, topic_id, state_code, quotes_per_state))
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("topic states: stance/meeting-kind tables unavailable ({}); newest passages per state", e)
            return list(await conn.fetch(_TOPIC_QUOTES_PER_STATE_FALLBACK_SQL, topic_id, state_code, quotes_per_state))
    try:
        return list(await conn.fetch(f"{stance}{_TOPIC_NEWEST_PER_STATE_SQL}", topic_id, state_code))
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
        logger.warning("topic states: stance/meeting-kind tables unavailable ({}); newest passage per state", e)
        return list(await conn.fetch(_TOPIC_NEWEST_PER_STATE_FALLBACK_SQL, topic_id, state_code))


class PropositionRef(BaseModel):
    """One proposition of a topic: its full slug and a label (the registry's verb phrase, else the slug)."""

    slug: str
    label: str


class TopicStanceStateCount(BaseModel):
    """One state's meetings and the AI reading of them (#1127). The counts are the topic's own meetings, each once, from the
    reading every screen shares (#5615; ``topic_meeting_lean`` where ``reading`` is "v1"), never counted speakers; 0 where the
    state has no reading."""

    state_code: str
    state: Optional[str] = None
    # Distinct meetings in the state whose transcript matched the topic (topic_transcript_link).
    meetings: int
    # Meetings the AI read for this topic in the state.
    lean_meetings: int = 0
    public_against_meetings: int = 0
    public_for_meetings: int = 0
    # Read as split (#1200): the public spoke but neither confidently supported nor opposed (mixed, or a lean under
    # P 0.7). A label outside the question's choices is in none of the four counts.
    no_side_meetings: int = 0
    # Read, but the public didn't speak on the topic (#1200): shown as missing, never as split.
    silent_meetings: int = 0
    # The public mostly opposed while officials mostly supported it (same rule as data centers).
    disagreement_meetings: int = 0
    # v4 readings (#2016). ``area_level`` is always "state" here. ``publishable`` is null for a topic still on the v1
    # reading (no gate); for a v4 topic it is true only where proposition_area_summary says the state meets the floor
    # AND validation passed for the side's axis. When false the counts above are still the real read counts, and
    # ``publish_reason`` says why: below_floor | not_validated | no_reading. Colour only where publishable is true.
    area_level: str = "state"
    publishable: Optional[bool] = None
    publish_reason: Optional[str] = None


class TopicStanceMap(BaseModel):
    topic_id: int
    # Which reading fed the counts: "v4" (proposition readings, side applies) or "v1" (topic_meeting_lean).
    reading: Literal["v1", "v4"] = "v1"
    # The side the counts are for (#2016); echoes the request. Ignored for "v1".
    side: TopicSide = TopicSide.public
    # v4 only: the ONE proposition the counts and gate are read on (full slug), and all the topic's propositions, p1
    # first, so the page can offer a picker. Propositions point in opposite directions and are never merged.
    proposition: Optional[str] = None
    propositions: List[PropositionRef] = []
    # #2101: how the proposition was chosen. "explicit" (?proposition=), "most_contested" (the scope's pick) or
    # "fallback_p1" (nothing contested in this scope yet). contested_counts = the pick's {for, against} public meetings.
    default_reason: Optional[Literal["all_questions", "most_coloured", "most_contested", "fallback_p1", "explicit", "unavailable"]] = None
    contested: bool = False
    contested_counts: Optional[Dict[str, int]] = None
    count_unit: Optional[Literal["areas", "meetings"]] = None
    # False when topic_meeting_lean isn't in this database yet or has no row for the topic: the map shows
    # meetings only and says so. Never a 0 that would read as "the public took no side anywhere".
    available: bool
    by_state: List[TopicStanceStateCount]


_TOPIC_LEAN_BY_STATE_SQL = """
    SELECT l.state_code,
           count(*)::int AS lean_meetings,
           count(*) FILTER (WHERE l.public_against)::int AS public_against_meetings,
           count(*) FILTER (WHERE l.public_for)::int AS public_for_meetings,
           count(*) FILTER (WHERE l.public_lean = 'did_not_speak')::int AS silent_meetings,
           count(*) FILTER (
               WHERE l.public_lean = 'mixed'
                  OR (l.public_lean IN ('mostly_opposed', 'mostly_supportive') AND coalesce(l.public_lean_p, 0) < 0.7)
           )::int AS no_side_meetings,
           count(*) FILTER (WHERE l.officials_sided_against_public)::int AS disagreement_meetings
    FROM topic_meeting_lean l
    WHERE l.topic_id = $1 AND l.state_code IS NOT NULL
      AND l.meeting_date IS NOT NULL
      AND l.meeting_date <= current_date
      AND ($2::text IS NULL OR l.state_code = $2::text)
    GROUP BY l.state_code
"""


def merge_stance_by_state(
    counts: List[Any], lean: Optional[List[Any]]
) -> tuple[bool, List[TopicStanceStateCount]]:
    """Meetings per state with each state's AI-reading counts. ``lean`` is None when the table can't be read."""
    lean_by = {r["state_code"]: r for r in (lean or [])}
    out: List[TopicStanceStateCount] = []
    for r in counts:
        lr = lean_by.get(r["state_code"])
        read = int(lr["lean_meetings"]) if lr else 0
        against = int(lr["public_against_meetings"]) if lr else 0
        for_ = int(lr["public_for_meetings"]) if lr else 0
        silent = int(lr["silent_meetings"]) if lr else 0
        split = int(lr["no_side_meetings"]) if lr else 0
        out.append(
            TopicStanceStateCount(
                state_code=r["state_code"],
                state=r["state"],
                meetings=int(r["meetings"]),
                lean_meetings=read,
                public_against_meetings=against,
                public_for_meetings=for_,
                no_side_meetings=split,
                silent_meetings=silent,
                disagreement_meetings=int(lr["disagreement_meetings"]) if lr else 0,
            )
        )
    return bool(lean), out


def merge_v4_stance_by_state(
    counts: List[Any], v4: List[Any], gate: Optional[List[Any]]
) -> List[TopicStanceStateCount]:
    """Meetings per state with the v4 reading's counts (same fields as the v1 merge) and each state's publish gate
    from proposition_area_summary (``gate`` None = summary not served: nothing published, reason no_reading)."""
    by = {r["state_code"]: r for r in v4}
    gate_by = {r["area_id"]: r for r in (gate or [])}
    out: List[TopicStanceStateCount] = []
    for r in counts:
        v = by.get(r["state_code"])
        ok, reason = readings.publish_gate(gate_by.get(r["state_code"]))
        out.append(
            TopicStanceStateCount(
                state_code=r["state_code"],
                state=r["state"],
                meetings=int(r["meetings"]),
                lean_meetings=int(v["read_meetings"]) if v else 0,
                public_against_meetings=int(v["against_meetings"]) if v else 0,
                public_for_meetings=int(v["for_meetings"]) if v else 0,
                no_side_meetings=int(v["split_meetings"]) if v else 0,
                silent_meetings=int(v["silent_meetings"]) if v else 0,
                publishable=ok,
                publish_reason=reason,
            )
        )
    return out


class TopicDefaultProposition(BaseModel):
    """The question a topic page opens on for its scope (#2101), read once per page so every map, caption and list on it
    shows the same question."""

    topic_id: int
    proposition: Optional[str] = None  # None: a v1 topic with no proposition readings
    propositions: List[PropositionRef] = Field(default_factory=list)
    default_reason: Optional[Literal["all_questions", "most_coloured", "most_contested", "fallback_p1", "explicit", "unavailable"]] = None
    contested: bool = False
    contested_counts: Optional[Dict[str, int]] = None
    count_unit: Optional[Literal["areas", "meetings"]] = None


@router.get("/{topic_id}/default-proposition", response_model=TopicDefaultProposition)
async def topic_default_proposition(
    topic_id: int = Path(..., description="Topic id."),
    state: Optional[str] = Query(None, description="Optional 2-letter state code: the state's pick."),
    city: Optional[str] = Query(None, description="Optional city or town (with state): the town's pick."),
) -> TopicDefaultProposition:
    """The most contested proposition for the page's scope (#2101): a town with ``state`` + ``city``, a state with
    ``state``, else the nation. The page passes the answer as ``proposition=`` to its map, caption and list requests, so
    the one-question-per-page rule (#2016) holds even when those requests are scoped differently."""
    state_code = state.strip().upper() if state else None
    city_like = _city_param(city) if state_code else None
    with tracer.start_as_current_span("topic-default-proposition") as span:
        span.set_attribute("topics.topic_id", topic_id)
        span.set_attribute("topics.state", state_code or "")
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            choice = await readings.resolve_proposition(conn, topic_id, None, state_code=state_code, city_like=city_like)
        if choice is None:
            return TopicDefaultProposition(topic_id=topic_id)
        return TopicDefaultProposition(
            topic_id=topic_id,
            proposition=choice.slug,
            propositions=[PropositionRef(slug=sl, label=lb) for sl, lb in choice.propositions],
            **choice.response_fields(),
        )


@router.get("/{topic_id}/state-map", response_model=TopicStanceMap)
async def topic_state_map(
    topic_id: int = Path(..., description="Topic id (curated topics have meeting links)."),
    state: Optional[str] = Query(None, description="Optional 2-letter state code."),
    side: TopicSide = Query(
        TopicSide.public,
        description="Whose position the counts and the publish gate are for (#2016): 'public' (public_presence), "
        "'council' (officials) or 'all' (either). Read only for topics with v4 proposition readings.",
    ),
    proposition: Optional[str] = Query(
        None,
        description="The one proposition to read (full slug; #2016). 'all' (#2592) reads every question merged by colour, and is the default where every question has a colour direction; else the default is the most contested proposition for the scope (#2101), else the topic's p1. 422 if it is not one of "
        "the topic's propositions.",
    ),
) -> TopicStanceMap:
    """Meetings per state for a topic story's box map, with the AI reading of those meetings (#1127): how many the
    public mostly opposed, mostly supported or was split on, from ``topic_meeting_lean`` (#1126). Until that table has the
    topic, ``available`` is false and the map shows meetings only."""
    with tracer.start_as_current_span("topic-state-map") as span:
        state_code = state.strip().upper() if state and state.strip() else None
        span.set_attribute("topics.topic_id", topic_id)
        span.set_attribute("topics.state", state_code or "")
        span.set_attribute("topics.side", side.value)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                counts = await _fetch_topic_state_counts(conn, topic_id, state_code)
                choice = await readings.resolve_proposition(conn, topic_id, proposition, state_code=state_code)
                if choice:
                    span.set_attribute("topics.proposition", choice.slug)
                    with tracer.start_as_current_span("topic-state-map.v4"):
                        try:
                            v4 = list(
                                await conn.fetch(readings.v4_counts_by("state_code", side), topic_id, state_code, choice.slug)
                            )
                        except asyncpg.exceptions.PostgresError as e:
                            logger.warning("topic state-map: v4 readings unavailable ({}); meetings only", e)
                            v4 = []
                        gate = await readings.fetch_gate(
                            conn, readings.AREA_GATE_SQL, topic_id, state_code, ["state"], list(readings.SIDE_AXES[side]),
                            choice.slug,
                        )
                    by_state_v4 = merge_v4_stance_by_state(list(counts), v4, gate)
                    span.set_attribute("topics.lean_available", bool(v4))
                    return TopicStanceMap(
                        topic_id=topic_id, reading="v4", side=side, available=bool(v4), by_state=by_state_v4,
                        proposition=choice.slug, propositions=[PropositionRef(slug=a, label=b) for a, b in choice.propositions],
                        **choice.response_fields(),
                    )
                try:
                    lean: Optional[List[Any]] = list(await conn.fetch(_TOPIC_LEAN_BY_STATE_SQL, topic_id, state_code))
                except asyncpg.exceptions.PostgresError as e:
                    # Not built yet (#1126) or a column is missing: meetings only, never a 500.
                    logger.warning("topic state-map: topic_meeting_lean unavailable ({}); meetings only", e)
                    lean = None
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("topic state-map failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="This topic's map is unavailable right now.") from exc
        available, by_state = merge_stance_by_state(list(counts), lean)
        span.set_attribute("topics.lean_available", available)
        return TopicStanceMap(topic_id=topic_id, available=available, by_state=by_state)


class TopicPlaceCount(BaseModel):
    """One government's meetings on a topic in the scoped state (#1349), in the shape of the data-center map's
    ``counts.by_place`` so ``StoryCountyMap`` reads both. The ``speakers_*`` fields carry MEETINGS as the AI read them
    (public mostly opposed, mostly supported, split), as the state map's ``topicStanceForMap`` does: never counted
    speakers. 0 where the government has no reading."""

    jurisdiction_id: str
    jurisdiction_name: Optional[str] = None
    jurisdiction_type: Optional[str] = None
    geoid: Optional[str] = None
    # #2916: the 5-digit geoid of the county this government lies in, so the map shades a county with its towns' meetings
    # rolled up. A county government is its own county; a city or town comes from jurisdiction_county_crosswalk (point in
    # polygon). Null for a school district or a place the crosswalk lacks: those stay unrolled, never guessed.
    county_geoid: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    meetings: int
    lean_meetings: int = 0
    speakers_against: int = 0
    speakers_for: int = 0
    speakers_neutral: int = 0
    speakers_question: int = 0
    silent_meetings: int = 0
    # Public-against is already a band above; only the officials-against-the-public count is carried as a lean.
    public_against_meetings: int = 0
    disagreement_meetings: int = 0
    # v4 readings (#2016): null for a v1 topic. True only where proposition_place_summary says this government meets
    # the floor AND validation passed for the side's axis; else false with publish_reason below_floor | not_validated |
    # no_reading, and the counts above are still the real read counts.
    publishable: Optional[bool] = None
    publish_reason: Optional[str] = None
    # #2961 / #2982: what the public said at the microphone, from topic_place_comment (adult public commenters whose
    # own words name the topic, from YouTube and Open Publica with meetings in both counted once as YouTube). Each
    # comment is in one bucket: for (+), against (-), asked a question (?) or no side; the four add up to ``comments``
    # (and youtube_comments + openpublica_comments = comments). 0 where nobody commented on the topic, or the mart
    # isn't served yet.
    meetings_with_public_comment: int = 0
    comments: int = 0
    youtube_comments: int = 0
    openpublica_comments: int = 0
    comments_for: int = 0
    comments_against: int = 0
    comments_question: int = 0
    comments_neutral: int = 0
    # #3202: this government's recorded (transcribed) meetings, all years (recorded_meeting_year, matched by the same name
    # as ``meetings``). Null when the denominator wasn't read.
    recorded_meetings: Optional[int] = None


class TopicRecordedPlace(BaseModel):
    """#3202: one government with recorded meetings in the state, whether or not any was on the topic: the denominator
    of the share a county is shaded by (topic meetings / recorded meetings, same governments, all years). Placed on a
    county the same way as ``TopicPlaceCount``."""

    jurisdiction_id: str
    jurisdiction_type: Optional[str] = None
    geoid: Optional[str] = None
    county_geoid: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    # Meetings on the topic (0 for a government that recorded meetings but never discussed it).
    meetings: int = 0
    recorded_meetings: int


class TopicAreaReading(BaseModel):
    """A county, or the state, rolled up from proposition_area_summary for one topic and side (#2016). Counts are
    meetings in the area for the axis named in ``axis`` (for side=all, the axis with a publishable reading, else the
    one with the most evidence). Colour the area only where ``publishable``; otherwise it is "talked about it" (or
    "not checked yet" when ``publish_reason`` is not_validated)."""

    area_level: Literal["county", "state"]
    area_id: str  # 5-digit county geoid, or the 2-letter state code
    area_name: Optional[str] = None
    axis: str
    meetings_read: int = 0
    meetings_enough_evidence: int = 0
    for_meetings: int = 0
    against_meetings: int = 0
    split_meetings: int = 0
    silent_meetings: int = 0
    publishable: bool = False
    publish_reason: Optional[str] = None


class TopicPlaces(BaseModel):
    topic_id: int
    # Which reading fed the counts: "v4" (proposition readings; side applies) or "v1" (topic_meeting_lean).
    reading: Literal["v1", "v4"] = "v1"
    side: TopicSide = TopicSide.public
    # v4 only: the ONE proposition read (full slug) and the topic's propositions, p1 first (see TopicStanceMap).
    proposition: Optional[str] = None
    propositions: List[PropositionRef] = []
    # #2101: how the proposition was chosen. "explicit" (?proposition=), "most_contested" (the scope's pick) or
    # "fallback_p1" (nothing contested in this scope yet). contested_counts = the pick's {for, against} public meetings.
    default_reason: Optional[Literal["all_questions", "most_coloured", "most_contested", "fallback_p1", "explicit", "unavailable"]] = None
    contested: bool = False
    contested_counts: Optional[Dict[str, int]] = None
    count_unit: Optional[Literal["areas", "meetings"]] = None
    # v4 only: the state, and each county in it, from proposition_area_summary with the publish gate.
    state_area: Optional[TopicAreaReading] = None
    by_county: List[TopicAreaReading] = []
    state_code: str
    # Distinct meetings on the topic in the state (topic_transcript_link): the same count as /states for the state.
    total_meetings: int
    # Meetings whose government can't be drawn (not in jurisdictions, filed under another state, or no county geoid or
    # coordinates): total_meetings minus the sum of by_place.meetings. The map footnotes them.
    unplaced_meetings: int
    # False when topic_place_meeting isn't in this database yet: the page keeps the state outline.
    available: bool
    by_place: List[TopicPlaceCount]
    # #3202: every government with recorded meetings in the state (by_place's governments, plus those with none on the
    # topic), for the share of recorded meetings the map shades by. Null when recorded_meeting_year wasn't read: the map
    # then has no share to draw and says so.
    recorded_places: Optional[List[TopicRecordedPlace]] = None


def _places_grouped_sql(recorded: bool, *, prefer_topic: bool) -> str:
    """The places queries' name CTEs. With ``recorded`` (#3202), every government name in ``recorded_meeting_year`` for
    the state joins the topic's names, each carrying its recorded meetings (all years, as the topic count), so the
    share a map shades by (topic meetings / recorded meetings) has its numerator and denominator matched to the same
    governments by the same name match. Rows with no topic meeting then come back with ``meetings`` 0."""
    names = (
        """
    rec_name AS (
        SELECT r.jurisdiction_name, sum(r.recorded_meetings)::int AS recorded_meetings
        FROM recorded_meeting_year r
        WHERE r.state_code = $2 AND r.jurisdiction_name IS NOT NULL AND btrim(r.jurisdiction_name) <> ''
        GROUP BY r.jurisdiction_name
    ),
    all_name AS (
        SELECT coalesce(t.jurisdiction_name, r.jurisdiction_name) AS jurisdiction_name,
               coalesce(t.meetings, 0)::int AS meetings, coalesce(r.recorded_meetings, 0)::int AS recorded_meetings
        FROM topic_name t FULL JOIN rec_name r ON r.jurisdiction_name = t.jurisdiction_name
    ),"""
        if recorded
        else """
    all_name AS (SELECT t.jurisdiction_name, t.meetings, NULL::int AS recorded_meetings FROM topic_name t),"""
    )
    return (
        """
    WITH topic_name AS (
        SELECT m.jurisdiction_name, sum(m.meetings)::int AS meetings
        FROM topic_meeting_year m
        WHERE m.topic_id = $1 AND m.state_code = $2
          AND m.jurisdiction_name IS NOT NULL AND btrim(m.jurisdiction_name) <> ''
        GROUP BY m.jurisdiction_name
        HAVING sum(m.meetings) > 0
    ),"""
        + names
        + jurisdiction_match_ctes(state_sql="$2", topic_sql="$1" if prefer_topic else None)
        + """,
    grouped AS (
        SELECT m.jurisdiction_id,
               max(m.jname) AS jurisdiction_name,
               max(m.jurisdiction_type) AS jurisdiction_type,
               max(m.geoid) AS geoid,
               max(m.latitude) AS latitude,
               max(m.longitude) AS longitude,
               sum(m.meetings)::int AS meetings,
               sum(m.recorded_meetings)::int AS recorded_meetings
        FROM matched m
        GROUP BY m.jurisdiction_id
    )"""
    )


def _places_lean_sql(recorded: bool = False) -> str:
    """The places query with the v1 lean overlay; ``recorded`` adds each government's recorded meetings (#3202)."""
    return _places_grouped_sql(recorded, prefer_topic=True) + """
    SELECT g.jurisdiction_id, g.jurisdiction_name, g.jurisdiction_type, g.geoid, g.latitude, g.longitude,
           g.meetings, g.recorded_meetings,
           coalesce(p.lean_meetings, 0)::int AS lean_meetings,
           coalesce(p.public_against_meetings, 0)::int AS public_against_meetings,
           coalesce(p.public_for_meetings, 0)::int AS public_for_meetings,
           coalesce(p.no_side_meetings, 0)::int AS no_side_meetings,
           coalesce(p.silent_meetings, 0)::int AS silent_meetings,
           coalesce(p.disagreement_meetings, 0)::int AS disagreement_meetings
    FROM grouped g
    LEFT JOIN topic_place_meeting p
      ON p.topic_id = $1 AND p.state_code = $2 AND p.jurisdiction_id = g.jurisdiction_id
    ORDER BY g.meetings DESC, g.jurisdiction_id
"""


_TOPIC_PLACES_YOY_SQL = _places_lean_sql()


def _places_no_lean_sql(recorded: bool = False) -> str:
    """The places query without a lean overlay; ``recorded`` adds each government's recorded meetings (#3202)."""
    return _places_grouped_sql(recorded, prefer_topic=False) + """
    SELECT g.jurisdiction_id, g.jurisdiction_name, g.jurisdiction_type, g.geoid, g.latitude, g.longitude,
           g.meetings, g.recorded_meetings,
           0::int AS lean_meetings,
           0::int AS public_against_meetings,
           0::int AS public_for_meetings,
           0::int AS no_side_meetings,
           0::int AS silent_meetings,
           0::int AS disagreement_meetings
    FROM grouped g
    ORDER BY g.meetings DESC, g.jurisdiction_id
"""


_TOPIC_PLACES_YOY_NO_LEAN_SQL = _places_no_lean_sql()


def _places_v4_sql(side: TopicSide, recorded: bool = False, *, prefer_topic: bool = True) -> str:
    """Use the common government match, but only v4 readings for stance counts ($3 = proposition slug)."""
    return (
        _places_grouped_sql(recorded, prefer_topic=prefer_topic)
        + f""",
    {readings.v4_stance_ctes(side, '$3')},
    v4p AS (
        SELECT s.jurisdiction_id,
               count(*) FILTER (WHERE s.stance IS NOT NULL)::int AS read_meetings,
               count(*) FILTER (WHERE s.stance = 'for')::int AS for_meetings,
               count(*) FILTER (WHERE s.stance = 'against')::int AS against_meetings,
               count(*) FILTER (WHERE s.stance = 'split')::int AS split_meetings,
               count(*) FILTER (WHERE s.stance = 'silent')::int AS silent_meetings
        FROM v4_stance s WHERE s.jurisdiction_id IS NOT NULL GROUP BY s.jurisdiction_id
    )
    SELECT g.jurisdiction_id, g.jurisdiction_name, g.jurisdiction_type, g.geoid, g.latitude, g.longitude,
           g.meetings, g.recorded_meetings,
           coalesce(v.read_meetings, 0)::int AS lean_meetings,
           coalesce(v.against_meetings, 0)::int AS public_against_meetings,
           coalesce(v.for_meetings, 0)::int AS public_for_meetings,
           coalesce(v.split_meetings, 0)::int AS no_side_meetings,
           coalesce(v.silent_meetings, 0)::int AS silent_meetings,
           0::int AS disagreement_meetings
    FROM grouped g LEFT JOIN v4p v ON v.jurisdiction_id = g.jurisdiction_id
    ORDER BY g.meetings DESC, g.jurisdiction_id
"""
    )


_TOPIC_STATE_TOTAL_YOY_SQL = """
    SELECT coalesce(sum(m.meetings), 0)::int FROM topic_meeting_year m
    WHERE m.topic_id = $1 AND m.state_code = $2
"""

_TOPIC_PLACES_SQL = """
    SELECT p.jurisdiction_id, p.jurisdiction_name, p.jurisdiction_type, p.geoid, p.latitude, p.longitude,
           p.meetings, p.lean_meetings, p.public_against_meetings, p.public_for_meetings, p.no_side_meetings,
           p.silent_meetings, p.disagreement_meetings
    FROM topic_place_meeting p
    WHERE p.topic_id = $1 AND p.state_code = $2
    ORDER BY p.meetings DESC, p.jurisdiction_id
"""

_TOPIC_STATE_TOTAL_SQL = """
    SELECT count(DISTINCT l.video_id)::int FROM topic_transcript_link l
    WHERE l.topic_id = $1 AND l.state_code = $2 AND """ + not_student_event("l") + """
"""


async def _fetch_topic_places_fallback(
    conn: Any, topic_id: int, state_code: str
) -> tuple[int, list[Any] | None]:
    total = int(await conn.fetchval(_TOPIC_STATE_TOTAL_SQL, topic_id, state_code) or 0)
    try:
        rows: list[Any] | None = list(await conn.fetch(_TOPIC_PLACES_SQL, topic_id, state_code))
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic places: topic_place_meeting unavailable ({}); outline only", e)
        rows = None
    return total, rows


async def _fetch_topic_places(
    conn: Any,
    topic_id: int,
    state_code: str,
    v4_side: Optional[TopicSide] = None,
    proposition: Optional[str] = None,
    *,
    with_recorded: bool = False,
) -> tuple[int, list[Any] | None]:
    """Fetch (state_total, per_place_rows) from topic_meeting_year + jurisdictions (same source and dating
    as /api/topics/yoy, #1449), overlaying topic_place_meeting AI readings when available. Falls back to
    topic_transcript_link + topic_place_meeting when topic_meeting_year is absent or has no rows for the topic.

    ``with_recorded`` (#3202): the rows also carry ``recorded_meetings`` (recorded_meeting_year, all years), and every
    government with recorded meetings but none on the topic comes back with ``meetings`` 0, so the map can shade by the
    share of recorded meetings. When recorded_meeting_year can't be read the rows come back without it (no share)."""
    try:
        total = int(await conn.fetchval(_TOPIC_STATE_TOTAL_YOY_SQL, topic_id, state_code) or 0)
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic places: topic_meeting_year unavailable ({}); falling back", e)
        return await _fetch_topic_places_fallback(conn, topic_id, state_code)

    if total == 0:
        return await _fetch_topic_places_fallback(conn, topic_id, state_code)

    async def fetch_places(recorded: bool) -> list[Any]:
        if v4_side is None:
            sql = _places_lean_sql(True) if recorded else _TOPIC_PLACES_YOY_SQL
            fallback = _places_no_lean_sql(True) if recorded else _TOPIC_PLACES_YOY_NO_LEAN_SQL
            return await fetch_matched_places(conn, sql, fallback, topic_id, state_code)
        return await fetch_matched_places(
            conn,
            _places_v4_sql(v4_side, recorded),
            _places_v4_sql(v4_side, recorded, prefer_topic=False),
            topic_id,
            state_code,
            proposition,
        )

    rows: list[Any] | None = None
    if with_recorded:
        try:
            return total, await fetch_places(True)
        except asyncpg.exceptions.PostgresError as e:
            logger.warning("topic places: recorded meetings unavailable ({}); no shares", e)
    try:
        rows = await fetch_places(False)
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic places: lean overlay unavailable ({}); meetings only", e)
        try:
            rows = list(await conn.fetch(_TOPIC_PLACES_YOY_NO_LEAN_SQL, topic_id, state_code))
        except asyncpg.exceptions.PostgresError as e2:
            logger.warning("topic places: jurisdictions lookup unavailable ({}); outline only", e2)
            rows = None
    return total, rows


def _area_reading(r: Any, level: str) -> TopicAreaReading:
    ok, reason = readings.publish_gate(r)
    axis = r["axis"]
    return TopicAreaReading(
        area_level=level,  # type: ignore[arg-type]
        area_id=str(r["area_id"]),
        area_name=r["area_name"],
        axis=axis,
        meetings_read=int(r["meetings_read"] or 0),
        meetings_enough_evidence=int(r["meetings_enough_evidence"] or 0),
        for_meetings=int(r["for_only_meetings"] or 0),
        against_meetings=int(r["against_only_meetings"] or 0),
        split_meetings=int(r["both_heard_meetings"] or 0),
        silent_meetings=(
            int(r["silent_meetings"] or 0) if "silent_meetings" in r.keys()  # noqa: SIM118 (asyncpg Record). All questions: merged per meeting (#2592)
            else readings.silent_from_label_counts(r["label_counts"], axis)
        ),
        publishable=ok,
        publish_reason=reason,
    )


_COUNTY_OF_SQL = """
    SELECT geoid, county_fips FROM jurisdiction_county_crosswalk
    WHERE state_code = $1 AND county_fips IS NOT NULL
"""


async def fetch_county_of(conn: Any, state_code: str) -> Dict[str, str]:
    """City/town geoid -> containing county geoid for one state (#2916). Empty when the crosswalk can't be read: the
    places then keep no county here and the map places them by their coordinates."""
    try:
        return {str(r["geoid"]): str(r["county_fips"]) for r in await conn.fetch(_COUNTY_OF_SQL, state_code)}
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic places: county crosswalk unavailable ({})", e)
        return {}


def county_geoid_of(jurisdiction_type: Optional[str], geoid: Optional[str], county_of: Optional[Mapping[str, str]]) -> Optional[str]:
    """The county a government's meetings count toward (#2916). A county government counts once, under its own geoid;
    a consolidated city-county has one jurisdiction row, so it is not counted twice. A school district has none."""
    if not geoid:
        return None
    if jurisdiction_type == "county":
        return str(geoid)
    if jurisdiction_type in ("city", "town", "municipality"):
        return (county_of or {}).get(str(geoid))
    return None


_COMMENT_FIELDS = (
    "meetings_with_public_comment",
    "comments",
    "youtube_comments",
    "openpublica_comments",
    "comments_for",
    "comments_against",
    "comments_question",
    "comments_neutral",
)

_TOPIC_PLACE_COMMENTS_SQL = """
    SELECT jurisdiction_id, meetings_with_public_comment, comments, youtube_comments, openpublica_comments,
           comments_for, comments_against, comments_question, comments_neutral
    FROM topic_place_comment
    WHERE topic_id = $1 AND state_code = $2
"""

_TOPIC_PLACE_COMMENTS_LEGACY_SQL = """
    SELECT jurisdiction_id, meetings_with_public_comment, comments, comments_for, comments_against, comments_question,
           comments_neutral
    FROM topic_place_comment
    WHERE topic_id = $1 AND state_code = $2
"""


async def fetch_topic_place_comments(conn: Any, topic_id: int, state_code: str) -> dict[str, Any]:
    """jurisdiction_id -> public comment counts for one topic in one state (#2961, #2982). Falls back to the legacy
    YouTube-only column list if ``youtube_comments`` / ``openpublica_comments`` are not deployed yet, and returns empty
    when ``topic_place_comment`` can't be read."""
    try:
        rows = await conn.fetch(_TOPIC_PLACE_COMMENTS_SQL, topic_id, state_code)
    except asyncpg.exceptions.UndefinedColumnError:
        try:
            rows = await conn.fetch(_TOPIC_PLACE_COMMENTS_LEGACY_SQL, topic_id, state_code)
        except asyncpg.exceptions.PostgresError as e:
            logger.warning("topic places: topic_place_comment unavailable ({})", e)
            return {}
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic places: topic_place_comment unavailable ({})", e)
        return {}
    return {str(r["jurisdiction_id"]): r for r in rows}


def _recorded_of(row: Any) -> Optional[int]:
    """A row's recorded meetings (#3202), or None when the query didn't read recorded_meeting_year."""
    try:
        v = row["recorded_meetings"]
    except (KeyError, IndexError):
        return None
    return None if v is None else int(v)


def _comment_counts(row: Any) -> dict[str, int]:
    if row is None:
        return {}
    out: dict[str, int] = {}
    for f in _COMMENT_FIELDS:
        try:
            val = row[f]
        except (KeyError, IndexError):
            val = 0
        out[f] = int(val or 0)
    return out


def shape_topic_places(
    topic_id: int,
    state_code: str,
    total: int,
    rows: Optional[List[Any]],
    *,
    reading: Literal["v1", "v4"] = "v1",
    side: TopicSide = TopicSide.public,
    choice: Optional[readings.PropositionChoice] = None,
    place_gate: Optional[List[Any]] = None,
    area_gate: Optional[List[Any]] = None,
    county_of: Optional[Mapping[str, str]] = None,
    comments: Mapping[str, Any] | None = None,
) -> TopicPlaces:
    """Per-government counts and the unplaced remainder. ``rows`` is None when the mart can't be read. For a v4 topic,
    ``place_gate`` / ``area_gate`` are the summary rows (None = summary not served: nothing is published)."""
    if rows is None:
        return TopicPlaces(
            topic_id=topic_id, state_code=state_code, total_meetings=total, unplaced_meetings=total, available=False,
            by_place=[], reading=reading, side=side, proposition=choice.slug if choice else None,
            propositions=[PropositionRef(slug=a, label=b) for a, b in choice.propositions] if choice else [],
            **(choice.response_fields() if choice else {}),
        )
    v4 = reading == "v4"
    gate_by = {str(g["jurisdiction_id"]): g for g in (place_gate or [])}
    places = [
        TopicPlaceCount(
            jurisdiction_id=str(r["jurisdiction_id"]),
            jurisdiction_name=r["jurisdiction_name"],
            jurisdiction_type=r["jurisdiction_type"],
            geoid=r["geoid"],
            county_geoid=county_geoid_of(r["jurisdiction_type"], r["geoid"], county_of),
            latitude=float(r["latitude"]) if r["latitude"] is not None else None,
            longitude=float(r["longitude"]) if r["longitude"] is not None else None,
            meetings=int(r["meetings"] or 0),
            lean_meetings=int(r["lean_meetings"] or 0),
            speakers_against=int(r["public_against_meetings"] or 0),
            speakers_for=int(r["public_for_meetings"] or 0),
            speakers_neutral=int(r["no_side_meetings"] or 0),
            silent_meetings=int(r["silent_meetings"] or 0),
            disagreement_meetings=int(r["disagreement_meetings"] or 0),
            **(
                dict(zip(("publishable", "publish_reason"), readings.publish_gate(gate_by.get(str(r["jurisdiction_id"])))))
                if v4
                else {}
            ),
            **_comment_counts((comments or {}).get(str(r["jurisdiction_id"]))),
            recorded_meetings=_recorded_of(r),
        )
        for r in rows
        if int(r["meetings"] or 0) > 0
    ]
    recorded_places = (
        [
            TopicRecordedPlace(
                jurisdiction_id=str(r["jurisdiction_id"]),
                jurisdiction_type=r["jurisdiction_type"],
                geoid=r["geoid"],
                county_geoid=county_geoid_of(r["jurisdiction_type"], r["geoid"], county_of),
                latitude=float(r["latitude"]) if r["latitude"] is not None else None,
                longitude=float(r["longitude"]) if r["longitude"] is not None else None,
                meetings=int(r["meetings"] or 0),
                recorded_meetings=int(_recorded_of(r) or 0),
            )
            for r in rows
            if (_recorded_of(r) or 0) > 0
        ]
        if any(_recorded_of(r) is not None for r in rows)
        else None
    )
    placed = sum(p.meetings for p in places)
    areas = [_area_reading(g, g["area_level"]) for g in (area_gate or [])] if v4 else []
    return TopicPlaces(
        reading=reading,
        side=side,
        proposition=choice.slug if choice else None,
        propositions=[PropositionRef(slug=a, label=b) for a, b in choice.propositions] if choice else [],
        **(choice.response_fields() if choice else {}),
        state_area=next((a for a in areas if a.area_level == "state"), None),
        by_county=[a for a in areas if a.area_level == "county"],
        topic_id=topic_id,
        state_code=state_code,
        total_meetings=total,
        unplaced_meetings=max(0, total - placed),
        available=True,
        by_place=places,
        recorded_places=recorded_places,
    )


# #2539: a short in-process cache for the places answer. The reads are heavy only cold (page I/O on the warehouse,
# 10-25 s while a dbt build holds it), and the marts change only at a rebuild, so one answer per (topic, state, side,
# proposition) is kept for TOPIC_PLACES_CACHE_TTL_S (default 900; 0 turns it off). Only a real answer is kept, never the
# "unavailable" outline. The HTTP response cache (core_lib, 300 s) sits in front of this and expires sooner.
_PLACES_CACHE_MAX = 512
_places_cache: dict[tuple[int, str, str, Optional[str]], tuple[float, TopicPlaces]] = {}


def _places_cache_ttl() -> float:
    try:
        return max(0.0, float(os.environ.get("TOPIC_PLACES_CACHE_TTL_S", "900")))
    except ValueError:
        return 900.0


def _places_cache_get(key: tuple[int, str, str, Optional[str]]) -> Optional[TopicPlaces]:
    hit = _places_cache.get(key)
    if hit is None:
        return None
    if time.monotonic() - hit[0] >= _places_cache_ttl():
        _places_cache.pop(key, None)
        return None
    return hit[1]


def _places_cache_put(key: tuple[int, str, str, Optional[str]], value: TopicPlaces) -> None:
    if _places_cache_ttl() <= 0:
        return
    if len(_places_cache) >= _PLACES_CACHE_MAX:
        _places_cache.clear()
    _places_cache[key] = (time.monotonic(), value)


@router.get("/{topic_id}/places", response_model=TopicPlaces)
async def topic_places(
    topic_id: int = Path(..., description="Topic id (curated topics have meeting links)."),
    state: str = Query(..., min_length=2, max_length=2, description="2-letter state code (required: the county map is per state)."),
    side: TopicSide = Query(
        TopicSide.public,
        description="Whose position colours the map (#2016): 'public' (public_presence), 'council' (officials) or "
        "'all' (either). Read only for topics with v4 proposition readings; others keep the v1 reading.",
    ),
    proposition: Optional[str] = Query(
        None,
        description="The one proposition to read (full slug; #2016). 'all' (#2592) reads every question merged by colour, and is the default where every question has a colour direction; else the default is the most contested proposition for the scope (#2101), else the topic's p1. 422 if it is not one of "
        "the topic's propositions.",
    ),
) -> TopicPlaces:
    """Meetings per government in one state for a topic story's county map (#1349, #1449): each government's geoid and
    coordinates (a county is drawn by its geoid; a city, town or school district is placed in the county its point falls
    in), with the AI reading of its meetings. Counts come from ``topic_meeting_year`` (same sources and dating as
    ``/api/topics/yoy`` and ``/states``), overlaid with AI readings from ``topic_place_meeting``; meetings that can't be
    placed are reported as ``unplaced_meetings``, never spread or guessed."""
    with tracer.start_as_current_span("topic-places") as span:
        state_code = state.strip().upper()
        span.set_attribute("topics.topic_id", topic_id)
        span.set_attribute("topics.state", state_code)
        span.set_attribute("topics.side", side.value)
        cache_key = (topic_id, state_code, side.value, proposition)
        hit = _places_cache_get(cache_key)
        if hit is not None:
            span.set_attribute("topics.places_cache", "hit")
            return hit
        place_gate: Optional[List[Any]] = None
        area_gate: Optional[List[Any]] = None
        county_of: Dict[str, str] = {}
        comments: dict[str, Any] = {}
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                choice = await readings.resolve_proposition(conn, topic_id, proposition, state_code=state_code)

            # #2539: the reads are independent, so they run on their own connections at once; the request then waits
            # for the slowest one, not their sum (cold, each read is page I/O on the warehouse).
            async def _places() -> tuple[int, list[Any] | None]:
                async with pool.acquire() as c:
                    return await _fetch_topic_places(
                        c, topic_id, state_code, side if choice else None, choice.slug if choice else None,
                        with_recorded=True,
                    )

            async def _gates() -> tuple[Optional[List[Any]], Optional[List[Any]]]:
                if not choice:
                    return None, None
                axes = list(readings.SIDE_AXES[side])
                # #2592: All questions rolls the merged readings up itself (the summary is per question).
                area_sql = readings.all_area_gate_sql() if choice.slug == readings.ALL_QUESTIONS else readings.AREA_GATE_SQL
                async with pool.acquire() as c1, pool.acquire() as c2:
                    pg, ag = await asyncio.gather(
                        readings.fetch_gate(c1, readings.PLACE_GATE_SQL, topic_id, state_code, axes, choice.slug),
                        readings.fetch_gate(c2, area_sql, topic_id, state_code, ["county", "state"], axes, choice.slug),
                    )
                    return pg, ag

            async def _extras() -> tuple[Dict[str, str], dict[str, Any]]:
                async with pool.acquire() as c:
                    return await fetch_county_of(c, state_code), await fetch_topic_place_comments(c, topic_id, state_code)

            (total, rows), (place_gate, area_gate), (county_of, comments) = await asyncio.gather(
                _places(), _gates(), _extras()
            )
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("topic places failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="This topic's county map is unavailable right now.") from exc
        out = shape_topic_places(
            topic_id, state_code, total, rows,
            reading="v4" if choice else "v1", side=side, choice=choice, place_gate=place_gate, area_gate=area_gate,
            county_of=county_of, comments=comments,
        )
        span.set_attribute("topics.reading", out.reading)
        span.set_attribute("topics.places_with_comments", sum(1 for p in out.by_place if p.comments))
        span.set_attribute("topics.places", len(out.by_place))
        span.set_attribute("topics.unplaced", out.unplaced_meetings)
        if out.available:
            _places_cache_put(cache_key, out)
        return out


class DivergenceSide(BaseModel):
    """One axis (the public, or the voting officials) in one area for the divergence view (#2038). All counts are meetings."""

    positioned_meetings: int = 0  # meetings with a position (for + against, plus no-side ones when neutral=include)
    for_meetings: int = 0
    against_meetings: int = 0
    neutral_meetings: int = 0  # heard, but no side taken
    majority: Optional[Literal["for", "against"]] = None  # the side holding more than half of positioned_meetings
    majority_pct: Optional[int] = None  # that side's share of positioned_meetings, whole percent
    publishable: bool = False


class DivergenceArea(BaseModel):
    area_level: Literal["county", "state"]
    area_id: str  # 5-digit county geoid, or the 2-letter state code
    area_name: Optional[str] = None
    public: DivergenceSide
    officials: DivergenceSide
    officials_validated: bool = False
    # Meetings read in the area: the larger of the two axes' meetings with enough evidence (the same meeting is read on both).
    meetings: int = 0
    # True only when both axes are publishable, each has >= position_floor meetings with a position and a majority side, and
    # the two majorities are opposite. ``divergence_reason`` is "divergent", or why not.
    divergence: bool = False
    divergence_reason: str


class TopicDivergence(BaseModel):
    topic_id: int
    proposition: Optional[str] = None
    # #2101: how the proposition was chosen. "explicit" (?proposition=), "most_contested" (the scope's pick) or
    # "fallback_p1" (nothing contested in this scope yet). contested_counts = the pick's {for, against} public meetings.
    default_reason: Optional[Literal["all_questions", "most_coloured", "most_contested", "fallback_p1", "explicit", "unavailable"]] = None
    contested: bool = False
    contested_counts: Optional[Dict[str, int]] = None
    count_unit: Optional[Literal["areas", "meetings"]] = None
    neutral: NeutralMode = NeutralMode.exclude
    position_floor: int = readings.DIVERGENCE_FLOOR
    # False until the officials axis passes its known-answer validation: nothing is then highlighted (areas say "not checked yet").
    officials_validated: bool = False
    available: bool = False
    areas: List[DivergenceArea] = []


def _divergence_side(r: Any, p: str) -> DivergenceSide:
    return DivergenceSide(
        positioned_meetings=int(r[f"{p}_positioned"] or 0),
        for_meetings=int(r[f"{p}_for"] or 0),
        against_meetings=int(r[f"{p}_against"] or 0),
        neutral_meetings=int(r[f"{p}_neutral"] or 0),
        majority=r[f"{p}_majority"],
        majority_pct=int(r[f"{p}_pct"]) if r[f"{p}_pct"] is not None else None,
        publishable=bool(r[f"{p}_publishable"]),
    )


def shape_divergence(
    topic_id: int, choice: Optional[readings.PropositionChoice], neutral: NeutralMode, rows: Optional[List[Any]]
) -> TopicDivergence:
    """Assemble the divergence rows (``readings.divergence_sql``, where the rule is computed). ``rows`` None = summary not served."""
    if rows is None or choice is None:
        return TopicDivergence(
            topic_id=topic_id, neutral=neutral, proposition=choice.slug if choice else None,
            **(choice.response_fields() if choice else {}),
        )
    areas = [
        DivergenceArea(
            area_level=r["area_level"], area_id=str(r["area_id"]), area_name=r["area_name"],
            public=_divergence_side(r, "pub"), officials=_divergence_side(r, "off"),
            officials_validated=bool(r["off_validated"]), meetings=int(r["meetings"] or 0),
            divergence=bool(r["divergence"]), divergence_reason=r["divergence_reason"],
        )
        for r in rows
    ]
    return TopicDivergence(
        topic_id=topic_id, proposition=choice.slug, neutral=neutral, available=True, areas=areas,
        **choice.response_fields(),
        officials_validated=any(a.officials_validated for a in areas),
    )


@router.get("/{topic_id}/divergence", response_model=TopicDivergence)
async def topic_divergence(
    topic_id: int = Path(..., description="Topic id."),
    state: Optional[str] = Query(None, description="2-letter state: its counties and the state. Absent: every state."),
    neutral: NeutralMode = Query(
        NeutralMode.exclude,
        description="'exclude' (default): a side's base is meetings that took a side; 'include': meetings heard with no side "
        "taken count in the base too (#2038).",
    ),
    proposition: Optional[str] = Query(None, description="The one proposition to compare on (full slug). 'all' (#2592) reads every question merged by colour, and is the default where every question has a colour direction; else the default is the most contested proposition for the scope (#2101), else the topic's p1."),
) -> TopicDivergence:
    """Public vs. voting officials on ONE proposition per area (#2038): each side's meetings with a position and majority,
    and ``divergence`` where both have a majority of opposite sides (rule in ``readings.divergence_sql``)."""
    with tracer.start_as_current_span("topic-divergence") as span:
        state_code = state.strip().upper() if state and state.strip() else None
        span.set_attribute("topics.topic_id", topic_id)
        span.set_attribute("topics.neutral", neutral.value)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                choice = await readings.resolve_proposition(conn, topic_id, proposition, state_code=state_code)
                rows = None
                if choice:
                    levels = ["county", "state"] if state_code else ["state"]
                    src = readings.divergence_all_src_sql() if choice.slug == readings.ALL_QUESTIONS else readings.DIVERGENCE_SRC_SQL
                    rows = await readings.fetch_gate(
                        conn, readings.divergence_sql(src), topic_id, state_code, levels, choice.slug, neutral is NeutralMode.include
                    )
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("topic divergence failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="The divergence view is unavailable right now.") from exc
        return shape_divergence(topic_id, choice, neutral, rows)


@router.get("/{topic_id}/states", response_model=TopicStates)
async def topic_states(
    topic_id: int = Path(..., description="Topic id (curated topics have meeting links)."),
    state: Optional[str] = Query(None, description="Optional 2-letter state code."),
    quotes_per_state: int = Query(
        1,
        ge=0,
        le=6,
        description="Max distinct meeting passages returned per state (1..6). 0 returns the counts only, with no passages (#2960).",
    ),
) -> TopicStates:
    """Meetings per state for a curated topic, and each state's newest matched passage(s) (#1013, #1357): the data
    behind a topic story's map and headline. Counts are distinct meetings; nothing is estimated."""
    with tracer.start_as_current_span("topic-states") as span:
        state_code = state.strip().upper() if state and state.strip() else None
        span.set_attribute("topics.topic_id", topic_id)
        span.set_attribute("topics.state", state_code or "")
        span.set_attribute("topics.quotes_per_state", quotes_per_state)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                counts = await _fetch_topic_state_counts(conn, topic_id, state_code)
                # #3202: the share's denominator, only where the counts are topic_meeting_year's (the same catalog).
                recorded = await fetch_state_recorded(conn, state_code) if counts and _from_topic_meeting_year(counts[0]) else {}
                # #2960: the passages are the slow part (about 1 s warm, 3 to 6 s cold: they read every matched row), so a
                # map that only needs the counts asks for none and draws first; the quotes arrive in a second request.
                newest = await fetch_newest_per_state(conn, topic_id, state_code, quotes_per_state) if quotes_per_state > 0 else []
                speakers = await _passage_speakers(
                    conn, [str(r["topic_transcript_link_id"]) for r in newest if r.get("topic_transcript_link_id")]
                )
                recordings = await openpublica_recordings(conn, [r["video_id"] for r in newest])
                media_urls = await openpublica_media(conn, [r["video_id"] for r in newest])
                thumbnails = await openpublica_thumbnails(conn, [r["video_id"] for r in newest])
        except Exception as exc:  # noqa: BLE001
            logger.exception("topic states failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="This topic's map is unavailable right now.") from exc
        states = [
            TopicStateCount(
                state_code=r["state_code"], state=r["state"], meetings=int(r["meetings"]),
                recorded_meetings=recorded.get(str(r["state_code"])),
            )
            for r in counts
        ]
        span.set_attribute("topics.states", len(states))
        span.set_attribute("topics.newest_with_speaker", len(speakers))
        return await redact_response(TopicStates(
            topic_id=topic_id,
            total_meetings=sum(s.meetings for s in states),
            states=states,
            newest=[
                TopicMeeting(
                    video_id=r["video_id"],
                    title=r["event_title"],
                    date=r["event_date"].isoformat() if r["event_date"] else None,
                    state_code=r["state_code"],
                    state=r["state"],
                    city=r["city"],
                    jurisdiction_name=r["jurisdiction_name"],
                    video_url=r["video_url"],
                    excerpt=r["evidence_passage"],
                    n_keyword_hits=r["n_keyword_hits"] or 0,
                    start_seconds=float(r["start_seconds"]) if r.get("start_seconds") is not None else None,
                    youtube_id=recordings.get(r["video_id"]),
                    audio_url=media_urls.get(r["video_id"]),
                    thumbnail_url=thumbnails.get(r["video_id"]),
                    speaker_display_name=speaker_fields(speakers.get(str(r.get("topic_transcript_link_id"))))[0],
                    speaker_role=speaker_fields(speakers.get(str(r.get("topic_transcript_link_id"))))[1],
                    public_stance=r["public_stance"],
                )
                for r in newest
            ],
        ), TEXT_FIELDS, deep_fields=DECISION_JSON_FIELDS)


# --- Decisions: on the topic or in passing (#1293) ------------------------------------------------------------------------


class TopicDecision(DecisionPeople):
    """One decision on the topic, or one that mentions it, with where it was taken and why it is (or isn't) counted as a
    decision on the topic."""

    # The record's own id, unique with `source` (#6071).
    decision_id: str
    # 'youtube': our reading of a recording. 'openpublica': a vote Open Publica records.
    source: Literal["youtube", "openpublica"]
    # Debated on the record. False for an item taken up without debate.
    contested: bool
    # Set only for a debated decision, which has its own page.
    event_decision_id: Optional[str] = None
    title: str
    # The matched passage of the headline and statement, terms in <mark>…</mark> (render with highlightSnippet).
    excerpt: Optional[str] = None
    outcome: Optional[str] = None
    jurisdiction_name: Optional[str] = None
    state_code: Optional[str] = None
    state: Optional[str] = None
    meeting_name: Optional[str] = None
    # ISO yyyy-mm-dd or None.
    meeting_date: Optional[str] = None
    # The decision's page (/decisions/{id}), or None when it has none: link its meeting instead.
    decision_url: Optional[str] = None
    # The meeting's page in the app (/meetings/{event_meeting_id} or /meetings/openpublica/{meeting_id}), or None.
    meeting_url: Optional[str] = None
    # Open Publica's page for a vote it records: its terms ask every use to cite it with a link (#2725). Else None.
    source_url: Optional[str] = None
    # The recording (YouTube). Decisions carry no timestamp, so it opens at the start.
    video_url: Optional[str] = None
    video_id: Optional[str] = None
    relevance: Literal["on_topic", "in_passing"]
    # Which rule decided (api/routes/topic_relevance.py); for audit, never shown as a quote.
    relevance_basis: str


class TopicDecisionList(BaseModel):
    topic_id: int
    topic_slug: Optional[str] = None
    # Every decision in scope on the topic or mentioning it, and the split of them.
    total: int = 0
    on_topic_total: int = 0
    in_passing_total: int = 0
    # Newest first, at most `limit` of each.
    on_topic: List[TopicDecision] = []
    in_passing: List[TopicDecision] = []


# "On the topic" (#6071): every row of the shared table for the scope, newest first. No limit, so the total is the table's.
_TOPIC_DECISION_ROWS_SQL = """
    SELECT t.decision_id, t.source, t.contested, t.headline, t.outcome, t.votes_for, t.votes_against, t.jurisdiction_name,
           t.state_code, t.state, t.event_meeting_id, t.meeting_id, t.video_id, t.meeting_date::text AS meeting_date
    FROM topic_decision t
    WHERE t.topic_id = $1
      AND ($2::text IS NULL OR t.state_code = $2::text)
      AND ($3::text IS NULL OR """ + place_name_sql("t.jurisdiction_name", "$3::text") + """)
    ORDER BY t.meeting_date DESC NULLS LAST, t.topic_decision_id DESC
"""

# What a listed debated decision also shows: its statement, who was on each side and the body.
_DECISION_DETAIL_SQL = """
    SELECT d.event_decision_id, d.decision_statement, d.jurisdiction_type, d.competing_views::text AS competing_views,
           (SELECT ds.speaker_ids::text FROM decision_speakers ds WHERE ds.event_decision_id = d.event_decision_id) AS speaker_ids,
           ts_headline('english', d.decision_statement, to_tsquery('english', $2),
                       'MaxFragments=2, MinWords=5, MaxWords=18, StartSel=<mark>, StopSel=</mark>') AS excerpt
    FROM event_decision d
    WHERE d.event_decision_id = ANY($1::text[])
"""

_MEETING_BODY_SQL = "SELECT event_meeting_id::text AS id, body_name, NULL::text AS jurisdiction_type, NULL::text AS source_url FROM event_meeting WHERE event_meeting_id = ANY($1::int[])"
#: Names Open Publica takes from a video portal's page, not from the body that met. Shown as plain "Meeting".
_PORTAL_NAMES = frozenset({"default view", "meeting portal", "public meetings"})
_OPENPUBLICA_BODY_SQL = "SELECT meeting_id AS id, body_name, jurisdiction_type, openpublica_url AS source_url FROM meeting_openpublica WHERE meeting_id = ANY($1::text[])"

# "In passing": debated decisions whose headline or statement matched the topic's keywords and that aren't in the table.
_DECISIONS_IN_PASSING_SQL = """
    SELECT d.event_decision_id AS decision_id, 'youtube' AS source, TRUE AS contested, d.headline, d.decision_statement,
           d.outcome, d.jurisdiction_name, d.state_code, d.state,
           d.jurisdiction_type, d.competing_views::text AS competing_views, d.vote_tally::text AS vote_tally,
           (SELECT ds.speaker_ids::text FROM decision_speakers ds WHERE ds.event_decision_id = d.event_decision_id) AS speaker_ids,
           m.event_meeting_id, m.body_name, m.video_id,
           CASE WHEN COALESCE(NULLIF(m.event_date, ''), NULLIF(m.meeting_date, '')) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'
                THEN left(COALESCE(NULLIF(m.event_date, ''), NULLIF(m.meeting_date, '')), 10) END AS meeting_date,
           ts_headline('english', concat_ws('. ', NULLIF(d.headline, ''), NULLIF(d.decision_statement, '')),
                       to_tsquery('english', $1),
                       'MaxFragments=2, MinWords=5, MaxWords=18, StartSel=<mark>, StopSel=</mark>') AS excerpt
    FROM event_decision d
    LEFT JOIN LATERAL (
        SELECT e.event_meeting_id, e.body_name, e.video_id, e.event_date, e.meeting_date FROM event_meeting e
        WHERE e.c1_event_id = d.c1_event_id ORDER BY e.event_meeting_id LIMIT 1
    ) m ON TRUE
    WHERE d.search_tsv @@ to_tsquery('english', $1)
      AND ($2::text IS NULL OR d.state_code = $2::text)
      AND ($3::text IS NULL OR """ + place_name_sql("d.city", "$3::text") + """ OR """ + place_name_sql("d.jurisdiction_name", "$3::text") + """)
      AND NOT EXISTS (SELECT 1 FROM topic_decision t WHERE t.topic_id = $4 AND t.decision_id = d.event_decision_id)
    ORDER BY meeting_date DESC NULLS LAST, d.event_decision_id DESC
    LIMIT 2000
"""


def youtube_url(video_id: Optional[str]) -> Optional[str]:
    """The recording on YouTube for an 11-character video id; None for anything else."""
    if video_id and re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return f"https://www.youtube.com/watch?v={video_id}"
    return None


def decision_people_fields(r: dict[str, Any], officials: Any = None) -> dict[str, Any]:
    """The decision's people and vote (#1320); see api/routes/decision_people.py."""
    from api.routes.decision_people import people_fields

    return people_fields(r, officials)


def split_topic_decisions(
    slug: Optional[str], recorded: List[dict[str, Any]], mentions: List[dict[str, Any]]
) -> tuple[List[dict[str, Any]], List[dict[str, Any]]]:
    """(on the topic, in passing), each newest first. A ``topic_decision`` row is on the topic unless the topic's own rules
    set it aside (topic_relevance.classify_recorded); then it joins the decisions that only mention the topic."""
    from api.routes.topic_relevance import classify_recorded

    on: List[dict[str, Any]] = []
    passing = [{**r, "relevance": "in_passing", "basis": "mentions the topic; its headline doesn't name it"} for r in mentions]
    for r in recorded:
        relevance, basis = classify_recorded(slug, r.get("headline"))
        (on if relevance == "on_topic" else passing).append({**r, "relevance": relevance, "basis": basis})
    passing.sort(key=lambda r: r.get("meeting_date") or "", reverse=True)
    return on, passing


def topic_decision_card(r: dict[str, Any], officials: Any = None) -> TopicDecision:
    """One listed decision. It opens its own page when it was debated, else our page for the meeting; never the source site."""
    title = (r.get("headline") or r.get("decision_statement") or "Untitled decision").strip()
    outcome = (r.get("outcome") or "").strip()
    openpublica = r["source"] == "openpublica"
    decision_id = str(r["decision_id"])
    debated = bool(r["contested"]) and not openpublica
    meeting = r.get("meeting_id") if openpublica else r.get("event_meeting_id")
    people = decision_people_fields(r, officials)
    if "votes_for" in r:
        people["vote_yes"], people["vote_no"] = r["votes_for"], r["votes_against"]
    if people.get("vote_yes") is None or people.get("vote_no") is None:
        people["vote_yes"] = people["vote_no"] = None
    return TopicDecision(
        decision_id=decision_id,
        source=r["source"],
        contested=bool(r["contested"]),
        event_decision_id=decision_id if debated else None,
        title=title[:150] + ("…" if len(title) > 150 else ""),
        excerpt=r.get("excerpt"),
        outcome=outcome[:1].upper() + outcome[1:] or None,
        jurisdiction_name=r.get("jurisdiction_name"),
        state_code=r.get("state_code"),
        state=r.get("state"),
        meeting_name=r.get("body_name"),
        meeting_date=r.get("meeting_date"),
        decision_url=f"/decisions/{decision_id}" if debated else None,
        meeting_url=None if meeting is None else f"/meetings/{'openpublica/' if openpublica else ''}{quote(str(meeting), safe='')}",
        source_url=r.get("source_url"),
        video_url=youtube_url(r.get("video_id")),
        video_id=r.get("video_id") if youtube_url(r.get("video_id")) else None,
        relevance=r["relevance"],
        relevance_basis=r["basis"],
        **people,
    )


async def _add_decision_details(conn: Any, rows: List[dict[str, Any]], tsq: str) -> None:
    """Fill what only the listed ``topic_decision`` rows need: the statement, the people and the body that met."""
    table = [r for r in rows if "votes_for" in r]
    debated = [r["decision_id"] for r in table if r["contested"] and r["source"] == "youtube"]
    ours = sorted({r["event_meeting_id"] for r in table if r.get("event_meeting_id") is not None})
    theirs = sorted({r["meeting_id"] for r in table if r.get("meeting_id") is not None})
    details = {r["event_decision_id"]: dict(r) for r in await conn.fetch(_DECISION_DETAIL_SQL, debated, tsq)} if debated else {}
    bodies: dict[str, dict[str, Any]] = {}
    if ours:
        bodies |= {f"youtube:{r['id']}": dict(r) for r in await conn.fetch(_MEETING_BODY_SQL, ours)}
    if theirs:
        bodies |= {f"openpublica:{r['id']}": dict(r) for r in await conn.fetch(_OPENPUBLICA_BODY_SQL, theirs)}
    for r in table:
        key = r["meeting_id"] if r["source"] == "openpublica" else r["event_meeting_id"]
        body = bodies.get(f"{r['source']}:{key}") or {}
        r.update({k: body.get(k) for k in ("body_name", "jurisdiction_type", "source_url")})
        if (r["body_name"] or "").strip().lower() in _PORTAL_NAMES:
            r["body_name"] = None
        if r["source"] == "youtube" and r["contested"]:
            r.update(details.get(r["decision_id"]) or {})


@router.get("/{topic_id}/decisions", response_model=TopicDecisionList)
async def list_topic_decisions(
    topic_id: int = Path(..., description="Topic id."),
    state: Optional[str] = Query(None, description="Optional 2-letter state code."),
    city: Optional[str] = Query(None, description="Optional city; matches the government's whole name, ignoring case and a 'City of' style word."),
    limit: int = Query(12, ge=1, le=300, description="Decisions listed per group (1..300); the totals are the scope's."),
    offset: int = Query(0, ge=0, le=100_000, description="Decisions on the topic to skip, newest first. 'In passing' always starts at its newest."),
) -> TopicDecisionList:
    """Decisions on the topic, and ones that only mention it. On the topic: every decision in ``topic_decision``, whose
    headline names the topic, debated or not, from our own readings and Open Publica's votes, less the ones the topic's own
    rules set aside (api/routes/topic_relevance.py). In passing: those, and debated decisions whose words match the topic's
    keywords but whose headline doesn't name it. Rules only; no model call. Each links its own page or its meeting's."""
    from api.routes.search import resolve_topic_tsquery

    with tracer.start_as_current_span("topic-decisions") as span:
        state_code = state.strip().upper() if state and state.strip() else None
        city_like = _city_param(city) if state_code else None
        span.set_attribute("topics.topic_id", topic_id)
        span.set_attribute("topics.state", state_code or "")
        tsq = await resolve_topic_tsquery(topic_id)
        if not tsq:
            return await redact_response(TopicDecisionList(topic_id=topic_id), SNIPPET_FIELDS)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                slug = await conn.fetchval("SELECT query_id FROM civicsearch_topic WHERE topic_id = $1", topic_id)
                recorded = [dict(r) for r in await conn.fetch(_TOPIC_DECISION_ROWS_SQL, topic_id, state_code, city_like)]
                mentions = [dict(r) for r in await conn.fetch(_DECISIONS_IN_PASSING_SQL, tsq, state_code, city_like, topic_id)]
                on, passing = split_topic_decisions(slug, recorded, mentions)
                on_page, passing_page = on[offset : offset + limit], passing[:limit]
                listed = on_page + passing_page
                await _add_decision_details(conn, listed, tsq)
                from api.routes.decision_people import load_officials

                officials = await load_officials(conn, {(r.get("state_code"), r.get("jurisdiction_name")) for r in listed})
        except Exception as exc:  # noqa: BLE001
            logger.exception("topic decisions failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Decisions for this topic are unavailable right now.") from exc
        out = TopicDecisionList(
            topic_id=topic_id, topic_slug=slug, total=len(on) + len(passing), on_topic_total=len(on), in_passing_total=len(passing),
            on_topic=[topic_decision_card(r, officials) for r in on_page],
            in_passing=[topic_decision_card(r, officials) for r in passing_page],
        )
        span.set_attribute("topics.decisions_total", out.total)
        span.set_attribute("topics.decisions_on_topic", out.on_topic_total)
        return await redact_response(out, SNIPPET_FIELDS)


# --- A topic's meetings in a set of governments (#1894): the county click on a story map -----------------------------

MAX_PLACE_IDS = 50
DATA_CENTER_TOPIC_KEYS = frozenset({"data-centers", "data-center", "data_centers"})


class TopicPlaceMeeting(BaseModel):
    meeting_id: str = Field(..., description="The recording's video_id, or 'doc:<event_meeting_document_id>' for a meeting document (#4636).")
    kind: Literal["meeting", "document"] = Field(
        "meeting", description="'meeting' for a recorded meeting transcript; 'document' for a linked agenda or minutes PDF (#4636)."
    )
    document_type: Optional[str] = Field(
        None, description="Document kind ('minutes' or 'agenda') when kind is 'document'; null for recordings."
    )
    jurisdiction_id: Optional[str] = None
    jurisdiction_name: Optional[str] = None
    jurisdiction_type: Optional[str] = Field(
        None, description="Government type when known (e.g. 'county', 'school_district'); used for school-board privacy redaction."
    )
    meeting_date: Optional[str] = Field(None, description="ISO date; null when the record has none.")
    meeting_title: Optional[str] = None
    url: Optional[str] = Field(
        None,
        description="The meeting page (/meetings/<id>, at the passage's second when timed), else the recording's or document's own URL.",
    )
    snippet: Optional[str] = Field(
        None, description="Verbatim matched passage, matched words wrapped in <mark>; null when the source has none."
    )
    youtube_id: Optional[str] = Field(
        None, description="The recording's 11-character YouTube id when video_url is a YouTube URL (#2450); else null."
    )
    start_seconds: Optional[int] = Field(None, description="Seconds into the recording where the passage starts; null when unknown.")
    speaker_label: Optional[str] = Field(
        None,
        description='Who said the passage, from meeting_passage_speaker (#2450): "First L." for anyone but an official, '
        "an official's name as recorded; null when the record names no one.",
    )
    speaker_role: Optional[str] = Field(None, description="The speaker's role as recorded; null without a speaker.")


class TopicPlaceMeetings(BaseModel):
    topic: str
    state_code: str
    # False when the source mart isn't in this database: the page says the list could not be loaded, never "none".
    available: bool
    total: int = Field(
        0, description="Distinct meetings in those governments (plus linked documents when include_documents=true); items is the newest `limit`."
    )
    document_total: int = Field(
        0, description="How many of `total` are minutes and agendas, not meetings; 0 means `total` counts meetings only."
    )
    items: List[TopicPlaceMeeting] = Field(default_factory=list)


# One row per meeting (its first passage is the snippet), newest first. state_code is the story's state.
_DC_PLACE_MEETINGS_SQL = """
    WITH first_passage AS (
        SELECT DISTINCT ON (m.video_id) m.data_center_meeting_mention_id AS passage_id, m.video_id, m.video_url, m.meeting_title, m.meeting_date, m.jurisdiction_id,
               m.jurisdiction_name, m.start_seconds::float8 AS start_seconds, m.evidence
        FROM data_center_meeting_mention m
        WHERE m.state_code = $1 AND m.jurisdiction_id = ANY($2::text[])
          AND """ + safe_sql("m.meeting_title", "m.evidence") + """
        ORDER BY m.video_id, m.passage_index
    )
    SELECT f.*, count(*) OVER ()::int AS total_meetings
    FROM first_passage f
    ORDER BY f.meeting_date DESC NULLS LAST, f.video_id
    LIMIT $3
"""

# The government comes from meeting_video_jurisdiction (#1925): the same video -> government attribution
# topic_place_meeting counts, so a place's total equals the map's. _TOPIC_PLACE_MEETINGS_NAME_SQL is the fallback for a
# serving copy that has not published that table yet: topic_place_meeting's governments by the link's own state and
# government name (a name two of the topic's governments share in the state is left out rather than guessed).
_TOPIC_PLACE_MEETINGS_SQL = """
    WITH hits AS (
        SELECT l.topic_transcript_link_id AS passage_id, l.video_id, l.video_url, l.event_title AS meeting_title,
               l.event_date AS meeting_date, v.jurisdiction_id, j.jurisdiction_name, l.start_seconds::float8 AS start_seconds, l.evidence_passage AS evidence
        FROM topic_transcript_link l
        JOIN meeting_video_jurisdiction v ON v.video_id = l.video_id
        LEFT JOIN LATERAL (
            SELECT p.jurisdiction_name FROM topic_place_meeting p
            WHERE p.topic_id = l.topic_id AND p.jurisdiction_id = v.jurisdiction_id LIMIT 1
        ) j ON TRUE
        WHERE l.topic_id = $1 AND l.state_code = $2 AND v.jurisdiction_id = ANY($3::text[])
          AND """ + not_student_event("l") + """
          AND """ + safe_sql("l.event_title", "l.evidence_passage") + """
    )
    SELECT h.*, count(*) OVER ()::int AS total_meetings
    FROM hits h
    ORDER BY h.meeting_date DESC NULLS LAST, h.video_id
    LIMIT $4
"""

_TOPIC_PLACE_MEETINGS_NAME_SQL = """
    WITH ids AS (
        SELECT p.jurisdiction_id, p.jurisdiction_name, lower(btrim(p.jurisdiction_name)) AS name_key
        FROM topic_place_meeting p
        WHERE p.topic_id = $1 AND p.state_code = $2 AND p.jurisdiction_id = ANY($3::text[])
          AND NOT EXISTS (
              SELECT 1 FROM topic_place_meeting q
              WHERE q.topic_id = p.topic_id AND q.state_code = p.state_code
                AND q.jurisdiction_id <> p.jurisdiction_id
                AND lower(btrim(q.jurisdiction_name)) = lower(btrim(p.jurisdiction_name))
          )
    ), hits AS (
        SELECT l.topic_transcript_link_id AS passage_id, l.video_id, l.video_url, l.event_title AS meeting_title,
               l.event_date AS meeting_date, i.jurisdiction_id, i.jurisdiction_name, l.start_seconds::float8 AS start_seconds, l.evidence_passage AS evidence
        FROM topic_transcript_link l
        JOIN ids i ON i.name_key = lower(btrim(l.jurisdiction_name))
        WHERE l.topic_id = $1 AND l.state_code = $2 AND """ + not_student_event("l") + """
          AND """ + safe_sql("l.event_title", "l.evidence_passage") + """
    )
    SELECT h.*, count(*) OVER ()::int AS total_meetings
    FROM hits h
    ORDER BY h.meeting_date DESC NULLS LAST, h.video_id
    LIMIT $4
"""


_YOUTUBE_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_YOUTUBE_HOSTS = frozenset({"youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com", "youtu.be"})


def youtube_id_from_url(url: Optional[str], video_id: Optional[str] = None) -> Optional[str]:
    """The YouTube id of a recording (#2450): parsed from a YouTube ``url`` (watch?v=, youtu.be/, /embed/, /live/,
    /shorts/, /v/), else ``video_id`` when it is 11 characters and the URL is YouTube's. None for any other host."""
    if not url:
        return None
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    host = (parts.hostname or "").lower().removeprefix("www.")
    if host not in _YOUTUBE_HOSTS:
        return None
    segs = [s for s in parts.path.split("/") if s]
    found: Optional[str] = None
    if host == "youtu.be":
        found = segs[0] if segs else None
    elif segs and segs[0] == "watch":
        found = (parse_qs(parts.query).get("v") or [None])[0]
    elif len(segs) >= 2 and segs[0] in {"embed", "live", "shorts", "v"}:
        found = segs[1]
    if found and _YOUTUBE_ID.fullmatch(found):
        return found
    return video_id if video_id and _YOUTUBE_ID.fullmatch(video_id) else None


# Who said each listed passage (#2450): the same self-introduction attribution the story maps' hover cards use (#1231).
_DC_PASSAGE_SPEAKER_SQL = f"""
    SELECT s.data_center_meeting_mention_id AS passage_id, s.speaker_kind, s.speaker_display_name, s.speaker_role,
           s.meeting_passage_speaker_id, s.meeting_speaker_intro_id
    FROM meeting_passage_speaker s
    WHERE s.data_center_meeting_mention_id = ANY($1::text[])
      AND s.speaker_kind IS DISTINCT FROM 'suppressed'
      AND (s.speaker_display_name IS NOT NULL OR s.speaker_role IS NOT NULL)
      {TIER_FILTER}
"""
_TOPIC_PASSAGE_SPEAKER_SQL = f"""
    SELECT s.topic_transcript_link_id AS passage_id, s.speaker_kind, s.speaker_display_name, s.speaker_role,
           s.meeting_passage_speaker_id, s.meeting_speaker_intro_id
    FROM meeting_passage_speaker s
    WHERE s.topic_transcript_link_id = ANY($1::text[])
      AND s.speaker_kind IS DISTINCT FROM 'suppressed'
      AND (s.speaker_display_name IS NOT NULL OR s.speaker_role IS NOT NULL)
      {TIER_FILTER}
"""


async def place_meeting_speakers(conn: Any, rows: List[Any], is_dc: bool) -> dict[str, dict[str, Any]]:
    """passage_id -> its meeting_passage_speaker row, where the record names one. A serving copy without the table
    (or a column) gives no speakers, and the meetings are still served."""
    ids = [str(r["passage_id"]) for r in rows if r.get("passage_id")]
    if not ids:
        return {}
    try:
        found = await fetch_tier_aware(
            conn, _DC_PASSAGE_SPEAKER_SQL if is_dc else _TOPIC_PASSAGE_SPEAKER_SQL, ids, what="topic meetings by place"
        )
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("topic meetings by place: meeting_passage_speaker unavailable ({}); speakers null", e)
        return {}
    kept = await without_hidden_speakers(conn, found)
    return {str(r["passage_id"]): r for r in kept}


def shape_place_meeting(
    r: Any, meeting_urls: dict[str, str], speaker: Optional[Any] = None, recordings: Optional[dict[str, str]] = None
) -> TopicPlaceMeeting:
    video_id = str(r["video_id"])
    page = meeting_urls.get(video_id)
    secs = r.get("start_seconds")
    if page:
        url: Optional[str] = f"{page}?t={int(secs)}" if secs is not None else page
    else:
        url = r.get("video_url")
        if url and secs is not None and "youtu" in url:
            url = f"{url}{'&' if '?' in url else '?'}t={int(secs)}s"
    date_ = r.get("meeting_date")
    # A resident's name is cut to "First L." here whatever the table holds; officials keep name and role (#1231).
    name, role = speaker_fields(speaker)
    return TopicPlaceMeeting(
        meeting_id=video_id,
        jurisdiction_id=r.get("jurisdiction_id"),
        jurisdiction_name=r.get("jurisdiction_name"),
        meeting_date=date_.isoformat() if hasattr(date_, "isoformat") else (str(date_) if date_ else None),
        meeting_title=r.get("meeting_title"),
        url=url,
        snippet=(r.get("evidence") or None),
        youtube_id=youtube_id_from_url(r.get("video_url"), video_id) or (recordings or {}).get(video_id),
        start_seconds=int(secs) if secs is not None else None,
        speaker_label=name,
        speaker_role=role,
    )


_TOPIC_PLACE_DOCUMENTS_SQL = """
    WITH hits AS (
        SELECT td.event_meeting_document_id, td.jurisdiction_id, j.name AS jurisdiction_name,
               coalesce(j.jurisdiction_type, d.jurisdiction_type) AS jurisdiction_type,
               td.document_date AS meeting_date, td.document_type, td.document_url,
               d.meeting_title, td.evidence_passage AS evidence
        FROM topic_document_link td
        LEFT JOIN event_meeting_document d ON d.event_meeting_document_id = td.event_meeting_document_id
        LEFT JOIN jurisdictions j ON j.jurisdiction_id = td.jurisdiction_id
        WHERE td.topic_id = $1 AND td.state_code = $2 AND td.jurisdiction_id = ANY($3::text[])
          AND """ + not_student_event("d", "meeting_title") + """
          AND """ + safe_sql("d.meeting_title", "td.evidence_passage") + """
    )
    SELECT h.*, count(*) OVER ()::int AS total_documents
    FROM hits h
    ORDER BY h.meeting_date DESC NULLS LAST,
             CASE h.document_type WHEN 'minutes' THEN 1 WHEN 'agenda' THEN 2 ELSE 3 END,
             h.event_meeting_document_id
    LIMIT $4
"""


def shape_place_document(r: Any) -> TopicPlaceMeeting:
    date_ = r.get("meeting_date")
    return TopicPlaceMeeting(
        meeting_id=f"doc:{r['event_meeting_document_id']}",
        kind="document",
        document_type=r.get("document_type"),
        jurisdiction_id=r.get("jurisdiction_id"),
        jurisdiction_name=r.get("jurisdiction_name"),
        jurisdiction_type=r.get("jurisdiction_type"),
        meeting_date=date_.isoformat() if hasattr(date_, "isoformat") else (str(date_) if date_ else None),
        meeting_title=r.get("meeting_title"),
        url=r.get("document_url"),
        snippet=(r.get("evidence") or None),
        youtube_id=None,
        start_seconds=None,
        speaker_label=None,
        speaker_role=None,
    )


def _place_item_sort_key(item: TopicPlaceMeeting) -> tuple[int, int, int, int, int, str]:
    kind_rank = 0 if item.kind == "meeting" else (1 if item.document_type == "minutes" else (2 if item.document_type == "agenda" else 3))
    # Sort dated items newest first, undated last; within a date prefer recordings, then minutes, then agendas.
    if item.meeting_date:
        try:
            d = date.fromisoformat(item.meeting_date[:10])
            return (0, -d.year, -d.month, -d.day, kind_rank, item.meeting_id)
        except ValueError:
            pass
    return (1, 0, 0, 0, kind_rank, item.meeting_id)


@router.get("/{topic}/meetings-by-place", response_model=TopicPlaceMeetings)
async def topic_meetings_by_place(
    topic: str = Path(..., description="'data-centers' or a curated topic id."),
    state: str = Query(..., min_length=2, max_length=2, description="2-letter state code."),
    jurisdiction_ids: str = Query(..., description=f"Comma-separated jurisdiction_ids (the map's by_place rows); at most {MAX_PLACE_IDS} are read."),
    limit: int = Query(20, ge=1, le=50, description="Newest meetings to return (1..50)."),
    include_documents: bool = Query(
        False,
        description="When true, also include curated-topic meeting minutes and agendas from topic_document_link (#4636; curated topics only, ignored for data-centers).",
    ),
) -> TopicPlaceMeetings:
    """A topic's meetings in the given governments, newest first, one row per meeting with its verbatim matched passage
    (#1894). The story map already knows which governments are in a clicked county, so no county lookup happens here.
    Data centers read ``data_center_meeting_mention``; a curated topic reads ``topic_transcript_link`` (and, when
    ``include_documents=true``, ``topic_document_link`` for minutes and agendas, #4636)."""
    state_code = state.strip().upper()
    ids = list(dict.fromkeys(i.strip() for i in jurisdiction_ids.split(",") if i.strip()))[:MAX_PLACE_IDS]
    key = topic.strip().lower()
    is_dc = key in DATA_CENTER_TOPIC_KEYS
    if not is_dc and not key.isdigit():
        raise HTTPException(status_code=404, detail="Unknown topic.")
    with tracer.start_as_current_span("topic-meetings-by-place") as span:
        span.set_attribute("topics.topic", key)
        span.set_attribute("topics.state", state_code)
        span.set_attribute("topics.place_ids", len(ids))
        span.set_attribute("topics.include_documents", include_documents)
        if not ids:
            return TopicPlaceMeetings(topic=key, state_code=state_code, available=True)
        doc_rows: List[Any] = []
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                try:
                    if is_dc:
                        rows = await conn.fetch(_DC_PLACE_MEETINGS_SQL, state_code, ids, limit)
                    else:
                        try:
                            rows = await conn.fetch(_TOPIC_PLACE_MEETINGS_SQL, int(key), state_code, ids, limit)
                        except asyncpg.exceptions.UndefinedTableError as e:
                            logger.warning("topic meetings by place: meeting_video_jurisdiction missing, name match ({})", e)
                            rows = await conn.fetch(_TOPIC_PLACE_MEETINGS_NAME_SQL, int(key), state_code, ids, limit)
                except asyncpg.exceptions.UndefinedTableError as e:
                    logger.warning("topic meetings by place: source mart unavailable ({})", e)
                    return TopicPlaceMeetings(topic=key, state_code=state_code, available=False)
                if include_documents and not is_dc:
                    try:
                        doc_rows = await conn.fetch(_TOPIC_PLACE_DOCUMENTS_SQL, int(key), state_code, ids, limit)
                    except asyncpg.exceptions.UndefinedTableError as e:
                        logger.warning("topic meetings by place: topic_document_link unavailable ({}); skipping documents", e)
                        doc_rows = []
                urls = await said_meeting_urls(conn, [str(r["video_id"]) for r in rows])
                speakers = await place_meeting_speakers(conn, rows, is_dc)
                recordings = await openpublica_recordings(conn, [str(r["video_id"]) for r in rows])
        except Exception as exc:  # noqa: BLE001
            logger.exception("topic meetings by place failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Meetings for this place are unavailable right now.") from exc
        meeting_total = int(rows[0]["total_meetings"]) if rows else 0
        doc_total = int(doc_rows[0]["total_documents"]) if doc_rows else 0
        # #5306 / #5252: defense-in-depth content safety filter (AGENTS.md, "Content safety") in addition to SQL
        # safe_sql(). SQL is the authoritative count source; warn if Python ever drops rows SQL let through.
        meeting_items = [
            shape_place_meeting(r, urls, speakers.get(str(r.get("passage_id"))), recordings)
            for r in rows
        ]
        safe_meetings = [m for m in meeting_items if not is_unsafe(m.snippet, m.meeting_title)]
        dropped_meetings = len(meeting_items) - len(safe_meetings)
        doc_items = [shape_place_document(r) for r in doc_rows] if doc_rows else []
        safe_docs = [d for d in doc_items if not is_unsafe(d.snippet, d.meeting_title)]
        dropped_docs = len(doc_items) - len(safe_docs)
        if dropped_meetings or dropped_docs:
            logger.warning(
                "topic meetings by place: Python content safety dropped {} meeting(s) and {} document(s) "
                "after SQL safe_sql() (topic={}, state={})",
                dropped_meetings,
                dropped_docs,
                key,
                state_code,
            )
        meeting_total = max(0, meeting_total - dropped_meetings)
        doc_total = max(0, doc_total - dropped_docs)
        total = meeting_total + doc_total
        items = safe_meetings
        if safe_docs:
            items.extend(safe_docs)
            items.sort(key=_place_item_sort_key)
            items = items[:limit]
        span.set_attribute("topics.meetings_total", total)
        return await redact_response(
            TopicPlaceMeetings(
                topic=key, state_code=state_code, available=True, total=total, document_total=doc_total, items=items,
            ),
            SNIPPET_FIELDS | {"snippet", "meeting_title"},
            state_code=state_code,
        )
