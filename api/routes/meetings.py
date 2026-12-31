"""
Meeting transcript endpoint, backed by public.event_documents.

Powers the in-page video player on the decision / legislation drilldowns: the
client embeds the meeting recording (react-player) and renders the timed
transcript segments as clickable cues that seek the player to that moment.

GRAIN: event_documents may carry >1 doc per video_id, so we filter to
document_type='transcript' and LIMIT 1. `segments` is a JSONB array of timed
cues; we expose the minimal {start, text} shape the player needs.

SEGMENT SHAPE: two shapes are in the wild and both are tolerated:
  - dev/local: long form {"start", "duration", "text"}
  - Neon serving: slimmed form {"s": <start_seconds>, "t": <text>}
`_coerce_segments` reads start from `s` OR `start` and text from `t` OR `text`.

This reads only analyzed meetings (~6,397) since the 8.3 GB
bronze.bronze_event_youtube_transcript table is NOT mirrored to the Neon serving
DB; reduced cue coverage is the accepted product tradeoff.

The pool registers no JSON codec, so asyncpg returns JSONB as raw text — we
json.loads() it here.
"""
from __future__ import annotations

import json
import math
import re
from typing import Any, List, Literal, Optional

from fastapi import APIRouter, HTTPException, Path
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.meeting_actions import (
    OPENPUBLICA_VOTES_SQL,
    SPOKEN_VOTES_SQL,
    UNCONTESTED_SQL,
    MeetingAction,
    from_openpublica,
    from_recording,
    item_keys,
    openpublica_count,
    with_spoken_counts,
)
from api.content_safety import is_unsafe_speech
from api.headline import HEADLINE_COLS, HeadlineFields, headline_fields, headline_join
from api.meeting_type import (
    meeting_type_available,
    meeting_type_by_video_sql,
    meeting_type_label,
)
from api.provenance import Provenance, build_provenance
from api.record_place import record_place, recording_details
from api.routes import openpublica_meetings
from api.routes.search_postgres import get_db_pool
from core_lib.privacy import default_redactor, is_school_board
from api.privacy_redaction import (
    DECISION_JSON_FIELDS,
    SNIPPET_FIELDS,
    TEXT_FIELDS,
    WithDecisionSentence,
    ensure_officials,
    officials_for,
    redact_payload,
    redact_response,
)

router = APIRouter(prefix="/meeting", tags=["meeting"])

tracer = trace.get_tracer(__name__)


class TranscriptCue(BaseModel):
    """A single timed transcript line. `start` is seconds from the video start."""
    start: float
    text: str


class MeetingTranscript(BaseModel):
    """Timed transcript for a meeting recording, keyed by YouTube video_id."""
    video_id: str
    has_transcript: bool
    language: Optional[str] = None
    segment_count: int = 0
    segments: List[TranscriptCue] = []


_TRANSCRIPT_SQL = """
    SELECT
        video_id,
        language,
        segments,
        state_code,
        jurisdiction_name,
        jurisdiction_type,
        event_title,
        (segments IS NOT NULL AND jsonb_array_length(segments) > 0) AS has_transcript
    FROM public.event_documents
    WHERE video_id = $1
      AND document_type = 'transcript'
    LIMIT 1
"""


def _coerce_segments(value: Any) -> List[TranscriptCue]:
    """Normalize the JSONB `segments` array to a clean list of timed cues.

    Accepts BOTH segment shapes (see module docstring):
      - long form {"start", "duration", "text"} (dev/local)
      - slimmed form {"s": <start_seconds>, "t": <text>} (Neon serving)
    Start is read from `s` OR `start`, text from `t` OR `text`; `start` is kept
    as seconds (float) in the output cue.

    Tolerates already-parsed lists, raw JSON text, missing/invalid entries, and
    non-numeric starts — anything unusable is dropped rather than 500ing.
    """
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (json.JSONDecodeError, ValueError):
            return []
    if not isinstance(value, list):
        return []

    cues: List[TranscriptCue] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        # Slimmed Neon shape uses `s`/`t`; dev long form uses `start`/`text`.
        start = item.get("s")
        if start is None:
            start = item.get("start")
        text = item.get("t")
        if text is None:
            text = item.get("text")
        if start is None or not isinstance(text, str) or not text.strip():
            continue
        try:
            start_f = float(start)
        except (TypeError, ValueError):
            continue
        cues.append(TranscriptCue(start=start_f, text=text.strip()))
    return cues


async def _openpublica_transcript_fallback(
    video_id: str,
    row: Any,
    span: Any,
) -> MeetingTranscript:
    """Fall back to Open Publica's transcript route when event_documents lacks timed segments (#5801)."""
    op_id = video_id.split(":", 1)[1]
    if not openpublica_meetings._MEETING_ID_RE.fullmatch(op_id):
        return MeetingTranscript(video_id=video_id, has_transcript=False)
    span.set_attribute("meeting.openpublica_fallback", True)
    try:
        op = await openpublica_meetings.get_openpublica_transcript(op_id)
    except HTTPException as exc:
        span.set_attribute("meeting.openpublica_fallback_status", exc.status_code)
        if exc.status_code == 503:
            logger.warning("Open Publica transcript rate-limited for {}", op_id)
        return MeetingTranscript(video_id=video_id, has_transcript=False)
    raw_cues: list[TranscriptCue] = []
    for s in op.segments:
        if s.start is None or not isinstance(s.text, str) or not s.text.strip():
            continue
        start_f = float(s.start)
        if not math.isfinite(start_f):
            continue
        raw_cues.append(TranscriptCue(start=start_f, text=s.text.strip()))
    if not raw_cues:
        return MeetingTranscript(video_id=video_id, has_transcript=False)
    state_code = (row.get("state_code") if row is not None else None) or op.state_code
    jurisdiction_name = (row.get("jurisdiction_name") if row is not None else None) or op.jurisdiction_name
    jurisdiction_type = row.get("jurisdiction_type") if row is not None else None
    event_title = (row.get("event_title") if row is not None else None) or op.body_name
    await ensure_officials()
    cleaned = default_redactor().redact_segments(
        [c.text for c in raw_cues],
        official_names=officials_for(state_code, jurisdiction_name),
        school=is_school_board(jurisdiction_name, jurisdiction_type, event_title),
    )
    segments = [
        TranscriptCue(start=c.start, text=t)
        for c, t in zip(raw_cues, cleaned)
        if t.strip() and not is_unsafe_speech(t)
    ]
    span.set_attribute("meeting.segment_count", len(segments))
    return MeetingTranscript(
        video_id=video_id,
        has_transcript=len(segments) > 0,
        language=row.get("language") if row is not None else None,
        segment_count=len(segments),
        segments=segments,
    )


@router.get("/{video_id}/transcript", response_model=MeetingTranscript)
async def get_meeting_transcript(
    video_id: str = Path(
        ..., description="YouTube video id, 'openpublica:<id>', or 'ia:<archive.org identifier>', of the meeting recording"
    ),
) -> MeetingTranscript:
    """
    Return the timed transcript for a meeting recording so the client can render
    clickable cues that seek the embedded player.

    For ``openpublica:<id>`` recordings whose ``event_documents.segments`` is null
    or empty, falls back to Open Publica's transcript endpoint (#5801), redacting
    personal info and omitting unsafe spoken cues.

    Returns has_transcript=false with an empty segment list (HTTP 200) when no
    transcript row exists — the player still embeds, just without cues.
    """
    with tracer.start_as_current_span("meeting-transcript") as span:
        span.set_attribute("meeting.video_id", video_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                with tracer.start_as_current_span("meeting-transcript.query"):
                    row = await conn.fetchrow(_TRANSCRIPT_SQL, video_id)

            if row is None:
                span.set_attribute("meeting.found", False)
                if video_id.startswith("openpublica:"):
                    return await _openpublica_transcript_fallback(video_id, None, span)
                return MeetingTranscript(video_id=video_id, has_transcript=False)

            span.set_attribute("meeting.found", True)
            segments = _coerce_segments(row["segments"])
            if not segments and video_id.startswith("openpublica:"):
                return await _openpublica_transcript_fallback(video_id, row, span)
            # Private residents' full names -> "First L.", home addresses -> "(address removed)" (#1468, #4420).
            await ensure_officials()
            cleaned = default_redactor().redact_segments(
                [c.text for c in segments],
                official_names=officials_for(row.get("state_code"), row.get("jurisdiction_name")),
                school=is_school_board(row.get("jurisdiction_name"), row.get("jurisdiction_type"), row.get("event_title")),
            )
            segments = [TranscriptCue(start=c.start, text=t) for c, t in zip(segments, cleaned)]
            span.set_attribute("meeting.segment_count", len(segments))

            logger.info("🎬 Meeting transcript {} -> {} cues", video_id, len(segments))
            return MeetingTranscript(
                video_id=row["video_id"],
                has_transcript=bool(row["has_transcript"]) and len(segments) > 0,
                language=row["language"],
                segment_count=len(segments),
                segments=segments,
            )

        except Exception as e:
            span.record_exception(e)
            logger.error("Meeting transcript error for {}: {}", video_id, e)
            raise HTTPException(status_code=500, detail="Failed to load meeting transcript")


# ---------------------------------------------------------------------------
# Meeting detail (by event_meeting_id) — the real drilldown target for homepage
# "Raised Eyebrows" flags: /meetings/{event_meeting_id}?item=FINxxx. Lists the
# meeting's decisions + financial items so a flagged spend lands on its source.
# ---------------------------------------------------------------------------
class MeetingDecision(WithDecisionSentence):
    event_decision_id: str
    headline: Optional[str] = None
    outcome: Optional[str] = None
    primary_theme: Optional[str] = None
    # The recorded count (#5569); null when the record gives none, never 0 in its place.
    vote_yes: Optional[int] = None
    vote_no: Optional[int] = None


class MeetingFinancialItem(BaseModel):
    event_financial_item_id: str
    financial_item_id: Optional[str] = None
    event_description: Optional[str] = None
    amount: Optional[float] = None
    amount_type: Optional[str] = None


class MeetingDocument(BaseModel):
    document_type: str
    document_url: str
    doc_date: Optional[str] = None
    body_name: Optional[str] = None


SummarySource = Literal["claude_pass2", "event_meeting", "openpublica"]


class MeetingSummary(BaseModel):
    """The one summary the meeting page shows under the video (#3090).

    Picked in this order: ``claude_pass2`` (the checked Claude Pass 2 reading in ``meeting_reading``, #3076), else
    ``event_meeting`` (``event_meeting.meeting_summary``, the AI summary of the recording), else ``openpublica``
    (Open Publica's AI summary of the same recording). ``model`` and ``made_at`` are what the source recorded,
    null when it recorded none. The whole object is null when no source has a summary: nothing is made up.
    """
    text: str
    source: SummarySource
    model: str | None = None
    made_at: str | None = None


class MeetingOpenPublicaTopic(BaseModel):
    topic: str
    conversation_percentage: Optional[float] = None


class MeetingOpenPublicaCopy(BaseModel):
    """Open Publica's copy of the same meeting (#3218): their AI summary and topics, credited with a link.

    Found by ``meeting_source_map`` (the same ``meeting_key``: same recording, same Granicus clip, or the same spoken
    lines in both transcripts), else by Open Publica naming this YouTube video as its source. Null when they have none.
    """
    meeting_id: str
    title: Optional[str] = None
    meeting_date: Optional[str] = None
    summary: Optional[str] = None
    topics: List[MeetingOpenPublicaTopic] = []
    openpublica_url: str


class MeetingByVideo(HeadlineFields):
    """The meeting page for one recording (#3090): ``/meetings/video/:videoId`` redirects to it.

    ``video_id`` is the meeting's main copy (#3218): for an Open Publica id merged onto a YouTube meeting, that YouTube
    id. ``event_meeting_id`` is null when the main copy has no analysed meeting page; the link then goes to
    ``/meetings/video/<video_id>``. With no meeting page, the recording's light AI headline (``headline_*``, #1846,
    #2602) comes back when ``meeting_headline`` holds one, so the video page can show it below the player, labelled.
    With no meeting page, the recording's own title, day and town come too when a meeting list holds them (#5569).
    """
    video_id: str
    event_meeting_id: Optional[int] = None
    title: Optional[str] = None
    meeting_date: Optional[str] = None
    jurisdiction_name: Optional[str] = None
    state_code: Optional[str] = None
    # The town's page and what a follow of it is called; null unless it can be vouched for (api/record_place.py).
    jurisdiction_id: Optional[str] = None
    jurisdiction_place_name: Optional[str] = None


class MeetingDetail(HeadlineFields):
    event_meeting_id: int
    c1_event_id: Optional[str] = None
    body_name: Optional[str] = None
    jurisdiction_name: Optional[str] = None
    jurisdiction_type: Optional[str] = None
    state: Optional[str] = None
    state_code: Optional[str] = None
    meeting_date: Optional[str] = None
    video_id: Optional[str] = None
    # The town's page and what a follow of it is called (#5569); null unless it can be vouched for (api/record_place.py).
    jurisdiction_id: Optional[str] = None
    jurisdiction_place_name: Optional[str] = None
    meeting_type: Optional[str] = None  # normalized label; None when blank/UNKNOWN (#797)
    has_agenda: bool = False
    has_minutes: bool = False
    documents: List[MeetingDocument] = []
    decisions: List[MeetingDecision] = []
    # What else the meeting decided, with little or no debate (#5821); the page counts these with its decisions.
    other_actions: List[MeetingAction] = []
    financial_items: List[MeetingFinancialItem] = []
    # How the meeting's AI summary was made (#1099), the same facts as the decision page's footer (#798).
    provenance: Optional[Provenance] = None
    # The summary shown under the video (#3090); null when there is none.
    summary: MeetingSummary | None = None
    # What the transcript under the summary is made of: "speaker_turns" when the meeting was read by Pass 2 and at
    # least one turn is served (GET /api/meeting/{id}/turns), else YouTube's caption cues (#3090 part 2).
    transcript_kind: Literal["speaker_turns", "captions"] = "captions"
    # Open Publica's copy of the same meeting (#3218). The page shows its summary under ours, "Summary from
    # OpenPublica", unless it is already the main summary (``summary.source == "openpublica"``).
    openpublica: MeetingOpenPublicaCopy | None = None


class MeetingTurn(BaseModel):
    """One turn of the speaker-turn transcript (#3090 part 2), from ``public.meeting_reading_turn``.

    ``speaker_display`` is a roster-confirmed official's name, else "First L." or null. ``text`` is the name-filtered
    turn text, or null when the filter held it back to protect a private person. ``speaker_label`` is the transcript's
    own speaker id (no name), so a page can tell two unnamed speakers apart.
    """
    turn_id: str
    start_seconds: int
    end_seconds: int | None = None
    speaker_label: str | None = None
    speaker_role: Literal["official", "staff", "public", "unknown"] = "unknown"
    speaker_display: str | None = None
    text: str | None = None


def _meeting_iso_date(value: Any) -> Optional[str]:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


_MEETING_SQL = """
    SELECT
        event_meeting_id,
        c1_event_id,
        body_name,
        jurisdiction_name,
        jurisdiction_type,
        state,
        state_code,
        city,
        CASE WHEN COALESCE(NULLIF(event_date, ''), NULLIF(meeting_date, '')) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'
             THEN COALESCE(NULLIF(event_date, ''), NULLIF(meeting_date, '')) END AS meeting_date,
        video_id,
        meeting_summary,
        source_ai_model,
        extracted_at,
        __MEETING_TYPE__
    FROM event_meeting
    WHERE event_meeting_id = $1
"""

# Open Publica's copy of the same meeting (#3218): every Open Publica meeting meeting_source_map gives this recording's
# meeting_key, the best-evidenced first. Best-effort: the map or meeting_openpublica may not be published.
_MEETING_OPENPUBLICA_SQL = """
    SELECT o.meeting_id, o.title, k.meeting_date, o.summary, o.topics, o.openpublica_url
    FROM meeting_source_map k
    JOIN meeting_openpublica o ON o.meeting_id = substr(k.source_id, length('openpublica:') + 1)
    WHERE k.meeting_key = (SELECT meeting_key FROM meeting_source_map WHERE source_id = $1)
      AND k.source = 'openpublica' AND NULLIF(btrim(o.summary), '') IS NOT NULL
    ORDER BY CASE k.match_rule WHEN 'same_recording' THEN 0 WHEN 'same_clip' THEN 1 ELSE 2 END,
             k.match_score DESC NULLS LAST, o.meeting_id
    LIMIT 1
"""

# Fallback when meeting_source_map isn't published: Open Publica names this YouTube video as its source (#2191).
_MEETING_OPENPUBLICA_BY_VIDEO_SQL = """
    SELECT meeting_id, title, meeting_date, summary, topics, openpublica_url
    FROM meeting_openpublica
    WHERE video_id = $1 AND NULLIF(btrim(summary), '') IS NOT NULL
    ORDER BY meeting_date DESC NULLS LAST, meeting_id
    LIMIT 1
"""

# Claude's checked Pass 2 summary of the same recording (#3076), preferred over every other summary (#3090 part 2).
# Best-effort: meeting_reading may not be published.
_MEETING_READING_SUMMARY_SQL = """
    SELECT summary_text, model, read_at
    FROM meeting_reading
    WHERE video_id = $1 AND NULLIF(btrim(summary_text), '') IS NOT NULL
    ORDER BY read_at DESC NULLS LAST, prompt_version DESC
    LIMIT 1
"""

# Whether the speaker-turn transcript has a served turn for the recording (#3090 part 2). Best-effort.
_MEETING_HAS_TURNS_SQL = """
    SELECT EXISTS (SELECT 1 FROM meeting_reading_turn WHERE video_id = $1 AND text IS NOT NULL)
"""

# The meeting the turns belong to, with the place facts the privacy redaction needs.
_MEETING_FOR_TURNS_SQL = """
    SELECT video_id, state_code, jurisdiction_name, jurisdiction_type, body_name
    FROM event_meeting
    WHERE event_meeting_id = $1
"""

# The speaker-turn transcript (#3090 part 2): already privacy-filtered in dbt (meeting_reading_turn).
_MEETING_TURNS_SQL = """
    SELECT turn_id, start_seconds, end_seconds, speaker_label, speaker_role, speaker_display, text
    FROM meeting_reading_turn
    WHERE video_id = $1
    ORDER BY turn_no, turn_id
"""

# One recording's meeting page (#3090). A few recordings sit on two event_meeting rows; the one with a summary
# wins, then the lower id, so the redirect always lands on the same page.
_MEETING_BY_VIDEO_SQL = """
    SELECT event_meeting_id
    FROM event_meeting
    WHERE video_id = $1 AND event_meeting_id IS NOT NULL
    ORDER BY (NULLIF(btrim(meeting_summary), '') IS NOT NULL) DESC, event_meeting_id
    LIMIT 1
"""

# The main copy of a meeting (#3218): an Open Publica id ('openpublica:<id>') or another copy resolves to the
# meeting_key meeting_source_map gives it, so its link lands on the one meeting page.
# The light AI headline of a recording with no meeting page (#2602), shown on /meetings/video/:videoId.
_HEADLINE_BY_VIDEO_SQL = f"""
    SELECT {HEADLINE_COLS}
    FROM (SELECT $1::text AS video_id) v
    {headline_join('v.video_id')}
"""

_MEETING_KEY_SQL = """
    SELECT meeting_key FROM meeting_source_map WHERE source_id = $1
"""

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")
# An Open Publica copy's id in our catalogs (#3218): 'openpublica:<meeting_id>'.
_OPENPUBLICA_SOURCE_RE = re.compile(r"^openpublica:[A-Za-z0-9]{6,64}$")
# An archive.org recording's id (#5700): 'ia:<identifier>'. archive.org's own rule for an identifier.
_ARCHIVE_SOURCE_RE = re.compile(r"^ia:[A-Za-z0-9][A-Za-z0-9._-]{0,199}$")

# The main copy of an archive.org recording (#5700): the meeting's other recording when it is a copy of one, or its own YouTube
# video when that video's words are the ones we hold. A "Part 2" keeps its own page, as a YouTube one does (#3272).
_ARCHIVE_MAIN_SQL = """
    SELECT COALESCE(
        (SELECT k.meeting_key FROM meeting_source_map k WHERE k.source_id = $1 AND k.match_rule <> 'same_meeting_part'),
        (SELECT a.youtube_video_id
         FROM meeting_internet_archive a
         JOIN event_documents d ON d.video_id = a.youtube_video_id
         WHERE a.identifier = substr($1::text, 4)
         LIMIT 1)
    )
"""


def _is_recording(video_id: str) -> bool:
    """A recording with a page of its own: a YouTube video or an archive.org one."""
    return bool(_VIDEO_ID_RE.match(video_id) or _ARCHIVE_SOURCE_RE.match(video_id))


def _op_topics(raw: Any) -> List[MeetingOpenPublicaTopic]:
    """Open Publica's topics JSON ([{topic, conversation_percentage}]), largest share first; [] when unreadable."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return []
    out = [
        MeetingOpenPublicaTopic(topic=str(t["topic"]), conversation_percentage=t.get("conversation_percentage"))
        for t in (raw if isinstance(raw, list) else [])
        if isinstance(t, dict) and t.get("topic")
    ]
    out.sort(key=lambda t: -(t.conversation_percentage or 0))
    return out


def openpublica_copy(row: Any) -> MeetingOpenPublicaCopy | None:
    """The page's Open Publica block from a meeting_openpublica row, or None when there is no row or no link."""
    if row is None:
        return None
    get = row.get if hasattr(row, "get") else (lambda k: row[k])
    url = get("openpublica_url")
    if not url:
        return None
    return MeetingOpenPublicaCopy(
        meeting_id=str(get("meeting_id")),
        title=get("title"),
        meeting_date=_meeting_iso_date(get("meeting_date")),
        summary=(get("summary") or None),
        topics=_op_topics(get("topics")),
        openpublica_url=url,
    )


async def _action_rows(
    conn: Any, event_meeting_id: int, op_id: str | None, video_id: str | None
) -> tuple[list[Any], list[Any]]:
    """The items our reading lists as undebated, and Open Publica's outcomes with the counts heard in the recording
    (#5821). Never fails the page."""
    out: list[list[Any]] = []
    spoken_of = video_id if op_id else None
    for sql, key in (
        (UNCONTESTED_SQL, event_meeting_id), (OPENPUBLICA_VOTES_SQL, op_id), (SPOKEN_VOTES_SQL, spoken_of),
    ):
        try:
            out.append(list(await conn.fetch(sql, key)) if key is not None else [])
        except Exception as err:  # noqa: BLE001 - a table not published yet lists nothing
            logger.warning("Other actions unavailable for meeting {}: {}", event_meeting_id, err)
            out.append([])
    return out[0], with_spoken_counts(out[1], out[2])


async def _openpublica_row(conn: Any, video_id: str, event_meeting_id: int) -> Any:
    """Open Publica's copy of the meeting: by meeting_key, else by their source video. Never fails the page."""
    try:
        return await conn.fetchrow(_MEETING_OPENPUBLICA_SQL, video_id)
    except Exception as err:  # noqa: BLE001 - meeting_source_map not published: fall back to the source video
        logger.warning("meeting_source_map lookup failed for meeting {}: {}", event_meeting_id, err)
    try:
        return await conn.fetchrow(_MEETING_OPENPUBLICA_BY_VIDEO_SQL, video_id)
    except Exception as err:  # noqa: BLE001 - never fail the meeting for Open Publica
        logger.warning("Open Publica lookup failed for meeting {}: {}", event_meeting_id, err)
        return None


def pick_summary(row: Any, openpublica_summary: str | None, claude: Any = None) -> MeetingSummary | None:
    """The summary the page shows (#3090): Claude's Pass 2 summary (``claude``, a ``meeting_reading`` row), else our
    own meeting summary, else Open Publica's, else None. Nothing is made up."""
    cget = claude.get if hasattr(claude, "get") else (lambda _k: None)
    ctext = (cget("summary_text") or "").strip()
    if ctext:
        return MeetingSummary(
            text=ctext,
            source="claude_pass2",
            model=(cget("model") or None),
            made_at=_meeting_iso_date(cget("read_at")),
        )
    get = row.get if hasattr(row, "get") else (lambda _k: None)
    text = (get("meeting_summary") or "").strip()
    if text:
        return MeetingSummary(
            text=text,
            source="event_meeting",
            model=(get("source_ai_model") or None),
            made_at=_meeting_iso_date(get("extracted_at")),
        )
    op = (openpublica_summary or "").strip()
    if op:
        return MeetingSummary(text=op, source="openpublica")
    return None

# Decisions / financial items share the meeting's c1_event_id (the stable cross-
# table meeting key), so join on that rather than the per-row analysis_id.
_MEETING_DECISIONS_SQL = """
    SELECT event_decision_id, headline, decision_statement, outcome, primary_theme,
           CASE WHEN vote_tally->>'yes' ~ '^[0-9]+$' THEN (vote_tally->>'yes')::int END AS vote_yes,
           CASE WHEN vote_tally->>'no' ~ '^[0-9]+$' THEN (vote_tally->>'no')::int END AS vote_no
    FROM event_decision
    WHERE c1_event_id = $1
    ORDER BY headline
"""

_MEETING_FINANCIAL_SQL = """
    SELECT event_financial_item_id, financial_item_id, event_description,
           amount, amount_type
    FROM event_financial_item
    WHERE c1_event_id = $1
    ORDER BY amount DESC NULLS LAST
"""

# How the meeting's analysis was made (#1099). event_meeting_id is not the bronze analysis id (#2691),
# so the row is the preferred analysis of this meeting's video (#2695). Best-effort: the table may not
# be published yet, and a meeting with no video has no provenance row.
_MEETING_PROVENANCE_SQL = """
    SELECT video_id, ai_model, generated_at, analysis_tier, prompt_name, prompt_sha,
           transcript_source, analyses_for_meeting
    FROM event_analysis_provenance
    WHERE video_id = $1
    ORDER BY is_preferred DESC, generated_at DESC NULLS LAST
    LIMIT 1
"""

_MEETING_DOCUMENTS_SQL = """
    SELECT document_type, document_url, doc_date, body_name
    FROM event_meeting_document
    WHERE event_meeting_id = $1
    ORDER BY
        CASE document_type WHEN 'agenda' THEN 0 WHEN 'minutes' THEN 1 ELSE 2 END,
        doc_date NULLS LAST
"""


@router.get("/{event_meeting_id}", response_model=MeetingDetail)
async def get_meeting(event_meeting_id: int = Path(..., ge=1)) -> MeetingDetail:
    """Return one meeting (+ its decisions and financial items). 404 if absent."""
    with tracer.start_as_current_span("meeting-detail") as span:
        span.set_attribute("meeting.event_meeting_id", event_meeting_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                has_type = await meeting_type_available(conn)
                meeting_sql = _MEETING_SQL.replace(
                    "__MEETING_TYPE__", meeting_type_by_video_sql("event_meeting.video_id", has_type)
                )
                # The AI headline rides the same round trip (#1846): null when the meeting has none.
                row = await conn.fetchrow(
                    f"SELECT em.*, {HEADLINE_COLS} FROM ({meeting_sql}) em {headline_join('em.video_id')}",
                    event_meeting_id,
                )
                if row is None:
                    raise HTTPException(
                        status_code=404,
                        detail=f"No meeting found for event_meeting_id {event_meeting_id}",
                    )
                c1 = row["c1_event_id"]
                decisions = await conn.fetch(_MEETING_DECISIONS_SQL, c1) if c1 else []
                financial = await conn.fetch(_MEETING_FINANCIAL_SQL, c1) if c1 else []
                documents = await conn.fetch(
                    _MEETING_DOCUMENTS_SQL, event_meeting_id
                )
                town_id, town_name, town_state = await record_place(
                    conn, event_meeting_id,
                    state_code=row["state_code"], jurisdiction=row["jurisdiction_name"], city=row.get("city"),
                    body_name=row["body_name"],
                )
                prov_row = None
                if row["video_id"]:
                    try:
                        prov_row = await conn.fetchrow(_MEETING_PROVENANCE_SQL, row["video_id"])
                    except Exception as pv_err:  # noqa: BLE001 - never fail the meeting for the footer
                        logger.warning("provenance lookup failed for meeting {}: {}", event_meeting_id, pv_err)
                claude_row = None
                has_turns = False
                if row["video_id"]:
                    try:
                        claude_row = await conn.fetchrow(_MEETING_READING_SUMMARY_SQL, row["video_id"])
                    except Exception as cr_err:  # noqa: BLE001 - never fail the meeting for the Pass 2 summary
                        logger.warning("Pass 2 summary lookup failed for meeting {}: {}", event_meeting_id, cr_err)
                    try:
                        has_turns = bool(await conn.fetchval(_MEETING_HAS_TURNS_SQL, row["video_id"]))
                    except Exception as ht_err:  # noqa: BLE001 - the caption transcript still works
                        logger.warning("Speaker-turn lookup failed for meeting {}: {}", event_meeting_id, ht_err)
                op = None
                if row["video_id"]:
                    op = openpublica_copy(await _openpublica_row(conn, row["video_id"], event_meeting_id))
                undebated, op_votes = await _action_rows(
                    conn, event_meeting_id, op.meeting_id if op else None, row["video_id"]
                )
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("Meeting detail error for {}: {}", event_meeting_id, e)
            raise HTTPException(status_code=500, detail="Failed to load meeting")

        doc_models = [
            MeetingDocument(
                document_type=d["document_type"],
                document_url=d["document_url"],
                doc_date=_meeting_iso_date(d["doc_date"]),
                body_name=d["body_name"],
            )
            for d in documents
        ]
        logger.info(
            "🏛️ Meeting {} -> {} decisions, {} financial items, {} documents",
            event_meeting_id, len(decisions), len(financial), len(doc_models),
        )
        counts = [
            openpublica_count(op_votes, d["outcome"], d["headline"], d["decision_statement"])
            if d.get("vote_yes") is None and d.get("vote_no") is None else (d.get("vote_yes"), d.get("vote_no"))
            for d in decisions
        ]
        other_actions = from_recording(undebated) or from_openpublica(
            op_votes, op.summary if op else None,
            item_keys(*(d[k] for d in decisions for k in ("headline", "decision_statement"))), bool(decisions),
        )
        return await redact_response(MeetingDetail(
            event_meeting_id=row["event_meeting_id"],
            c1_event_id=c1,
            body_name=row["body_name"],
            jurisdiction_name=row["jurisdiction_name"],
            jurisdiction_type=row["jurisdiction_type"],
            state=row["state"],
            state_code=row["state_code"] or town_state,
            meeting_date=_meeting_iso_date(row["meeting_date"]),
            video_id=row["video_id"],
            jurisdiction_id=town_id,
            jurisdiction_place_name=town_name,
            meeting_type=meeting_type_label(row["meeting_type"]),
            has_agenda=any(d.document_type == "agenda" for d in doc_models),
            has_minutes=any(d.document_type == "minutes" for d in doc_models),
            documents=doc_models,
            decisions=[
                MeetingDecision(
                    event_decision_id=d["event_decision_id"],
                    headline=d["headline"],
                    decision_statement=d["decision_statement"],
                    outcome=d["outcome"],
                    primary_theme=d["primary_theme"],
                    vote_yes=yes,
                    vote_no=no,
                )
                for d, (yes, no) in zip(decisions, counts, strict=True)
            ],
            other_actions=other_actions,
            financial_items=[
                MeetingFinancialItem(
                    event_financial_item_id=f["event_financial_item_id"],
                    financial_item_id=f["financial_item_id"],
                    event_description=f["event_description"],
                    amount=float(f["amount"]) if f["amount"] is not None else None,
                    amount_type=f["amount_type"],
                )
                for f in financial
            ],
            provenance=build_provenance(
                dict(prov_row) if prov_row is not None else None, video_id=row["video_id"]
            ),
            summary=pick_summary(row, op.summary if op else None, claude_row),
            transcript_kind="speaker_turns" if has_turns else "captions",
            openpublica=op,
            **headline_fields(row),
        ), SNIPPET_FIELDS | {"event_description", "outcome"}, deep_fields=DECISION_JSON_FIELDS, one_record=True)


@router.get("/{event_meeting_id}/turns", response_model=list[MeetingTurn])
async def get_meeting_turns(event_meeting_id: int = Path(..., ge=1)) -> list[MeetingTurn]:
    """The speaker-turn transcript of one meeting (#3090 part 2): who spoke (role, and a name only where the privacy
    rules allow it), what they said, and when, in time order. Empty when the meeting wasn't read by Pass 2.

    The turns come privacy-filtered from ``meeting_reading_turn``. The served text also goes through the API's privacy
    redaction for the meeting's place. At a school board, a speaker who isn't an official or staff is shown by role only
    and their words are held back (``text`` null): a resident there may be a student (AGENTS.md, minors).
    """
    with tracer.start_as_current_span("meeting-turns") as span:
        span.set_attribute("meeting.event_meeting_id", event_meeting_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                meeting = await conn.fetchrow(_MEETING_FOR_TURNS_SQL, event_meeting_id)
                if meeting is None:
                    raise HTTPException(
                        status_code=404,
                        detail=f"No meeting found for event_meeting_id {event_meeting_id}",
                    )
                rows: list[Any] = []
                if meeting["video_id"]:
                    try:
                        rows = await conn.fetch(_MEETING_TURNS_SQL, meeting["video_id"])
                    except Exception as t_err:  # noqa: BLE001 - not published yet: no turns
                        logger.warning("Speaker turns unavailable for meeting {}: {}", event_meeting_id, t_err)
                        rows = []
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("Meeting turns error for {}: {}", event_meeting_id, e)
            raise HTTPException(status_code=500, detail="Failed to load the meeting transcript")

    get = meeting.get if hasattr(meeting, "get") else (lambda k: meeting[k])
    state_code, juris = get("state_code"), get("jurisdiction_name")
    school = is_school_board(juris, get("jurisdiction_type"), get("body_name"))
    turns: list[MeetingTurn] = []
    for r in rows:
        role = r["speaker_role"] if r["speaker_role"] in ("official", "staff", "public") else "unknown"
        display, text = r["speaker_display"], r["text"]
        if school and role not in ("official", "staff"):
            display, text = None, None
        turns.append(MeetingTurn(
            turn_id=r["turn_id"],
            start_seconds=int(r["start_seconds"] or 0),
            end_seconds=int(r["end_seconds"]) if r["end_seconds"] is not None else None,
            speaker_label=r["speaker_label"],
            speaker_role=role,
            speaker_display=display,
            text=text,
        ))
    await ensure_officials()
    redact_payload(turns, frozenset({"text"}), (state_code, juris, school), name_fields=frozenset())
    logger.info("🗣️ Meeting {} -> {} speaker turns", event_meeting_id, len(turns))
    return turns


@router.get("/by-video/{video_id}", response_model=MeetingByVideo, response_model_exclude_unset=True)
async def get_meeting_by_video(
    video_id: str = Path(..., description="YouTube video id, 'ia:<archive.org identifier>' or 'openpublica:<id>', of a meeting recording"),
) -> MeetingByVideo:
    """The meeting page for one recording (#3090), so ``/meetings/video/:videoId`` can redirect to ``/meetings/:id``.

    An Open Publica copy ('openpublica:<id>') and an archive.org one ('ia:<identifier>', #5700) resolve to their meeting's
    main copy first (#3218, ``meeting_source_map``), so their links land on the one meeting page. With no analysed page it gives what we hold on the recording: its light AI
    headline, and its title, day and town (#5569). 404 when we hold none of these: the page asked for stays as it is.
    """
    is_op = bool(_OPENPUBLICA_SOURCE_RE.match(video_id))
    if not is_op and not _is_recording(video_id):
        raise HTTPException(status_code=404, detail="No meeting page for this recording")
    with tracer.start_as_current_span("meeting-by-video") as span:
        span.set_attribute("meeting.video_id", video_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                key = video_id
                try:
                    # Not for a YouTube id: a "Part 2" video shares its meeting's key but keeps its own page (#3272).
                    if is_op:
                        key = (await conn.fetchval(_MEETING_KEY_SQL, video_id)) or video_id
                    elif _ARCHIVE_SOURCE_RE.match(video_id):
                        key = (await conn.fetchval(_ARCHIVE_MAIN_SQL, video_id)) or video_id
                except Exception as k_err:  # noqa: BLE001 - map not published: the recording is its own meeting
                    logger.warning("meeting_source_map lookup failed for {}: {}", video_id, k_err)
                emid = await conn.fetchval(_MEETING_BY_VIDEO_SQL, key) if _VIDEO_ID_RE.match(key) else None
                headline: dict[str, Any] = {}
                recording: dict[str, Any] = {}
                if emid is None and _is_recording(key):
                    try:
                        row = await conn.fetchrow(_HEADLINE_BY_VIDEO_SQL, key)
                        headline = headline_fields(row) if row is not None else {}
                    except Exception as h_err:  # noqa: BLE001 - no headline table: the page shows "No summary yet"
                        logger.warning("meeting_headline lookup failed for {}: {}", key, h_err)
                    recording = await recording_details(conn, key)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("Meeting by-video lookup failed for {}: {}", video_id, e)
            raise HTTPException(status_code=500, detail="Failed to look up the meeting")
    if emid is None and not headline and not recording and not (key != video_id and _is_recording(key)):
        raise HTTPException(status_code=404, detail="No meeting page for this recording")
    if emid is not None:
        found = MeetingByVideo(video_id=key, event_meeting_id=int(emid))
    else:
        found = MeetingByVideo(video_id=key, event_meeting_id=None, **headline, **recording)
    # Redacted like every other served headline (privacy: speaker names as "First L."), with the place's own rules (a school
    # board's are stricter, #2602).
    return await redact_response(
        found, TEXT_FIELDS | {"title"}, deep_fields=DECISION_JSON_FIELDS,
        state_code=recording.get("state_code"), jurisdiction=recording.get("jurisdiction_name"),
    )
