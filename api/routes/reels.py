"""Ready-to-play clips for the Reels page (#5432, #5580).

``GET /api/reels/{reel_id}`` is one clip of that list (#5998).

``GET /api/reels?kinds=&topic=&place=&theme=&state=&meeting=&q=&block=&block_group=&tract=&fallback=&limit=&offset=``

Reads ``public.reel`` (one row per playable YouTube clip, or video file of Open Publica or a city's meeting portal), ``public.reel_topic`` with ``public.civicsearch_topic`` for each
clip's topics, and ``public.meeting_place_tract`` when a Census block (15 digits), block group (12 digits), or tract (11
digits) is asked. All are dbt models: nothing is derived here. ``kinds`` chooses the clips (#5698): ``decision``, the
default, is a decision on record; ``topic`` is the minute of a recording where a topic is said most. A topic clip is not a
decision: it has no decision id, outcome, vote, theme or summary, its headline is the topic's own name, and it may have no
meeting page. ``side`` is one side's full statement on a decision, and ``pair`` finds the other (#6095). Census areas and themes are read from decisions, so they leave decision clips only. Private-home rows are
always excluded from playable clips (``NOT mpt.is_private_home``), and GEOIDs are never logged or attached to trace spans.
Listings that hold unsafe words are left out of the items and the total (``api.content_safety``), and headlines pass through
name redaction (#1468). ``q`` is matched after that, on the words we serve (#5589, ``api/reel_search.py``). ``summary`` is
the decision's sentence as its own page serves it (#5590).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Sequence
from datetime import date
from typing import Annotated, Any, Literal, get_args

import asyncpg
from fastapi import APIRouter, HTTPException, Query, Response
from fastapi import Path as PathParam
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field, StringConstraints

from api.content_safety import is_unsafe, safe_sql
from api.privacy_redaction import SNIPPET_FIELDS, WithDecisionSentence, redact_response
from api.reel_search import search_clips, search_words
from api.routes.search_postgres import get_db_pool
from api.routes.topics import _DETAIL_SQL

router = APIRouter(prefix="/reels", tags=["reels"])
#: One clip by its id (#5998). The apps add it after every other reels router: it would read "overview" as an id.
clip_router = APIRouter(prefix="/reels", tags=["reels"])
tracer = trace.get_tracer(__name__)

ReelKind = Literal["decision", "topic", "viral", "side"]
REEL_KINDS: tuple[ReelKind, ...] = get_args(ReelKind)
ReelPlayer = Literal["youtube", "file", "vimeo"]
ReelSide = Literal["for", "against"]
VIRAL_CATEGORY_SLUGS: frozenset[str] = frozenset({
    "challenging_officials",
    "development_projects",
    "humor_unusual",
    "taxes_spending_salaries",
    "meeting_confrontations",
})
KindsParam = Annotated[str, Query(description="Which clips: a comma list of decision, topic, viral, and side.")]
#: More places than a reader follows; a list this long still fits a web address.
MOST_PLACES = 50
PlacesParam = Annotated[
    list[Annotated[str, StringConstraints(min_length=1, max_length=120)]] | None,
    Query(
        max_length=MOST_PLACES,
        description="Optional jurisdiction_id of a place, e.g. mobile_0150000. Repeat it for the clips of any of several places.",
    ),
]

GeoScope = Literal["block", "block_group", "tract", "place"]
_CensusScope = Literal["block", "block_group", "tract"]
_GEO_COLUMNS: dict[_CensusScope, str] = {
    "block": "block_geoid",
    "block_group": "block_group_geoid",
    "tract": "tract_geoid",
}

# ``clip_start_seconds`` came with #5591, ``discussion_end_seconds`` with #5949, and viral metadata with #5959, the side columns with #6095.
# Read through the row's JSON they are null, not an error, where the table was built before.
_COLUMNS = """c.reel_id, c.kind, c.event_decision_id, c.event_meeting_id, c.video_id,
    to_jsonb(c) ->> 'player' AS player, to_jsonb(c) ->> 'media_url' AS media_url,
    to_jsonb(c) ->> 'media_offset_seconds' AS media_offset_seconds,
    c.window_start_seconds,
    c.clip_end_seconds, to_jsonb(c) ->> 'clip_start_seconds' AS clip_start_seconds,
    to_jsonb(c) ->> 'discussion_end_seconds' AS discussion_end_seconds,
    to_jsonb(c) ->> 'viral_category' AS viral_category,
    to_jsonb(c) ->> 'viral_view_count' AS viral_view_count,
    to_jsonb(c) ->> 'viral_source_url' AS viral_source_url,
    to_jsonb(c) ->> 'viral_checked_date' AS viral_checked_date,
    to_jsonb(c) ->> 'pair_id' AS pair_id, to_jsonb(c) ->> 'side' AS side,
    to_jsonb(c) ->> 'side_label' AS side_label, to_jsonb(c) ->> 'decided_date' AS decided_date,
    c.headline, c.jurisdiction_id, c.jurisdiction_name, c.state_code, c.state, c.body_name, c.meeting_date,
    c.outcome, c.vote_yes, c.vote_no, c.topic_mentions, c.matched_phrases,
    (SELECT json_agg(json_build_object('slug', ct.query_id, 'name', ct.name) ORDER BY ct.name)
     FROM reel_topic rt JOIN civicsearch_topic ct ON ct.topic_id = rt.topic_id WHERE rt.reel_id = c.reel_id) AS topics,
    ed.decision_statement AS decision_statement, ed.primary_theme AS primary_theme"""
_DECISION_LATERAL = """ LEFT JOIN LATERAL (
        SELECT e.decision_statement, e.primary_theme FROM event_decision e
        WHERE c.event_decision_id IS NOT NULL AND e.event_decision_id = c.event_decision_id
        ORDER BY e.extracted_at DESC LIMIT 1
    ) ed ON true"""
_SAFE = safe_sql("c.headline", "c.body_name", "c.jurisdiction_name", "c.outcome")
# Every meeting's first clip, newest meeting first, then every meeting's second clip, and so on.
_ALL_ORDER = "c.meeting_clip_number, c.meeting_date DESC NULLS LAST, c.reel_id"
# The same with topic clips in the list: every decision first, so Reels opens on something a town decided (#5761).
_DECISIONS_FIRST_ORDER = f"(c.kind <> 'decision'), {_ALL_ORDER}"
# Within viral clips alone: highest reported view count first, then newest meeting (#5959).
_VIRAL_ORDER = "COALESCE((to_jsonb(c) ->> 'viral_view_count')::bigint, 0) DESC, c.meeting_date DESC NULLS LAST, c.reel_id"
# Within one topic, place, theme, or Census area: the newest meetings' clips.
_FILTERED_ORDER = "c.meeting_date DESC NULLS LAST, c.meeting_clip_number, c.reel_id"
# Within one meeting: as it happened, like the Topic map's timeline.
_MEETING_ORDER = "c.window_start_seconds, c.reel_id"
#: The decision's own theme, from its latest reading. The Topic map counts themes with the same join, so the counts match.
#: An inner join: a topic clip has no decision, so a theme leaves decision clips only.
THEME_JOIN = """ JOIN LATERAL (
        SELECT e.primary_theme FROM event_decision e
        WHERE c.event_decision_id IS NOT NULL AND e.event_decision_id = c.event_decision_id
        ORDER BY e.extracted_at DESC LIMIT 1
    ) d ON true"""


# A topic clip holds only our topic names and where it is from, none of it changed by the name filter, so the database can drop
# those a search can't find: a word that is nowhere in them. ``search_clips`` still decides, with its own word rule.
# ``_queries`` unrolls one bound ``ILIKE`` condition per word so Postgres hashes ``reel_topic`` once per word instead of
# running a correlated subquery per row.


def area_key(level: str, code: str) -> str:
    """``reel_area.area_key``, as the dbt macro ``reel_area_key`` makes it. An index value, not a secret."""
    return hashlib.md5(f"{level}:{code}".encode(), usedforsecurity=False).hexdigest()


def _queries(
    topic_id: int | None,
    place: str | Sequence[str] | None,
    theme: str | None = None,
    geo_scope: _CensusScope | None = None,
    geo_id: str | None = None,
    *,
    state: str | None = None,
    meeting: int | None = None,
    newest: bool = False,
    kinds: Sequence[ReelKind] = ("decision",),
    words: Sequence[str] = (),
    since: date | None = None,
    area: tuple[str, str] | None = None,
    viral_category: str | None = None,
    pair: str | None = None,
) -> tuple[str, str, list[Any]]:
    """(count SQL, items SQL, filter parameters). The items SQL takes LIMIT and OFFSET after the filter parameters.
    ``newest`` asks for the newest meetings first with no filter, as a search does. ``words`` are the search's: they only narrow
    the topic clips to read. ``since`` keeps meetings on or after that date; a clip with no meeting date is left out then.
    ``area`` is a level and the area's code (``reel_area``, #5841).

    Only fixed text goes into the SQL; the reader's values are bound parameters.
    """
    source, where, params = "reel c", [_SAFE], []
    if topic_id is not None:
        params.append(topic_id)
        source += " JOIN reel_topic t ON t.reel_id = c.reel_id"
        where.append(f"t.topic_id = ${len(params)}::int")
    if isinstance(place, str):
        params.append(place)
        where.append(f"c.jurisdiction_id = ${len(params)}::text")
    elif place is not None:
        params.append(list(place))
        where.append(f"c.jurisdiction_id = ANY(${len(params)}::text[])")
    if theme is not None:
        params.append(theme)
        source += THEME_JOIN
        where.append(f"d.primary_theme = ${len(params)}::text")
    if state is not None:
        params.append(state)
        where.append(f"c.state_code = ${len(params)}::text")
    if meeting is not None:
        params.append(meeting)
        where.append(f"c.event_meeting_id = ${len(params)}::int")
    if since is not None:
        params.append(since)
        where.append(f"c.meeting_date >= ${len(params)}::date")
    if geo_scope is not None and geo_id is not None:
        col = _GEO_COLUMNS[geo_scope]
        params.append(geo_id)
        where.append(
            "EXISTS (SELECT 1 FROM meeting_place_tract mpt "
            f"WHERE mpt.event_decision_id = c.event_decision_id AND NOT mpt.is_private_home AND mpt.{col} = ${len(params)}::text)"
        )
    if area is not None:
        params += [area[0], area_key(*area)]
        where.append(
            "EXISTS (SELECT 1 FROM reel_area a WHERE a.reel_id = c.reel_id "
            f"AND a.level = ${len(params) - 1}::text AND a.area_key = ${len(params)}::text)"
        )
    if viral_category is not None:
        params.append(viral_category)
        where.append(f"c.viral_category = ${len(params)}::text")
    if pair is not None:
        params.append(pair)
        where.append(f"c.kind = 'side' AND to_jsonb(c) ->> 'pair_id' = ${len(params)}::text")
    # ``kinds`` is bound last and is not a choice of the reader's for the order: with no other filter it stays the default one.
    filtered = bool(params) or newest
    params.append(list(kinds))
    where.append(f"c.kind = ANY(${len(params)}::text[])")
    word_params: list[tuple[str, int]] = []
    if words and "topic" in kinds:
        for w in words:
            params.append(f"%{w}%")
            p = len(params)
            word_params.append((w, p))
            where.append(
                f"(c.kind <> 'topic' OR concat_ws(' ', c.headline, c.jurisdiction_name, c.body_name, c.state, c.state_code) ILIKE ${p}::text"
                f" OR c.reel_id IN (SELECT x.reel_id FROM reel_topic x JOIN civicsearch_topic ct ON ct.topic_id = x.topic_id WHERE ct.name ILIKE ${p}::text))"
            )
    body = f"FROM {source} WHERE {' AND '.join(where)}"
    order = (
        _MEETING_ORDER
        if meeting is not None
        else _VIRAL_ORDER
        if tuple(kinds) == ("viral",)
        else _FILTERED_ORDER
        if filtered
        else _DECISIONS_FIRST_ORDER
        if "topic" in kinds
        else _ALL_ORDER
    )
    page = f"LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}"
    if words:
        # Narrow decision rows in SQL for 2+ letter words using the already-bound params (1-letter words can match initials after redaction).
        dec_filter = "".join(
            f"\n  AND (c.kind = 'topic' OR concat_ws(' ', c.headline, dec.decision_statement, c.jurisdiction_name, c.body_name, c.state, c.state_code, ta.topics::text) ILIKE ${p}::text)"
            for w, p in word_params
            if len(w) >= 2
        )
        items_sql = f"""WITH cand AS MATERIALIZED (
    SELECT c.reel_id {body}
),
dec AS (
    SELECT DISTINCT ON (event_decision_id) event_decision_id, decision_statement, primary_theme
    FROM event_decision
    WHERE event_decision_id IN (SELECT r.event_decision_id FROM reel r JOIN cand ON cand.reel_id = r.reel_id WHERE r.event_decision_id IS NOT NULL)
    ORDER BY event_decision_id, extracted_at DESC
),
topics_agg AS (
    SELECT rt.reel_id, json_agg(json_build_object('slug', ct.query_id, 'name', ct.name) ORDER BY ct.name) AS topics
    FROM reel_topic rt
    JOIN civicsearch_topic ct ON ct.topic_id = rt.topic_id
    WHERE rt.reel_id IN (SELECT reel_id FROM cand)
    GROUP BY rt.reel_id
)
SELECT c.reel_id, c.kind, c.event_decision_id, c.event_meeting_id, c.video_id,
    cj.j ->> 'player' AS player, cj.j ->> 'media_url' AS media_url,
    cj.j ->> 'media_offset_seconds' AS media_offset_seconds,
    c.window_start_seconds,
    c.clip_end_seconds, cj.j ->> 'clip_start_seconds' AS clip_start_seconds,
    cj.j ->> 'discussion_end_seconds' AS discussion_end_seconds,
    cj.j ->> 'viral_category' AS viral_category,
    cj.j ->> 'viral_view_count' AS viral_view_count,
    cj.j ->> 'viral_source_url' AS viral_source_url,
    cj.j ->> 'viral_checked_date' AS viral_checked_date,
    cj.j ->> 'pair_id' AS pair_id, cj.j ->> 'side' AS side,
    cj.j ->> 'side_label' AS side_label, cj.j ->> 'decided_date' AS decided_date,
    c.headline, c.jurisdiction_id, c.jurisdiction_name, c.state_code, c.state, c.body_name, c.meeting_date,
    c.outcome, c.vote_yes, c.vote_no, c.topic_mentions, c.matched_phrases,
    ta.topics, dec.decision_statement, dec.primary_theme
FROM reel c
JOIN cand ON cand.reel_id = c.reel_id
CROSS JOIN LATERAL (SELECT to_jsonb(c) AS j) cj
LEFT JOIN topics_agg ta ON ta.reel_id = c.reel_id
LEFT JOIN dec ON dec.event_decision_id = c.event_decision_id
WHERE true{dec_filter}
ORDER BY {order} {page}"""
        return f"SELECT count(*) {body}", items_sql, params
    return f"SELECT count(*) {body}", f"SELECT {_COLUMNS} FROM {source}{_DECISION_LATERAL} WHERE {' AND '.join(where)} ORDER BY {order} {page}", params


def one_or_all(places: Sequence[str] | None) -> str | Sequence[str] | None:
    """A lone place as itself, so its query stays the one its index and plan are made for."""
    return places[0] if places and len(places) == 1 else places or None


def _geo_steps(
    block: str | None,
    block_group: str | None,
    tract: str | None,
    place: str | Sequence[str] | None,
    fallback: bool,
) -> list[tuple[GeoScope | None, _CensusScope | None, str | None, str | Sequence[str] | None]]:
    """Ordered ``(label, census_scope, geoid, place_filter)`` steps to try for a request."""
    if block is not None:
        if not fallback:
            return [("block", "block", block, place)]
        steps: list[tuple[GeoScope | None, _CensusScope | None, str | None, str | Sequence[str] | None]] = [
            ("block", "block", block, None),
            ("block_group", "block_group", block[:12], None),
            ("tract", "tract", block[:11], None),
        ]
        if place is not None:
            steps.append(("place", None, None, place))
        return steps
    if block_group is not None:
        if not fallback:
            return [("block_group", "block_group", block_group, place)]
        steps = [
            ("block_group", "block_group", block_group, None),
            ("tract", "tract", block_group[:11], None),
        ]
        if place is not None:
            steps.append(("place", None, None, place))
        return steps
    if tract is not None:
        if not fallback:
            return [("tract", "tract", tract, place)]
        steps = [("tract", "tract", tract, None)]
        if place is not None:
            steps.append(("place", None, None, place))
        return steps
    return [(None, None, None, place)]


class ReelTopic(BaseModel):
    #: ``civicsearch_topic.query_id``, as the ``topic`` filter takes it.
    slug: str
    name: str


class ReelClip(WithDecisionSentence):
    #: The clip's own id. A decision clip's is its ``event_decision_id``, so saved clips and old links still work.
    reel_id: str
    #: ``decision``: a decision on record. ``topic``: the minute of a recording where a topic is said most. ``side``: one side's
    #: full statement on a decision (#6095).
    kind: ReelKind
    #: Null on a topic clip.
    event_decision_id: str | None
    #: Null when the recording has no meeting page.
    event_meeting_id: int | None
    video_id: str
    #: ``youtube`` (YouTube embed), ``file`` (HTML5 video for Open Publica MP4s, #5702, and a meeting portal's own, #5988), or ``vimeo`` (Vimeo embed, #5959).
    player: ReelPlayer = "youtube"
    #: Direct http(s) video URL for ``file`` or ``vimeo`` clips; null for ``youtube`` clips.
    media_url: str | None = None
    #: Seconds to add to this clip's times to get the same moment in ``media_url``: a copy of a YouTube recording can start
    #: at another second (#6010). Null for every other clip.
    media_offset_seconds: float | None = None
    #: For a recording on a city's own meeting portal: its meeting page's id, ``GET /api/meetings/platform/{id}`` (#5988).
    platform_meeting_id: str | None = None
    #: Where the page starts playing: ``reel.clip_start_seconds``, or the window's start when that is missing.
    start_seconds: float
    #: Where the clip's own minute ends: at most 60 seconds after ``start_seconds``.
    end_seconds: float
    #: How far the page may play on to hear the discussion out (#5949). Never before ``end_seconds``, into a moment that may
    #: show a young person, or past the meeting's next clip. Null on a topic clip, and when the end isn't known.
    discussion_end_seconds: float | None = None
    #: The decision's headline, or the topic's own name on a topic clip.
    headline: str
    jurisdiction_id: str | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    state: str | None = None
    body_name: str | None = None
    # Bare ISO date string (YYYY-MM-DD) or None.
    meeting_date: str | None = None
    #: The record's own word for what was decided ("Approved", "Tabled"); null when the record has none.
    outcome: str | None = None
    #: Null when the record has no count; never 0 in its place.
    vote_yes: int | None = None
    vote_no: int | None = None
    #: The decision's own theme, as ``theme`` filters by it; null when the reading gave none.
    theme: str | None = None
    #: The AI's sentence on what was decided, word for word as ``GET /api/decision/{id}`` serves it; null when it has unsafe
    #: words. ``add_summary`` sets it.
    summary: str | None = None
    #: With ``q``: the headline or the decision's sentence that has the words, ``<mark>`` around them. Null without ``q``, and
    #: when only the place, the body, the state or a topic's name has them.
    matched_text: str | None = None
    #: The clip's topics, by name.
    topics: list[ReelTopic] = Field(default_factory=list)
    #: How often the topic is said in the clip; null on a decision clip.
    topic_mentions: int | None = None
    #: Our phrases for the topic that are said in the clip; empty on a decision clip.
    matched_phrases: list[str] = Field(default_factory=list)
    #: Discovery category slug for ``viral`` clips (#5959); null on decision and topic clips.
    viral_category: str | None = None
    #: Reported view count on the linked viral post when verified (#5959).
    viral_view_count: int | None = None
    #: URL of the viral post or coverage backing ``viral_view_count`` (#5959).
    viral_source_url: str | None = None
    #: Bare ISO date string (YYYY-MM-DD) when the view count and segment were checked (#5959).
    viral_checked_date: str | None = None
    #: The two sides of one decision share it, as the ``pair`` filter takes it; null unless ``kind`` is ``side`` (#6095).
    pair_id: str | None = None
    side: ReelSide | None = None
    #: The side in plain words: "Against the cameras".
    side_label: str | None = None
    #: The day it was decided, YYYY-MM-DD, on a ``side`` clip; null when we found no vote.
    decided_date: str | None = None


class ReelList(BaseModel):
    items: list[ReelClip]
    #: Clips matching the same filters as ``items``.
    total: int
    #: The earliest meeting among all the clips ``total`` counts, YYYY-MM-DD: on a place's first page only, null otherwise.
    first_meeting_date: str | None = None
    #: The kinds of clip asked: ``decision`` unless ``kinds`` said otherwise.
    kinds: list[ReelKind]
    #: The slug the ``topic`` filter resolved to; null when no topic was asked.
    topic: str | None = None
    #: The ``place`` filter as asked; null when no place, or more than one, was asked.
    place: str | None = None
    #: The ``theme``, ``state``, ``meeting`` and ``q`` filters as asked; null when not asked.
    theme: str | None = None
    state: str | None = None
    meeting: int | None = None
    q: str | None = None
    #: The geographic level that matched when a Census filter was asked (``block``, ``block_group``, ``tract``, or ``place``).
    matched_scope: GeoScope | None = None
    limit: int
    offset: int


def parse_kinds(kinds: str) -> list[ReelKind]:
    """The ``kinds`` parameter, each kind once and in one order. Anything else, and nothing at all, is 422."""
    asked = {k.strip() for k in kinds.split(",")}
    if not asked <= set(REEL_KINDS):
        raise HTTPException(status_code=422, detail="kinds is a comma list of decision, topic, viral, and side.")
    return [k for k in REEL_KINDS if k in asked]


#: ``<platform>:<meeting_uid>``: a recording read from a city's own meeting portal.
_PORTAL_VIDEO_ID = re.compile(r"(?!openpublica:|ia:)([a-z_]+):(.+)")


def platform_meeting_id(video_id: str) -> str | None:
    """The id of a portal recording's meeting page, made as ``stg_bronze_platform_meeting`` makes it. Null for any other."""
    m = _PORTAL_VIDEO_ID.fullmatch(video_id)
    return hashlib.md5(f"{m[1]}|{m[2]}".encode(), usedforsecurity=False).hexdigest() if m else None


def _clip(r) -> ReelClip:
    raw_player = r.get("player")
    player: ReelPlayer = "file" if raw_player == "file" else "vimeo" if raw_player == "vimeo" else "youtube"
    raw_views = r.get("viral_view_count")
    viral_view_count = int(raw_views) if raw_views not in (None, "") else None
    raw_checked = r.get("viral_checked_date")
    viral_checked_date = (
        raw_checked.isoformat() if hasattr(raw_checked, "isoformat") else (str(raw_checked)[:10] if raw_checked else None)
    )
    return ReelClip(
        reel_id=r["reel_id"],
        kind=r["kind"],
        event_decision_id=r["event_decision_id"],
        event_meeting_id=r["event_meeting_id"],
        video_id=r["video_id"],
        player=player,
        media_url=r.get("media_url") if player in ("file", "vimeo") else None,
        media_offset_seconds=(float(r.get("media_offset_seconds") or 0) or None) if player == "file" else None,
        platform_meeting_id=platform_meeting_id(r["video_id"]),
        start_seconds=float(r.get("clip_start_seconds") or r["window_start_seconds"]),
        end_seconds=float(r["clip_end_seconds"]),
        discussion_end_seconds=float(said) if (said := r.get("discussion_end_seconds")) is not None else None,
        headline=r["headline"],
        decision_statement=r["decision_statement"],
        jurisdiction_id=r["jurisdiction_id"],
        jurisdiction_name=r["jurisdiction_name"],
        state_code=r["state_code"],
        state=r["state"],
        body_name=r["body_name"],
        meeting_date=r["meeting_date"].isoformat() if r["meeting_date"] else None,
        outcome=r["outcome"],
        vote_yes=r["vote_yes"],
        vote_no=r["vote_no"],
        theme=r["primary_theme"],
        # asyncpg gives json as text; null when the clip has no topic.
        topics=json.loads(r["topics"] or "[]"),
        topic_mentions=r["topic_mentions"],
        matched_phrases=r["matched_phrases"] or [],
        viral_category=r.get("viral_category"),
        viral_view_count=viral_view_count,
        viral_source_url=r.get("viral_source_url"),
        viral_checked_date=viral_checked_date,
        pair_id=r.get("pair_id"),
        side=r.get("side"),
        side_label=r.get("side_label"),
        decided_date=r.get("decided_date"),
    )


#: Our own ids: a decision's id, or ``topic-`` or ``viral-`` and a key.
StillId = Annotated[str, PathParam(pattern=r"^[A-Za-z0-9_.:-]{1,160}$", description="A clip's reel_id.")]


@router.get(
    "/stills/{reel_id}.jpg",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}}}, 404: {"description": "We hold no picture of this clip."}},
)
async def reel_still(reel_id: StillId) -> Response:
    """The still frame of a clip on a city's own meeting portal (#6055). YouTube and archive.org serve their own."""
    pool = await get_db_pool()
    try:
        async with pool.acquire() as conn:
            jpeg = await conn.fetchval("SELECT jpeg FROM public.reel_still WHERE reel_id = $1", reel_id)
    except asyncpg.UndefinedTableError:  # a warehouse the table hasn't reached yet
        jpeg = None
    if not jpeg:
        raise HTTPException(status_code=404, detail="We hold no picture of this clip.")
    return Response(bytes(jpeg), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


def add_summary(clips: Sequence[ReelClip]) -> None:
    """Give each clip its sentence to serve (#5590), just before ``redact_response``, which cleans it. A sentence with unsafe
    words is left empty, and its clip still plays. Only for the clips of one answer: a search reads every clip."""
    for c in clips:
        c.summary = None if is_unsafe(c.decision_statement) else c.decision_statement


@router.get("", response_model=ReelList)
async def list_reels(
    response: Response,
    kinds: KindsParam = "decision",
    topic: str | None = Query(None, description="Optional topic slug (query_id) or numeric id."),
    place: PlacesParam = None,
    theme: str | None = Query(
        None, min_length=1, max_length=120, description="Optional theme, as GET /api/reels/overview lists it, e.g. Zoning and Land Use."
    ),
    state: str | None = Query(None, pattern="^[A-Z]{2}$", description="Optional state, two capital letters, e.g. AL."),
    meeting: int | None = Query(
        None, ge=1, le=2_147_483_647, description="Optional event_meeting_id: that meeting's clips, in the order they happened."
    ),
    since: date | None = Query(None, description="Optional first meeting date, YYYY-MM-DD: only meetings on or after it."),
    viral_category: str | None = Query(
        None,
        description="Optional viral discovery category slug (challenging_officials, development_projects, humor_unusual, taxes_spending_salaries, meeting_confrontations).",
    ),
    pair: str | None = Query(
        None, pattern=r"^[a-z0-9-]{1,80}$", description="Optional pair_id: the two sides of one decision, with kinds=side."
    ),
    q: str | None = Query(
        None,
        min_length=2,
        max_length=80,
        description="Optional words, all of which have to be in the clip's headline, decision sentence, place, body, state or topic names.",
    ),
    block: str | None = Query(
        None, pattern=r"^\d{15}$", description="Optional 15-digit 2020 Census block GEOID."
    ),
    block_group: str | None = Query(
        None, pattern=r"^\d{12}$", description="Optional 12-digit Census block group GEOID."
    ),
    tract: str | None = Query(
        None, pattern=r"^\d{11}$", description="Optional 11-digit Census tract GEOID."
    ),
    fallback: bool = Query(
        False,
        description="When true with block, block_group, or tract, widen through parent Census areas (and place, if given) if a narrower level has no clips.",
    ),
    limit: int = Query(12, ge=1, le=60, description="Page size (1..60)."),
    offset: int = Query(0, ge=0, description="Pagination offset."),
) -> ReelList:
    """Meeting clips that can be played now: decisions, and with ``kinds`` also the minutes where a topic is said most.
    Without a filter, one clip from each of the newest meetings comes first; with a topic, place, theme, state, date, words or
    Census area (or several), the newest meetings' clips; with a meeting, its clips in the order they happened. A filter or
    known topic with no clips is an empty list; an unknown topic is 404."""
    asked_kinds = parse_kinds(kinds)
    if viral_category is not None and viral_category not in VIRAL_CATEGORY_SLUGS:
        raise HTTPException(status_code=422, detail="Unknown viral_category.")
    # Never stored anywhere: a reader's Census area, their own list of places, or a free-text search (#5947).
    if len(place or []) > 1 or any(x is not None for x in (block, block_group, tract, q)):
        response.headers["Cache-Control"] = "no-store"
    geo_count = sum(x is not None for x in (block, block_group, tract))
    if geo_count > 1:
        raise HTTPException(status_code=422, detail="Pass at most one of block, block_group, or tract.")
    requested_scope: _CensusScope | None = (
        "block" if block is not None else "block_group" if block_group is not None else "tract" if tract is not None else None
    )
    steps = _geo_steps(block, block_group, tract, one_or_all(place), fallback)
    ref = (topic or "").strip()
    with tracer.start_as_current_span("reels-list") as span:
        span.set_attribute("reels.topic", ref)
        span.set_attribute("reels.kinds", ",".join(asked_kinds))
        # One place is a page's own. Several are a reader's own list: only how many (reader privacy).
        span.set_attribute("reels.place", place[0] if place and len(place) == 1 else "")
        span.set_attribute("reels.places", len(place or []))
        span.set_attribute("reels.theme", theme or "")
        span.set_attribute("reels.state", state or "")
        span.set_attribute("reels.meeting", meeting or 0)
        span.set_attribute("reels.since", since.isoformat() if since else "")
        # That there was a search, not its words. (The request's own span has the address, as for every search here.)
        span.set_attribute("reels.search", q is not None)
        # Never attach Census GEOIDs to spans or logs (reader privacy).
        span.set_attribute("reels.geo_scope", requested_scope or "")
        span.set_attribute("reels.fallback", fallback)
        span.set_attribute("reels.limit", limit)
        span.set_attribute("reels.offset", offset)
        slug: str | None = None
        topic_id: int | None = None
        total = 0
        rows: list = []
        first_date: date | None = None
        matched_scope: GeoScope | None = None
        try:
            pool = await get_db_pool()
            if ref:
                # The lookup GET /api/topics/{ref}/status uses: slug or id, a curated topic first (#4361).
                async with pool.acquire() as conn:
                    found = await conn.fetchrow(_DETAIL_SQL, ref)
                if found is None:
                    raise HTTPException(status_code=404, detail="Unknown topic.")
                slug, topic_id = found["query_id"], found["topic_id"]
            chosen: dict[str, Any] = {
                "state": state,
                "meeting": meeting,
                "newest": q is not None,
                "kinds": asked_kinds,
                "since": since,
                "viral_category": viral_category,
                "pair": pair,
            }
            # A search reads every clip the other filters leave, and pages and counts what matches.
            page = (limit, offset) if q is None else (None, 0)
            # No connection is held here: each read takes its own, and one that waits for a second while holding a first
            # can lock up the whole pool (#5947).
            with tracer.start_as_current_span("reels-list.query"):
                if len(steps) == 1:
                    label, census_scope, geoid, step_place = steps[0]
                    words = search_words(q) if q is not None else []
                    count_sql, items_sql, params = _queries(topic_id, step_place, theme, census_scope, geoid, words=words, **chosen)
                    want_first = place is not None and offset == 0 and q is None

                    async def _fetch_count() -> tuple[int, date | None]:
                        if q is not None:
                            return 0, None
                        async with pool.acquire() as conn:
                            if not want_first:
                                return int(await conn.fetchval(count_sql, *params) or 0), None
                            r = await conn.fetchrow(
                                count_sql.replace("count(*)", "count(*) AS total, min(c.meeting_date) AS first_date", 1), *params
                            )
                        t = int(r["total"] or 0) if r else 0
                        return t, (r["first_date"] if t > 0 else None)

                    async def _fetch_items() -> list:
                        async with pool.acquire() as conn:
                            return list(await conn.fetch(items_sql, *params, *page))

                    (total, first_date), rows = await asyncio.gather(_fetch_count(), _fetch_items())
                    if label is not None and (total > 0 or rows):
                        matched_scope = label
                else:
                    async with pool.acquire() as conn:
                        for label, census_scope, geoid, step_place in steps:
                            count_sql, items_sql, params = _queries(topic_id, step_place, theme, census_scope, geoid, **chosen)
                            step_total = int(await conn.fetchval(count_sql, *params) or 0)
                            if step_total > 0:
                                total = step_total
                                rows = await conn.fetch(items_sql, *params, *page)
                                matched_scope = label
                                break
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("reels list failed")
            span.record_exception(exc)
            # A failed query is not "no clips" (#816).
            raise HTTPException(status_code=503, detail="Clips are unavailable right now.") from exc

        # A second check in Python (AGENTS.md, "Content safety"). SQL is the count's source; say so if the two differ.
        safe = [r for r in rows if not is_unsafe(r["headline"], r["body_name"], r["jurisdiction_name"], r["outcome"])]
        dropped = len(rows) - len(safe)
        if dropped:
            logger.warning("reels: Python filter dropped {} row(s) after SQL safe_sql() (topic={})", dropped, slug)
        total = max(int(total or 0) - dropped, 0)
        items = [_clip(r) for r in safe]
        if q is not None:
            items, total = await search_clips(items, q, limit, offset)
        if total == 0:
            matched_scope = None
        span.set_attribute("reels.total", total)
        span.set_attribute("reels.matched_scope", matched_scope or "")
        add_summary(items)
        return await redact_response(
            ReelList(
                items=items,
                total=total,
                first_meeting_date=first_date.isoformat() if first_date else None,
                kinds=asked_kinds,
                topic=slug,
                place=place[0] if place and len(place) == 1 else None,
                theme=theme,
                state=state,
                meeting=meeting,
                q=q,
                matched_scope=matched_scope,
                limit=limit,
                offset=offset,
            ),
            SNIPPET_FIELDS | {"outcome"},
        )


@clip_router.get("/{reel_id}", response_model=ReelClip, responses={404: {"description": "We don't serve this clip."}})
async def get_reel(reel_id: StillId) -> ReelClip:
    """One clip by its id, as the list serves it, for an address that names it (#5998)."""
    with tracer.start_as_current_span("reels-one") as span:
        span.set_attribute("reels.reel_id", reel_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                row = await conn.fetchrow(
                    f"SELECT {_COLUMNS} FROM reel c{_DECISION_LATERAL} WHERE {_SAFE} AND c.reel_id = $1::text", reel_id
                )
        except Exception as exc:
            logger.exception("reels: one clip failed")
            span.record_exception(exc)
            # A failed query is not "we don't have it" (#816).
            raise HTTPException(status_code=503, detail="Clips are unavailable right now.") from exc
        if row is None or is_unsafe(row["headline"], row["body_name"], row["jurisdiction_name"], row["outcome"]):
            raise HTTPException(status_code=404, detail="We don't serve this clip.")
        clip = _clip(row)
        add_summary([clip])
        return await redact_response(clip, SNIPPET_FIELDS | {"outcome"})
