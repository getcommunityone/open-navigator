"""Postgres store for recordings saved by hand (#3465). Creates its one bronze table; never drops anything."""

from __future__ import annotations

from datetime import date
from typing import Any

DDL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.bronze_manual_recording (
    recording_id text PRIMARY KEY,
    platform text NOT NULL,
    source_url text NOT NULL,
    meeting_lookup_id bigint,
    jurisdiction_id text NOT NULL,
    meeting_date date NOT NULL,
    title text,
    duration_seconds integer,
    file_path text NOT NULL,
    fetched_at timestamptz NOT NULL DEFAULT now()
);
"""

UPSERT_SQL = """
INSERT INTO bronze.bronze_manual_recording
    (recording_id, platform, source_url, meeting_lookup_id, jurisdiction_id, meeting_date, title, duration_seconds,
     file_path, fetched_at)
VALUES (%(recording_id)s, %(platform)s, %(source_url)s, %(meeting_lookup_id)s, %(jurisdiction_id)s, %(meeting_date)s,
        %(title)s, %(duration_seconds)s, %(file_path)s, now())
ON CONFLICT (recording_id) DO UPDATE SET
    source_url = EXCLUDED.source_url, meeting_lookup_id = EXCLUDED.meeting_lookup_id,
    jurisdiction_id = EXCLUDED.jurisdiction_id, meeting_date = EXCLUDED.meeting_date, title = EXCLUDED.title,
    duration_seconds = EXCLUDED.duration_seconds, file_path = EXCLUDED.file_path, fetched_at = now()
"""

# Lookup meetings (#3422) we hold no recording of: no video matched, and nothing saved by hand for that row yet.
UNHELD_SQL = """
SELECT m.meeting_lookup_id, m.place_text, m.body_text, m.meeting_date, m.link, m.jurisdiction_id, j.name AS place,
       m.proposition_slug
FROM bronze.bronze_meeting_lookup_meeting AS m
JOIN bronze.bronze_meeting_lookup_answer AS a USING (answer_id)
LEFT JOIN public.jurisdictions AS j ON j.jurisdiction_id = m.jurisdiction_id
WHERE a.state_code = %s AND a.status NOT IN ('matching', 'void') AND m.match_basis <> 'superseded'
  AND m.video_id IS NULL
  AND NOT EXISTS (SELECT 1 FROM bronze.bronze_manual_recording r WHERE r.meeting_lookup_id = m.meeting_lookup_id)
ORDER BY m.meeting_date DESC NULLS LAST, m.place_text
"""

SAVED_SQL = """
SELECT r.recording_id, r.file_path, r.meeting_date, r.duration_seconds, r.source_url, j.name AS place, j.state_code
FROM bronze.bronze_manual_recording AS r
JOIN public.jurisdictions AS j ON j.jurisdiction_id = r.jurisdiction_id
WHERE (%(state)s::text IS NULL OR j.state_code = %(state)s)
ORDER BY r.meeting_date
"""

JURISDICTION_SQL = (
    "SELECT name, state_code FROM public.jurisdictions WHERE jurisdiction_id = %s"
)


def ensure_table(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(DDL)
    conn.commit()


def save(conn, row: dict[str, Any]) -> None:
    with conn.cursor() as cur:
        cur.execute(UPSERT_SQL, row)
    conn.commit()


def _rows(conn, sql: str, params: Any) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def unheld_meetings(conn, state_code: str) -> list[dict[str, Any]]:
    rows = _rows(conn, UNHELD_SQL, (state_code.upper(),))
    for r in rows:
        if isinstance(r.get("meeting_date"), date):
            r["meeting_date"] = r["meeting_date"].isoformat()
    return rows


def saved_recordings(conn, state_code: str | None = None) -> list[dict[str, Any]]:
    return _rows(conn, SAVED_SQL, {"state": state_code.upper() if state_code else None})


def jurisdiction(conn, jurisdiction_id: str) -> tuple[str, str] | None:
    with conn.cursor() as cur:
        cur.execute(JURISDICTION_SQL, (jurisdiction_id,))
        row = cur.fetchone()
    return (row[0], row[1]) if row else None
