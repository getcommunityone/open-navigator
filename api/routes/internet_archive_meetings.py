"""Archive.org Community Media government meetings API (#4889, #4740).

Serves ``public.meeting_internet_archive`` (dbt mart): matched government-body meetings from archive.org's
Community Media collection with source link, embed player URL, YouTube URL when present, and honest
transcript/summary status.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

import asyncpg
from fastapi import APIRouter, Query
from loguru import logger
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool

router = APIRouter(tags=["internet-archive-meetings"])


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
    summary_status: str


class ArchiveOrgMeetingsResponse(BaseModel):
    jurisdiction_id: str
    since: date | None = None
    total: int
    meetings: list[ArchiveOrgMeetingItem]


def _row_to_item(row: dict[str, Any]) -> ArchiveOrgMeetingItem:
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
        has_transcript=bool(row["has_transcript"]),
        summary_status=row["summary_status"],
    )


@router.get("/internet-archive-meetings", response_model=ArchiveOrgMeetingsResponse)
async def list_internet_archive_meetings(
    jurisdiction_id: Annotated[str, Query(min_length=1, max_length=120)],
    since: Annotated[date | None, Query(description="Only meetings dated on or after YYYY-MM-DD.")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> ArchiveOrgMeetingsResponse:
    """List matched government-body meetings from archive.org for a jurisdiction."""
    pool = await get_db_pool()
    clauses = ["jurisdiction_id = $1"]
    params: list[Any] = [jurisdiction_id]
    if since is not None:
        params.append(since)
        clauses.append(f"meeting_date >= ${len(params)}")
    where = " AND ".join(clauses)

    try:
        async with pool.acquire() as conn:
            total = int(await conn.fetchval(f"SELECT COUNT(*) FROM meeting_internet_archive WHERE {where}", *params) or 0)
            params.append(limit)
            rows = await conn.fetch(
                f"""
                SELECT identifier, jurisdiction_id, source_url, embed_url, title, meeting_date,
                       creator, youtube_video_id, youtube_url, match_method,
                       in_meeting_video_jurisdiction, has_transcript, summary_status
                FROM meeting_internet_archive
                WHERE {where}
                ORDER BY meeting_date DESC NULLS LAST, title ASC NULLS LAST, identifier ASC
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
