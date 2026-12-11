"""Admin screen behind /admin/news-refresh: pasted Google News results become news stories (#3199).

A person runs the Google News search themselves (the page only shows the link) and pastes the results. We parse the
text, match each story to a place of the chosen state by code rules, show a preview, and save the stories the person
keeps into ``bronze.bronze_news_paste*``; dbt carries them into ``public.news_story``. Nothing here fetches Google.

    GET  /api/admin/news-paste/topics
    POST /api/admin/news-paste/preview
    POST /api/admin/news-paste/save
"""

from __future__ import annotations

import csv
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated

import psycopg2
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from ingestion.news import paste_store
from ingestion.news.paste import (
    PlaceIndex,
    PlaceMatch,
    headline_search_url,
    match_place,
    news_search_url,
    normalise_headline,
    normalise_publisher,
    parse_paste,
    paste_story_id,
    topic_keyword,
)
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.auth import require_admin
from api.models import User
from api.routes.stats_neon import DATABASE_URL
from api.topic_registry import load_activation

admin_router = APIRouter(
    prefix="/admin/news-paste",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

tracer = trace.get_tracer(__name__)

_SEED = (
    Path(__file__).resolve().parents[2] / "dbt_project" / "seeds" / "curated_topics.csv"
)

# The 50 states and DC (no territories), as the web app's lib/usStates.ts.
STATE_CODES = frozenset(
    [
        "AL",
        "AK",
        "AZ",
        "AR",
        "CA",
        "CO",
        "CT",
        "DE",
        "DC",
        "FL",
        "GA",
        "HI",
        "ID",
        "IL",
        "IN",
        "IA",
        "KS",
        "KY",
        "LA",
        "ME",
        "MD",
        "MA",
        "MI",
        "MN",
        "MS",
        "MO",
        "MT",
        "NE",
        "NV",
        "NH",
        "NJ",
        "NM",
        "NY",
        "NC",
        "ND",
        "OH",
        "OK",
        "OR",
        "PA",
        "RI",
        "SC",
        "SD",
        "TN",
        "TX",
        "UT",
        "VT",
        "VA",
        "WA",
        "WV",
        "WI",
        "WY",
    ]
)


class PasteTopic(BaseModel):
    slug: str
    name: str


class TopicsOut(BaseModel):
    topics: list[PasteTopic]


class PasteIn(BaseModel):
    topic_slug: str = Field(..., max_length=100)
    state_code: str = Field(..., min_length=2, max_length=2)
    query: str = Field("", max_length=300)
    text: str = Field(..., max_length=500_000)


class PastePreviewStory(BaseModel):
    position: int
    publisher: str | None = None
    title: str
    snippet: str | None = None
    age_text: str | None = Field(
        None, description="The age line as pasted ('3 weeks ago', 'Dec 3, 2025')."
    )
    story_at: datetime | None = None
    story_at_precision: str | None = Field(
        None, description="'about' for a relative age, 'day' for a printed date."
    )
    jurisdiction_id: str | None = None
    jurisdiction_name: str | None = None
    place_match: str | None = Field(
        None, description="The words that matched the place, as written."
    )
    place_field: str | None = Field(
        None, description="'title' or 'snippet': where the place was found."
    )
    match_text: str | None = Field(
        None, description="The topic keyword found in the headline, if any."
    )
    url: str = Field(
        ..., description="A search for the exact headline; never the article itself."
    )
    url_kind: str = "search"
    duplicate: bool = Field(
        False,
        description="Already saved under this topic (same publisher and headline).",
    )
    notes: list[str] = Field(default_factory=list)


class PastePreviewOut(BaseModel):
    topic_slug: str
    state_code: str
    query: str
    search_url: str
    stories: list[PastePreviewStory]
    skipped_lines: list[str]


class SelectedStory(BaseModel):
    title: str = Field(..., max_length=1000)
    publisher: str | None = Field(None, max_length=300)


class PasteSaveIn(PasteIn):
    stories: list[SelectedStory] = Field(..., max_length=200)


class PasteSaveOut(BaseModel):
    paste_id: int
    saved: int
    duplicates: int
    not_in_paste: int = Field(
        0, description="Selected stories not found in the pasted text (ignored)."
    )


@lru_cache(maxsize=1)
def _topics() -> dict[str, tuple[str, list[str]]]:
    """Active curated topics: slug -> (name, keywords), in the seed's order."""
    active = load_activation()
    out: dict[str, tuple[str, list[str]]] = {}
    with _SEED.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            slug = (r.get("query_id") or "").strip()
            if slug and (active is None or slug in active):
                out[slug] = (
                    (r.get("name") or slug).strip(),
                    [k for k in (r.get("keywords") or "").split("|") if k],
                )
    return out


def _check(body: PasteIn) -> tuple[str, str]:
    slug = body.topic_slug.strip().lower()
    state = body.state_code.strip().upper()
    if slug not in _topics():
        raise HTTPException(status_code=400, detail=f"Unknown topic: {body.topic_slug}")
    if state not in STATE_CODES:
        raise HTTPException(status_code=400, detail=f"Unknown state: {body.state_code}")
    return slug, state


def _db(fn, *args):
    if not DATABASE_URL:
        raise HTTPException(status_code=503, detail="Database not configured")

    def run():
        with paste_store.connect(DATABASE_URL) as conn:
            return fn(conn, *args)

    return run_in_threadpool(run)


def _places_and_held(conn, state: str, slug: str) -> tuple[PlaceIndex, set[str]]:
    """The state's place index, and the paste_story_ids already held for the topic. Reads only; writes nothing."""
    return PlaceIndex(paste_store.state_places(conn, state)), paste_store.held_ids(
        conn, slug
    )


def build_preview(
    body: PasteIn,
    slug: str,
    state: str,
    index: PlaceIndex,
    held: set[str],
    now: datetime,
) -> PastePreviewOut:
    """The preview for a paste: one row per parsed story, with its place, link and notes. Pure."""
    _name, keywords = _topics()[slug]
    parsed = parse_paste(body.text, now)
    stories = []
    for s in parsed.stories:
        m: PlaceMatch | None = match_place(s.title, s.snippet, index)
        notes = list(s.notes)
        if m is None:
            notes.append(
                "No county, city or town of the state named: saved as a state-level story."
            )
        sid = paste_story_id(slug, s.publisher, s.title)
        stories.append(
            PastePreviewStory(
                position=s.position,
                publisher=s.publisher,
                title=s.title,
                snippet=s.snippet,
                age_text=s.age_text,
                story_at=s.story_at,
                story_at_precision=s.story_at_precision,
                jurisdiction_id=m.jurisdiction_id if m else None,
                jurisdiction_name=m.name if m else None,
                place_match=m.matched_text if m else None,
                place_field=m.field if m else None,
                match_text=topic_keyword(s.title, keywords),
                url=headline_search_url(s.title),
                duplicate=sid in held,
                notes=notes,
            )
        )
    query = body.query.strip()
    return PastePreviewOut(
        topic_slug=slug,
        state_code=state,
        query=query,
        search_url=news_search_url(query) if query else "",
        stories=stories,
        skipped_lines=parsed.skipped_lines,
    )


@admin_router.get("/topics", response_model=TopicsOut)
async def news_paste_topics() -> TopicsOut:
    """The active topics a paste can be filed under."""
    return TopicsOut(
        topics=[PasteTopic(slug=k, name=v[0]) for k, v in _topics().items()]
    )


@admin_router.post("/preview", response_model=PastePreviewOut)
async def news_paste_preview(body: PasteIn) -> PastePreviewOut:
    """Parse the pasted Google News text and match places. Saves nothing."""
    with tracer.start_as_current_span("admin.news_paste.preview") as span:
        slug, state = _check(body)
        span.set_attribute("news_paste.topic", slug)
        span.set_attribute("news_paste.state", state)
        try:
            index, held = await _db(_places_and_held, state, slug)
        except psycopg2.Error as exc:
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="The warehouse could not be read."
            ) from exc
        out = build_preview(body, slug, state, index, held, datetime.now(UTC))
        span.set_attribute("news_paste.stories", len(out.stories))
        span.set_attribute("news_paste.skipped_lines", len(out.skipped_lines))
        return out


@admin_router.post("/save", response_model=PasteSaveOut)
async def news_paste_save(
    body: PasteSaveIn, user: Annotated[User, Depends(require_admin)]
) -> PasteSaveOut:
    """Store the paste whole and the selected stories. The text is parsed again here: only stories found in it are
    saved, with the server's own dates and places."""
    with tracer.start_as_current_span("admin.news_paste.save") as span:
        slug, state = _check(body)
        span.set_attribute("news_paste.topic", slug)
        span.set_attribute("news_paste.state", state)
        try:
            index, held = await _db(_places_and_held, state, slug)
        except psycopg2.Error as exc:
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="The warehouse could not be read."
            ) from exc
        preview = build_preview(body, slug, state, index, held, datetime.now(UTC))
        # Keyed by publisher and headline: a syndicated headline from two publishers is two stories.
        by_key = {
            (normalise_publisher(s.publisher), normalise_headline(s.title)): s
            for s in preview.stories
        }
        rows: list[paste_store.StoryRow] = []
        missing = 0
        for sel in body.stories:
            s = by_key.get(
                (normalise_publisher(sel.publisher), normalise_headline(sel.title))
            )
            if s is None:
                missing += 1
                continue
            rows.append(
                paste_store.StoryRow(
                    paste_story_id=paste_story_id(slug, s.publisher, s.title),
                    position=s.position,
                    publisher=s.publisher,
                    title=s.title,
                    snippet=s.snippet,
                    age_text=s.age_text,
                    story_at=s.story_at,
                    story_at_precision=s.story_at_precision,
                    jurisdiction_id=s.jurisdiction_id,
                    place_match=s.place_match,
                    place_field=s.place_field,
                    url=s.url,
                )
            )
        pasted_by = str(getattr(user, "user_id", "") or "") or None

        def write(conn):
            paste_store.ensure_tables(conn)
            return paste_store.save_paste(
                conn,
                pasted_by=pasted_by,
                topic_slug=slug,
                state_code=state,
                query=body.query.strip() or None,
                raw_text=body.text,
                stories=rows,
            )

        try:
            paste_id, saved, duplicates = await _db(write)
        except psycopg2.Error as exc:
            span.record_exception(exc)
            raise HTTPException(
                status_code=503, detail="The stories could not be saved."
            ) from exc
        span.set_attribute("news_paste.saved", saved)
        span.set_attribute("news_paste.duplicates", duplicates)
        logger.info(
            "news paste {} saved by user {}: {} saved, {} duplicates",
            paste_id,
            pasted_by,
            saved,
            duplicates,
        )
        return PasteSaveOut(
            paste_id=paste_id, saved=saved, duplicates=duplicates, not_in_paste=missing
        )
