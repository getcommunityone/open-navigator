"""Load Open Publica governments and meetings into bronze (#2190, story #2186).

Tables (created on first run; PK and FK declared):

- ``bronze.bronze_openpublica_government``: one row per ``government_id``. ``meetings_fetched_at`` records when that
  government's meetings were last fully loaded, so an interrupted ``--meetings`` run resumes where it stopped.
- ``bronze.bronze_openpublica_meeting``: one row per ``meeting_id`` (FK ``government_id``). The record is kept
  verbatim in ``raw``; frequently used fields are typed columns. ``video_id`` is parsed from a YouTube ``source_url``
  so a meeting can be matched to our own recordings.

- ``bronze.bronze_openpublica_transcript``: one row per ``meeting_id`` (FK meeting) with the transcript's plain text
  and segment count (``--transcripts``; owner decision 2026-12-07 on #2186: we run our own analysis on them and use
  Open Publica's summaries to grade it). The timed segments go to the gzipped cache
  ``data/cache/openpublica/transcripts/<meeting_id>.json.gz`` that the API also reads (#2191). Only text, times and
  "Speaker N" are kept in that cache, so the API never serves a name. The whole response, ``speaker_names`` and
  ``metadata`` included, is kept verbatim in bronze (``raw``, ``speaker_names``, ``metadata``; owner decision
  2026-12-07, #2295): every piece of Open Publica information stays available there, and nothing served reads it.
  ``--backfill-raw`` re-fetches stored transcripts that predate those columns.
  The run stops when C: has less than ``--min-free-gb`` free (WSL's disk image grows on C:).

Requests are throttled to one per second, honour ``Retry-After``, and stop on a 403 (see ``client``).

Usage (local warehouse only; the DSN comes from OPEN_NAVIGATOR_DATABASE_URL / DATABASE_URL):
    python -m ingestion.openpublica.load --governments
    python -m ingestion.openpublica.load --meetings                  # governments not yet loaded
    python -m ingestion.openpublica.load --meetings --refresh-older-than 7   # re-pull governments older than 7 days
    python -m ingestion.openpublica.load --meetings --since 2026-11-01       # only meetings on/after a date
    python -m ingestion.openpublica.load --all --dry-run --limit-governments 2
    python -m ingestion.openpublica.load --transcripts --limit-transcripts 200   # bounded slice, newest first
    python -m ingestion.openpublica.load --transcripts                           # the rest (~18 h at 1 req/s)
    python -m ingestion.openpublica.load --nightly                               # what the 3 a.m. timer runs (#4206)
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from loguru import logger
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from ingestion.pgutil import get_engine

from .client import (
    DATA_SOURCE,
    OpenPublicaBlocked,
    OpenPublicaClient,
    allowed_url,
    reduce_transcript,
    youtube_video_id,
)

GOV_TABLE = "bronze.bronze_openpublica_government"
MEETING_TABLE = "bronze.bronze_openpublica_meeting"
TRANSCRIPT_TABLE = "bronze.bronze_openpublica_transcript"
CACHE_DIR = Path(
    os.environ.get("OPENPUBLICA_TRANSCRIPT_CACHE")
    or Path(__file__).resolve().parents[5] / "data" / "cache" / "openpublica" / "transcripts"
)

DDL = (
    "CREATE SCHEMA IF NOT EXISTS bronze",
    f"""
    CREATE TABLE IF NOT EXISTS {GOV_TABLE} (
        government_id        TEXT PRIMARY KEY,
        name                 TEXT,
        city                 TEXT,
        state                TEXT,
        longitude            DOUBLE PRECISION,
        latitude             DOUBLE PRECISION,
        categories           JSONB,
        topics               JSONB,
        raw                  JSONB,
        data_source          TEXT DEFAULT 'Open Publica',
        meetings_fetched_at  TIMESTAMPTZ,
        ingestion_date       TIMESTAMPTZ DEFAULT NOW()
    )
    """,
    f"""
    CREATE TABLE IF NOT EXISTS {MEETING_TABLE} (
        meeting_id        TEXT PRIMARY KEY,
        government_id     TEXT NOT NULL REFERENCES {GOV_TABLE}(government_id),
        title             TEXT,
        meeting_date      DATE,
        epoch_timestamp   BIGINT,
        duration_seconds  DOUBLE PRECISION,
        category_name     TEXT,
        category_tag      TEXT,
        summary           TEXT,
        topics            JSONB,
        source_url        TEXT,
        video_id          TEXT,
        video_url         TEXT,
        thumbnail_url     TEXT,
        transcript_url    TEXT,
        raw               JSONB,
        data_source       TEXT DEFAULT 'Open Publica',
        ingestion_date    TIMESTAMPTZ DEFAULT NOW()
    )
    """,
    f"CREATE INDEX IF NOT EXISTS idx_bopm_government ON {MEETING_TABLE}(government_id)",
    f"CREATE INDEX IF NOT EXISTS idx_bopm_video_id ON {MEETING_TABLE}(video_id) WHERE video_id IS NOT NULL",
    f"CREATE INDEX IF NOT EXISTS idx_bopm_date ON {MEETING_TABLE}(meeting_date)",
    f"CREATE TABLE IF NOT EXISTS {TRANSCRIPT_TABLE} (meeting_id TEXT PRIMARY KEY)",
    # ADD COLUMN IF NOT EXISTS, so an older empty copy of the table is upgraded in place, never dropped.
    f"ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS transcript_text TEXT",
    f"ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS segment_count INTEGER",
    f"ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS last_end_seconds DOUBLE PRECISION",
    f"ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS cache_file TEXT",
    f"ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS status TEXT",
    f"ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS data_source TEXT DEFAULT 'Open Publica'",
    f"ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS fetched_at TIMESTAMPTZ DEFAULT NOW()",
    # The whole API response, verbatim (#2295). Bronze only: nothing served selects these.
    f"ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS raw JSONB",
    f"ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS speaker_names JSONB",
    f"ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS metadata JSONB",
    f"""
    DO $fk$ BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'bronze_openpublica_transcript_meeting_fk') THEN
            ALTER TABLE {TRANSCRIPT_TABLE} ADD CONSTRAINT bronze_openpublica_transcript_meeting_fk
                FOREIGN KEY (meeting_id) REFERENCES {MEETING_TABLE}(meeting_id);
        END IF;
    END $fk$
    """,
)

UPSERT_GOV = text(
    f"""
    INSERT INTO {GOV_TABLE} (government_id, name, city, state, longitude, latitude, categories, topics, raw)
    VALUES (:government_id, :name, :city, :state, :longitude, :latitude,
            CAST(:categories AS JSONB), CAST(:topics AS JSONB), CAST(:raw AS JSONB))
    ON CONFLICT (government_id) DO UPDATE SET
        name = EXCLUDED.name, city = EXCLUDED.city, state = EXCLUDED.state,
        longitude = EXCLUDED.longitude, latitude = EXCLUDED.latitude,
        categories = EXCLUDED.categories, topics = EXCLUDED.topics, raw = EXCLUDED.raw,
        ingestion_date = NOW()
    """
)

UPSERT_MEETING = text(
    f"""
    INSERT INTO {MEETING_TABLE} (meeting_id, government_id, title, meeting_date, epoch_timestamp, duration_seconds,
        category_name, category_tag, summary, topics, source_url, video_id, video_url, thumbnail_url,
        transcript_url, raw)
    VALUES (:meeting_id, :government_id, :title, :meeting_date, :epoch_timestamp, :duration_seconds,
        :category_name, :category_tag, :summary, CAST(:topics AS JSONB), :source_url, :video_id, :video_url,
        :thumbnail_url, :transcript_url, CAST(:raw AS JSONB))
    ON CONFLICT (meeting_id) DO UPDATE SET
        government_id = EXCLUDED.government_id, title = EXCLUDED.title, meeting_date = EXCLUDED.meeting_date,
        epoch_timestamp = EXCLUDED.epoch_timestamp, duration_seconds = EXCLUDED.duration_seconds,
        category_name = EXCLUDED.category_name, category_tag = EXCLUDED.category_tag, summary = EXCLUDED.summary,
        topics = EXCLUDED.topics, source_url = EXCLUDED.source_url, video_id = EXCLUDED.video_id,
        video_url = EXCLUDED.video_url, thumbnail_url = EXCLUDED.thumbnail_url,
        transcript_url = EXCLUDED.transcript_url, raw = EXCLUDED.raw, ingestion_date = NOW()
    """
)

UPSERT_TRANSCRIPT = text(
    f"""
    INSERT INTO {TRANSCRIPT_TABLE} (meeting_id, transcript_text, segment_count, last_end_seconds, cache_file, status,
        raw, speaker_names, metadata)
    VALUES (:meeting_id, :transcript_text, :segment_count, :last_end_seconds, :cache_file, :status,
        CAST(:raw AS JSONB), CAST(:speaker_names AS JSONB), CAST(:metadata AS JSONB))
    ON CONFLICT (meeting_id) DO UPDATE SET
        transcript_text = EXCLUDED.transcript_text, segment_count = EXCLUDED.segment_count,
        last_end_seconds = EXCLUDED.last_end_seconds, cache_file = EXCLUDED.cache_file,
        status = EXCLUDED.status, raw = EXCLUDED.raw, speaker_names = EXCLUDED.speaker_names,
        metadata = EXCLUDED.metadata, fetched_at = NOW()
    """
)

MARK_FETCHED = text(f"UPDATE {GOV_TABLE} SET meetings_fetched_at = NOW() WHERE government_id = :gid")


def _clean(v: Any) -> Any:
    """Drop NUL characters (Postgres text and JSONB reject them) from every string, and turn NaN / Infinity into
    None (JSON has no such numbers; Postgres rejects ``NaN``, #2387), recursively. Everything else is kept as sent."""
    if isinstance(v, str):
        return v.replace("\x00", "")
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if isinstance(v, list):
        return [_clean(x) for x in v]
    if isinstance(v, dict):
        return {_clean(k): _clean(x) for k, x in v.items()}
    return v


def _s(v: Any) -> str | None:
    if v is None:
        return None
    s = str(_clean(v)).strip()
    return s or None


def _num(v: Any) -> float | None:
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


def _date(v: Any, epoch: Any = None) -> date | None:
    s = _s(v)
    if s:
        try:
            return date.fromisoformat(s[:10])
        except ValueError:
            pass
    if isinstance(epoch, (int, float)) and epoch > 0:
        return datetime.fromtimestamp(epoch, tz=UTC).date()
    return None


def government_record(g: dict[str, Any]) -> dict[str, Any]:
    g = _clean(g)
    coords = ((g.get("location") or {}).get("coordinates") or [None, None]) + [None, None]
    raw = dict(g)
    raw.pop("imageUrl", None)
    return {
        "government_id": g["government_id"],
        "name": _s(g.get("name")),
        "city": _s(g.get("city")),
        "state": _s(g.get("state")),
        "longitude": _num(coords[0]),
        "latitude": _num(coords[1]),
        "categories": json.dumps(g.get("categories") or []),
        "topics": json.dumps(g.get("topics") or []),
        "raw": json.dumps(raw),
    }


def meeting_record(m: dict[str, Any], government_id: str | None = None) -> dict[str, Any] | None:
    m = _clean(m)
    mid = _s(m.get("meeting_id"))
    gid = _s(m.get("government_id")) or government_id
    if not mid or not gid:
        return None
    epoch = m.get("epoch_timestamp")
    source_url = _s(m.get("source_url"))
    return {
        "meeting_id": mid,
        "government_id": gid,
        "title": _s(m.get("title")),
        "meeting_date": _date(m.get("date"), epoch),
        "epoch_timestamp": int(epoch) if isinstance(epoch, (int, float)) else None,
        "duration_seconds": _num(m.get("duration_seconds")),
        "category_name": _s(m.get("category_name")),
        "category_tag": _s(m.get("category_tag")),
        "summary": _s(m.get("summary")),
        "topics": json.dumps(m.get("topics") or []),
        "source_url": source_url,
        "video_id": youtube_video_id(source_url) or youtube_video_id(_s(m.get("video_url"))),
        "video_url": _s(m.get("video_url")),
        "thumbnail_url": _s(m.get("thumbnail_url")),
        "transcript_url": _s(m.get("transcript_url")),
        "raw": json.dumps(m),
    }


_ADD_COLUMN_RE = re.compile(r"ALTER TABLE\s+(\w+)\.(\w+)\s+ADD COLUMN IF NOT EXISTS\s+(\w+)", re.IGNORECASE)


def _column_exists(conn: Any, schema: str, table: str, column: str) -> bool:
    return bool(
        conn.execute(
            text(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_schema = :s AND table_name = :t AND column_name = :c"
            ),
            {"s": schema, "t": table, "c": column},
        ).first()
    )


def bootstrap(engine: Engine, lock_timeout_s: float = 5.0, retry_for_s: float = 1800.0, sleep=time.sleep) -> None:
    """Create or upgrade the tables (#2339). ``ADD COLUMN IF NOT EXISTS`` still takes an exclusive lock when the
    column exists, so it would queue behind a long reader (a dbt build) and block everyone behind it: a column that
    exists is skipped. DDL that does run waits at most ``lock_timeout_s`` for its lock and is retried every 30 s for
    up to ``retry_for_s``, never sitting in the lock queue."""
    deadline = time.monotonic() + retry_for_s
    for stmt in DDL:
        m = _ADD_COLUMN_RE.search(stmt)
        while True:
            try:
                with engine.begin() as conn:
                    if m and _column_exists(conn, m.group(1), m.group(2), m.group(3)):
                        break
                    conn.execute(text(f"SET LOCAL lock_timeout = '{int(lock_timeout_s * 1000)}ms'"))
                    conn.execute(text(stmt))
                break
            except OperationalError as e:
                if "lock timeout" not in str(e).lower() or time.monotonic() > deadline:
                    raise
                logger.info("Table busy (another session is reading it); retrying in 30 s")
                sleep(30)


def load_governments(
    client: OpenPublicaClient, engine: Engine | None, limit: int | None = None
) -> int:
    rows = []
    for g in client.iter_governments():
        if not g.get("government_id"):
            continue
        rows.append(government_record(g))
        if limit and len(rows) >= limit:
            break
    if engine is not None and rows:
        with engine.begin() as conn:
            conn.execute(UPSERT_GOV, rows)
    logger.success("{} governments from {} ({} requests)", len(rows), DATA_SOURCE, client.requests)
    return len(rows)


def governments_to_fetch(
    engine: Engine, refresh_older_than_days: int | None, only: Iterable[str] | None, limit: int | None
) -> list[str]:
    where = ["meetings_fetched_at IS NULL"]
    params: dict[str, Any] = {}
    if refresh_older_than_days is not None:
        where = ["(meetings_fetched_at IS NULL OR meetings_fetched_at < NOW() - make_interval(days => :d))"]
        params["d"] = refresh_older_than_days
    if only:
        where = ["government_id = ANY(:only)"]
        params["only"] = list(only)
    sql = f"SELECT government_id FROM {GOV_TABLE} WHERE {' AND '.join(where)} ORDER BY government_id"
    if limit:
        sql += f" LIMIT {int(limit)}"
    with engine.connect() as conn:
        return [r[0] for r in conn.execute(text(sql), params)]


def load_meetings(
    client: OpenPublicaClient,
    engine: Engine | None,
    government_ids: list[str],
    since: str | None = None,
    failed: list[str] | None = None,
) -> int:
    """Upsert each government's meetings. With ``failed``, a government whose request fails is added to that list and
    the run goes on (the nightly pull, #4206); without it the error is raised. A 403 always stops."""
    total = 0
    for i, gid in enumerate(government_ids, 1):
        try:
            batch = [r for r in (meeting_record(m, gid) for m in client.iter_meetings(gid, since)) if r]
        except httpx.HTTPError as e:
            if failed is None:
                raise
            logger.warning("[{}/{}] {}: {}; going on", i, len(government_ids), gid, e.__class__.__name__)
            failed.append(gid)
            continue
        if engine is not None:
            with engine.begin() as conn:
                if batch:
                    conn.execute(UPSERT_MEETING, batch)
                conn.execute(MARK_FETCHED, {"gid": gid})
        total += len(batch)
        logger.info("[{}/{}] {}: {} meetings (total {:,}, {} requests)", i, len(government_ids), gid,
                    len(batch), total, client.requests)
    logger.success("{:,} meetings from {} governments", total, len(government_ids))
    return total


def c_drive_free_gb() -> float | None:
    """Free GB on Windows C: (where WSL's disk image grows); falls back to the cache filesystem."""
    try:
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", "(Get-PSDrive C).Free"],
            capture_output=True, text=True, timeout=20, check=False,
        )
        if out.returncode == 0 and out.stdout.strip().isdigit():
            return int(out.stdout.strip()) / 1e9
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        return shutil.disk_usage(CACHE_DIR).free / 1e9
    except OSError:
        return None


def _json_or_none(v: Any) -> str | None:
    return None if v is None else json.dumps(_clean(v))


def transcript_record(
    meeting_id: str, reduced: dict[str, Any] | None, cache_file: str | None, raw: dict[str, Any] | None = None
) -> dict[str, Any]:
    """One bronze row: the served form's text and counts, plus the whole response in ``raw`` (only NUL characters
    removed, which Postgres rejects)."""
    segs = (reduced or {}).get("segments") or []
    ends = [s["end"] for s in segs if isinstance(s.get("end"), (int, float))]
    return {
        "meeting_id": meeting_id,
        "transcript_text": (reduced or {}).get("text") or None,
        "segment_count": len(segs),
        "last_end_seconds": max(ends) if ends else None,
        "cache_file": cache_file,
        "status": "ok" if segs else "empty",
        "raw": _json_or_none(raw),
        "speaker_names": _json_or_none((raw or {}).get("speaker_names")),
        "metadata": _json_or_none((raw or {}).get("metadata")),
    }


def write_cache(meeting_id: str, reduced: dict[str, Any]) -> str:
    """The same gzipped ``{"segments": [...]}`` file the API reads (#2191)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{meeting_id}.json.gz"
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as fh:
        json.dump({"segments": reduced["segments"]}, fh)
    tmp.replace(path)
    return path.name


def transcripts_to_fetch(engine: Engine, limit: int | None, backfill_raw: bool = False) -> list[tuple[str, str]]:
    """Transcripts not yet stored, newest first. With ``backfill_raw``, those come first and then the stored ones
    fetched before ``raw`` was kept (#2295), so one process does both at the polite rate."""
    missing = "t.meeting_id IS NULL"
    if backfill_raw:
        missing = "(t.meeting_id IS NULL OR (t.raw IS NULL AND t.status IN ('ok', 'empty')))"
    sql = f"""
        SELECT m.meeting_id, m.transcript_url FROM {MEETING_TABLE} m
        LEFT JOIN {TRANSCRIPT_TABLE} t ON t.meeting_id = m.meeting_id
        WHERE m.transcript_url IS NOT NULL AND {missing}
        ORDER BY (t.meeting_id IS NOT NULL), m.meeting_date DESC NULLS LAST, m.meeting_id
    """
    if limit:
        sql += f" LIMIT {int(limit)}"
    with engine.connect() as conn:
        return [(r[0], r[1]) for r in conn.execute(text(sql))]


def load_transcripts(
    client: OpenPublicaClient, engine: Engine, todo: list[tuple[str, str]], min_free_gb: float,
    free_gb=c_drive_free_gb,
) -> int:
    done = 0
    for i, (mid, url) in enumerate(todo, 1):
        if i == 1 or i % 250 == 0:
            free = free_gb()
            if free is not None and free < min_free_gb:
                logger.warning("Stopping: {:.1f} GB free on C: (< {} GB)", free, min_free_gb)
                break
        if not allowed_url(url):
            rec = transcript_record(mid, None, None) | {"status": "skipped_host"}
        else:
            try:
                raw = client.fetch_transcript_raw(url)
            except OpenPublicaBlocked as e:
                logger.error("Stopping: {} (a 403 means stop, not retry)", e)
                break
            reduced = reduce_transcript(raw)
            if reduced and reduced["segments"]:
                rec = transcript_record(mid, reduced, write_cache(mid, reduced), raw)
            else:
                rec = transcript_record(mid, None, None, raw) | {"status": "missing" if raw is None else "empty"}
        with engine.begin() as conn:
            conn.execute(UPSERT_TRANSCRIPT, rec)
        done += 1
        if i % 50 == 0:
            logger.info("[{}/{}] transcripts ({} requests)", i, len(todo), client.requests)
    logger.success("{:,} transcripts stored", done)
    return done


#: Governments that may fail in one nightly run before the run counts as failed.
NIGHTLY_MAX_FAILED = 25


def held_counts(engine: Engine) -> tuple[int, int]:
    """Meetings and transcripts with text that we hold."""
    with engine.connect() as conn:
        return (
            conn.execute(text(f"SELECT count(*) FROM {MEETING_TABLE}")).scalar_one(),
            conn.execute(text(f"SELECT count(*) FROM {TRANSCRIPT_TABLE} WHERE status = 'ok'")).scalar_one(),
        )


def nightly(
    client: OpenPublicaClient, engine: Engine, since_days: int, min_free_gb: float, today: date | None = None
) -> int:
    """The nightly pull (#4206): the government list, every government's meetings dated in the last ``since_days``
    days, then the transcripts we don't hold. Open Publica has no "changed since" filter and posts a meeting days
    after it happened, so each night looks back over the whole window. Returns the exit code: 0, or 1 when it was
    blocked, stopped early, or lost more than ``NIGHTLY_MAX_FAILED`` governments."""
    started = time.monotonic()
    since = ((today or datetime.now(UTC).date()) - timedelta(days=since_days)).isoformat()
    meetings_before, transcripts_before = held_counts(engine)
    failed: list[str] = []
    problem = None
    try:
        load_governments(client, engine)
        load_meetings(client, engine, governments_to_fetch(engine, 0, None, None), since=since, failed=failed)
        todo = transcripts_to_fetch(engine, None)
        logger.info("{:,} transcripts to fetch", len(todo))
        done = load_transcripts(client, engine, todo, min_free_gb)
        if done < len(todo):
            problem = f"stopped after {done:,} of {len(todo):,} transcripts"
    except (OpenPublicaBlocked, httpx.HTTPError) as e:
        problem = f"{e.__class__.__name__}: {e}"
    if problem is None and len(failed) > NIGHTLY_MAX_FAILED:
        problem = f"{len(failed)} governments failed"
    meetings, transcripts = held_counts(engine)
    log = logger.error if problem else logger.success
    log(
        "Nightly pull {}: {:,} new meetings, {:,} new transcripts, {} governments failed, {} requests, {:.0f} minutes",
        f"FAILED ({problem})" if problem else "done", meetings - meetings_before, transcripts - transcripts_before,
        len(failed), client.requests, (time.monotonic() - started) / 60,
    )
    return 1 if problem else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--governments", action="store_true", help="load the government list")
    ap.add_argument("--meetings", action="store_true", help="load meetings for governments not yet loaded")
    ap.add_argument("--all", action="store_true", help="governments, then meetings")
    ap.add_argument("--transcripts", action="store_true", help="fetch transcripts not yet stored, newest first")
    ap.add_argument("--nightly", action="store_true",
                    help="governments, every government's recent meetings (--since-days), then new transcripts (#4206)")
    ap.add_argument("--since-days", type=int, default=45, help="with --nightly: how many days back to look")
    ap.add_argument("--limit-transcripts", type=int, help="cap transcripts fetched this run")
    ap.add_argument("--backfill-raw", action="store_true",
                    help="with --transcripts: after new ones, re-fetch stored transcripts that have no raw response")
    ap.add_argument("--min-free-gb", type=float, default=15.0, help="stop when C: has less free space (GB)")
    ap.add_argument("--government-id", action="append", help="only these government ids (repeatable)")
    ap.add_argument("--refresh-older-than", type=int, metavar="DAYS", help="also re-pull governments loaded before")
    ap.add_argument("--since", help="only meetings on/after YYYY-MM-DD")
    ap.add_argument("--limit-governments", type=int, help="cap governments processed (testing)")
    ap.add_argument("--min-interval", type=float, default=1.0, help="seconds between requests (>= 1.0)")
    ap.add_argument("--dry-run", action="store_true", help="fetch and count; write nothing")
    args = ap.parse_args(argv)
    if not (args.governments or args.meetings or args.all or args.transcripts or args.nightly):
        ap.error("pick --governments, --meetings, --all, --transcripts or --nightly")
    if args.nightly and (args.governments or args.meetings or args.all or args.transcripts or args.dry_run):
        ap.error("--nightly runs on its own")
    if args.nightly and args.since_days < 1:
        ap.error("--since-days must be 1 or more")
    if args.transcripts and args.dry_run:
        ap.error("--transcripts has no dry run; use --limit-transcripts for a small slice")
    if args.min_interval < 1.0:
        ap.error("--min-interval below 1.0s is not allowed (Open Publica fair use)")

    engine = None if args.dry_run else get_engine()
    if engine is not None:
        bootstrap(engine)
    with OpenPublicaClient(min_interval=args.min_interval) as client:
        if args.nightly:
            assert engine is not None
            return nightly(client, engine, args.since_days, args.min_free_gb)
        if args.governments or args.all:
            load_governments(client, engine, limit=args.limit_governments if args.dry_run else None)
        if args.meetings or args.all:
            if engine is None:
                gids = args.government_id or [
                    g["government_id"] for _, g in zip(range(args.limit_governments or 2), client.iter_governments())
                ]
            else:
                gids = governments_to_fetch(engine, args.refresh_older_than, args.government_id,
                                            args.limit_governments)
            load_meetings(client, engine, gids, since=args.since)
        if args.transcripts and engine is not None:
            todo = transcripts_to_fetch(engine, args.limit_transcripts, backfill_raw=args.backfill_raw)
            logger.info("{:,} transcripts to fetch", len(todo))
            load_transcripts(client, engine, todo, args.min_free_gb)
    return 0


if __name__ == "__main__":
    sys.exit(main())
