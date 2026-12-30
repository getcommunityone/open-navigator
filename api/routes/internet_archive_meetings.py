"""Archive.org Community Media government meetings API (#4889, #4740, #4901).

Serves ``public.meeting_internet_archive`` (dbt mart): matched government-body meetings from archive.org's
Community Media collection with source link, embed player URL and YouTube URL when present.

A recording whose words we hold is a meeting like any other (#5700): it is in the place's own list (GET /api/meetings) and has
our own page, /meetings/video/ia:<identifier>. ``without_transcript`` leaves those out here, so a page that shows both lists
shows no meeting twice. The transcript route reads the few loaded through VidNavigator (``bronze.internet_archive_transcript``)
and hides private people's names and home addresses, as the meeting page does.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Annotated, Any

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from pydantic import BaseModel

from api.privacy_redaction import ensure_officials, officials_for
from api.routes.search_postgres import get_db_pool
from core_lib.privacy import default_redactor, is_school_board

router = APIRouter(tags=["internet-archive-meetings"])


# The recording's words are in event_documents, under its own id or as the YouTube video it is a copy of (#5700).
_NO_WORDS_HELD = (
    "NOT EXISTS (SELECT 1 FROM event_documents d WHERE d.video_id = 'ia:' || m.identifier) "
    "AND NOT EXISTS (SELECT 1 FROM event_documents d WHERE d.video_id = m.youtube_video_id)"
)

_TRANSCRIPT_SQL = """
    SELECT t.identifier, t.source, t.segment_count, t.duration_seconds, t.segments,
           m.title, j.name AS jurisdiction_name, j.jurisdiction_type, j.state_code
    FROM bronze.internet_archive_transcript t
    JOIN meeting_internet_archive m ON m.identifier = t.identifier
    JOIN jurisdictions j ON j.jurisdiction_id = m.jurisdiction_id
    WHERE t.identifier = $1
"""


class ArchiveOrgMeetingItem(BaseModel):
    identifier: str
    jurisdiction_id: str
    source_url: str
    embed_url: str
    title: str | None = None
    meeting_date: date | None = None
    creator: str | None = None
    youtube_video_id: str | None = None
    youtube_url: str | None = None
    match_method: str
    in_meeting_video_jurisdiction: bool
    has_transcript: bool
    transcript_segment_count: int = 0
    summary_status: str


class ArchiveOrgMeetingsResponse(BaseModel):
    jurisdiction_id: str
    since: date | None = None
    total: int
    meetings: list[ArchiveOrgMeetingItem]


class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str


class ArchiveOrgTranscriptResponse(BaseModel):
    identifier: str
    source: str
    segment_count: int
    duration_seconds: float | None = None
    segments: list[TranscriptSegment]


def _row_to_item(row: dict[str, Any]) -> ArchiveOrgMeetingItem:
    seg_count = int(row.get("transcript_segment_count") or 0)
    return ArchiveOrgMeetingItem(
        identifier=row["identifier"],
        jurisdiction_id=row["jurisdiction_id"],
        source_url=row["source_url"],
        embed_url=row["embed_url"],
        title=row.get("title"),
        meeting_date=row.get("meeting_date"),
        creator=row.get("creator"),
        youtube_video_id=row.get("youtube_video_id"),
        youtube_url=row.get("youtube_url"),
        match_method=row["match_method"],
        in_meeting_video_jurisdiction=bool(row["in_meeting_video_jurisdiction"]),
        has_transcript=bool(row["has_transcript"]) or seg_count > 0,
        transcript_segment_count=seg_count,
        summary_status=row["summary_status"],
    )


@router.get("/internet-archive-meetings", response_model=ArchiveOrgMeetingsResponse)
async def list_internet_archive_meetings(
    jurisdiction_id: Annotated[str, Query(min_length=1, max_length=120)],
    since: Annotated[date | None, Query(description="Only meetings dated on or after YYYY-MM-DD.")] = None,
    without_transcript: Annotated[
        bool,
        Query(description="Only recordings whose words we don't hold; the others are in the place's own meeting list."),
    ] = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> ArchiveOrgMeetingsResponse:
    """List matched government-body meetings from archive.org for a jurisdiction."""
    pool = await get_db_pool()
    clauses = ["m.jurisdiction_id = $1"]
    params: list[Any] = [jurisdiction_id]
    if since is not None:
        params.append(since)
        clauses.append(f"m.meeting_date >= ${len(params)}")
    if without_transcript:
        clauses.append(_NO_WORDS_HELD)
    where = " AND ".join(clauses)

    try:
        async with pool.acquire() as conn:
            total = int(
                await conn.fetchval(f"SELECT COUNT(*) FROM meeting_internet_archive m WHERE {where}", *params) or 0
            )
            params.append(limit)
            try:
                rows = await conn.fetch(
                    f"""
                    SELECT m.identifier, m.jurisdiction_id, m.source_url, m.embed_url, m.title, m.meeting_date,
                           m.creator, m.youtube_video_id, m.youtube_url, m.match_method,
                           m.in_meeting_video_jurisdiction, m.has_transcript,
                           COALESCE(t.segment_count, 0) AS transcript_segment_count,
                           m.summary_status
                    FROM meeting_internet_archive m
                    LEFT JOIN bronze.internet_archive_transcript t ON t.identifier = m.identifier
                    WHERE {where}
                    ORDER BY m.meeting_date DESC NULLS LAST, m.title ASC NULLS LAST, m.identifier ASC
                    LIMIT ${len(params)}
                    """,
                    *params,
                )
            except asyncpg.UndefinedTableError:
                rows = await conn.fetch(
                    f"""
                    SELECT m.identifier, m.jurisdiction_id, m.source_url, m.embed_url, m.title, m.meeting_date,
                           m.creator, m.youtube_video_id, m.youtube_url, m.match_method,
                           m.in_meeting_video_jurisdiction, m.has_transcript,
                           0 AS transcript_segment_count,
                           m.summary_status
                    FROM meeting_internet_archive m
                    WHERE {where}
                    ORDER BY m.meeting_date DESC NULLS LAST, m.title ASC NULLS LAST, m.identifier ASC
                    LIMIT ${len(params)}
                    """,
                    *params,
                )
    except (asyncpg.UndefinedTableError, asyncpg.PostgresError) as exc:
        logger.warning("meeting_internet_archive unavailable for {}: {}", jurisdiction_id, exc)
        return ArchiveOrgMeetingsResponse(jurisdiction_id=jurisdiction_id, since=since, total=0, meetings=[])

    return ArchiveOrgMeetingsResponse(
        jurisdiction_id=jurisdiction_id,
        since=since,
        total=total,
        meetings=[_row_to_item(dict(r)) for r in rows],
    )


@router.get("/internet-archive-meetings/{identifier}/transcript", response_model=ArchiveOrgTranscriptResponse)
async def get_internet_archive_transcript(identifier: str) -> ArchiveOrgTranscriptResponse:
    """Return the loaded timestamped transcript for an archive.org meeting, private people's full names shortened."""
    pool = await get_db_pool()
    try:
        async with pool.acquire() as conn:
            row = await conn.fetchrow(_TRANSCRIPT_SQL, identifier)
    except (asyncpg.UndefinedTableError, asyncpg.PostgresError) as exc:
        logger.warning("internet_archive_transcript unavailable for {}: {}", identifier, exc)
        raise HTTPException(status_code=404, detail="Transcript not available.") from exc

    if not row:
        raise HTTPException(status_code=404, detail="Transcript not available.")

    raw = json.loads(row["segments"]) if isinstance(row["segments"], str) else row["segments"]
    segments = [TranscriptSegment(**s) for s in (raw or [])]
    await ensure_officials()
    cleaned = default_redactor().redact_segments(
        [s.text for s in segments],
        official_names=officials_for(row["state_code"], row["jurisdiction_name"]),
        school=is_school_board(row["jurisdiction_name"], row["jurisdiction_type"], row["title"]),
    )
    return ArchiveOrgTranscriptResponse(
        identifier=row["identifier"],
        source=row["source"],
        segment_count=int(row["segment_count"]),
        duration_seconds=row["duration_seconds"],
        segments=[s.model_copy(update={"text": t}) for s, t in zip(segments, cleaned)],
    )
