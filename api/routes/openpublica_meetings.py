"""
Open Publica meetings: list, detail and on-demand transcript (#2191, story #2186).

Serves public.meeting_openpublica (dbt, #2190): meetings for places we don't record ourselves, with Open Publica's
AI summary, topics and links. Rules this module keeps (web_docs/docs/data-sources/openpublica.md):

- **Attribution.** Every payload carries ``openpublica_url`` (the meeting's page; their citation rule is title, date
  and link) and an ``attribution`` line that labels the summary as Open Publica's AI text.
- **Privacy** (AGENTS.md, "Privacy and data ethics"). Summary and transcript text pass through
  ``redact_response`` (#1468): a private resident becomes "First L.", a home address "(address removed)", and school-board
  names are masked. Open Publica's ``speaker_names`` map is dropped when a transcript is read and never stored or
  served: a speaker is "Speaker N".
- **Fair use.** A transcript is fetched from Open Publica only when a page first asks for it, at most one upstream
  request per second for the whole process, identifying as ``open-navigator``; then it is cached gzipped under
  ``data/cache/openpublica/transcripts/``. Only Open Publica hosts are fetched (no open proxy).
- **Places we record too** (owner, 2026-12-06). Open Publica meetings are served for every matched place, including
  the same recordings we analysed ourselves: ``our_event_meeting_id`` then names our meeting page, and
  ``/by-video/{video_id}`` lets our meeting page show Open Publica's summary and transcript beside our analysis.
  ``exclude_ours=true`` leaves those out where a list must not repeat a meeting.
"""
from __future__ import annotations

import asyncio
import gzip
import json
import os
import re
import time
from pathlib import Path
from typing import Any, List, Optional
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.privacy_redaction import TEXT_FIELDS, redact_response
from api.routes.search_postgres import get_db_pool, normalize_state_input

router = APIRouter(prefix="/openpublica/meetings", tags=["meetings", "openpublica"])
tracer = trace.get_tracer(__name__)

USER_AGENT = "open-navigator (civic research; https://github.com/getcommunityone/open-navigator)"
ATTRIBUTION = (
    "AI summary and transcript by Open Publica (openpublica.com). They may contain errors; "
    "the official record is authoritative."
)
_ALLOWED_HOST_RE = re.compile(r"^(openpublica\.s3[.a-z0-9-]*\.amazonaws\.com|([a-z0-9-]+\.)*openpublica\.com)$")
_MEETING_ID_RE = re.compile(r"^[a-z0-9]{24}\Z")
_MIN_INTERVAL_S = 1.0
_PREVIEW_CHARS = 280

CACHE_DIR = Path(
    os.environ.get("OPENPUBLICA_TRANSCRIPT_CACHE")
    or Path(__file__).resolve().parents[2] / "data" / "cache" / "openpublica" / "transcripts"
)

# Fields whose strings are verbatim or AI meeting text: redacted before serving.
OP_TEXT_FIELDS: frozenset[str] = TEXT_FIELDS | {"summary", "summary_preview"}

_fetch_lock = asyncio.Lock()
_last_fetch = 0.0


# --- models -------------------------------------------------------------------------------------------------------


class OpenPublicaTopic(BaseModel):
    topic: str
    conversation_percentage: Optional[float] = None


class OpenPublicaMeetingCard(BaseModel):
    meeting_id: str
    title: Optional[str] = None
    meeting_date: Optional[str] = None  # ISO yyyy-mm-dd
    body_name: Optional[str] = None
    jurisdiction_id: Optional[str] = None
    jurisdiction_name: Optional[str] = None
    jurisdiction_type: Optional[str] = None
    state_code: Optional[str] = None
    state: Optional[str] = None
    summary_preview: Optional[str] = None
    topics: List[OpenPublicaTopic] = []
    video_id: Optional[str] = None
    source_url: Optional[str] = None
    openpublica_url: str
    in_our_archive: bool = False
    our_event_meeting_id: Optional[int] = None


class OpenPublicaMeetingDetail(OpenPublicaMeetingCard):
    summary: Optional[str] = None
    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration_seconds: Optional[float] = None
    transcript_available: bool = False
    attribution: str = ATTRIBUTION


class OpenPublicaPagination(BaseModel):
    total: int
    limit: int
    offset: int


class OpenPublicaMeetingList(BaseModel):
    items: List[OpenPublicaMeetingCard]
    pagination: OpenPublicaPagination
    attribution: str = ATTRIBUTION


class TranscriptSegment(BaseModel):
    start: Optional[float] = None
    end: Optional[float] = None
    speaker: Optional[str] = None  # "Speaker N"; never a name
    text: str


class OpenPublicaTranscript(BaseModel):
    meeting_id: str
    jurisdiction_name: Optional[str] = None
    state_code: Optional[str] = None
    body_name: Optional[str] = None
    segments: List[TranscriptSegment]
    openpublica_url: str
    source_url: Optional[str] = None
    attribution: str = ATTRIBUTION


class UnredactedTranscript(OpenPublicaTranscript):
    """The transcript as Open Publica gives it, for our own code only (#5911): filter it before serving any of it."""

    # What kind of government it is: a school district's may not say so in its name. Never served.
    jurisdiction_type: Optional[str] = Field(default=None, exclude=True)


# --- helpers ------------------------------------------------------------------------------------------------------

# The meeting's day (#5709): meeting_source_map's, the same on every copy of the meeting, else Open Publica's corrected
# date. Every query here names the map k, so the page, the list and the by-video copy show one day.
_DAY = "COALESCE(k.meeting_date, m.meeting_date)"
_FROM = "meeting_openpublica m LEFT JOIN meeting_source_map k ON k.source_id = 'openpublica:' || m.meeting_id"
_COLS = f"""
    m.meeting_id, m.title, {_DAY} AS meeting_date, m.body_name, m.jurisdiction_id, m.jurisdiction_name,
    m.jurisdiction_type, m.state_code, m.state_name, m.summary, m.topics, m.video_id, m.source_url,
    m.openpublica_url, m.in_our_archive, m.our_event_meeting_id
"""


def _iso(v: Any) -> Optional[str]:
    if v is None:
        return None
    return v.isoformat() if hasattr(v, "isoformat") else str(v)


def summary_preview(summary: Optional[str], limit: int = _PREVIEW_CHARS) -> Optional[str]:
    """First prose of a markdown summary: headings and list markers dropped, cut at a word near ``limit``."""
    if not summary:
        return None
    lines = []
    for line in summary.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        s = re.sub(r"^[-*+]\s+|^\d+\.\s+", "", s)
        s = re.sub(r"\*\*|__|`", "", s)
        lines.append(s)
    text = " ".join(lines).strip()
    if len(text) <= limit:
        return text or None
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(",;:") + "…"


def _topics(raw: Any) -> List[OpenPublicaTopic]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return []
    out = []
    for t in raw or []:
        if isinstance(t, dict) and t.get("topic"):
            out.append(OpenPublicaTopic(topic=str(t["topic"]), conversation_percentage=t.get("conversation_percentage")))
    out.sort(key=lambda t: -(t.conversation_percentage or 0))
    return out


def _card_kwargs(row: Any) -> dict[str, Any]:
    return dict(
        meeting_id=row["meeting_id"],
        title=row["title"],
        meeting_date=_iso(row["meeting_date"]),
        body_name=row["body_name"],
        jurisdiction_id=row["jurisdiction_id"],
        jurisdiction_name=row["jurisdiction_name"],
        jurisdiction_type=row["jurisdiction_type"],
        state_code=row["state_code"],
        state=row["state_name"],
        summary_preview=summary_preview(row["summary"]),
        topics=_topics(row["topics"]),
        video_id=row["video_id"],
        source_url=row["source_url"],
        openpublica_url=row["openpublica_url"],
        in_our_archive=bool(row["in_our_archive"]),
        our_event_meeting_id=row["our_event_meeting_id"],
    )


_DETAIL_COLS = _COLS + ", m.video_url, m.thumbnail_url, m.duration_seconds, m.transcript_url"


def _detail(row: Any) -> OpenPublicaMeetingDetail:
    return OpenPublicaMeetingDetail(
        **_card_kwargs(row),
        summary=row["summary"],
        video_url=row["video_url"],
        thumbnail_url=row["thumbnail_url"],
        duration_seconds=row["duration_seconds"],
        transcript_available=allowed_transcript_url(row["transcript_url"]),
    )


def allowed_transcript_url(url: Optional[str]) -> bool:
    """Only https URLs on Open Publica's own hosts are fetched."""
    if not url:
        return False
    try:
        p = urlparse(url)
    except ValueError:
        return False
    return p.scheme == "https" and bool(_ALLOWED_HOST_RE.match((p.hostname or "").lower()))


def reduce_transcript(raw: Any) -> list[dict[str, Any]]:
    """Timed text only. The diarizer's number becomes "Speaker N"; ``speaker_names`` is never read."""
    if not isinstance(raw, dict):
        return []
    out = []
    for s in raw.get("segments") or []:
        if not isinstance(s, dict):
            continue
        text = (s.get("text") or "").strip()
        if not text:
            continue
        spk = s.get("speaker")
        out.append(
            {
                "start": s.get("start") if isinstance(s.get("start"), (int, float)) else None,
                "end": s.get("end") if isinstance(s.get("end"), (int, float)) else None,
                "speaker": f"Speaker {spk}" if isinstance(spk, int) else None,
                "text": text,
            }
        )
    return out


def _cache_path(meeting_id: str) -> Path:
    if not _MEETING_ID_RE.fullmatch(meeting_id):
        raise ValueError("Invalid Open Publica meeting id")
    base = os.path.normpath(str(CACHE_DIR.resolve()))
    full = os.path.normpath(os.path.join(base, f"{meeting_id}.json.gz"))
    if not full.startswith(base + os.sep):
        raise ValueError("Invalid Open Publica cache path")
    return Path(full)


def _read_cache(meeting_id: str) -> Optional[list[dict[str, Any]]]:
    p = _cache_path(meeting_id)
    if not p.exists():
        return None
    try:
        with gzip.open(p, "rt", encoding="utf-8") as fh:
            return json.load(fh)["segments"]
    except (OSError, ValueError, KeyError) as e:
        logger.warning("Open Publica transcript cache unreadable for {}: {}", meeting_id, e)
        return None


def _write_cache(meeting_id: str, segments: list[dict[str, Any]]) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        target = _cache_path(meeting_id)
        tmp = target.with_suffix(".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump({"segments": segments}, fh)
        tmp.replace(target)
    except OSError as e:  # a full disk must not break the page
        logger.warning("Open Publica transcript cache write failed for {}: {}", meeting_id, e)


async def _fetch_upstream(url: str) -> Any:
    """One polite GET to Open Publica (process-wide 1 request/second)."""
    global _last_fetch
    async with _fetch_lock:
        wait = _MIN_INTERVAL_S - (time.monotonic() - _last_fetch)
        if wait > 0:
            await asyncio.sleep(wait)
        _last_fetch = time.monotonic()
        async with httpx.AsyncClient(
            timeout=30.0, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}, follow_redirects=False
        ) as client:
            resp = await client.get(url)
    if resp.status_code == 429:
        raise HTTPException(status_code=503, detail="Transcript source is busy; try again shortly")
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


async def _get_row(meeting_id: str, cols: str) -> Any:
    if not _MEETING_ID_RE.fullmatch(meeting_id):
        raise HTTPException(status_code=404, detail="Meeting not found")
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(f"SELECT {cols} FROM {_FROM} WHERE m.meeting_id = $1", meeting_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return row


# --- routes -------------------------------------------------------------------------------------------------------


@router.get("", response_model=OpenPublicaMeetingList)
async def list_openpublica_meetings(
    jurisdiction_id: Optional[str] = Query(None, description="Our jurisdiction id."),
    state: Optional[str] = Query(None, description="2-letter code or full state name."),
    city: Optional[str] = Query(None, description="Place name (ILIKE on jurisdiction_name)."),
    q: Optional[str] = Query(None, description="Free text (ILIKE) over title, body and topic names."),
    exclude_ours: bool = Query(False, description="Leave out recordings we also analysed ourselves."),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> OpenPublicaMeetingList:
    """Open Publica meetings attached to our jurisdictions, newest first. Empty when none are loaded."""
    clauses = ["m.jurisdiction_id IS NOT NULL", f"({_DAY} IS NULL OR {_DAY} <= current_date)"]
    params: list[Any] = []

    def add(sql: str, value: Any) -> None:
        params.append(value)
        clauses.append(sql.replace("$?", f"${len(params)}"))

    if exclude_ours:
        clauses.append("NOT m.in_our_archive")
    if jurisdiction_id and jurisdiction_id.strip():
        add("m.jurisdiction_id = $?", jurisdiction_id.strip())
    state_code = normalize_state_input(state)
    if state_code:
        add("m.state_code = $?", state_code)
    if city and city.strip():
        add("m.jurisdiction_name ILIKE $?", f"%{city.strip()}%")
    if q and q.strip():
        # Not the summary: it is matched before redaction, so a search for a private person's name would find them.
        add(
            "(m.title ILIKE $? OR m.body_name ILIKE $? OR EXISTS (SELECT 1 FROM jsonb_array_elements("
            "CASE WHEN jsonb_typeof(m.topics::jsonb) = 'array' THEN m.topics::jsonb ELSE '[]'::jsonb END) t "
            "WHERE t->>'topic' ILIKE $?))",
            f"%{q.strip()}%",
        )
    where = " AND ".join(clauses)

    with tracer.start_as_current_span("openpublica-meetings-list") as span:
        span.set_attribute("openpublica.jurisdiction_id", jurisdiction_id or "")
        span.set_attribute("openpublica.state_code", state_code or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                total = int(await conn.fetchval(f"SELECT COUNT(*) FROM {_FROM} WHERE {where}", *params) or 0)
                rows = await conn.fetch(
                    f"""SELECT {_COLS} FROM {_FROM} WHERE {where}
                        ORDER BY {_DAY} DESC NULLS LAST, m.meeting_id DESC
                        LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}""",
                    *params, limit, offset,
                )
        except Exception as e:  # noqa: BLE001
            if e.__class__.__name__ == "UndefinedTableError":
                logger.warning("meeting_openpublica not deployed here; serving none")
                total, rows = 0, []
            else:
                span.record_exception(e)
                logger.error("Open Publica meetings list failed: {}", e)
                raise HTTPException(status_code=500, detail="Failed to load meetings")
        span.set_attribute("openpublica.total", total)

    payload = OpenPublicaMeetingList(
        items=[OpenPublicaMeetingCard(**_card_kwargs(r)) for r in rows],
        pagination=OpenPublicaPagination(total=total, limit=limit, offset=offset),
    )
    return await redact_response(payload, OP_TEXT_FIELDS)


_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


@router.get("/by-video/{video_id}", response_model=Optional[OpenPublicaMeetingDetail])
async def get_openpublica_meeting_by_video(video_id: str) -> Optional[OpenPublicaMeetingDetail]:
    """Open Publica's copy of one of our recordings (a YouTube id), or null when they don't have it.

    The copy is the Open Publica meeting with the same ``meeting_key`` in ``meeting_source_map`` (#3218), else the one
    whose source is this video."""
    if not _VIDEO_ID_RE.match(video_id):
        return None
    with tracer.start_as_current_span("openpublica-meeting-by-video") as span:
        span.set_attribute("openpublica.video_id", video_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                row = None
                try:
                    # #3218: Open Publica's copy of the same meeting, by meeting_key (same recording, same clip or
                    # the same spoken lines), best evidence first.
                    row = await conn.fetchrow(
                        f"""SELECT {_DETAIL_COLS} FROM meeting_source_map k
                            JOIN meeting_openpublica m ON m.meeting_id = substr(k.source_id, length('openpublica:') + 1)
                            WHERE k.meeting_key = (SELECT meeting_key FROM meeting_source_map WHERE source_id = $1)
                              AND k.source = 'openpublica'
                            ORDER BY CASE k.match_rule WHEN 'same_recording' THEN 0 WHEN 'same_clip' THEN 1 ELSE 2 END,
                                     k.match_score DESC NULLS LAST, m.meeting_id
                            LIMIT 1""",
                        video_id,
                    )
                except Exception as map_err:  # noqa: BLE001 - try their named source video instead
                    if map_err.__class__.__name__ != "UndefinedTableError":
                        logger.warning("meeting_source_map lookup failed for {}: {}", video_id, map_err)
                if row is None:
                    row = await conn.fetchrow(
                        f"""SELECT {_DETAIL_COLS} FROM {_FROM} WHERE m.video_id = $1
                            ORDER BY {_DAY} DESC NULLS LAST, m.meeting_id LIMIT 1""",
                        video_id,
                    )
        except Exception as e:  # noqa: BLE001
            if e.__class__.__name__ == "UndefinedTableError":
                return None
            span.record_exception(e)
            logger.error("Open Publica by-video lookup failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load meeting")
    if row is None:
        return None
    return await redact_response(_detail(row), OP_TEXT_FIELDS)


@router.get("/{meeting_id}", response_model=OpenPublicaMeetingDetail)
async def get_openpublica_meeting(meeting_id: str) -> OpenPublicaMeetingDetail:
    with tracer.start_as_current_span("openpublica-meeting-detail") as span:
        span.set_attribute("openpublica.meeting_id", meeting_id)
        row = await _get_row(meeting_id, _DETAIL_COLS)
    return await redact_response(_detail(row), OP_TEXT_FIELDS)


async def unredacted_transcript(meeting_id: str) -> UnredactedTranscript:
    """The cached copy, else one fetch from Open Publica, before any privacy filter (#5911). Never return it from a route."""
    with tracer.start_as_current_span("openpublica-meeting-transcript") as span:
        span.set_attribute("openpublica.meeting_id", meeting_id)
        row = await _get_row(
            meeting_id,
            "m.meeting_id, m.jurisdiction_name, m.jurisdiction_type, m.state_code, m.body_name, m.transcript_url, "
            "m.openpublica_url, m.source_url",
        )
        # Use the database row's stored meeting_id, never the request string (#2144, CodeQL path-injection).
        canonical_id = str(row["meeting_id"])
        segments = _read_cache(canonical_id)
        span.set_attribute("openpublica.cache_hit", segments is not None)
        if segments is None:
            url = row["transcript_url"]
            if not allowed_transcript_url(url):
                raise HTTPException(status_code=404, detail="No transcript for this meeting")
            try:
                raw = await _fetch_upstream(url)
            except HTTPException:
                raise
            except Exception as e:  # noqa: BLE001
                span.record_exception(e)
                logger.warning("Open Publica transcript fetch failed for {}: {}", canonical_id, e)
                raise HTTPException(status_code=502, detail="Transcript source unavailable")
            if raw is None:
                raise HTTPException(status_code=404, detail="No transcript for this meeting")
            segments = reduce_transcript(raw)
            _write_cache(canonical_id, segments)
        span.set_attribute("openpublica.segments", len(segments))

    return UnredactedTranscript(
        meeting_id=row["meeting_id"],
        jurisdiction_name=row["jurisdiction_name"],
        jurisdiction_type=row["jurisdiction_type"],
        state_code=row["state_code"],
        body_name=row["body_name"],
        segments=[TranscriptSegment(**s) for s in segments],
        openpublica_url=row["openpublica_url"],
        source_url=row["source_url"],
    )


@router.get("/{meeting_id}/transcript", response_model=OpenPublicaTranscript)
async def get_openpublica_transcript(meeting_id: str) -> OpenPublicaTranscript:
    """The meeting's transcript: cached copy, else one fetch from Open Publica. Speaker labels are "Speaker N"."""
    return await redact_response(await unredacted_transcript(meeting_id), OP_TEXT_FIELDS)
