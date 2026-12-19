"""Polite fetcher for archive.org speaker-still metadata (#4241).

Reads Open Publica meetings hosted on ``https://archive.org/`` whose bronze
transcript carries timed ``raw->'segments'`` with speaker numbers, classifies
only verified civic official/staff intros (never religious titles, residents,
minors, or school boards), fetches ``https://archive.org/metadata/<item>``
politely (default 1.0s between requests, ``core_lib.http.USER_AGENT``, stops on
403, honours 429 ``Retry-After``), and applies
:func:`ingestion.openpublica.speaker_stills.select_speaker_stills`.

Outputs JSONL by default (dry run); pass ``--apply`` to upsert into local
``bronze.bronze_openpublica_speaker_still`` (PK ``(meeting_id, speaker_number)``).
"""

from __future__ import annotations

import argparse
import json
import os
import time
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import httpx
from core_lib.http import USER_AGENT
from loguru import logger

from ingestion.openpublica.speaker_stills import (
    ARCHIVE_HOST,
    SpeakerStillRow,
    SpeakerTurn,
    archive_item_url,
    extract_archive_item,
    parse_archive_thumbnails,
    select_speaker_stills,
)

OFFICIAL_TITLE_TOKENS: frozenset[str] = frozenset(
    {
        "alderman",
        "alderwoman",
        "chairman",
        "chairperson",
        "chairwoman",
        "commissioner",
        "councilmember",
        "councillor",
        "councilman",
        "councilwoman",
        "councilor",
        "mayor",
        "supervisor",
    }
)
STAFF_TITLE_TOKENS: frozenset[str] = frozenset(
    {
        "captain",
        "chief",
        "clerk",
        "director",
        "lieutenant",
        "manager",
        "officer",
        "sergeant",
    }
)


class ArchiveBlocked(RuntimeError):
    """archive.org answered 403; stop fetching immediately (AGENTS.md, Scraping)."""


def classify_title_token(title_token: str | None) -> str | None:
    """Return 'official' or 'staff' for a civic title token, else None.

    Never classifies religious, academic, or courtesy titles (reverend, pastor,
    father, sister, brother, professor, mr, ms, miss) as government roles.
    """
    if not title_token:
        return None
    norm = title_token.strip().lower().rstrip(".")
    if norm in OFFICIAL_TITLE_TOKENS:
        return "official"
    if norm in STAFF_TITLE_TOKENS:
        return "staff"
    return None


def build_speaker_turns(
    meeting_id: str,
    segments: Iterable[Mapping[str, Any]],
    speaker_roles: Mapping[int, str],
    minor_speakers: set[int] | None = None,
    *,
    is_school_board: bool = False,
) -> list[SpeakerTurn]:
    """Merge consecutive segments of one speaker into contiguous SpeakerTurns."""
    minors = minor_speakers or set()
    turns: list[SpeakerTurn] = []
    cur_spk: int | None = None
    cur_start = 0
    cur_end = 0

    def _flush() -> None:
        if cur_spk is None:
            return
        role = speaker_roles.get(cur_spk, "unknown")
        turns.append(
            SpeakerTurn(
                meeting_id=meeting_id,
                speaker_number=cur_spk,
                start_seconds=cur_start,
                end_seconds=cur_end,
                role=role,
                mentions_minor=cur_spk in minors,
                is_school_board=is_school_board,
            )
        )

    for seg in segments:
        spk_raw = seg.get("speaker")
        if spk_raw is None:
            continue
        try:
            spk = int(spk_raw)
            start = int(float(seg.get("start", 0)))
            end = int(float(seg.get("end", start)))
        except (TypeError, ValueError):
            continue
        end = max(end, start)
        if spk == cur_spk:
            cur_end = max(cur_end, end)
        else:
            _flush()
            cur_spk = spk
            cur_start = start
            cur_end = end
    _flush()
    return turns


def match_intros_to_speakers(
    segments: Iterable[Mapping[str, Any]],
    intros: Iterable[Mapping[str, Any]],
) -> tuple[dict[int, str], set[int]]:
    """Map intro rows (start_seconds, matched_text, title_token, mentions_minor) to speaker numbers.

    Prefers exact ``start_seconds`` matching (within 3s). When ``start_seconds`` is
    null (plain-text transcript scan), falls back to case-insensitive ``matched_text``
    matching only when a single speaker's segment matches (never guesses on ambiguity).
    Only civic official/staff titles are added to ``roles``; ``mentions_minor`` always
    flags the matched speaker so no still is emitted for them.
    """
    seg_list: list[tuple[float, float, int, str]] = []
    for seg in segments:
        spk_raw = seg.get("speaker")
        if spk_raw is None:
            continue
        try:
            seg_list.append(
                (float(seg.get("start", 0)), float(seg.get("end", 0)), int(spk_raw), str(seg.get("text") or "").lower())
            )
        except (TypeError, ValueError):
            continue

    roles: dict[int, str] = {}
    minors: set[int] = set()
    for intro in intros:
        matched_spk: int | None = None
        sec_raw = intro.get("start_seconds")
        if sec_raw is not None:
            try:
                sec = float(sec_raw)
            except (TypeError, ValueError):
                sec = None
            if sec is not None:
                # Prefer exact containment first, then nearest segment within ±3.0s.
                for start, end, spk, _ in seg_list:
                    if start <= sec <= end:
                        matched_spk = spk
                        break
                if matched_spk is None:
                    best_dist = 3.0001
                    for start, end, spk, _ in seg_list:
                        dist = start - sec if sec < start else sec - end
                        if dist < best_dist:
                            best_dist = dist
                            matched_spk = spk
        if matched_spk is None:
            needle = str(intro.get("matched_text") or "").strip().lower()
            if len(needle) >= 8:
                hits = {spk for _, _, spk, txt in seg_list if needle in txt}
                if len(hits) == 1:
                    matched_spk = next(iter(hits))
        if matched_spk is None:
            continue
        if intro.get("mentions_minor"):
            minors.add(matched_spk)
        role = classify_title_token(intro.get("title_token"))
        if role and matched_spk not in roles:
            roles[matched_spk] = role
    return roles, minors


def fetch_item_metadata(
    client: httpx.Client,
    item: str,
    *,
    last_request_at: list[float] | None = None,
    min_interval: float = 1.0,
    max_retries: int = 3,
) -> dict[str, Any]:
    """Fetch ``https://archive.org/metadata/<item>`` politely."""
    archive_item_url(item)  # validates item id (no traversal / path injection)
    url = f"https://{ARCHIVE_HOST}/metadata/{item}"
    for attempt in range(max_retries):
        if last_request_at is not None:
            wait = min_interval - (time.monotonic() - last_request_at[0])
            if wait > 0:
                time.sleep(wait)
            last_request_at[0] = time.monotonic()
        resp = client.get(url, headers={"User-Agent": USER_AGENT}, timeout=20.0)
        if resp.status_code == 403:
            raise ArchiveBlocked(f"archive.org returned 403 for {item}")
        if resp.status_code == 429:
            retry_raw = resp.headers.get("Retry-After")
            delay = min(float(retry_raw), 120.0) if retry_raw and retry_raw.isdigit() else 2.0 ** (attempt + 1)
            logger.warning("archive.org 429 for {}; sleeping {:.1f}s", item, delay)
            time.sleep(delay)
            continue
        resp.raise_for_status()
        payload = resp.json()
        return payload if isinstance(payload, dict) else {}
    raise RuntimeError(f"archive.org retries exhausted for {item}")


def _write_jsonl(path: Path, rows: Iterable[SpeakerStillRow]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(
                json.dumps(
                    {
                        "meeting_id": row.meeting_id,
                        "speaker_number": row.speaker_number,
                        "still_url": row.still_url,
                        "still_seconds": row.still_seconds,
                        "turn_start_seconds": row.turn_start_seconds,
                        "turn_end_seconds": row.turn_end_seconds,
                    }
                )
                + "\n"
            )
            count += 1
    return count


def _upsert_bronze(dsn: str, rows: list[SpeakerStillRow]) -> None:
    import psycopg2

    conn = psycopg2.connect(dsn)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS bronze.bronze_openpublica_speaker_still (
                    meeting_id text NOT NULL,
                    speaker_number integer NOT NULL,
                    still_url text NOT NULL,
                    still_seconds integer NOT NULL,
                    turn_start_seconds integer NOT NULL,
                    turn_end_seconds integer NOT NULL,
                    fetched_at timestamptz NOT NULL DEFAULT now(),
                    PRIMARY KEY (meeting_id, speaker_number)
                )
                """
            )
            for row in rows:
                cur.execute(
                    """
                    INSERT INTO bronze.bronze_openpublica_speaker_still
                        (meeting_id, speaker_number, still_url, still_seconds, turn_start_seconds, turn_end_seconds)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (meeting_id, speaker_number) DO UPDATE SET
                        still_url = EXCLUDED.still_url,
                        still_seconds = EXCLUDED.still_seconds,
                        turn_start_seconds = EXCLUDED.turn_start_seconds,
                        turn_end_seconds = EXCLUDED.turn_end_seconds,
                        fetched_at = now()
                    """,
                    (
                        row.meeting_id,
                        row.speaker_number,
                        row.still_url,
                        row.still_seconds,
                        row.turn_start_seconds,
                        row.turn_end_seconds,
                    ),
                )
    finally:
        conn.close()


def _load_candidates(dsn: str, limit: int) -> list[dict[str, Any]]:
    import psycopg2

    conn = psycopg2.connect(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH picked AS (
                    SELECT mo.meeting_id, mo.video_url, mo.meeting_date
                    FROM bronze.bronze_meeting_speaker_intro i
                    JOIN gold.meeting_openpublica mo ON 'openpublica:' || mo.meeting_id = i.video_id
                    WHERE mo.video_url ILIKE 'https://archive.org/%%'
                      AND lower(rtrim(btrim(i.title_token), '.')) = ANY(%s)
                      AND NOT EXISTS (
                          SELECT 1 FROM intermediate.int_school_board_recording sb
                          WHERE sb.video_id = 'openpublica:' || mo.meeting_id
                             OR (mo.video_id IS NOT NULL AND sb.video_id = mo.video_id)
                      )
                    GROUP BY mo.meeting_id, mo.video_url, mo.meeting_date
                    ORDER BY mo.meeting_date DESC NULLS LAST, mo.meeting_id
                    LIMIT %s
                )
                SELECT p.meeting_id, p.video_url, t.raw->'segments' AS segments,
                       jsonb_agg(jsonb_build_object(
                           'start_seconds', i.start_seconds,
                           'matched_text', i.matched_text,
                           'title_token', i.title_token,
                           'mentions_minor', i.mentions_minor
                       )) AS intros
                FROM picked p
                JOIN bronze.bronze_openpublica_transcript t ON t.meeting_id = p.meeting_id
                JOIN bronze.bronze_meeting_speaker_intro i ON i.video_id = 'openpublica:' || p.meeting_id
                WHERE t.raw ? 'segments'
                GROUP BY p.meeting_id, p.video_url, p.meeting_date, t.meeting_id
                ORDER BY p.meeting_date DESC NULLS LAST, p.meeting_id
                """,
                (sorted(OFFICIAL_TITLE_TOKENS | STAFF_TITLE_TOKENS), limit),
            )
            return [
                {"meeting_id": r[0], "video_url": r[1], "segments": r[2] or [], "intros": r[3] or []}
                for r in cur.fetchall()
            ]
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch archive.org speaker-still metadata (#4241).")
    parser.add_argument("--limit", type=int, default=20, help="Max archive.org meetings to fetch (default 20).")
    parser.add_argument("--min-interval", type=float, default=1.0, help="Seconds between archive.org requests.")
    parser.add_argument("--out", type=Path, default=Path("data/cache/openpublica_speaker_stills.jsonl"))
    parser.add_argument("--apply", action="store_true", help="Upsert into local bronze.bronze_openpublica_speaker_still.")
    parser.add_argument("--dsn", default=os.getenv("LOCAL_DATABASE_URL") or os.getenv("OPEN_NAVIGATOR_DATABASE_URL"))
    args = parser.parse_args(argv)

    if args.limit <= 0:
        logger.error("--limit must be positive (got {})", args.limit)
        return 2
    if args.min_interval < 0:
        logger.error("--min-interval must be non-negative (got {})", args.min_interval)
        return 2
    if not args.dsn:
        logger.error("No --dsn or LOCAL_DATABASE_URL configured.")
        return 2

    candidates = _load_candidates(args.dsn, args.limit)
    logger.info("archive.org still candidates loaded: {}", len(candidates))
    all_rows: list[SpeakerStillRow] = []
    last_req = [0.0]
    with httpx.Client(follow_redirects=True) as client:
        for cand in candidates:
            item = extract_archive_item(cand["video_url"])
            if not item:
                continue
            roles, minors = match_intros_to_speakers(cand["segments"], cand["intros"])
            if not roles:
                continue
            try:
                meta = fetch_item_metadata(client, item, last_request_at=last_req, min_interval=args.min_interval)
            except ArchiveBlocked as exc:
                logger.error("Stopping on 403: {}", exc)
                break
            except httpx.HTTPError as exc:
                logger.warning("Skipping {} ({})", item, exc)
                continue
            thumbs = parse_archive_thumbnails(item, meta.get("files") or [])
            turns = build_speaker_turns(cand["meeting_id"], cand["segments"], roles, minors)
            picked = select_speaker_stills(thumbs, turns)
            all_rows.extend(picked)
            logger.info("{} item={} thumbs={} picked={}", cand["meeting_id"], item, len(thumbs), len(picked))

    written = _write_jsonl(args.out, all_rows)
    logger.success("Wrote {} speaker still row(s) to {}", written, args.out)
    if args.apply and all_rows:
        _upsert_bronze(args.dsn, all_rows)
        logger.success("Upserted {} row(s) into bronze.bronze_openpublica_speaker_still", len(all_rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
