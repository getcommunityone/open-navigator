"""Jurisdiction-grain scraped meeting documents API.

Serves the agenda/minutes documents scraped for a JURISDICTION's meetings from
public.event_meeting_document, grouped by meeting (doc_date + the board's name). Crucially
this INCLUDES orphan rows where event_meeting_id IS NULL — documents that were
scraped but never matched to an analyzed meeting (e.g. ~2,090 Tuscaloosa rows,
2021-2026). Those rows are otherwise only reachable from the decision-detail page,
which requires an analyzed meeting; this endpoint surfaces them directly.

DISTINCT from /jurisdiction/{id}/documents (api.routes.jurisdiction_documents),
which serves jurisdiction-OWNED plans & ordinances, and from /decision documents
(api.routes.decisions), which require an analyzed decision.

public.event_meeting_document has no JSONB columns we read here, so the asyncpg
JSONB-as-text caveat that applies to decisions.py does not apply. We still group
in Python rather than using jsonb_agg, since the pool has no JSONB codec.
"""

import re
from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.content_safety import is_unsafe
from api.routes.meeting_official_documents import SOURCE_LABELS, opens_here
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/jurisdiction", tags=["jurisdiction"])

tracer = trace.get_tracer(__name__)


class MeetingDocumentFile(BaseModel):
    """One scraped document (agenda or minutes) within a meeting group."""

    document_type: str          # 'agenda' | 'minutes'
    document_url: str
    source: Optional[str] = None
    source_label: str | None = None  # where it is published, in a reader's words (#5880)
    opens_here: bool = True             # False for a file our viewer can't draw: a Word file, a web page


class MeetingDocumentGroup(BaseModel):
    """All scraped documents for a single meeting (doc_date + the board's name, see ``board_name``)."""

    doc_date: Optional[date] = None      # real DATE -> serializes as ISO string
    body_name: Optional[str] = None
    event_meeting_id: Optional[int] = None   # set if any doc matched an analyzed meeting
    documents: list[MeetingDocumentFile]


class JurisdictionMeetingDocuments(BaseModel):
    """Scraped meeting documents for a jurisdiction, grouped by meeting."""

    jurisdiction_id: str
    meeting_count: int
    document_count: int
    meetings: list[MeetingDocumentGroup]


# Accept EITHER the slug-style jurisdiction_id ('tuscaloosa_0177256') OR the bare
# Census geoid ('0177256'). The jurisdiction-search results the UI links from only
# expose the geoid (api.routes.search_postgres builds /jurisdictions/{geoid}), so
# the path param is usually a geoid; analyst/API callers may pass the full id.
#
# #400: a 7-digit NCES school-district id can equal a 7-digit Census place geoid.
# Exact jurisdiction_id matches always return that jurisdiction's documents; bare
# census_geoid lookups exclude school districts unless jurisdiction_type is given
# (e.g. ?jurisdiction_type=school_district).
_MEETING_DOCUMENTS_SQL = """
    SELECT doc_date, body_name, meeting_title, document_type, document_url, source, event_meeting_id
    FROM public.event_meeting_document
    WHERE (
        $2::text IS NULL
        AND (
            jurisdiction_id = $1
            OR (census_geoid = $1 AND jurisdiction_type <> 'school_district')
        )
    ) OR (
        $2::text IS NOT NULL
        AND (jurisdiction_id = $1 OR census_geoid = $1)
        AND jurisdiction_type = $2
    )
    ORDER BY doc_date DESC NULLS LAST, body_name ASC, meeting_title ASC,
      CASE document_type WHEN 'agenda' THEN 0 WHEN 'minutes' THEN 1 ELSE 2 END
"""

_JTYPE_ALIASES = {
    "city": "municipality",
    "municipality": "municipality",
    "county": "county",
    "school_district": "school_district",
}


def _normalize_jurisdiction_type(raw: Optional[str]) -> Optional[str]:
    if raw is None or not raw.strip():
        return None
    key = raw.strip().lower()
    if key not in _JTYPE_ALIASES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid jurisdiction_type {raw!r}; expected county, municipality (or city), or school_district",
        )
    return _JTYPE_ALIASES[key]


# Words the platforms put around the name: "Event, Human Rights Commission on 2026-05-07 6:45 PM", "5:00 p.m. City Council".
_AROUND_THE_NAME = re.compile(
    r"^\s*(?:(?:meeting\s+)?(?:name|body|type|event|meeting|date)\s*,\s*)+"
    r"|^\s*\d{1,2}:\d{2}\s*[ap]\.?m\.?\s+"
    r"|\s*open video only in windows media player.*$"
    r"|\s+on\s+\d{4}-\d{2}-\d{2}\b.*$",
    re.IGNORECASE,
)
# "Download Agenda PDF", "10-24-2016_exphtml", "https://...": the file's name or its button, not a board's.
_NOT_A_NAME = re.compile(r"://|\.(?:pdf|docx?|html?)\b|_|^(?:download|agenda|minutes|packet|view|pdf|\W|\d)*$", re.IGNORECASE)
_CODE = re.compile(r"[a-z]+(?:_[a-z]+)*")


def board_name(row: dict[str, Any]) -> Optional[str]:
    """The board's name as the government's own listing gives it, else our label for it, else None.

    ``body_name`` holds our short code ("zoning_board") on the rows that have one, and it is wrong for some boards
    ("Urban Redevelopment Agency" is under "council"), so the listing's title goes first. The titles of the first scrape
    are link texts and mixtures, so they aren't used.
    """
    title = "" if row.get("source") == "scraped_meetings" else (row.get("meeting_title") or "")
    for _ in range(2):  # "Event, 5:00 p.m. City Council"
        title = _AROUND_THE_NAME.sub("", title)
    title = " ".join(title.split())
    if title and len(title) <= 120 and not _NOT_A_NAME.search(title):
        return title
    label = (row.get("body_name") or "").strip()
    return (label.replace("_", " ").capitalize() if _CODE.fullmatch(label) else label) or None


def _group_meeting_documents(rows: list[dict[str, Any]]) -> list[MeetingDocumentGroup]:
    """Group flat rows into meetings by (doc_date, board's name), in the order they come.

    "City Council" and "City Council Meeting" of one day are one meeting. event_meeting_id for the group is the first
    non-null value among its rows (may be None for orphan-only groups).
    """
    groups: dict[tuple[Any, Any], MeetingDocumentGroup] = {}
    for row in rows:
        name = board_name(row)
        key = (row.get("doc_date"), re.sub(r"\s+meeting$", "", name.lower()) if name else None)
        doc = MeetingDocumentFile(
            document_type=row["document_type"],
            document_url=row["document_url"],
            source=row.get("source"),
            source_label=SOURCE_LABELS.get(row.get("source")),
            opens_here=opens_here(row["document_url"]),
        )
        group = groups.get(key)
        if group is None:
            groups[key] = MeetingDocumentGroup(
                doc_date=row.get("doc_date"),
                body_name=name,
                event_meeting_id=row.get("event_meeting_id"),
                documents=[doc],
            )
            continue
        group.documents.append(doc)
        if group.event_meeting_id is None:
            group.event_meeting_id = row.get("event_meeting_id")
    return list(groups.values())


@router.get(
    "/{jurisdiction_id}/meeting-documents",
    response_model=JurisdictionMeetingDocuments,
)
async def get_jurisdiction_meeting_documents(
    jurisdiction_id: str,
    jurisdiction_type: Optional[str] = None,
    limit: Optional[int] = Query(
        None, ge=1, le=500, description="Only the newest meetings, this many. Without it, all of them. The counts stay those of the whole place."
    ),
) -> JurisdictionMeetingDocuments:
    """Scraped agenda/minutes for a jurisdiction's meetings, grouped by meeting.

    Includes orphan documents (event_meeting_id IS NULL). Returns empty lists with
    a 200 (not 404) when the jurisdiction has no scraped meeting documents.
    """
    norm_jtype = _normalize_jurisdiction_type(jurisdiction_type)
    with tracer.start_as_current_span("get_jurisdiction_meeting_documents") as span:
        span.set_attribute("jurisdiction_id", jurisdiction_id)
        if norm_jtype:
            span.set_attribute("jurisdiction_type", norm_jtype)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_MEETING_DOCUMENTS_SQL, jurisdiction_id, norm_jtype)
        except Exception as exc:  # noqa: BLE001 — surface as 500, don't leak internals
            logger.error(
                "jurisdiction meeting documents query failed for {}: {}",
                jurisdiction_id,
                exc,
            )
            raise HTTPException(
                status_code=500, detail="Failed to load jurisdiction meeting documents"
            )

        rows = [dict(r) for r in rows if not (is_unsafe(r["body_name"]) or is_unsafe(r["meeting_title"]))]  # the listing's own words
        meetings = _group_meeting_documents(rows)
        span.set_attribute("meeting_count", len(meetings))
        span.set_attribute("document_count", len(rows))
        return JurisdictionMeetingDocuments(
            jurisdiction_id=jurisdiction_id,
            meeting_count=len(meetings),
            document_count=len(rows),
            meetings=meetings if limit is None else meetings[:limit],
        )
