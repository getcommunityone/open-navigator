"""Fetch and load VidNavigator transcripts for archive.org meetings (#4901, #4883).

Uses the VidNavigator API (https://api.vidnavigator.com/v1/transcript, ``VIDNAVIGATOR_API_KEY``) to fetch
timestamped transcripts for matched government meetings that lack captions on archive.org.

Rules:
- One request at a time, polite ``--min-interval`` pause (default 0.5s).
- Stops immediately on HTTP 403 or 429 (``VidNavigatorBlocked``).
- Never logs or prints ``VIDNAVIGATOR_API_KEY``.
- Caches every JSON response under ``data/cache/vidnavigator/<youtube_video_id>.json``.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import httpx
import psycopg2
from psycopg2.extras import Json

API_URL = "https://api.vidnavigator.com/v1/transcript"
DEFAULT_CACHE_DIR = Path("data/cache/vidnavigator")

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS bronze.internet_archive_transcript (
    identifier text PRIMARY KEY,
    youtube_video_id text NOT NULL,
    source text NOT NULL DEFAULT 'vidnavigator',
    segment_count integer NOT NULL,
    duration_seconds double precision,
    segments jsonb NOT NULL,
    fetched_at timestamptz NOT NULL DEFAULT now()
);
"""

UPSERT_SQL = """
INSERT INTO bronze.internet_archive_transcript (
    identifier, youtube_video_id, source, segment_count, duration_seconds, segments, fetched_at
) VALUES (%s, %s, 'vidnavigator', %s, %s, %s, now())
ON CONFLICT (identifier) DO UPDATE SET
    youtube_video_id = EXCLUDED.youtube_video_id,
    source = EXCLUDED.source,
    segment_count = EXCLUDED.segment_count,
    duration_seconds = EXCLUDED.duration_seconds,
    segments = EXCLUDED.segments,
    fetched_at = now();
"""


class VidNavigatorBlocked(RuntimeError):
    """Raised when VidNavigator returns HTTP 403 or 429."""


def parse_vidnavigator_payload(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], float | None]:
    """Normalize a VidNavigator /v1/transcript JSON payload into (segments, duration_seconds)."""
    data = payload.get("data") or {}
    raw_segments = data.get("transcript") or []
    segments: list[dict[str, Any]] = []
    for seg in raw_segments:
        text = str(seg.get("text") or "").strip()
        if not text:
            continue
        start = float(seg.get("start") or 0.0)
        end = float(seg.get("end") or start)
        segments.append({"start": round(start, 2), "end": round(end, 2), "text": text})
    duration = (data.get("video_info") or {}).get("duration")
    duration_f = float(duration) if duration is not None else None
    return segments, duration_f


def fetch_transcript(
    client: httpx.Client,
    api_key: str,
    youtube_video_id: str,
) -> dict[str, Any] | None:
    """Fetch one transcript from VidNavigator. Returns None on 404 (not available); raises on 403/429."""
    resp = client.post(
        API_URL,
        headers={"X-API-Key": api_key, "Content-Type": "application/json"},
        json={"video_url": f"https://www.youtube.com/watch?v={youtube_video_id}"},
        timeout=60,
    )
    if resp.status_code in (403, 429):
        raise VidNavigatorBlocked(f"HTTP {resp.status_code} from VidNavigator for {youtube_video_id}")
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


def load_cached_into_db(
    conn: Any,
    cache_dir: Path,
    rows: Sequence[tuple[str, str]],
) -> int:
    """Upsert all cached VidNavigator transcripts matching (identifier, youtube_video_id) rows."""
    loaded = 0
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
        for ident, yt_id in rows:
            path = cache_dir / f"{yt_id}.json"
            if not path.exists():
                continue
            payload = json.loads(path.read_text(encoding="utf-8"))
            segments, duration = parse_vidnavigator_payload(payload)
            if not segments:
                continue
            cur.execute(UPSERT_SQL, (ident, yt_id, len(segments), duration, Json(segments)))
            loaded += 1
    conn.commit()
    return loaded


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch/load VidNavigator transcripts for archive.org meetings.")
    parser.add_argument("--jurisdictions", nargs="+", default=["atlanta_1304000", "tuscaloosa_0177256", "fulton_13121"])
    parser.add_argument("--since", default="2026-11-20")
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument("--min-interval", type=float, default=0.5)
    parser.add_argument("--load-only", action="store_true", help="Only load cached JSON files into Postgres.")
    parser.add_argument("--dsn", default=os.environ.get("OPEN_NAVIGATOR_DATABASE_URL", ""))
    args = parser.parse_args(argv)

    if not args.dsn:
        raise RuntimeError("Set OPEN_NAVIGATOR_DATABASE_URL or pass --dsn.")

    conn = psycopg2.connect(args.dsn)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT identifier, youtube_video_id
            FROM public.meeting_internet_archive
            WHERE jurisdiction_id = ANY(%s)
              AND meeting_date >= %s
              AND youtube_video_id IS NOT NULL
            ORDER BY jurisdiction_id, meeting_date DESC, identifier
            """,
            (args.jurisdictions, args.since),
        )
        rows: list[tuple[str, str]] = cur.fetchall()

    args.cache_dir.mkdir(parents=True, exist_ok=True)
    if not args.load_only:
        api_key = os.environ.get("VIDNAVIGATOR_API_KEY", "")
        if not api_key:
            raise RuntimeError("Set VIDNAVIGATOR_API_KEY to fetch transcripts.")
        with httpx.Client() as client:
            for _ident, yt_id in rows:
                dest = args.cache_dir / f"{yt_id}.json"
                if dest.exists():
                    continue
                for attempt in range(2):
                    try:
                        payload = fetch_transcript(client, api_key, yt_id)
                        break
                    except (httpx.RemoteProtocolError, httpx.ReadTimeout):
                        if attempt == 1:
                            payload = None
                        else:
                            time.sleep(2.0)
                if payload is not None:
                    dest.write_text(json.dumps(payload), encoding="utf-8")
                time.sleep(max(0.0, args.min_interval))

    loaded = load_cached_into_db(conn, args.cache_dir, rows)
    print(f"Loaded {loaded} VidNavigator transcripts into bronze.internet_archive_transcript")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
