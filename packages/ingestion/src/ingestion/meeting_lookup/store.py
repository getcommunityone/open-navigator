"""Postgres store for the meeting lookup (#3422). Creates its own two bronze tables; never drops anything."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date

import psycopg2
from loguru import logger

from ingestion.meeting_lookup.matcher import Candidate, Place
from ingestion.meeting_lookup.parser import Mention, strip_urls

DDL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.bronze_meeting_lookup_answer (
    answer_id bigserial PRIMARY KEY,
    state_code text NOT NULL,
    proposition_slug text NOT NULL,
    prompt text NOT NULL,
    pasted_text text NOT NULL,
    pasted_at timestamptz NOT NULL DEFAULT now(),
    status text NOT NULL DEFAULT 'matching',
    unparsed jsonb NOT NULL DEFAULT '[]'::jsonb,
    error text,
    matched_at timestamptz,
    topic text
);
CREATE TABLE IF NOT EXISTS bronze.bronze_meeting_lookup_meeting (
    meeting_lookup_id bigserial PRIMARY KEY,
    answer_id bigint NOT NULL REFERENCES bronze.bronze_meeting_lookup_answer (answer_id),
    place_text text NOT NULL,
    body_text text,
    meeting_date date,
    meeting_date_to date,
    date_text text,
    link text,
    jurisdiction_id text,
    video_id text,
    event_title text,
    event_date date,
    match_basis text NOT NULL DEFAULT 'pending',
    has_transcript boolean NOT NULL DEFAULT false,
    already_read boolean NOT NULL DEFAULT false,
    proposition_slug text
);
CREATE INDEX IF NOT EXISTS bronze_meeting_lookup_meeting_answer_idx
    ON bronze.bronze_meeting_lookup_meeting (answer_id);
"""

#: Columns added after the first release; added by the lock-safe helper, never by the DDL (#2345).
ADDED_COLUMNS = {
    "bronze.bronze_meeting_lookup_answer": {"topic": "text"},
    "bronze.bronze_meeting_lookup_meeting": {"proposition_slug": "text"},
}

PLACES_SQL = """
SELECT jurisdiction_id, name, jurisdiction_type FROM public.jurisdictions
WHERE state_code = %s AND is_government AND jurisdiction_type IN ('county', 'city', 'town')
  AND nullif(trim(name), '') IS NOT NULL
"""

CANDIDATES_SQL = """
SELECT e.video_id, e.event_date, e.title, e.jurisdiction_id, e.duration_minutes,
       (e.transcript_download_at IS NOT NULL
        OR EXISTS (SELECT 1 FROM gold.event_documents d WHERE d.video_id = e.video_id)) AS has_transcript,
       EXISTS (SELECT 1 FROM gold.meeting_reading r WHERE r.video_id = e.video_id) AS already_read
FROM bronze.bronze_event_youtube e
WHERE e.jurisdiction_id = %s AND e.event_date BETWEEN %s AND %s
ORDER BY e.event_date, e.video_id
"""

# Meetings only in gold.event_documents (#3426): its jurisdiction_name + state_code equal the jurisdiction's own.
# One row per video_id; event_date and state_code are indexed, and the transcript text is never selected.
DOCUMENT_CANDIDATES_SQL = """
SELECT DISTINCT ON (d.video_id) d.video_id, d.event_date, d.event_title,
       EXISTS (SELECT 1 FROM gold.meeting_reading r WHERE r.video_id = d.video_id) AS already_read
FROM public.jurisdictions j
JOIN gold.event_documents d ON d.state_code = j.state_code AND d.jurisdiction_name = j.name
WHERE j.jurisdiction_id = %s AND d.event_date BETWEEN %s AND %s AND d.video_id IS NOT NULL
ORDER BY d.video_id, d.event_date
"""


# #3463: one meeting by the video id in a recording link: our YouTube catalog first, then a transcript-only meeting.
VIDEO_SQL = """
SELECT e.video_id, e.event_date, e.title, e.jurisdiction_id, e.duration_minutes,
       (e.transcript_download_at IS NOT NULL
        OR EXISTS (SELECT 1 FROM gold.event_documents d WHERE d.video_id = e.video_id)) AS has_transcript,
       EXISTS (SELECT 1 FROM gold.meeting_reading r WHERE r.video_id = e.video_id) AS already_read
FROM bronze.bronze_event_youtube e
WHERE e.video_id = %s AND e.event_date IS NOT NULL
LIMIT 1
"""

# #3510: a government's Facebook video a person saved (bronze_manual_recording), by its recording_id 'facebook:<id>'.
MANUAL_VIDEO_SQL = """
SELECT r.recording_id, r.meeting_date, coalesce(r.title, ''), r.jurisdiction_id,
       (r.duration_seconds / 60)::int,
       EXISTS (SELECT 1 FROM gold.meeting_reading g WHERE g.video_id = r.recording_id) AS already_read
FROM bronze.bronze_manual_recording r
WHERE r.recording_id = %s AND r.meeting_date IS NOT NULL
LIMIT 1
"""

DOCUMENT_VIDEO_SQL = """
SELECT d.video_id, d.event_date, d.event_title,
       EXISTS (SELECT 1 FROM gold.meeting_reading r WHERE r.video_id = d.video_id) AS already_read
FROM gold.event_documents d
WHERE d.video_id = %s AND d.event_date IS NOT NULL
LIMIT 1
"""


@contextmanager
def connect(dsn: str | None = None):
    conn = psycopg2.connect(dsn or os.environ["OPEN_NAVIGATOR_DATABASE_URL"])
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def ensure_tables(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(DDL)
    conn.commit()
    from core_lib.db.lock_safe import ensure_columns

    for table, columns in ADDED_COLUMNS.items():
        ensure_columns(conn, table, columns)


VOID = "void"  # an answer set aside (#3438): kept, but no longer counted anywhere


def answered_pairs(conn) -> set[tuple[str, str]]:
    """The (state, slug) pairs answered in the current round: a prompt asking for the top 10 with a recording link
    (``pairs.is_current_round``, #3467). Older answers stay stored and matched; their topics are asked again."""
    from ingestion.meeting_lookup.pairs import ROUND_MARKS

    marks = " OR ".join("lower(prompt) LIKE %s" for _ in ROUND_MARKS)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT state_code, proposition_slug FROM bronze.bronze_meeting_lookup_answer "
            f"WHERE status <> 'void' AND lower(prompt) LIKE '%%recording link%%' AND ({marks})",
            tuple(f"%{m}%" for m in ROUND_MARKS),
        )
        return {(r[0], r[1]) for r in cur.fetchall()}


def state_places(conn, state_code: str) -> list[Place]:
    with conn.cursor() as cur:
        cur.execute(PLACES_SQL, (state_code.upper(),))
        return [Place(*r) for r in cur.fetchall()]


def fetch_candidates(
    conn, jurisdiction_id: str, d_from: date, d_to: date
) -> list[Candidate]:
    with conn.cursor() as cur:
        cur.execute(CANDIDATES_SQL, (jurisdiction_id, d_from, d_to))
        out = [
            Candidate(r[0], r[1], r[2] or "", r[3], r[4], bool(r[5]), bool(r[6]))
            for r in cur.fetchall()
        ]
        seen = {c.video_id for c in out}
        cur.execute(DOCUMENT_CANDIDATES_SQL, (jurisdiction_id, d_from, d_to))
        for r in cur.fetchall():
            if r[0] not in seen:
                seen.add(r[0])
                out.append(
                    Candidate(
                        r[0], r[1], r[2] or "", jurisdiction_id, None, True, bool(r[3])
                    )
                )
        out.sort(key=lambda c: (c.event_date, c.video_id))
        return out


def fetch_by_video(conn, video_id: str) -> Candidate | None:
    """The meeting a YouTube recording link points to, if we hold it (#3463). A transcript-only meeting has no
    jurisdiction of its own here (""), so it is taken for the place Google named. #3510: a ``facebook:<id>`` key is a
    government's Facebook video a person saved; it counts as transcribed once it has been read."""
    with conn.cursor() as cur:
        if video_id.startswith("facebook:"):
            cur.execute(MANUAL_VIDEO_SQL, (video_id,))
            r = cur.fetchone()
            if not r:
                return None
            return Candidate(r[0], r[1], r[2] or "", r[3] or "", r[4], bool(r[5]), bool(r[5]))
        cur.execute(VIDEO_SQL, (video_id,))
        r = cur.fetchone()
        if r:
            return Candidate(
                r[0], r[1], r[2] or "", r[3] or "", r[4], bool(r[5]), bool(r[6])
            )
        cur.execute(DOCUMENT_VIDEO_SQL, (video_id,))
        r = cur.fetchone()
        if r:
            return Candidate(r[0], r[1], r[2] or "", "", None, True, bool(r[3]))
    return None


def insert_answer(
    conn,
    state: str,
    slug: str,
    prompt: str,
    text: str,
    unparsed: list[str],
    topic: str | None = None,
) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO bronze.bronze_meeting_lookup_answer "
            "(state_code, proposition_slug, prompt, pasted_text, unparsed, topic) VALUES (%s,%s,%s,%s,%s,%s) "
            "RETURNING answer_id",
            (state.upper(), slug, prompt, text, json.dumps(unparsed), topic),
        )
        return cur.fetchone()[0]


def insert_mentions(
    conn, answer_id: int, mentions: list[Mention], slugs: list[str | None] | None = None
) -> list[int]:
    """One row per mention; ``slugs[i]`` is the question slug of ``mentions[i]`` (None when not known)."""
    ids: list[int] = []
    slugs = slugs or [None] * len(mentions)
    with conn.cursor() as cur:
        for m, slug in zip(mentions, slugs, strict=True):
            cur.execute(
                "INSERT INTO bronze.bronze_meeting_lookup_meeting "
                "(answer_id, place_text, body_text, meeting_date, meeting_date_to, date_text, link, proposition_slug) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING meeting_lookup_id",
                (
                    answer_id,
                    m.place_text,
                    m.body_text,
                    m.date_from,
                    m.date_to,
                    m.date_text,
                    m.link,
                    slug,
                ),
            )
            ids.append(cur.fetchone()[0])
    return ids


def answer_state(conn, answer_id: int) -> str | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT state_code FROM bronze.bronze_meeting_lookup_answer WHERE answer_id = %s",
            (answer_id,),
        )
        r = cur.fetchone()
        return r[0] if r else None


def pending_mentions(conn, answer_id: int) -> list[tuple[int, Mention, str | None]]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT meeting_lookup_id, place_text, body_text, meeting_date, meeting_date_to, date_text, link, "
            "proposition_slug "
            "FROM bronze.bronze_meeting_lookup_meeting WHERE answer_id = %s ORDER BY meeting_lookup_id",
            (answer_id,),
        )
        return [
            (
                r[0],
                Mention(
                    strip_urls(r[1]) or "",
                    strip_urls(r[2]),
                    r[3],
                    r[4],
                    strip_urls(r[5]),
                    r[6],
                    "",
                ),
                r[7],
            )
            for r in cur.fetchall()
        ]


def reset_answer(conn, answer_id: int) -> int:
    """Back to pending for a rematch (#3426): the parsed text is kept (URLs stripped), the match is cleared.

    A range mention earlier wrote extra rows with the same parsed fields. They stay and are reused by
    ``assistant.match_answer`` (one group of identical rows = one mention), so a rematch never duplicates rows.
    Returns the number of rows reset.
    """
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE bronze.bronze_meeting_lookup_meeting SET jurisdiction_id=NULL, video_id=NULL, event_title=NULL, "
            "event_date=NULL, match_basis='pending', has_transcript=false, already_read=false, "
            "place_text=regexp_replace(place_text, '\\s*\\(\\s*https?://[^)]*\\)', '', 'gi'), "
            "body_text=regexp_replace(body_text, '\\s*\\(\\s*https?://[^)]*\\)', '', 'gi'), "
            "date_text=regexp_replace(date_text, '\\s*\\(\\s*https?://[^)]*\\)', '', 'gi') "
            "WHERE answer_id=%s",
            (answer_id,),
        )
        n = cur.rowcount
        cur.execute(
            "UPDATE bronze.bronze_meeting_lookup_answer SET status='matching', error=NULL, matched_at=NULL "
            "WHERE answer_id=%s",
            (answer_id,),
        )
        return n


def supersede(conn, row_ids: list[int]) -> None:
    """Rows a rematch no longer needs (it found fewer results than the earlier run's range): hidden from the report."""
    if row_ids:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE bronze.bronze_meeting_lookup_meeting SET match_basis='superseded', jurisdiction_id=NULL, "
                "video_id=NULL, event_title=NULL, event_date=NULL, has_transcript=false, already_read=false "
                "WHERE meeting_lookup_id = ANY(%s)",
                (row_ids,),
            )


def write_match(
    conn,
    row_id: int,
    answer_id: int,
    mention: Mention,
    match,
    *,
    first: bool,
    slug: str | None = None,
) -> None:
    """The first result of a mention updates its pending row; further results (a range) become new rows."""
    c = match.candidate
    vals = (
        match.place.jurisdiction_id
        if match.place
        else ((match.candidate.jurisdiction_id or None) if match.candidate else None),
        match.video_id,
        c.title if c else None,
        c.event_date if c else None,
        match.basis,
        bool(c and c.has_transcript),
        bool(c and c.already_read),
    )
    with conn.cursor() as cur:
        if first:
            cur.execute(
                "UPDATE bronze.bronze_meeting_lookup_meeting SET jurisdiction_id=%s, video_id=%s, event_title=%s, "
                "event_date=%s, match_basis=%s, has_transcript=%s, already_read=%s WHERE meeting_lookup_id=%s",
                (*vals, row_id),
            )
        else:
            cur.execute(
                "INSERT INTO bronze.bronze_meeting_lookup_meeting (answer_id, place_text, body_text, meeting_date, "
                "meeting_date_to, date_text, link, jurisdiction_id, video_id, event_title, event_date, match_basis, "
                "has_transcript, already_read, proposition_slug) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    answer_id,
                    mention.place_text,
                    mention.body_text,
                    mention.date_from,
                    mention.date_to,
                    mention.date_text,
                    mention.link,
                    *vals,
                    slug,
                ),
            )


def set_status(conn, answer_id: int, status: str, error: str | None = None) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE bronze.bronze_meeting_lookup_answer SET status=%s, error=%s, "
            "matched_at = CASE WHEN %s = 'matching' THEN NULL ELSE now() END WHERE answer_id=%s",
            (status, error, status, answer_id),
        )


_POOL: ThreadPoolExecutor | None = None


def pool(workers: int = 4) -> ThreadPoolExecutor:
    """One shared pool: several submits run at once, each worker on its own connection."""
    global _POOL
    if _POOL is None:
        _POOL = ThreadPoolExecutor(
            max_workers=workers, thread_name_prefix="meeting-lookup"
        )
        logger.info("Meeting lookup pool: {} workers", workers)
    return _POOL
