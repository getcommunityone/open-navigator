#!/usr/bin/env python3
"""
Load YouTube catalog (videos + streams tabs) for a single jurisdiction into bronze.

Examples::

    # City of Tuscaloosa, AL (channel from meetings manifest / @TuscaloosaCityAL)
    python packages/scrapers/src/scrapers/youtube/load_youtube_for_jurisdiction.py \\
        --jurisdiction-id municipality_0177256 \\
        --jurisdiction-name Tuscaloosa \\
        --state AL \\
        --channel-id UC74dczS0B3MhDhUHp2ZGRPA \\
        --max-videos 100 --days 0 \\
        --force

    # Then download meeting audio for that city only
    python packages/scrapers/src/scrapers/youtube/download_audio_to_drive.py \\
        --channels Tuscaloosa --meetings-only --years-back 5 --limit 100
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger

from core_lib.paths import repo_root
_root = repo_root(__file__)
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from scrapers.youtube.download_audio_to_drive import (  # noqa: E402
    DEFAULT_YOUTUBE_COOKIES_FILE,
)
from scrapers.youtube.load_youtube_events_to_postgres import (  # noqa: E402
    YouTubeEventsLoader,
)
from scrapers.youtube.discover_progress import (  # noqa: E402
    stamp_channel_checked_for_jurisdiction,
)
from scrapers.youtube.vpn_guard import exit_if_vpn_off, require_vpn  # noqa: E402
from scrapers.youtube.youtube_api_keys import youtube_api_key

# Discover loads only what a launch status needs: the last few meetings, not a channel's history (#3563).
DEFAULT_MAX_VIDEOS = 20
DEFAULT_DAYS = 45


def _resolve_cookies_path(explicit: str | None) -> str | None:
    if explicit and Path(explicit).is_file():
        return explicit
    env = (os.getenv("YOUTUBE_COOKIES") or "").strip()
    if env and Path(env).is_file():
        return env
    if DEFAULT_YOUTUBE_COOKIES_FILE.is_file():
        return str(DEFAULT_YOUTUBE_COOKIES_FILE.resolve())
    return None


@exit_if_vpn_off
def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Load YouTube events for one jurisdiction (Videos + Streams tabs)"
    )
    parser.add_argument("--jurisdiction-id", required=True)
    parser.add_argument("--jurisdiction-name", required=True)
    parser.add_argument("--state", required=True, help="USPS state code, e.g. AL")
    parser.add_argument("--channel-id", required=True, help="YouTube channel ID (UC…)")
    parser.add_argument("--channel-title", default=None)
    parser.add_argument(
        "--channel-url",
        default=None,
        help="Defaults to https://www.youtube.com/channel/{channel_id}",
    )
    parser.add_argument("--jurisdiction-type", default="municipality")
    parser.add_argument(
        "--discovery-method",
        default="jurisdictions_details",
        help="Provenance label for channel mapping (e.g. website_scrape, pattern_match, fallback_discovery)",
    )
    parser.add_argument(
        "--confidence-score",
        type=float,
        default=None,
        help="Optional mapping confidence in [0, 1] when known",
    )
    parser.add_argument(
        "--source-priority",
        default="",
        help="Optional source priority tag (e.g. scraped_official_website, fallback_discovery)",
    )
    parser.add_argument(
        "--max-videos",
        type=int,
        default=DEFAULT_MAX_VIDEOS,
        help=f"Most recent videos to catalog per channel (default: {DEFAULT_MAX_VIDEOS}; #3563)",
    )
    parser.add_argument(
        "--min-duration-seconds",
        type=int,
        default=120,
        help="Skip videos shorter than this many seconds (default: 120)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help=f"Only videos published in the last N days (default: {DEFAULT_DAYS}; 0 = no date limit; #3563)",
    )
    parser.add_argument(
        "--title-regex",
        default=None,
        help="Keep only videos whose title matches (case-insensitive); for shared regional channels (#2209)",
    )
    parser.add_argument("--skip-transcripts", action="store_true")
    parser.add_argument(
        "--transcript-delay",
        type=float,
        default=5.0,
        help="Seconds between caption fetches (default 5; use 8+ if rate limited)",
    )
    parser.add_argument(
        "--cookies",
        default="",
        help="Netscape cookies.txt (or set YOUTUBE_COOKIES / repo youtube_cookies.txt)",
    )
    parser.add_argument(
        "--proxy",
        default="",
        help="Proxy for caption API (or set YOUTUBE_TRANSCRIPT_PROXY)",
    )
    parser.add_argument("--force", action="store_true", help="Ignore incremental cursor")
    parser.add_argument(
        "--database-url",
        default=None,
        help="Postgres URL override (default from OPEN_NAVIGATOR_DATABASE_URL / NEON_DATABASE_URL_DEV)",
    )
    parser.add_argument(
        "--target",
        choices=("dev", "prod"),
        default="dev",
        help="Database target: dev (default) or prod (explicit opt-in)",
    )
    args = parser.parse_args()
    require_vpn()  # channel listing and captions reach YouTube (#488)

    from core_lib.db import dsn_host, resolve_target_database_url

    if args.database_url:
        db_url = args.database_url.strip()
        target_label = "override"
    else:
        try:
            db_url = resolve_target_database_url(args.target)
        except (RuntimeError, ValueError) as exc:
            logger.error("{}", exc)
            raise SystemExit(2) from exc
        target_label = args.target
    logger.info("Target database ({}): {}", target_label, dsn_host(db_url))
    channel_id = args.channel_id.strip()

    cookies = _resolve_cookies_path((args.cookies or "").strip() or None)
    proxy = (args.proxy or os.getenv("YOUTUBE_TRANSCRIPT_PROXY") or "").strip() or None
    if cookies:
        logger.info("Using cookies for transcript fetches: {}", cookies)
    if proxy:
        logger.info("Using proxy for transcript fetches: {}", proxy)
    if not args.skip_transcripts and not cookies:
        logger.warning(
            "No cookies file — anonymous caption fetches often hit IP blocks in WSL. "
            "Use --skip-transcripts or export youtube_cookies.txt (see BYPASS_IP_BLOCK.md)"
        )

    loader = YouTubeEventsLoader(
        database_url=db_url,
        # First key still in quota today; the scraper rotates through the rest on quotaExceeded (#3563).
        youtube_api_key=youtube_api_key(),
        max_videos_per_channel=args.max_videos,
        min_duration_seconds=args.min_duration_seconds,
        days_lookback=args.days if args.days and args.days > 0 else None,
        fetch_transcripts=not args.skip_transcripts,
        force_full_fetch=args.force,
        transcript_delay=args.transcript_delay,
        cookies_file=cookies,
        proxy_url=proxy,
        title_regex=args.title_regex,
    )

    jurisdiction = jurisdiction_payload(
        jurisdiction_id=args.jurisdiction_id,
        jurisdiction_name=args.jurisdiction_name,
        state=args.state,
        jurisdiction_type=args.jurisdiction_type,
        channel_id=channel_id,
        channel_title=args.channel_title,
        channel_url=args.channel_url,
        discovery_method=args.discovery_method,
        confidence_score=args.confidence_score,
        source_priority=args.source_priority,
    )

    logger.info(
        "Loading YouTube for {} ({}) channel {} [videos+streams]",
        jurisdiction["jurisdiction_name"],
        jurisdiction["jurisdiction_id"],
        channel_id,
    )
    inserted = load_and_stamp(loader, jurisdiction)
    if inserted > 0:
        logger.success("Done — wrote {} new/updated event row(s)", inserted)
    else:
        logger.info(
            "Done — NOOP (0 new rows written; channel already up to date or no videos found)"
        )
    loader.conn.close()


def jurisdiction_payload(
    *,
    jurisdiction_id: str,
    jurisdiction_name: str,
    state: str,
    jurisdiction_type: str,
    channel_id: str,
    channel_title: str | None = None,
    channel_url: str | None = None,
    discovery_method: str | None = None,
    confidence_score: float | None = None,
    source_priority: str | None = None,
) -> dict:
    """The jurisdiction dict ``YouTubeEventsLoader.process_jurisdiction`` takes, for one channel.

    Shared by this CLI and the batch loader, which loads many rows in one process (#4586).
    """
    channel_id = (channel_id or "").strip()
    name = (jurisdiction_name or "").strip()
    title = (channel_title or name).strip()
    url = (channel_url or f"https://www.youtube.com/channel/{channel_id}").strip()
    method = (discovery_method or "").strip() or "jurisdictions_details"
    priority = (source_priority or "").strip()
    fuzzy_loaded = priority == "fallback_discovery" or method in {"pattern_match", "youtube_api", "fallback_discovery"}
    state_code = (state or "").strip().upper()
    return {
        "jurisdiction_id": (jurisdiction_id or "").strip(),
        "jurisdiction_name": name,
        "state_code": state_code,
        "state": state_code,
        "jurisdiction_type": (jurisdiction_type or "").strip(),
        "youtube_channels": [
            {
                "channel_id": channel_id,
                "channel_url": url,
                "channel_title": title,
                "channel_type": "municipal",
                "discovery_method": method,
                "confidence": confidence_score,
                "source_priority": priority,
                "fuzzy_loaded": fuzzy_loaded,
            }
        ],
    }


def load_and_stamp(loader: YouTubeEventsLoader, jurisdiction: dict) -> int:
    """Load the jurisdiction's channel, then stamp its scraped row, with or without new videos (#770).

    The stamp is what moves Discover's Last activity while ``discover --load`` runs. A load that fails is not
    stamped: the stamp keeps Discover away for 60 days, and the channel would be lost (#4108).
    """
    jurisdiction_id = str(jurisdiction.get("jurisdiction_id") or "")
    try:
        inserted = loader.process_jurisdiction(jurisdiction)
    except Exception:
        try:
            loader.conn.rollback()  # a failed load can leave the transaction aborted
        except Exception:  # noqa: BLE001 - the load's own error is the one to raise
            pass
        raise
    stamp_channel_checked_for_jurisdiction(loader.conn, jurisdiction_id)
    return inserted


if __name__ == "__main__":
    main()
