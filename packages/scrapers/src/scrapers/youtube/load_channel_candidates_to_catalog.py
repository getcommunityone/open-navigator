#!/usr/bin/env python3
"""Load discovered channel candidates CSV into bronze YouTube catalog per jurisdiction.

Expected CSV columns:
- jurisdiction_id
- county_name (or jurisdiction_name)
- jurisdiction_type (optional; falls back to --jurisdiction-type)
- channel_id
- channel_url (optional)

By default each row is loaded by its own ``load_youtube_for_jurisdiction.py`` process. ``--in-process`` loads every
row in this one process with one loader and one database connection (#4586): Discover's batches use it, because a
fresh process spent 36 to 42 s starting for a load that takes 1 to 4 s. ``--results`` writes the jurisdiction ids
loaded, as JSON, so the caller marks only those places checked.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

# Same defaults as load_youtube_for_jurisdiction: the last few meetings, not the channel's history (#3563).
DEFAULT_MAX_VIDEOS = 20
DEFAULT_DAYS = 45


def row_spec(r: dict[str, str], default_jtype: str) -> dict[str, Any] | None:
    """One CSV row's load arguments, or ``None`` when it has no jurisdiction, name or channel."""
    jid = (r.get("jurisdiction_id") or "").strip()
    name = (r.get("county_name") or r.get("jurisdiction_name") or "").strip()
    jtype = (r.get("jurisdiction_type") or "").strip() or (default_jtype or "").strip() or "county"
    cid = (r.get("channel_id") or "").strip()
    if not (jid and name and cid):
        return None
    raw_confidence = (r.get("confidence_score") or "").strip() or (r.get("confidence") or "").strip()
    confidence: float | None = None
    if raw_confidence:
        try:
            confidence = float(raw_confidence)
        except ValueError:
            confidence = None
    return {
        "jurisdiction_id": jid,
        "jurisdiction_name": name,
        "jurisdiction_type": jtype,
        "channel_id": cid,
        "channel_url": (r.get("channel_url") or "").strip() or f"https://www.youtube.com/channel/{cid}",
        "channel_title": (r.get("channel_title") or "").strip() or name,
        "discovery_method": (r.get("discovery_method") or "").strip() or "fallback_discovery",
        "source_priority": (r.get("source_priority") or "").strip() or "fallback_discovery",
        "confidence_score": confidence,
    }


def load_specs_in_process(specs: list[dict[str, Any]], args: argparse.Namespace) -> tuple[list[str], int]:
    """Load every spec with one ``YouTubeEventsLoader`` in this process; ``(loaded ids, failed count)`` (#4586).

    Same work as one ``load_youtube_for_jurisdiction.py`` per row: the VPN check, the dev database, ``--force``,
    and the stamp after each load that succeeds. A row that fails (its load or its stamp) is rolled back and counted;
    the rest go on.
    """
    from core_lib.db import dsn_host, resolve_target_database_url
    from core_lib.paths import repo_root
    from dotenv import load_dotenv
    from loguru import logger

    from scrapers.youtube import load_youtube_for_jurisdiction as lyj
    from scrapers.youtube.vpn_guard import require_vpn
    from scrapers.youtube.youtube_api_keys import youtube_api_key

    load_dotenv(repo_root(__file__) / ".env")
    require_vpn()  # channel listing reaches YouTube (#488)
    db_url = resolve_target_database_url("dev")
    logger.info("Target database (dev): {}", dsn_host(db_url))
    loader = lyj.YouTubeEventsLoader(
        database_url=db_url,
        youtube_api_key=youtube_api_key(),
        max_videos_per_channel=args.max_videos,
        min_duration_seconds=args.min_duration_seconds,
        days_lookback=args.days if args.days and args.days > 0 else None,
        fetch_transcripts=bool(args.load_transcripts),
        force_full_fetch=True,
        transcript_delay=args.transcript_delay,
        cookies_file=lyj._resolve_cookies_path((args.cookies or "").strip() or None),
        proxy_url=(args.proxy or os.getenv("YOUTUBE_TRANSCRIPT_PROXY") or "").strip() or None,
        title_regex=None,
    )
    loaded: list[str] = []
    failed = 0
    try:
        for spec in specs:
            jurisdiction = lyj.jurisdiction_payload(state=args.state, **spec)
            logger.info(
                "Loading YouTube for {} ({}) channel {}",
                spec["jurisdiction_name"],
                spec["jurisdiction_id"],
                spec["channel_id"],
            )
            try:
                lyj.load_and_stamp(loader, jurisdiction)
            except Exception as exc:  # noqa: BLE001 - one channel's failure leaves the others loading
                failed += 1
                logger.warning("Load failed for {}: {}", spec["jurisdiction_id"], exc)
                try:
                    loader.conn.rollback()  # a failed stamp leaves the transaction aborted for the next row
                except Exception as rb_exc:  # noqa: BLE001 - the row is already counted as failed
                    logger.debug("Rollback after failed row {}: {}", spec["jurisdiction_id"], rb_exc)
                continue
            loaded.append(spec["jurisdiction_id"])
    finally:
        loader.conn.close()
    return loaded, failed


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", required=True, help="Path to candidates CSV")
    p.add_argument("--state", default="GA", help="State code for load_youtube_for_jurisdiction")
    p.add_argument("--jurisdiction-type", default="county")
    p.add_argument(
        "--max-videos",
        type=int,
        default=DEFAULT_MAX_VIDEOS,
        help=f"Most recent videos to catalog per channel (default: {DEFAULT_MAX_VIDEOS}; #3563)",
    )
    p.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help=f"Only videos published in the last N days (default: {DEFAULT_DAYS}; 0 = no date limit; #3563)",
    )
    p.add_argument(
        "--min-duration-seconds",
        type=int,
        default=120,
        help="Skip videos shorter than this many seconds (default: 120)",
    )
    p.add_argument("--python", default=".venv/bin/python", help="Python executable")
    p.add_argument(
        "--load-transcripts",
        action="store_true",
        help="Fetch captions/transcripts during load (default: skip for faster catalog ingestion)",
    )
    p.add_argument(
        "--transcript-delay",
        type=float,
        default=6.0,
        help="Seconds between transcript fetches when --load-transcripts is enabled",
    )
    p.add_argument(
        "--cookies",
        default="",
        help="Path to YouTube cookies.txt for transcript fetches",
    )
    p.add_argument(
        "--proxy",
        default="",
        help="Optional proxy URL for transcript fetches",
    )
    p.add_argument(
        "--in-process",
        action="store_true",
        help="Load every row in this one process instead of one child process per row (#4586)",
    )
    p.add_argument("--results", default="", help="Write the jurisdiction ids loaded to this JSON file (#4586)")
    args = p.parse_args()

    path = Path(args.input).expanduser().resolve()
    if not path.exists():
        print(f"ERROR: input CSV not found: {path}")
        return 2

    rows = list(csv.DictReader(path.open("r", encoding="utf-8")))
    loaded_ok = 0
    skipped_no_channel = 0
    failed = 0

    if args.in_process:
        specs = [spec for spec in (row_spec(r, args.jurisdiction_type) for r in rows) if spec is not None]
        skipped_no_channel = len(rows) - len(specs)
        loaded_ids, failed = load_specs_in_process(specs, args)
        if args.results:
            Path(args.results).expanduser().write_text(json.dumps({"loaded": loaded_ids}), encoding="utf-8")
        print({"loaded_ok": len(loaded_ids), "skipped_no_channel": skipped_no_channel, "failed": failed})
        return 1 if failed else 0

    for r in rows:
        jid = (r.get("jurisdiction_id") or "").strip()
        name = (r.get("county_name") or r.get("jurisdiction_name") or "").strip()
        jtype = (r.get("jurisdiction_type") or "").strip() or (args.jurisdiction_type or "").strip() or "county"
        cid = (r.get("channel_id") or "").strip()
        curl = (r.get("channel_url") or "").strip() or f"https://www.youtube.com/channel/{cid}"
        ctitle = (r.get("channel_title") or "").strip() or name
        discovery_method = (r.get("discovery_method") or "").strip() or "fallback_discovery"
        source_priority = (r.get("source_priority") or "").strip() or "fallback_discovery"

        raw_confidence = (
            (r.get("confidence_score") or "").strip()
            or (r.get("confidence") or "").strip()
        )
        confidence_args: list[str] = []
        if raw_confidence:
            try:
                confidence = float(raw_confidence)
                confidence_args = ["--confidence-score", str(confidence)]
            except ValueError:
                confidence_args = []

        if not (jid and name and cid):
            skipped_no_channel += 1
            continue

        cmd = [
            args.python,
            "packages/scrapers/src/scrapers/youtube/load_youtube_for_jurisdiction.py",
            "--jurisdiction-id",
            jid,
            "--jurisdiction-name",
            name,
            "--state",
            args.state,
            "--jurisdiction-type",
            jtype,
            "--channel-id",
            cid,
            "--channel-title",
            ctitle,
            "--channel-url",
            curl,
            "--discovery-method",
            discovery_method,
            "--source-priority",
            source_priority,
            "--max-videos",
            str(args.max_videos),
            "--min-duration-seconds",
            str(args.min_duration_seconds),
            "--days",
            str(max(0, int(args.days))),
            "--force",
        ] + confidence_args

        if args.load_transcripts:
            cmd += ["--transcript-delay", str(args.transcript_delay)]
            if args.cookies.strip():
                cmd += ["--cookies", args.cookies.strip()]
            if args.proxy.strip():
                cmd += ["--proxy", args.proxy.strip()]
        else:
            cmd += ["--skip-transcripts"]

        rc = subprocess.run(cmd).returncode
        if rc == 0:
            loaded_ok += 1
        else:
            failed += 1

    print({
        "loaded_ok": loaded_ok,
        "skipped_no_channel": skipped_no_channel,
        "failed": failed,
    })

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
