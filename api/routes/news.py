"""GET /api/news: the "In the news" block's stories (#1834).

Reads ``news_story`` (one row per news item and topic), which already holds only headlines that passed two gates in
SQL: Jev's screen says a local government body acted, and the headline contains a word of its topic. The third gate
runs here, when the stories are served: ``NameRedactor`` must find no private name in the headline (a name that
matches an official of the story's place is allowed). A headline that fails is dropped, never shown shortened, and
no person's name is stored from news. Headlines only: no article text is held or returned.
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterable
from datetime import datetime
from typing import Any

import asyncpg
from core_lib.privacy.news_gate import (
    headline_withheld,
    is_excluded_source,
    public_figures,
)
from core_lib.text import normalize_place_name, place_name_sql
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.place_scope import clean_place_id
from api.privacy_redaction import ensure_officials, officials_for, redact_text
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/api/news", tags=["news"])
tracer = trace.get_tracer(__name__)

# Candidates read before the name gate; the gate and the dedupe then trim to ``limit``.
CANDIDATE_CAP = 300
_MARK_TAG_RE = re.compile(r"</?mark>", re.IGNORECASE)


class NewsItem(BaseModel):
    news_story_id: str
    news_item_id: str | None = Field(None, description="The feed item; null for a story a person pasted (#3199).")
    topic_slug: str | None = Field(None, description="Curated topic slug matched by this story (#5009).")
    topic_confidence: float | None = Field(None, description="Jev confidence for the classified public-safety topic (#5009).")
    is_serious_public_safety_p: float | None = Field(None, description="Jev probability (0-1) that the item is a serious public-safety matter (#5009).")
    is_policy_or_budget_p: float | None = Field(None, description="Jev probability (0-1) that the item is about policy, budget, or staffing (#5009).")
    severity_score: float | None = Field(None, description="Jev 0-3 severity rubric score (#5009).")
    title: str
    title_marked: str = Field(..., description="The headline with the topic word in <mark>; render with highlightSnippet.")
    url: str = Field(..., description="The publisher's link, or a search for the headline when url_kind is 'search'.")
    url_kind: str = Field("article", description="'article' (the publisher's page) or 'search' (a search for the headline; not the article).")
    source: str | None = Field(None, description="Where the story came from: 'paste' (a person pasted it), 'place_pick' (a person added it to this place, #5796) or the feed's name.")
    publisher: str | None = None
    author: str | None = Field(None, description="Journalist byline when available (#4991).")
    story_at: datetime | None = None
    story_at_precision: str | None = Field(None, description="'exact', 'day' or 'about' (counted back from a relative age).")
    state_code: str | None = None
    county_name: str | None = Field(
        None,
        description="With include_county: the county's name when the story is about the place's county, else null (#5937).",
    )
    archive_url: str | None = Field(
        None,
        description=(
            "The Internet Archive's saved copy of the homepage that listed the story; set for a story from a place's "
            "own news site found there (source 'ia_local_news', #4916), else null. A story from the paper's own feed "
            "(source 'outlet_rss', #5673) has none."
        ),
    )


class NewsResponse(BaseModel):
    items: list[NewsItem]
    total: int = Field(..., description="Stories served in scope after the name gate (before the limit).")
    checked_through: datetime | None = Field(None, description="The newest story date held.")
    checked_at: datetime | None = Field(
        None,
        description=(
            "When the place's own local news sites were last read (#5673). Set only for a request by jurisdiction_id "
            "with no topic; null when unknown."
        ),
    )
    topic_tracked: bool | None = Field(
        None,
        description=(
            "Whether news is tagged for this topic at all (#2674): true when any story, in any place, carries the "
            "topic; false when none ever has, so 0 means 'not tracked yet', not 'no news'. Null when no topic was "
            "asked or the news mart is not published."
        ),
    )


#: Whether the topic has any story at all, anywhere (#2674). One indexed probe, not a count.
TOPIC_TRACKED_SQL = "SELECT EXISTS (SELECT 1 FROM news_story WHERE topic_slug = $1::text)"


#: When a place's local news sites were last read (``place_local_news_check``, #5673).
NEWS_CHECKED_SQL = "SELECT checked_at FROM place_local_news_check WHERE jurisdiction_id = $1::text"


#: The county a city or town is in (#5937): its own row in ``jurisdictions``. None for a county, which has its own news.
COUNTY_ID_SQL = """
    SELECT c.jurisdiction_id
    FROM jurisdiction_county jc
    JOIN jurisdictions c ON c.geoid = jc.county_geoid AND c.jurisdiction_type = 'county'
    WHERE jc.jurisdiction_id = $1::text AND c.jurisdiction_id <> $1::text
    LIMIT 1
"""


async def county_of_place(conn: Any, place_id: str) -> str | None:
    """The id of the county ``place_id`` is in, or None; the place's own stories still serve where the table isn't published."""
    try:
        return await conn.fetchval(COUNTY_ID_SQL, place_id)
    except asyncpg.exceptions.UndefinedTableError:
        return None


def mark_title(title: str, match_text: str | None) -> str:
    """``title`` with every occurrence of ``match_text`` (any case) wrapped in <mark>. Markup already in the title is
    dropped first. Nothing is HTML-escaped here: the client renders the segments React-escaped."""
    clean = _MARK_TAG_RE.sub("", title or "")
    words = (match_text or "").strip()
    if not words:
        return clean
    return re.sub(re.escape(words), lambda m: f"<mark>{m.group(0)}</mark>", clean, flags=re.IGNORECASE)


_SCHOOL_TOPIC_RE = re.compile(r"school|education|student", re.IGNORECASE)


_PLACE_NAMES_TTL_S = 3600.0
_place_names_cache: dict[str, tuple[float, frozenset[str]]] = {}


def place_names_for(state_code: str | None) -> frozenset[str]:
    """City and town names of a state (lower-case), as last loaded by ``ensure_place_names``; empty when not loaded."""
    if not state_code:
        return frozenset()
    return _place_names_cache.get(state_code.strip().upper(), (0.0, frozenset()))[1]


async def ensure_place_names(conn: Any, state_codes: Iterable[str | None]) -> None:
    """Load (hourly, one query for all missing states) the city and town names of public.jurisdictions (#3251) that the
    name gate uses for "Jackson council". On failure keep what we have: the gate then withholds, never excuses."""
    now = time.monotonic()
    want = sorted({str(c).strip().upper() for c in state_codes if c and str(c).strip()})
    stale = [c for c in want if c not in _place_names_cache or now - _place_names_cache[c][0] > _PLACE_NAMES_TTL_S]
    if not stale:
        return
    try:
        rows = await conn.fetch(
            "SELECT upper(state_code) AS state_code, lower(name) AS name FROM jurisdictions "
            "WHERE jurisdiction_type IN ('city', 'town') AND upper(state_code) = ANY($1::text[])",
            stale,
        )
    except Exception as exc:  # noqa: BLE001 - any failure leaves the gate stricter
        logger.warning("news: place names not loaded ({}); city names get no exception", exc)
        return
    by_state: dict[str, set[str]] = {c: set() for c in stale}
    for r in rows:
        by_state[r["state_code"]].add(r["name"])
    for c, names in by_state.items():
        _place_names_cache[c] = (now, frozenset(names))


def passes_name_gate(title: str, state_code: str | None, jurisdiction: str | None) -> bool:
    """Gate 3, second layer (the first is the ``news_gate`` macro in dbt): true when no rule fires. The rules are the
    mart's (incident words, a given name no official or public figure accounts for, initials, mostly capitals) plus the
    redactor's own check, with the officials of the story's place and state. Call ``ensure_officials()`` first; with no
    officials loaded every name fails. A bare surname with no other cue can pass."""
    if headline_withheld(
        title, officials_for(state_code, jurisdiction), public_figures(), state_code, place_names_for(state_code)
    ):
        return False
    return redact_text(title, state_code, jurisdiction) == title


#: Optional Jev public-safety rationale lookup (#5009); skipped gracefully if the staging view is absent.
JEV_RATIONALE_SQL = (
    "SELECT news_item_id, topic_confidence, is_serious_public_safety_p, is_policy_or_budget_p, severity_score "
    "FROM stg_jev__public_safety_news WHERE news_item_id = ANY($1::text[])"
)


async def fetch_jev_rationale(conn: Any, news_item_ids: Iterable[str | None]) -> dict[str, dict[str, Any]]:
    """Fetch optional Jev public-safety rationale signals for the returned feed items."""
    ids = sorted({nid for nid in news_item_ids if nid})
    if not ids:
        return {}
    try:
        rows = await conn.fetch(JEV_RATIONALE_SQL, ids)
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError):
        return {}
    return {r["news_item_id"]: dict(r) for r in rows}


def _headline_key(title: str | None) -> str:
    """A headline as compared for duplicates: its words only, in lower case."""
    return re.sub(r"\W+", " ", (title or "").lower()).strip()


def apply_gates(rows: Iterable[Any]) -> tuple[list[dict[str, Any]], int]:
    """Publisher gate, name gate and de-duplication over candidate rows (newest first). Returns (kept, withheld).
    Two rows with one headline (the same story under two URLs, or one story under two topics) keep the first."""
    kept: list[dict[str, Any]] = []
    seen: set[str] = set()
    withheld = 0
    for r in rows:
        key = _headline_key(r["title"])
        if not key or key in seen:
            continue
        if _SCHOOL_TOPIC_RE.search(r.get("topic_slug") or "") or not (r.get("url") or "").lower().startswith(("http://", "https://")):
            withheld += 1
            continue
        if is_excluded_source(r.get("url"), r.get("publisher")):  # a hate site or one side's own outlet (#5603)
            withheld += 1
            continue
        if not passes_name_gate(r["title"], r["state_code"], r.get("jurisdiction_name")):
            withheld += 1
            continue
        seen.add(key)
        kept.append(dict(r))
    return kept, withheld


def build_news_query(
    topic: str | None,
    state_code: str | None,
    city: str | None,
    jurisdiction_id: str | None = None,
    topics: list[str] | None = None,
    county_id: str | None = None,
) -> tuple[str, list]:
    """SQL and params: candidate stories in scope, newest first, capped. The place name comes from ``jurisdictions``.
    ``jurisdiction_id`` is one government exactly (#4219), where ``city`` matches any place of that name.
    ``topics`` narrows to any of the given curated topic slugs (#5009). ``county_id`` adds that county's stories to the
    government's own (#5937)."""
    params: list = [topic, state_code, (normalize_place_name(city) or None) if city else None, CANDIDATE_CAP]
    extra = ""
    if jurisdiction_id and county_id:
        params.append([jurisdiction_id, county_id])
        extra += f"      AND s.jurisdiction_id = ANY(${len(params)}::text[])\n"
    elif jurisdiction_id:
        params.append(jurisdiction_id)
        extra += f"      AND s.jurisdiction_id = ${len(params)}::text\n"
    if topics:
        params.append(topics)
        extra += f"      AND s.topic_slug = ANY(${len(params)}::text[])\n"
    sql = """
    SELECT s.news_story_id, s.news_item_id, s.topic_slug, s.title, s.match_text, s.url, s.url_kind, s.source,
           s.publisher, s.story_at, s.story_at_precision, s.state_code, j.name AS jurisdiction_name,
           s.jurisdiction_id
    FROM news_story s
    LEFT JOIN jurisdictions j ON j.jurisdiction_id = s.jurisdiction_id
    WHERE ($1::text IS NULL OR s.topic_slug = $1::text)
      AND ($2::text IS NULL OR s.state_code = $2::text)
      AND ($3::text IS NULL OR (j.name IS NOT NULL AND """ + place_name_sql("j.name", "$3::text") + """))
""" + extra + """    ORDER BY s.story_at DESC NULLS LAST, s.news_story_id
    LIMIT $4::int
    """
    return sql, params


#: How far back a place's own news-site stories are served (#4916): the last four weeks.
LOCAL_NEWS_DAYS = 28
#: A story a person added to one town (site_key 'place_pick', #5796) stays for a year, with its date shown.
PLACE_PICK_DAYS = 365


def build_local_news_query(
    state_code: str | None, city: str | None, jurisdiction_id: str | None = None, topics: list[str] | None = None,
    county_id: str | None = None,
) -> tuple[str, list] | None:
    """SQL and params for the local government stories from a place's own news site (``place_local_news``, #4916),
    from the last ``LOCAL_NEWS_DAYS`` days (``PLACE_PICK_DAYS`` for one a person added), newest first, capped. None for a national request: these stories are
    only ever shown for the place they serve. Rows have the same columns as ``build_news_query``'s, plus
    ``archive_url``. With ``topics``, only a story ``news_story`` files under one of them: the table has no topic of its
    own, so a story whose topic isn't known is left out (#5690). ``county_id`` adds that county's stories (#5937)."""
    if not (state_code or city or jurisdiction_id):
        return None
    params: list = [state_code, (normalize_place_name(city) or None) if city else None, CANDIDATE_CAP, LOCAL_NEWS_DAYS,
                    PLACE_PICK_DAYS]
    exact = ""
    if jurisdiction_id and county_id:
        params.append([jurisdiction_id, county_id])
        exact = "      AND l.jurisdiction_id = ANY($6::text[])\n"
    elif jurisdiction_id:
        params.append(jurisdiction_id)
        exact = "      AND l.jurisdiction_id = $6::text\n"
    if topics:
        params.append(topics)
        exact += (
            "      AND EXISTS (SELECT 1 FROM news_story t WHERE t.news_item_id = l.news_item_id "
            f"AND t.topic_slug = ANY(${len(params)}::text[]))\n"
        )
    sql = """
    SELECT l.place_local_news_id AS news_story_id, l.news_item_id, 'local-news' AS topic_slug, l.title, l.match_text,
           l.url, 'article' AS url_kind,
           CASE WHEN l.site_key = 'place_pick' THEN 'place_pick'
                WHEN l.archive_url IS NULL THEN 'outlet_rss' ELSE 'ia_local_news' END AS source,
           l.publisher, l.author, l.story_at, l.story_at_precision,
           l.state_code, j.name AS jurisdiction_name, l.jurisdiction_id, l.archive_url
    FROM place_local_news l
    LEFT JOIN jurisdictions j ON j.jurisdiction_id = l.jurisdiction_id
    WHERE ($1::text IS NULL OR l.state_code = $1::text)
      AND ($2::text IS NULL OR (j.name IS NOT NULL AND """ + place_name_sql("j.name", "$2::text") + """))
      AND l.story_at >= now() - make_interval(
            days => CASE WHEN l.site_key = 'place_pick' THEN $5::int ELSE $4::int END)
""" + exact + """    ORDER BY l.story_at DESC NULLS LAST, l.place_local_news_id
    LIMIT $3::int
    """
    return sql, params


def newest_first(rows: Iterable[Any]) -> list[Any]:
    """Rows from both queries in one list, newest first; a row with no date goes last."""
    return sorted(rows, key=lambda r: (r["story_at"] is not None, r["story_at"] or datetime.min), reverse=True)


@router.get("", response_model=NewsResponse)
async def news(
    topic: str | None = Query(None, description="Curated topic slug (curated_topics.query_id)."),
    topics: str | None = Query(None, description="Optional comma-separated curated topic slugs (#5009)."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    city: str | None = Query(None, description="Optional city; case-insensitive match on the place name."),
    jurisdiction_id: str | None = Query(None, description="One government exactly, by its id (#4219)."),
    include_county: bool = Query(
        False, description="With jurisdiction_id: also the stories of the county that place is in, each with county_name set (#5937)."
    ),
    limit: int = Query(10, ge=1, le=50),
) -> NewsResponse:
    """Local-government news headlines for a topic and place, newest first, each with the topic word marked. With no
    topic and a place, the place's own local news sites' local government stories from the last four weeks come too
    (``place_local_news``, #4916), with the government word marked and, when the story was found there, a link to the
    Internet Archive's saved copy. A request by ``jurisdiction_id`` also says when those sites were last read
    (``checked_at``, #5673). With ``include_county`` it also returns its county's stories (#5937).

    Example:
        GET /api/news?topic=data-centers&state=AL&limit=5
    """
    topic_clean = topic.strip().lower() if topic and topic.strip() else None
    topics_list = (
        sorted({t.strip().lower() for t in topics.split(",") if t.strip()})
        if topics and topics.strip()
        else None
    )
    state_code = state.strip().upper() if state and state.strip() else None
    city_clean = city.strip() if city and city.strip() else None
    try:
        place_id = clean_place_id(jurisdiction_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    with tracer.start_as_current_span("news.list") as span:
        span.set_attribute("news.topic", topic_clean or (",".join(topics_list) if topics_list else ""))
        span.set_attribute("news.scope_level", "place" if place_id else "city" if city_clean else ("state" if state_code else "national"))
        rationale: dict[str, dict[str, Any]] = {}
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                county_id = await county_of_place(conn, place_id) if place_id and include_county else None
                sql, params = build_news_query(topic_clean, state_code, city_clean, place_id, topics_list, county_id)
                rows = await conn.fetch(sql, *params)
                local = build_local_news_query(state_code, city_clean, place_id, topics_list, county_id) if not topic_clean else None
                if local:
                    try:
                        local_rows = await conn.fetch(local[0], *local[1])
                    except asyncpg.exceptions.UndefinedTableError:
                        local_rows = []  # not published here yet (#4916): the other stories still serve
                    rows = newest_first([*rows, *local_rows])
                    span.set_attribute("news.local_site_candidates", len(local_rows))
                checked_at = None
                if place_id and not topic_clean and not topics_list:
                    try:
                        checked_at = await conn.fetchval(NEWS_CHECKED_SQL, place_id)
                    except asyncpg.exceptions.UndefinedTableError:
                        pass  # not published here yet (#5673): the page says nothing about the time
                latest = await conn.fetchval("SELECT max(story_at) FROM news_story")
                tracked = bool(await conn.fetchval(TOPIC_TRACKED_SQL, topic_clean)) if topic_clean else None
                rationale = await fetch_jev_rationale(conn, (r.get("news_item_id") for r in rows))
                await ensure_place_names(conn, [state_code, *(r["state_code"] for r in rows)])
            await ensure_officials()
        except asyncpg.exceptions.UndefinedTableError:
            span.set_attribute("news.relation_missing", True)
            return NewsResponse(items=[], total=0, checked_through=None)
        except Exception as exc:
            logger.exception("news failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="News is unavailable right now.") from exc
        if county_id:  # one headline held for both the place and its county is the place's own (#5937)
            own = {_headline_key(r["title"]) for r in rows if r["jurisdiction_id"] == place_id}
            rows = [r for r in rows if r["jurisdiction_id"] == place_id or _headline_key(r["title"]) not in own]
        kept, withheld = apply_gates(rows)
        span.set_attribute("news.candidates", len(rows))
        span.set_attribute("news.withheld_by_name_gate", withheld)
        items = [
            NewsItem(
                news_story_id=r["news_story_id"],
                news_item_id=r["news_item_id"],
                topic_slug=r.get("topic_slug"),
                topic_confidence=(rationale.get(r["news_item_id"] or "", {}).get("topic_confidence")),
                is_serious_public_safety_p=(rationale.get(r["news_item_id"] or "", {}).get("is_serious_public_safety_p")),
                is_policy_or_budget_p=(rationale.get(r["news_item_id"] or "", {}).get("is_policy_or_budget_p")),
                severity_score=(rationale.get(r["news_item_id"] or "", {}).get("severity_score")),
                title=_MARK_TAG_RE.sub("", r["title"]),
                title_marked=mark_title(r["title"], r["match_text"]),
                url=r["url"],
                url_kind=r.get("url_kind") or "article",
                source=r.get("source"),
                publisher=r["publisher"],
                author=r.get("author"),
                story_at=r["story_at"],
                story_at_precision=r.get("story_at_precision"),
                state_code=r["state_code"],
                county_name=r["jurisdiction_name"] if county_id and r["jurisdiction_id"] == county_id else None,
                archive_url=r.get("archive_url"),
            )
            for r in kept[:limit]
        ]
        return NewsResponse(
            items=items, total=len(kept), checked_through=latest, checked_at=checked_at, topic_tracked=tracked
        )


class NewsCitation(BaseModel):
    """One verifiable source link held for a news story (#5045)."""

    label: str
    url: str
    kind: str = Field(..., description="'source' (publisher or search link) or 'archive' (archive.org snapshot).")


class NewsDetail(BaseModel):
    """Intermediary detail view for one news story (#5045)."""

    news_story_id: str
    news_item_id: str | None = None
    title: str
    url: str
    url_kind: str = "article"
    archive_url: str | None = None
    publisher: str | None = None
    author: str | None = None
    source: str | None = None
    story_at: datetime | None = None
    story_at_precision: str | None = None
    state_code: str | None = None
    jurisdiction_id: str | None = None
    jurisdiction_name: str | None = None
    topic_slug: str | None = None
    summary: str | None = None
    citations: list[NewsCitation] = Field(default_factory=list)


_NEWS_DETAIL_FROM_STORY_SQL = """
    SELECT s.news_story_id, s.news_item_id, s.topic_slug, s.title, s.url, s.url_kind,
           s.source, s.publisher, s.story_at, s.story_at_precision, s.state_code,
           s.jurisdiction_id, j.name AS jurisdiction_name,
           l.archive_url, l.author
    FROM news_story s
    LEFT JOIN jurisdictions j ON j.jurisdiction_id = s.jurisdiction_id
    LEFT JOIN LATERAL (
        SELECT p.archive_url, p.author
        FROM place_local_news p
        WHERE p.news_item_id = s.news_item_id OR p.url = s.url
        ORDER BY (p.archive_url IS NOT NULL AND p.archive_url <> '') DESC
        LIMIT 1
    ) l ON TRUE
    WHERE s.news_story_id = $1::text
    LIMIT 1
"""

# #5309: where place_local_news isn't published (production today), the LATERAL join above raises UndefinedTableError.
# Fall back to news_story alone so existing stories still render with null archive_url and author.
_NEWS_DETAIL_FROM_STORY_NO_LOCAL_SQL = """
    SELECT s.news_story_id, s.news_item_id, s.topic_slug, s.title, s.url, s.url_kind,
           s.source, s.publisher, s.story_at, s.story_at_precision, s.state_code,
           s.jurisdiction_id, j.name AS jurisdiction_name,
           NULL::text AS archive_url, NULL::text AS author
    FROM news_story s
    LEFT JOIN jurisdictions j ON j.jurisdiction_id = s.jurisdiction_id
    WHERE s.news_story_id = $1::text
    LIMIT 1
"""

_NEWS_DETAIL_FROM_LOCAL_SQL = """
    SELECT l.place_local_news_id AS news_story_id, l.news_item_id, 'local-news' AS topic_slug,
           l.title, l.url, 'article' AS url_kind,
           l.site_key AS source, l.publisher, l.story_at, l.story_at_precision, l.state_code,
           l.jurisdiction_id, j.name AS jurisdiction_name,
           l.archive_url, l.author
    FROM place_local_news l
    LEFT JOIN jurisdictions j ON j.jurisdiction_id = l.jurisdiction_id
    WHERE l.place_local_news_id = $1::text
    LIMIT 1
"""


@router.get("/{news_story_id}", response_model=NewsDetail)
async def get_news_detail(news_story_id: str) -> NewsDetail:
    """Return source, archive.org link (when held), summary (when held), and citations for one news story (#5045)."""
    pool = await get_db_pool()
    row = None
    try:
        async with pool.acquire() as conn:
            try:
                row = await conn.fetchrow(_NEWS_DETAIL_FROM_STORY_SQL, news_story_id)
            except asyncpg.exceptions.UndefinedTableError:
                try:
                    row = await conn.fetchrow(_NEWS_DETAIL_FROM_STORY_NO_LOCAL_SQL, news_story_id)
                except asyncpg.exceptions.UndefinedTableError:
                    row = None
            if row is None:
                try:
                    row = await conn.fetchrow(_NEWS_DETAIL_FROM_LOCAL_SQL, news_story_id)
                except asyncpg.exceptions.UndefinedTableError:
                    row = None
            if row is not None:
                await ensure_place_names(conn, [row["state_code"]])
        if row is not None:
            await ensure_officials()
    except Exception as exc:
        logger.exception("news detail failed")
        raise HTTPException(status_code=503, detail="News is unavailable right now.") from exc

    # #5298: the story page runs the list's gates (name gate, school topics, http links), so a story the list
    # withholds can't be read at /news/:id either. A withheld story answers like one we don't hold.
    if row is None or not apply_gates([dict(row)])[0]:
        raise HTTPException(status_code=404, detail="News story not found.")

    url_kind = row["url_kind"] or "article"
    publisher = row["publisher"]
    url = row["url"]
    archive_url = row["archive_url"]
    citations: list[NewsCitation] = []
    if url:
        label = (
            f"Headline search ({publisher})" if url_kind == "search" and publisher
            else "Headline search" if url_kind == "search"
            else publisher or "Original source"
        )
        citations.append(NewsCitation(label=label, url=url, kind="source"))
    if archive_url:
        citations.append(NewsCitation(label="Internet Archive (archive.org) snapshot", url=archive_url, kind="archive"))

    return NewsDetail(
        news_story_id=row["news_story_id"],
        news_item_id=row["news_item_id"],
        title=_MARK_TAG_RE.sub("", row["title"] or ""),
        url=url,
        url_kind=url_kind,
        archive_url=archive_url,
        publisher=publisher,
        author=row["author"],
        source=row["source"],
        story_at=row["story_at"],
        story_at_precision=row["story_at_precision"],
        state_code=row["state_code"],
        jurisdiction_id=row["jurisdiction_id"],
        jurisdiction_name=row["jurisdiction_name"],
        topic_slug=row["topic_slug"],
        summary=None,
        citations=citations,
    )
