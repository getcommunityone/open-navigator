#!/usr/bin/env python3
"""
Promote scraped YouTube meeting videos from ``bronze.bronze_event_youtube`` into
the OCD-aligned ``public.civic_event`` table, attaching each video as a
``civic_eventmedia`` recording.

Why this exists
---------------
``bronze.bronze_events_analysis_ai`` carries a foreign key
``event_id -> public.civic_event(legacy_id)``. The live analyze step
(``llm.enrichment.load_meeting_transcripts``) and the cache backfill
(``llm.enrichment.load_analysis_cache_to_bronze``) both need a ``civic_event`` row
to attach an analysis to. But the YouTube meeting videos those analyses describe
were never promoted into ``civic_event`` — that table only held ``openstates`` and
``bronze_meetings_promotion`` events — so every analysis insert failed the FK and
the table stayed empty. This loader fills that gap, mirroring
``scripts/discovery/promote_bronze_meetings_to_c1_event.py`` for the YouTube source.

The civic_event identity / bridge
------------------------------
``civic_event`` has two keys:
  * ``id``        — varchar ``ocd-event/<uuid5>``; referenced by child tables
                    (``civic_eventmedia.event_id``, ``civic_eventdocument.event_id``).
  * ``legacy_id`` — integer sequence PK; the target of the analysis FK.

One YouTube video == one event (1:1), so we key the event on the video:
  * ``dedupe_key = 'youtube|<video_id>'``  (UPSERT conflict target — the partial
    unique index ``ix_c1_event_dedupe_key_unique`` enforces it)
  * ``id        = ocd-event/<uuid5(dedupe_key)>``  (deterministic, safe re-run)

Keying on ``dedupe_key`` gives the analysis loader an exact, parse-free
``video_id -> legacy_id`` lookup::

    SELECT legacy_id FROM public.civic_event WHERE dedupe_key = 'youtube|' || %s

Scope
-----
By default only videos that passed the Gemini policy gate
(``policy_analysis_at IS NOT NULL``) are promoted — the curated meeting set whose
analyses are cached. Raw scrapes (which include non-government noise) are skipped.
Pass ``--all-dated`` to promote every video that has an ``event_date`` instead.

Idempotent: re-running upserts the same ``dedupe_key`` and uses deterministic
child UUIDs, so no duplicate rows.

Usage::

    python -m ingestion.youtube.promote_to_c1_event --dry-run
    python -m ingestion.youtube.promote_to_c1_event
    python -m ingestion.youtube.promote_to_c1_event --states AL,GA
    python -m ingestion.youtube.promote_to_c1_event --all-dated
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
from loguru import logger
from psycopg2 import errors as pg_errors
from psycopg2.extras import RealDictCursor

from core_lib.db import dsn_host, resolve_target_database_url

# Same namespace the meetings promotion uses, so deterministic ids are consistent
# across both promotion paths.
_UUID_NS_EVENT_RESOURCE = uuid.UUID("9c8a5d2b-1f4e-4a6b-a8c1-3e7f9b2c4d5a")

# Default classification when the scraped meeting_type is empty.
_DEFAULT_CLASSIFICATION = "committee-meeting"
_SOURCE = "bronze_youtube_promotion"

# The full warehouse lives in `gold` post the gold/public split; civic_event and
# civic_eventmedia are gold base tables (public holds only thin serving views).
# The SQL below is schema-unqualified and resolves via this search_path, so the
# writer can't silently break if the base tables move again.
_WAREHOUSE_SCHEMA = "gold"


@dataclass
class YouTubeEvent:
    """A single bronze_event_youtube row eligible for promotion."""

    video_id: str
    event_date: str | None          # ISO YYYY-MM-DD (text) or None
    event_time: str | None
    title: str | None
    description: str | None
    jurisdiction_id: str | None
    jurisdiction_name: str | None
    jurisdiction_type: str | None
    city: str | None
    state_code: str | None
    meeting_type: str | None
    location: str | None
    location_description: str | None
    channel_id: str | None
    channel_url: str | None
    channel_type: str | None
    video_url: str | None
    view_count: int | None
    duration_minutes: int | None
    like_count: int | None
    language: str | None

    @property
    def dedupe_key(self) -> str:
        return f"youtube|{self.video_id}"

    @property
    def event_id(self) -> str:
        """Deterministic civic_event.id (the ocd-event string child rows reference)."""
        return f"ocd-event/{uuid.uuid5(_UUID_NS_EVENT_RESOURCE, self.dedupe_key)}"

    @property
    def name(self) -> str:
        title = (self.title or "").strip()
        if title:
            return title[:200]
        if self.event_date:
            return f"Meeting {self.event_date}"
        return self.video_id

    @property
    def classification(self) -> str:
        mt = (self.meeting_type or "").strip()
        return (mt or _DEFAULT_CLASSIFICATION)[:100]


def load_youtube_rows(conn, states: tuple[str, ...] | None,
                      all_dated: bool) -> list[YouTubeEvent]:
    """Load promotable bronze_event_youtube rows.

    Default scope: policy-analyzed videos (the curated meeting set whose Gemini
    analyses are cached). ``all_dated`` widens to every video carrying a date.
    """
    where = ["y.video_id IS NOT NULL"]
    args: list = []
    if all_dated:
        where.append("y.event_date IS NOT NULL")
    else:
        where.append("y.policy_analysis_at IS NOT NULL")
    if states:
        where.append("y.state_code = ANY(%s)")
        args.append(list(states))

    # jurisdiction_name comes from the dbt staging view, not raw bronze (#501):
    # older loads stored the jurisdiction ID as the name (`chilton_01021`,
    # `c-AL-01021`), and stg_youtube__event resolves those from int_jurisdictions.
    # Copying the raw value would put the id back into civic_event and every
    # event_* mart built from it.
    sql = f"""
        SELECT y.video_id, y.event_date::text AS event_date, y.event_time::text AS event_time,
               y.title, y.description, y.jurisdiction_id,
               s.jurisdiction_name, y.jurisdiction_type,
               y.city, y.state_code, y.meeting_type, y.location, y.location_description,
               y.channel_id, y.channel_url, y.channel_type, y.video_url,
               y.view_count, y.duration_minutes, y.like_count, y.language
        FROM bronze.bronze_event_youtube y
        LEFT JOIN staging.stg_youtube__event s ON s.video_id = y.video_id
        WHERE {' AND '.join(where)}
        ORDER BY y.video_id
    """
    rows: list[YouTubeEvent] = []
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, args)
            for r in cur.fetchall():
                rows.append(YouTubeEvent(**r))
    except pg_errors.UndefinedTable as exc:
        if "stg_youtube__event" in str(exc):
            raise RuntimeError(
                "staging.stg_youtube__event does not exist. Rebuild it with "
                "`dbt run --select stg_youtube__event` (via `hosting.dbt_guard` on local dev), "
                "then re-run promote_to_c1_event."
            ) from exc
        raise
    return rows


def upsert_events(conn, events: list[YouTubeEvent], *, dry_run: bool) -> int:
    """UPSERT civic_event rows keyed on dedupe_key; preserve id/legacy_id on conflict."""
    if dry_run:
        return len(events)
    n = 0
    insert_sql = """
        INSERT INTO civic_event (
            id, name, description, start_date, event_time,
            jurisdiction_id, jurisdiction_name, jurisdiction_type, city, state,
            location, location_description, classification, status, source,
            channel_id, channel_url, channel_type, video_url,
            view_count, duration_minutes, like_count, language,
            dedupe_key, created_at, updated_at, extras, links, sources
        ) VALUES (
            %(id)s, %(name)s, %(description)s, %(start_date)s::date, %(event_time)s::time,
            %(jurisdiction_id)s, %(jurisdiction_name)s, %(jurisdiction_type)s, %(city)s, %(state)s,
            %(location)s, %(location_description)s, %(classification)s, 'confirmed', %(source)s,
            %(channel_id)s, %(channel_url)s, %(channel_type)s, %(video_url)s,
            %(view_count)s, %(duration_minutes)s, %(like_count)s, %(language)s,
            %(dedupe_key)s, now(), now(), '{}'::jsonb, '[]'::jsonb, '[]'::jsonb
        )
        ON CONFLICT (dedupe_key) WHERE dedupe_key IS NOT NULL
        DO UPDATE SET
            -- preserve existing id / legacy_id; refresh mutable metadata
            name = EXCLUDED.name,
            description = EXCLUDED.description,
            start_date = EXCLUDED.start_date,
            event_time = EXCLUDED.event_time,
            jurisdiction_id = EXCLUDED.jurisdiction_id,
            -- bronze is authoritative for the jurisdiction of YouTube-derived events;
            -- keep the human-readable place fields in sync so a row first created with a
            -- stale/code value (e.g. a county FIPS like "c-AL-01125") gets corrected to the
            -- real name on a later promote. Without these, name-based filters miss the rows.
            jurisdiction_name = EXCLUDED.jurisdiction_name,
            jurisdiction_type = EXCLUDED.jurisdiction_type,
            city = EXCLUDED.city,
            state = EXCLUDED.state,
            video_url = EXCLUDED.video_url,
            view_count = EXCLUDED.view_count,
            like_count = EXCLUDED.like_count,
            updated_at = now()
    """
    with conn.cursor() as cur:
        for e in events:
            cur.execute(insert_sql, {
                "id": e.event_id, "name": e.name, "description": e.description,
                "start_date": e.event_date, "event_time": e.event_time,
                "jurisdiction_id": e.jurisdiction_id, "jurisdiction_name": e.jurisdiction_name,
                "jurisdiction_type": e.jurisdiction_type, "city": e.city, "state": e.state_code,
                "location": e.location, "location_description": e.location_description,
                "classification": e.classification, "source": _SOURCE,
                "channel_id": e.channel_id, "channel_url": e.channel_url,
                "channel_type": e.channel_type, "video_url": e.video_url,
                "view_count": e.view_count, "duration_minutes": e.duration_minutes,
                "like_count": e.like_count, "language": e.language,
                "dedupe_key": e.dedupe_key,
            })
            n += 1
    conn.commit()
    return n


def _det_uuid(event_id: str, url: str | None, kind: str) -> str:
    return str(uuid.uuid5(_UUID_NS_EVENT_RESOURCE, f"{kind}|{event_id}|{url or ''}"))


def insert_media(conn, events: list[YouTubeEvent], *, dry_run: bool) -> int:
    """Attach each video as a civic_eventmedia 'recording' row (idempotent)."""
    eligible = [e for e in events if e.video_url]
    if dry_run:
        return len(eligible)
    n = 0
    with conn.cursor() as cur:
        for e in eligible:
            media_id = _det_uuid(e.event_id, e.video_url, "media_youtube")
            links = json.dumps([{"url": e.video_url, "media_type": "video/youtube"}])
            cur.execute(
                """
                INSERT INTO civic_eventmedia
                    (id, note, date, event_id, classification, links)
                VALUES (%s::uuid, %s, %s, %s, 'recording', %s::jsonb)
                ON CONFLICT (id) DO NOTHING
                """,
                (media_id, (e.title or "YouTube recording")[:300],
                 e.event_date or "", e.event_id, links),
            )
            n += cur.rowcount
    conn.commit()
    return n


def local_warehouse_url() -> str:
    """The database the analysis cache loader writes to: ``NEON_DATABASE_URL_DEV``, else the local
    warehouse on ``localhost:5433``. Never ``NEON_DATABASE_URL`` (production).

    The Load tab runs promotion and the load back to back, so both must hit the same database, and
    that tab never touches production (#827). This is the same rule as ``DATABASE_URL`` in
    ``llm.enrichment.load_analysis_cache_to_bronze``; a test keeps the two in step.
    """
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "NEON_DATABASE_URL_DEV"):
        dev = (os.getenv(var) or "").strip()
        if dev:
            return dev
    raise RuntimeError(
        "No dev database URL configured: set OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV."
    )


def write_result_json(path: Path, stats: dict[str, int], *, dry_run: bool) -> None:
    """Counts for the Load tab's step row (#827)."""
    payload = {
        "schema": 1,
        "kind": "promote",
        "dry_run": dry_run,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "counts": stats,
        "items": [],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    tmp.replace(path)


def run(*, states: tuple[str, ...] | None = None, all_dated: bool = False,
        dry_run: bool = False, limit: int | None = None,
        database_url: str | None = None, target: str = "dev") -> dict[str, int]:
    db_url = database_url or resolve_target_database_url(target)  # type: ignore[arg-type]
    logger.info("=" * 70)
    logger.info("bronze_event_youtube -> public.civic_event promotion")
    logger.info("  target  : {} ({})", dsn_host(db_url), target)
    logger.info("  scope   : {}", "all dated videos" if all_dated else "policy-analyzed only")
    logger.info("  states  : {}", ",".join(states) if states else "ALL")
    logger.info("  dry-run : {}", dry_run)
    logger.info("=" * 70)

    conn = psycopg2.connect(db_url)
    try:
        with conn.cursor() as cur:
            cur.execute(f"SET search_path TO {_WAREHOUSE_SCHEMA}, public")
        conn.commit()
        events = load_youtube_rows(conn, states, all_dated)
        if limit:
            events = events[:limit]
        logger.info("Eligible YouTube events: {:,}", len(events))

        upserted = upsert_events(conn, events, dry_run=dry_run)
        media = insert_media(conn, events, dry_run=dry_run)
    finally:
        conn.close()

    stats = {"eligible": len(events), "events_upserted": upserted, "media_attached": media}
    logger.success(
        "Promotion {}: {events_upserted:,} civic_event upserted, {media_attached:,} recordings attached",
        "(dry-run)" if dry_run else "done", **stats,
    )
    return stats


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Promote bronze_event_youtube meeting videos into public.civic_event",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--states", default="", help="Comma-separated state codes; empty = all")
    p.add_argument("--all-dated", action="store_true",
                   help="Promote every video with an event_date (default: policy-analyzed only)")
    p.add_argument("--dry-run", action="store_true", help="Resolve & count, but no DB writes")
    p.add_argument("--limit", type=int, default=None, help="Cap rows processed (debug)")
    p.add_argument("--local-warehouse", action="store_true",
                   help="Write to the database the analysis loader uses (NEON_DATABASE_URL_DEV, else "
                        "localhost:5433); never NEON_DATABASE_URL")
    p.add_argument("--result-json", type=Path, default=None, help="Write the counts to this JSON file")
    p.add_argument("--target", choices=("dev", "prod"), default="dev", help="Database target (default: dev)")
    args = p.parse_args(argv)

    states = tuple(s.strip().upper() for s in args.states.split(",") if s.strip()) or None
    try:
        stats = run(states=states, all_dated=args.all_dated, dry_run=args.dry_run, limit=args.limit,
                    database_url=local_warehouse_url() if args.local_warehouse else None, target=args.target)
    except (RuntimeError, ValueError) as exc:
        logger.error("{}", exc)
        return 2
    if args.result_json:
        try:
            write_result_json(args.result_json, stats, dry_run=args.dry_run)
        except OSError as exc:
            logger.warning("Could not write the result file {}: {}", args.result_json, exc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
