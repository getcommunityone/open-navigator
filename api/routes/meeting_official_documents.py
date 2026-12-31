"""GET /api/meeting-documents?video_id=...: the government's own agenda and minutes for one recorded meeting (#5714).

Reads public.meeting_official_document, which decides which file belongs to which recording (its header holds the rules).
`documents` are the meeting's own files. `same_day` are files of the same place and date that we can't tie to this
meeting: the page lists them apart and says so. A key we don't know answers 200 with empty lists, like a meeting with none.

Different from GET /api/jurisdiction/{id}/meeting-documents, which lists every file of a place.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Literal, Optional
from urllib.parse import urlparse

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.content_safety import is_unsafe
from api.routes.search_postgres import get_db_pool

router = APIRouter(tags=["meetings"])

tracer = trace.get_tracer(__name__)

# Where the file is published, in the words a reader sees under the document.
SOURCE_LABELS = {
    "civicplus_agenda_center": "CivicPlus Agenda Center",
    "civicclerk": "CivicClerk",
    "granicus": "Granicus",
    "legistar": "Legistar",
    "suiteone": "SuiteOne",
    "powerdms": "PowerDMS",
    "municode_meetings": "Municode Meetings",
    "own_website": "The government's own website",
    "web_archive": "The government's own website, saved by archive.org",
    "video_description": "Linked by the government under its video",
}

# Our viewer draws PDFs. A Word file or a web page is opened where it is published.
_OTHER_FILE_ENDINGS = (".doc", ".docx", ".rtf", ".odt", ".htm", ".html", ".xls", ".xlsx", ".ppt", ".pptx")

# Archive.org's page of a saved copy. A PDF's address has "if_" after the time instead, which gives the file itself (#5880).
_ARCHIVE_PAGE = re.compile(r"https?://web\.archive\.org/web/\d+/", re.IGNORECASE)

#: Meeting systems whose agenda and minutes are web pages, not files (#5927): (host ending, start of the path).
_WEB_PAGES = (
    ("eboardsolutions.com", "/"),
    ("meetings.boardbook.org", "/public/"),
    ("primegov.com", "/portal/meeting"),
)

_SQL = """
    SELECT document_type, document_url, document_title, meeting_date, match_basis, is_this_meeting, source
    FROM meeting_official_document
    WHERE video_id = (
        -- a recording we first met through Open Publica is filed under that key, and its page asks with the YouTube id
        SELECT k.key
        FROM (SELECT $1::text AS key, 0 AS pick
              UNION ALL
              SELECT 'openpublica:' || o.meeting_id, 1 FROM meeting_openpublica AS o WHERE o.video_id = $1) AS k
        WHERE EXISTS (SELECT 1 FROM meeting_official_document AS d WHERE d.video_id = k.key)
        ORDER BY k.pick, k.key
        LIMIT 1
    )
    ORDER BY is_this_meeting DESC,
             CASE document_type WHEN 'agenda' THEN 0 WHEN 'packet' THEN 1 ELSE 2 END,
             document_title NULLS LAST, document_url
"""


class OfficialDocument(BaseModel):
    """One agenda, agenda packet or set of minutes, published by the government."""

    document_type: Literal["agenda", "minutes", "packet"]
    document_url: str
    document_title: Optional[str] = None
    meeting_date: Optional[date] = None
    match_basis: str
    source_label: Optional[str] = None
    opens_here: bool


class MeetingOfficialDocuments(BaseModel):
    """The files of one recorded meeting, and the other files of its place that day."""

    video_id: str
    documents: list[OfficialDocument]
    same_day: list[OfficialDocument]


def opens_here(url: str) -> bool:
    """False for a file our viewer can't draw, by its address."""
    parsed = urlparse(url)
    host, path = (parsed.hostname or "").lower(), parsed.path.lower()
    if any((host == end or host.endswith("." + end)) and path.startswith(start) for end, start in _WEB_PAGES):
        return False
    return not (_ARCHIVE_PAGE.match(url) or path.endswith(_OTHER_FILE_ENDINGS))


def split_documents(video_id: str, rows: list[dict[str, Any]]) -> MeetingOfficialDocuments:
    """The rows, in order, as the meeting's own files and the day's others."""
    own: list[OfficialDocument] = []
    same_day: list[OfficialDocument] = []
    for row in rows:
        if is_unsafe(row["document_title"]):  # a file's name is a third party's words
            continue
        doc = OfficialDocument(
            document_type=row["document_type"],
            document_url=row["document_url"],
            document_title=row["document_title"],
            meeting_date=row["meeting_date"],
            match_basis=row["match_basis"],
            source_label=SOURCE_LABELS.get(row["source"]),
            opens_here=opens_here(row["document_url"]),
        )
        (own if row["is_this_meeting"] else same_day).append(doc)
    return MeetingOfficialDocuments(video_id=video_id, documents=own, same_day=same_day)


@router.get("/meeting-documents", response_model=MeetingOfficialDocuments)
async def get_meeting_official_documents(
    video_id: str = Query(
        ...,
        min_length=1,
        max_length=200,
        description="The recording: a YouTube id, 'openpublica:<meeting id>' or 'ia:<archive.org id>'.",
    ),
) -> MeetingOfficialDocuments:
    """The official agenda and minutes of one recorded meeting, and the place's other files from that day."""
    with tracer.start_as_current_span("get_meeting_official_documents") as span:
        span.set_attribute("video_id", video_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_SQL, video_id)
        except asyncpg.exceptions.UndefinedTableError:
            logger.warning("meeting_official_document isn't in this database yet: no agendas or minutes for {}", video_id)
            rows = []
        except Exception as exc:  # noqa: BLE001 - answered as a 500 without internals
            logger.error("meeting official documents query failed for {}: {}", video_id, exc)
            raise HTTPException(status_code=500, detail="Failed to load the meeting's documents") from exc
        result = split_documents(video_id, [dict(r) for r in rows])
        span.set_attribute("document_count", len(result.documents))
        span.set_attribute("same_day_count", len(result.same_day))
        return result
