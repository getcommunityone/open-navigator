"""Timed YouTube captions for LocalView meetings, so they can be split into public comments (#3034).

LocalView supplies about 244,000 meeting transcripts (``gold.event_documents``, ``document_source = 'localview'``) as
plain text with no timings, so the comment splitter (``ingestion.meetings.comment_segments``) cannot use them. Every one
has an 11-character YouTube ``video_id``. This job lists the LocalView meetings that have no timed transcript yet, in
priority order (tracked-topic meetings, then the priority states, then newest first), fetches each video's timed
captions with the shared transcript client and stores the segments in ``bronze.bronze_event_youtube_transcript``.

Storage (decision, #3034): a video with no transcript row gets a new row (``transcript_source =
'youtube_transcript_api'``). A video that already has a row with text but no timings keeps its text and source; only its
``segments`` are filled, as ``fetch_quoted_captions`` does (#2726), so its topic links don't change.

Resumable: a video that gets segments drops out of the list, and a video with no caption track is recorded in
``bronze.bronze_transcript_fetch_attempts`` and not asked for again for ``--retry-days`` (default 30). Re-running picks
up where the last run stopped.

Scraping rules (AGENTS.md, YouTube): public captions only, one request at a time, slow (``--delay`` seconds between
videos, default 6, plus jitter), identified as open-navigator by the shared client, the cookies file per the shared
client, no Webshare or other proxy (forced off), VPN guard on, and no client-side retry. A ``RequestBlocked`` / ``IpBlocked`` (YouTube's 429) backs off once (``--backoff`` seconds) and
retries that one video; a second block stops the run. Never the home-line VPN retry for YouTube (#2014). Never Gemini.

After a run, split the newly timed meetings (new videos only, so no existing comment id changes, #2983)::

    python -m ingestion.meetings.comment_segments --video-id <id> [--video-id <id> ...]

``--write-fetched`` writes those ids to a file for that step.

    python -m scrapers.youtube.fetch_localview_captions --coverage
    python -m scrapers.youtube.fetch_localview_captions --list-only --topic-first
    python -m scrapers.youtube.fetch_localview_captions --decision-recordings
    python -m scrapers.youtube.fetch_localview_captions --state DE --limit 200 --topic-first --write-fetched ids.txt
"""

from __future__ import annotations

import argparse
import json
import os
import random
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

#: Same list as the YouTube event loader's default priority states.
PRIORITY_STATES: tuple[str, ...] = ("AL", "GA", "IN", "MA", "WA", "WI")

#: LocalView meetings with no timed transcript and no recent "no captions" attempt, in priority order.
CANDIDATES_SQL = """
    WITH lv AS (
        SELECT DISTINCT ON (trim(d.video_id)) trim(d.video_id) AS video_id, d.state_code, d.event_date
        FROM gold.event_documents d
        WHERE d.document_source = 'localview'
          AND trim(d.video_id) ~ '^[A-Za-z0-9_-]{11}$'
          AND (%(state)s = '' OR d.state_code = %(state)s)
          AND (NOT %(decision_recordings)s OR d.video_id IN (
              SELECT m.video_id FROM public.event_meeting m
              JOIN staging.stg_decision_media_anchor a ON a.analysis_id = m.event_meeting_id
              WHERE a.window_start_seconds IS NOT NULL
          ))
        ORDER BY trim(d.video_id), d.event_date DESC NULLS LAST
    )
    SELECT lv.video_id, lv.state_code, lv.event_date,
           EXISTS (SELECT 1 FROM public.topic_transcript_link l WHERE l.video_id = lv.video_id) AS on_topic
    FROM lv
    LEFT JOIN bronze.bronze_event_youtube_transcript t ON trim(t.video_id) = lv.video_id
    LEFT JOIN bronze.bronze_transcript_fetch_attempts a ON a.video_id = lv.video_id
    WHERE (t.video_id IS NULL OR (t.segments IS NULL AND coalesce(t.caption_text_timed, '') = ''))
      AND (a.video_id IS NULL OR a.last_attempt_at < CURRENT_TIMESTAMP - make_interval(days => %(retry_days)s))
"""

#: Fill segments on a row that has none; insert a row when the video has none. An existing row keeps its text and source.
STORE_SQL = """
    INSERT INTO bronze.bronze_event_youtube_transcript (
        video_id, raw_text, segments, language, is_auto_generated, transcript_source, has_transcript
    ) VALUES (
        %(video_id)s, %(raw_text)s, %(segments)s::jsonb, %(language)s, %(is_auto_generated)s,
        'youtube_transcript_api', TRUE
    )
    ON CONFLICT (video_id) DO UPDATE SET
        segments = EXCLUDED.segments,
        has_transcript = TRUE,
        last_updated = CURRENT_TIMESTAMP
    WHERE bronze.bronze_event_youtube_transcript.segments IS NULL
"""

#: Coverage of LocalView meetings: timed captions, and comments split.
COVERAGE_SQL = """
    WITH lv AS (
        SELECT DISTINCT trim(video_id) AS video_id
        FROM gold.event_documents
        WHERE document_source = 'localview' AND (%(state)s = '' OR state_code = %(state)s)
    )
    SELECT
        count(*) AS meetings,
        count(*) FILTER (WHERE EXISTS (
            SELECT 1 FROM bronze.bronze_event_youtube_transcript t
            WHERE trim(t.video_id) = lv.video_id
              AND (t.segments IS NOT NULL OR coalesce(t.caption_text_timed, '') <> '')
        )) AS timed,
        count(*) FILTER (WHERE EXISTS (
            SELECT 1 FROM bronze.bronze_meeting_comment_segment c WHERE c.video_id = lv.video_id
        )) AS with_comments
    FROM lv
"""


@dataclass(frozen=True)
class Candidate:
    video_id: str
    state_code: str | None
    event_date: Any
    on_topic: bool


def priority_key(c: Candidate, *, topic_first: bool, priority_states: Sequence[str] = PRIORITY_STATES) -> tuple:
    """Sort key: tracked-topic meetings first (with ``topic_first``), then priority states, then newest, then id."""
    date_rank = -c.event_date.toordinal() if c.event_date is not None and hasattr(c.event_date, "toordinal") else 0
    return (
        0 if (c.on_topic or not topic_first) else 1,
        0 if (c.state_code or "") in priority_states else 1,
        1 if c.event_date is None else 0,
        date_rank,
        c.video_id,
    )


def order_candidates(rows: Sequence[Candidate], *, topic_first: bool) -> list[Candidate]:
    return sorted(rows, key=lambda c: priority_key(c, topic_first=topic_first))


def load_candidates(
    conn: Any, *, state: str = "", retry_days: int = 30, decision_recordings: bool = False
) -> list[Candidate]:
    """``decision_recordings``: only recordings an AI reading found decisions in, whose Reels clips wait for times (#5989)."""
    cur = conn.cursor()
    try:
        cur.execute(
            CANDIDATES_SQL,
            {"state": (state or "").upper(), "retry_days": retry_days, "decision_recordings": decision_recordings},
        )
        return [Candidate(r[0], r[1], r[2], bool(r[3])) for r in cur.fetchall()]
    finally:
        cur.close()


def store_segments(conn: Any, video_id: str, payload: dict[str, Any]) -> bool:
    """Store the timed segments. True when a row was inserted or filled."""
    segs = payload.get("segments") or []
    cur = conn.cursor()
    try:
        cur.execute(
            STORE_SQL,
            {
                "video_id": video_id,
                "raw_text": payload.get("raw_text") or " ".join(str(s.get("text") or "") for s in segs).strip() or None,
                "segments": json.dumps(segs),
                "language": payload.get("language"),
                "is_auto_generated": bool(payload.get("is_auto_generated")),
            },
        )
        changed = cur.rowcount > 0
    finally:
        cur.close()
    conn.commit()
    return changed


@dataclass
class RunReport:
    tried: int = 0
    fetched: int = 0
    no_captions: int = 0
    failed: int = 0
    blocked: bool = False
    fetched_ids: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "tried": self.tried,
            "fetched": self.fetched,
            "no_captions": self.no_captions,
            "failed": self.failed,
            "blocked": self.blocked,
        }


def run(
    conn: Any,
    ids: Sequence[str],
    *,
    fetch: Callable[[str], dict[str, Any] | None],
    blocked: tuple[type[BaseException], ...],
    skippable: tuple[type[BaseException], ...] = (),
    record_unavailable: Callable[[Any, str], None],
    limit: int | None = None,
    delay: float = 6.0,
    backoff: float = 300.0,
    max_consecutive_failures: int = 5,
    sleep: Callable[[float], None] = time.sleep,
) -> RunReport:
    """Fetch and store one video at a time, slowly. A block backs off once, then stops the run."""
    rep = RunReport()
    consecutive_failures = 0
    for vid in ids[: limit or None]:
        rep.tried += 1
        payload: dict[str, Any] | None = None
        try:
            try:
                payload = fetch(vid)
            except blocked as exc:
                logger.warning("blocked on {} ({}): backing off {:.0f}s, then one retry", vid, type(exc).__name__, backoff)
                sleep(backoff)
                payload = fetch(vid)
        except blocked as exc:
            logger.error("blocked again on {} ({}): stopping, nothing retried harder", vid, type(exc).__name__)
            rep.blocked = True
            break
        except skippable as exc:  # no usable captions (private, unplayable, age-gated): not a block
            logger.warning("{}: {}", vid, type(exc).__name__)
            payload = None
        except Exception as exc:  # noqa: BLE001 - one bad video must not end the run
            logger.error("{} failed: {}", vid, exc)
            rep.failed += 1
            consecutive_failures += 1
            if consecutive_failures >= max_consecutive_failures:
                logger.error("{} failures in a row: stopping", consecutive_failures)
                break
            sleep(delay + random.uniform(0, delay / 2))
            continue
        consecutive_failures = 0
        if not (payload or {}).get("segments"):
            record_unavailable(conn, vid)
            rep.no_captions += 1
        elif store_segments(conn, vid, payload or {}):
            rep.fetched += 1
            rep.fetched_ids.append(vid)
        sleep(delay + random.uniform(0, delay / 2))
    return rep


def fetch_one(video_id: str, *, cookies_file: str | None = None) -> dict[str, Any] | None:
    """One caption request, with no client-side retry on a block: ``run`` alone decides to back off and retry.

    ``None`` when the video has no caption track or is unavailable; a block propagates."""
    from youtube_transcript_api._errors import (
        NoTranscriptFound,
        TranscriptsDisabled,
        VideoUnavailable,
    )

    from scrapers.youtube.transcript_api_client import fetch_transcript_from_api

    try:
        return fetch_transcript_from_api(video_id, cookies_file=cookies_file, retry_on_block=False)
    except (TranscriptsDisabled, NoTranscriptFound, VideoUnavailable):
        return None


def coverage(conn: Any, *, state: str = "") -> dict[str, int]:
    cur = conn.cursor()
    try:
        cur.execute(COVERAGE_SQL, {"state": (state or "").upper()})
        meetings, timed, with_comments = cur.fetchone()
    finally:
        cur.close()
    return {"meetings": int(meetings or 0), "timed": int(timed or 0), "with_comments": int(with_comments or 0)}


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument("--state", default="", help="only this state's LocalView meetings (2-letter code)")
    p.add_argument("--limit", type=int, default=0, help="most videos to try this run (0 = all)")
    p.add_argument("--topic-first", action="store_true", help="tracked-topic meetings before all others")
    p.add_argument(
        "--decision-recordings",
        action="store_true",
        help="only recordings with decisions: their Reels clips are held out until the words have times (#5989)",
    )
    p.add_argument("--delay", type=float, default=6.0, help="seconds between videos (plus up to half again)")
    p.add_argument("--backoff", type=float, default=300.0, help="seconds to wait after a block before the one retry")
    p.add_argument("--retry-days", type=int, default=30, help="skip videos found captionless this recently")
    p.add_argument("--cookies", default="", help="cookies.txt (default: the shared client's)")
    p.add_argument("--list-only", action="store_true", help="print the to-do list size and stop")
    p.add_argument("--coverage", action="store_true", help="print LocalView coverage (timed, with comments) and stop")
    p.add_argument("--write-fetched", default="", help="write the newly timed video ids here, for the comment splitter")
    args = p.parse_args(argv)

    # No proxy tricks (AGENTS.md: no rotating proxies): direct egress behind the VPN guard, with the cookies file.
    os.environ["YOUTUBE_USE_WEBSHARE"] = "0"
    import psycopg2

    from scrapers.youtube.backfill_transcripts import (
        _resolve_database_url,
        record_transcript_unavailable,
    )

    conn = psycopg2.connect(_resolve_database_url())
    try:
        before = coverage(conn, state=args.state)
        logger.info("LocalView coverage{}: {}", f" ({args.state.upper()})" if args.state else "", before)
        if args.coverage:
            return 0
        todo = order_candidates(
            load_candidates(
                conn, state=args.state, retry_days=args.retry_days, decision_recordings=args.decision_recordings
            ),
            topic_first=args.topic_first,
        )
        logger.info("{:,} LocalView meetings still need timed captions ({:,} on a tracked topic)", len(todo), sum(c.on_topic for c in todo))
        if args.list_only:
            return 0
        from youtube_transcript_api._errors import (
            CouldNotRetrieveTranscript,
            IpBlocked,
            RequestBlocked,
        )

        rep = run(
            conn,
            [c.video_id for c in todo],
            fetch=lambda v: fetch_one(v, cookies_file=args.cookies or None),
            blocked=(RequestBlocked, IpBlocked),
            skippable=(CouldNotRetrieveTranscript,),
            record_unavailable=lambda c, v: record_transcript_unavailable(c, v, status="no_captions"),
            limit=args.limit or None,
            delay=args.delay,
            backoff=args.backoff,
        )
        if args.write_fetched:
            with open(args.write_fetched, "w", encoding="utf-8") as fh:
                fh.write("\n".join(rep.fetched_ids) + ("\n" if rep.fetched_ids else ""))
        after = coverage(conn, state=args.state)
        logger.success("run: {} | coverage before {} after {}", rep.as_dict(), before, after)
        return 3 if rep.blocked else 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
