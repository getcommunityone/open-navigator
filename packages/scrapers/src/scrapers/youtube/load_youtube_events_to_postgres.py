#!/usr/bin/env python3
"""
Load YouTube Events to bronze.bronze_event_youtube

DECOMPOSITION NOTE (medallion refactor):
    This file is the FETCH layer — the live data acquisition (YouTube Data API,
    yt-dlp video catalog, yt-dlp subtitle download, youtube-transcript-api
    captions). That machinery is irreducible scraping and INTENTIONALLY stays a
    scraper here; it is not a plain REST GET and does not fit BaseAsyncClient.
    The YouTubeEventsLoader class below is kept intact (sibling scripts such as
    load_youtube_for_jurisdiction.py, backfill_jurisdiction_transcripts.py,
    download_tuscaloosa_city_meeting_audio.py, and scrape_priority_states.py
    still import it).

    The LAND layer (thin loader for PRE-COLLECTED records) now lives at
        packages/ingestion/src/ingestion/youtube/events.py
    a DataSourcePipeline that reads JSON/JSONL out of data/cache/youtube/ and
    lands raw rows into bronze.bronze_event_youtube (+ transcripts into
    bronze.bronze_event_youtube_transcript) with a stable SHA-based event_id.

    The DERIVE layer (title->meeting-date parsing, jurisdiction/channel
    classification, dedup) moves DOWNSTREAM to dbt:
        dbt_project/models/staging/stg_youtube__event.sql (+ _schema_stg_youtube.yml)
    No derivation happens in the LAND loader.

This script:
1. Reads YouTube channels from bronze.bronze_event_youtube (existing videos with channel data)
2. For each channel, fetches new videos using YouTube API or yt-dlp fallback
3. Fetches video transcripts (captions/subtitles) from YouTube
4. Incrementally adds/updates events in bronze.bronze_event_youtube table (bronze layer)
5. Stores video transcripts in bronze.bronze_event_youtube_transcript table (bronze layer)
6. Links events to jurisdictions via jurisdiction_id

Usage:
    # Process all jurisdictions with YouTube channels
    python packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py
    
    # Process specific states only
    python packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py --states AL,MA,WI

    # One jurisdiction (Northport) — refresh 2026 live streams into bronze
    python packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py \\
        --jurisdiction-id municipality_0155200 --days 200 --max-videos 80 --skip-transcripts
    
    # Process only new videos (published in last N days)
    python packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py --days 30
    
    # Limit videos per channel
    python packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py --max-videos 10
    
    # Skip transcript fetching (faster)
    python packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py --skip-transcripts
    
    # Fetch text transcripts only (no VTT downloads, faster and cleaner)
    python packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py --text-transcripts-only

    # Priority states: county channels from bronze_jurisdictions_counties_scraped (Neon dev)
    python packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py \\
        --channel-source counties-scraped --states AL,GA,IN,MA,WA,WI --workers 4

    # Same for municipalities with youtube_channel_url on municipalities_scraped
    python packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py \\
        --channel-source municipalities-scraped --states AL,GA,IN,MA,WA,WI --workers 4
"""

import os
import sys
import re
from pathlib import Path
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Dict, Optional, Any, Tuple, Union, Sequence
from collections import Counter
import argparse
import json
import threading
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, as_completed

# One transcript fetch at a time when jurisdiction workers > 1 (avoids IP blocks).
_TRANSCRIPT_FETCH_LOCK = threading.Lock()

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch, RealDictCursor
from loguru import logger
from dotenv import load_dotenv
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    TranscriptsDisabled, 
    NoTranscriptFound, 
    VideoUnavailable,
    IpBlocked
)
import yt_dlp

# YouTube scraper (handles API and yt-dlp fallback) — lives in the localview datasource.
from scrapers.youtube.scrape_youtube_channels import MunicipalYouTubeScraper

from scrapers.youtube.channel_about_links import (
    ensure_bronze_events_channels_link_columns,
)
from scrapers.youtube.youtube_loader_logging import (
    configure_youtube_loader_logging,
    log_progress,
)
from scrapers.youtube.vpn_guard import VpnRequiredError, exit_if_vpn_off, require_vpn  # noqa: E402
from scrapers.discovery.channel_government_mismatch import (  # noqa: E402
    real_channel_title,
    split_videos_naming_other_government,
    title_names_jurisdiction,
)
from scrapers.youtube.pattern_match_gate import PATTERN_MATCH_UNVERIFIED_METHOD  # noqa: E402
from scrapers.youtube import catalog_channels  # noqa: E402
from llm.gemini.transcript_cache_paths import resolve_meeting_event_date

# Pilot priority states. Must equal DEFAULT_PRIORITY_STATES in
# scripts/datasources/jurisdiction_pilot/scrape_priority_states.py (checked by
# tests/test_priority_states_default.py); defined here so the package does not
# import from the legacy scripts/ tree.
DEFAULT_PRIORITY_STATES = ("AL", "GA", "IN", "MA", "WA", "WI")

# Load environment variables from repo root (5 levels up from packages/scrapers/src/scrapers/youtube/)
_root = Path(__file__).resolve().parents[5]
load_dotenv(_root / ".env")


def resolve_loader_database_url(target: str = "dev") -> str:
    """Resolve the target Postgres URL via ``core_lib.db.resolve_target_database_url``.

    Defaults to ``dev`` (``OPEN_NAVIGATOR_DATABASE_URL`` / ``NEON_DATABASE_URL_DEV``)
    and never falls back to ``NEON_DATABASE_URL`` (production).
    """
    from core_lib.db import resolve_target_database_url

    return resolve_target_database_url(target)  # type: ignore[arg-type]


YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")

_CHANNEL_ID_RE = re.compile(r"/channel/((?:UC)[A-Za-z0-9_-]{20,})", re.I)
_HANDLE_RE = re.compile(r"youtube\.com/@([^/?#]+)", re.I)
# Older channel URLs: /user/Name and /c/Name. No API lookup for these; the page has the id.
_LEGACY_CHANNEL_RE = re.compile(r"youtube\.com/(user|c)/([^/?#]+)", re.I)
_UC_ID_CAPTURE = r"((?:UC)[A-Za-z0-9_-]{22})"
# ytInitialData / player response embeds (incl. subscribeEndpoint.channelIds)
_HTML_CHANNEL_ID_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("subscribeEndpoint.channelIds", re.compile(
        rf'"subscribeEndpoint"\s*:\s*\{{[^{{}}]*"channelIds"\s*:\s*\[\s*"{_UC_ID_CAPTURE}"',
        re.I,
    )),
    ("channelId", re.compile(rf'"channelId"\s*:\s*"{_UC_ID_CAPTURE}"', re.I)),
    ("externalId", re.compile(rf'"externalId"\s*:\s*"{_UC_ID_CAPTURE}"', re.I)),
    ("browseId", re.compile(rf'"browseId"\s*:\s*"{_UC_ID_CAPTURE}"', re.I)),
    ("channelMetadataRenderer", re.compile(
        rf'"channelMetadataRenderer"[^{{}}]*"externalId"\s*:\s*"{_UC_ID_CAPTURE}"',
        re.I | re.DOTALL,
    )),
    ("canonicalUrl", re.compile(
        rf"https?://www\.youtube\.com/channel/{_UC_ID_CAPTURE}",
        re.I,
    )),
    ("rssFeed", re.compile(
        rf"feeds/videos\.xml\?channel_id={_UC_ID_CAPTURE}",
        re.I,
    )),
)


def _channel_id_from_url(channel_url: str) -> Optional[str]:
    """Parse ``UC…`` from a canonical ``/channel/UC…`` URL without network I/O."""
    match = _CHANNEL_ID_RE.search(channel_url or "")
    return match.group(1) if match else None


# A jurisdiction id, never a display name (#501): the canonical slug id
# ``{place_slug}_{geoid}`` (``chilton_01021``) or the legacy county code
# ``c-{USPS}-{geoid}`` (``c-AL-01021``). Same patterns as the dbt macro
# ``jurisdiction_name_is_id_shaped`` (dbt_project/macros/jurisdiction_display_name.sql).
_JURISDICTION_SLUG_ID_RE = re.compile(r"^[a-z0-9_]+_[0-9]{5,10}$")
_JURISDICTION_COUNTY_CODE_RE = re.compile(r"^c-[A-Z]{2}-[0-9]+$")


def is_id_shaped_jurisdiction_name(name: Optional[str]) -> bool:
    """True when ``name`` looks like a jurisdiction id rather than a display name."""
    text = (name or "").strip()
    return bool(
        _JURISDICTION_SLUG_ID_RE.match(text) or _JURISDICTION_COUNTY_CODE_RE.match(text)
    )


def display_jurisdiction_name(
    name: Optional[str], jurisdiction_id: Optional[str]
) -> Optional[str]:
    """Return a human display name for ``jurisdiction_name``, or ``None``.

    ``jurisdiction_name`` must never hold an id (#501). Returns ``None`` when the
    name is blank, equals ``jurisdiction_id``, or is id-shaped, so the caller stores
    NULL (dbt staging then resolves the name from ``int_jurisdictions``).
    """
    text = (name or "").strip()
    if not text:
        return None
    if jurisdiction_id is not None and text == str(jurisdiction_id).strip():
        return None
    if is_id_shaped_jurisdiction_name(text):
        return None
    return text


def _log_jurisdiction_name_misses(rows: Sequence[Dict[str, Any]], source_table: str) -> None:
    """Warn once per jurisdiction whose id has no ``int_jurisdictions`` name."""
    for row in rows:
        if row.get("jurisdiction_name") is None:
            logger.warning(
                "No int_jurisdictions name for jurisdiction_id={} ({}); "
                "jurisdiction_name will be NULL — fix the id in {}",
                row.get("jurisdiction_id"),
                row.get("geoid"),
                source_table,
            )


@contextmanager
def _transcript_fetch_slot():
    """Serialize caption requests across parallel jurisdiction workers."""
    if os.getenv("YOUTUBE_LOADER_PARALLEL") == "1":
        with _TRANSCRIPT_FETCH_LOCK:
            yield
    else:
        yield


def _parallel_transcript_mode() -> bool:
    return os.getenv("YOUTUBE_LOADER_PARALLEL") == "1"


def _process_jurisdiction_worker(
    database_url: str,
    jurisdiction: Dict[str, Any],
    loader_kwargs: Dict[str, Any],
) -> int:
    """Thread worker: own DB connection and loader per jurisdiction."""
    loader = YouTubeEventsLoader(database_url=database_url, **loader_kwargs)
    try:
        return loader.process_jurisdiction(jurisdiction)
    finally:
        loader.close()


# True when the stored row belongs to another place on a shared channel and this
# refresh has no title evidence for its own jurisdiction (#778). Used inside
# insert_events' ON CONFLICT. Never keeps a NULL or placeholder (c-XX-nnnnn) id, and
# treats ids ending in the same GEOID (5+ digits) as the same place.
_KEEP_OTHER_PLACE_SQL = (
    "(%(shared_channel)s"
    " AND y.jurisdiction_id IS NOT NULL"
    " AND y.jurisdiction_id !~ '^c-[A-Z]{2}-[0-9]+$'"
    " AND COALESCE(substring(y.jurisdiction_id from '[0-9]{5,}$'), y.jurisdiction_id)"
    " IS DISTINCT FROM COALESCE(substring(EXCLUDED.jurisdiction_id from '[0-9]{5,}$'), EXCLUDED.jurisdiction_id)"
    " AND NOT %(title_names_jurisdiction)s)"
)


def filter_videos_by_title(videos: List[Dict[str, Any]], pattern: "re.Pattern[str]") -> tuple[List[Dict[str, Any]], int]:
    """Videos whose title matches ``pattern``, and how many were dropped (#2209)."""
    kept = [v for v in videos if pattern.search(str(v.get("title") or ""))]
    return kept, len(videos) - len(kept)


def event_title_names_its_jurisdiction(event: Dict[str, Any]) -> bool:
    """True when the event's title names the jurisdiction it is being filed under (#778)."""
    name = event.get("jurisdiction_name")
    if not name:
        return False
    return title_names_jurisdiction(
        event.get("title") or "",
        jurisdiction_name=name,
        jurisdiction_type=event.get("jurisdiction_type") or "",
    )


class YouTubeEventsLoader:
    """Load YouTube videos from jurisdictions into bronze.bronze_event_youtube table."""
    
    def __init__(
        self,
        database_url: str,
        youtube_api_key: Optional[str] = None,
        max_videos_per_channel: int = 200,
        min_duration_seconds: int = 120,
        days_lookback: Optional[int] = None,
        fetch_transcripts: bool = True,
        force_full_fetch: bool = False,
        transcript_delay: float = 2.0,
        use_ytdlp_fallback: bool = True,
        transcript_source: str = "auto",
        cookies_file: Optional[str] = None,
        proxy_url: Optional[str] = None,
        ensure_schema_setup: bool = True,
        transcript_workers: int = 1,
        max_transcripts_per_channel: Optional[int] = None,
        resolve_channels_ytdlp: Optional[bool] = None,
        persist_scraped_channel_ids: bool = True,
        write_policy_cache: bool = True,
        policy_cache_dir: Optional[Union[str, Path]] = None,
        title_regex: Optional[str] = None,
    ):
        # Sanitize database URL to fix common connection issues (Neon channel_binding)
        self.database_url = self._sanitize_database_url(database_url)
        self.youtube_api_key = youtube_api_key
        self.max_videos = max_videos_per_channel
        self.min_duration_seconds = max(0, int(min_duration_seconds or 0))
        # Shared regional channels (#2209): keep only titles that match, e.g. '^Mason County Commission'.
        self.title_regex = re.compile(title_regex, re.I) if title_regex else None
        self.days_lookback = days_lookback
        self.fetch_transcripts = fetch_transcripts
        self.force_full_fetch = force_full_fetch
        self.transcript_delay = transcript_delay  # Delay between transcript fetches (seconds)
        self.transcript_source = (transcript_source or "auto").strip().lower()
        if self.transcript_source == "api-only":
            use_ytdlp_fallback = False
        elif self.transcript_source == "ytdlp-only":
            use_ytdlp_fallback = True
        self.use_ytdlp_fallback = use_ytdlp_fallback
        self.cookies_file = cookies_file
        self.proxy_url = proxy_url  # Proxy URL to bypass IP blocks
        self._last_ytdlp_transcript_error: Optional[str] = None
        self.transcript_workers = max(1, int(transcript_workers or 1))
        self.max_transcripts_per_channel = (
            max(0, int(max_transcripts_per_channel))
            if max_transcripts_per_channel is not None
            else None
        )
        if self.max_transcripts_per_channel == 0:
            self.max_transcripts_per_channel = None

        env_ytdlp = (os.getenv("YOUTUBE_RESOLVE_CHANNELS_YTDLP") or "").strip().lower()
        if resolve_channels_ytdlp is None:
            resolve_channels_ytdlp = env_ytdlp in ("1", "true", "yes", "on")
        self.resolve_channels_ytdlp = bool(resolve_channels_ytdlp)
        self._youtube_api_quota_exceeded = False
        self.persist_scraped_channel_ids = bool(persist_scraped_channel_ids)
        self._scraped_channel_id_columns_ready: set[str] = set()
        self.write_policy_cache = bool(write_policy_cache)
        if policy_cache_dir is not None:
            self.policy_cache_dir = Path(policy_cache_dir)
        else:
            from scrapers.youtube.policy_transcript_cache import (
                DEFAULT_POLICY_CACHE_DIR,
            )

            self.policy_cache_dir = DEFAULT_POLICY_CACHE_DIR

        # Initialize YouTube scraper with cookies/proxy support
        self.scraper = MunicipalYouTubeScraper(
            api_key=youtube_api_key,
            cookies_file=cookies_file,
            proxy_url=proxy_url
        )
        if self.resolve_channels_ytdlp or not youtube_api_key:
            self.scraper.use_ytdlp_fallback = True
        
        # Connect to database
        self.conn = psycopg2.connect(self.database_url)
        
        # Ensure tables and columns exist (optional for tight backfill loops).
        if ensure_schema_setup:
            self._add_jurisdiction_id_column()
            self._create_bronze_event_youtube_transcript_table()
            self._create_bronze_events_channels_table()
            ensure_bronze_events_channels_link_columns(self.conn)
            from scrapers.youtube.bronze_transcript_tracking import (
                ensure_bronze_youtube_transcript_columns,
            )

            ensure_bronze_youtube_transcript_columns(self.conn)
    
    def _sanitize_database_url(self, url: str) -> str:
        """Sanitize database URL to fix common connection issues.
        
        Fixes:
        - Neon's channel_binding=require parameter (causes psycopg2 errors)
        - Quoted parameter values
        - Whitespace and newlines in URL
        """
        # Strip leading/trailing whitespace from entire URL
        url = url.strip()
        
        # Remove newlines and extra whitespace within the URL
        url = re.sub(r'\s+', ' ', url).replace('\n', '').replace('\r', '')
        
        # Fix channel_binding parameter (common issue with Neon/cloud PostgreSQL)
        # psycopg2 doesn't support channel_binding=require, change to prefer or remove
        if 'channel_binding=' in url:
            # First, remove any quotes and whitespace around the value
            url = re.sub(r'channel_binding=\s*["\']?\s*(require|prefer)\s*["\']?\s*', r'channel_binding=prefer', url)
            # Catch any remaining quoted values (with potential whitespace inside)
            url = re.sub(r'channel_binding=\s*["\']([^"\'\'\&\s]+)\s*["\']', r'channel_binding=\1', url)
        
        # Also fix sslmode if it has quotes or whitespace
        if 'sslmode=' in url:
            url = re.sub(r'sslmode=\s*["\']([^"\'\'\&\s]+)\s*["\']', r'sslmode=\1', url)
        
        return url
    
    def _add_jurisdiction_id_column(self):
        """Add jurisdiction_id and channel_id columns to event if they don't exist."""
        from scrapers.youtube.schema_guard import is_base_table, set_local_lock_timeout

        # ``event`` is a dbt view today; ALTER on it only fails, after waiting for a lock (#534).
        if not is_base_table(self.conn, "event"):
            self.conn.commit()
            return
        cursor = self.conn.cursor()
        
        try:
            set_local_lock_timeout(cursor)
            # Add jurisdiction_id column
            cursor.execute("""
                ALTER TABLE event 
                ADD COLUMN IF NOT EXISTS jurisdiction_id VARCHAR(50);
            """)
            
            # Add channel_id column for per-channel tracking
            cursor.execute("""
                ALTER TABLE event 
                ADD COLUMN IF NOT EXISTS channel_id VARCHAR(50);
            """)
            
            # Add YouTube metrics columns
            cursor.execute("""
                ALTER TABLE event
                ADD COLUMN IF NOT EXISTS view_count INTEGER;
            """)
            
            cursor.execute("""
                ALTER TABLE event
                ADD COLUMN IF NOT EXISTS duration_minutes INTEGER;
            """)
            
            cursor.execute("""
                ALTER TABLE event
                ADD COLUMN IF NOT EXISTS like_count INTEGER;
            """)
            
            # Add language column
            cursor.execute("""
                ALTER TABLE event
                ADD COLUMN IF NOT EXISTS language VARCHAR(10);
            """)
            
            # Add channel_type column
            cursor.execute("""
                ALTER TABLE event
                ADD COLUMN IF NOT EXISTS channel_type VARCHAR(50);
            """)
            
            # Add location_description column
            cursor.execute("""
                ALTER TABLE event
                ADD COLUMN IF NOT EXISTS location_description TEXT;
            """)
            
            # Add channel_url column
            cursor.execute("""
                ALTER TABLE event
                ADD COLUMN IF NOT EXISTS channel_url TEXT;
            """)
            
            # Create index for jurisdiction_id
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_events_jurisdiction_id 
                ON event(jurisdiction_id);
            """)
            
            # Create index for channel_id
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_events_channel_id 
                ON event(channel_id);
            """)
            
            # Add unique constraint on video_url to prevent duplicates
            cursor.execute("""
                DO $$ 
                BEGIN
                    ALTER TABLE event 
                    ADD CONSTRAINT unique_video_url 
                    UNIQUE (video_url);
                EXCEPTION
                    WHEN duplicate_object OR duplicate_table THEN NULL;
                END $$;
            """)
            
            # Add foreign key constraint (optional - helps data integrity)
            cursor.execute("""
                DO $$ 
                BEGIN
                    IF EXISTS (
                        SELECT 1
                        FROM information_schema.tables
                        WHERE table_schema = 'public' AND table_name = 'jurisdiction'
                    )
                    AND EXISTS (
                        SELECT 1
                        FROM information_schema.columns
                        WHERE table_schema = 'public'
                          AND table_name = 'jurisdiction'
                          AND column_name = 'jurisdiction_id'
                    ) THEN
                        IF EXISTS (
                            SELECT 1
                            FROM pg_constraint c
                            JOIN pg_class t ON t.oid = c.conrelid
                            JOIN pg_namespace n ON n.oid = t.relnamespace
                            JOIN unnest(c.conkey) WITH ORDINALITY AS cols(attnum, ord) ON TRUE
                            JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = cols.attnum
                            WHERE n.nspname = 'public'
                              AND t.relname = 'jurisdiction'
                              AND c.contype IN ('p', 'u')
                            GROUP BY c.oid
                                                        HAVING array_agg(a.attname::text ORDER BY cols.ord) = ARRAY['jurisdiction_id']
                        ) THEN
                            ALTER TABLE event 
                            ADD CONSTRAINT fk_events_jurisdiction
                            FOREIGN KEY (jurisdiction_id) 
                            REFERENCES jurisdiction(jurisdiction_id)
                            ON DELETE SET NULL;
                        END IF;
                    END IF;
                EXCEPTION
                    WHEN duplicate_object OR duplicate_table THEN NULL;
                END $$;
            """)
            
            self.conn.commit()
            logger.success("✓ Ensured jurisdiction_id, channel_id, metrics, language, location, and channel_url columns exist")
            
        except Exception as e:
            self.conn.rollback()
            logger.warning(f"Note: {e}")
        finally:
            cursor.close()
    
    def _create_bronze_event_youtube_transcript_table(self):
        """Create bronze.bronze_event_youtube_transcript table if it doesn't exist."""
        cursor = self.conn.cursor()
        
        try:
            from scrapers.youtube.schema_guard import set_local_lock_timeout

            set_local_lock_timeout(cursor)
            # Create bronze schema if it doesn't exist
            cursor.execute("CREATE SCHEMA IF NOT EXISTS bronze;")
            
            # Create table matching migration 004 schema
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bronze.bronze_event_youtube_transcript (
                    id SERIAL PRIMARY KEY,
                    video_id VARCHAR(64) NOT NULL,
                    raw_text TEXT,
                    segments JSONB,
                    language VARCHAR(10),
                    is_auto_generated BOOLEAN DEFAULT FALSE,
                    transcript_source VARCHAR(50),
                    ai_model VARCHAR(100),
                    ai_extraction_version VARCHAR(20),
                    has_transcript BOOLEAN DEFAULT FALSE,
                    transcript_quality VARCHAR(20),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            
            # Create indexes
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_bronze_event_youtube_transcript_video_id
                ON bronze.bronze_event_youtube_transcript(video_id);
            """)
            
            cursor.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_bronze_events_text_video_id_unique 
                ON bronze.bronze_event_youtube_transcript(video_id);
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_bronze_events_text_source 
                ON bronze.bronze_event_youtube_transcript(transcript_source);
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_bronze_events_text_quality 
                ON bronze.bronze_event_youtube_transcript(has_transcript, transcript_quality);
            """)
            
            # Full-text search index on raw_text
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_bronze_events_text_search_gin 
                ON bronze.bronze_event_youtube_transcript USING GIN (to_tsvector('english', COALESCE(raw_text, '')));
            """)
            
            self.conn.commit()
            logger.success("✓ Ensured bronze.bronze_event_youtube_transcript table exists")
            
        except Exception as e:
            self.conn.rollback()
            logger.warning(f"Note: {e}")
        finally:
            cursor.close()
    
    def _create_bronze_events_channels_table(self):
        """Create bronze.bronze_events_channels table if it doesn't exist."""
        cursor = self.conn.cursor()
        
        try:
            from scrapers.youtube.schema_guard import set_local_lock_timeout

            set_local_lock_timeout(cursor)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bronze.bronze_events_channels (
                    id SERIAL PRIMARY KEY,
                    channel_id VARCHAR(50) UNIQUE NOT NULL,
                    channel_url TEXT NOT NULL,
                    channel_title VARCHAR(500),
                    channel_type VARCHAR(50),
                    subscriber_count INTEGER,
                    video_count INTEGER,
                    
                    -- Source tracking
                    in_localview BOOLEAN DEFAULT FALSE,
                    in_jurisdictions_details BOOLEAN DEFAULT FALSE,
                    on_public_website BOOLEAN DEFAULT FALSE,
                    in_wikidata BOOLEAN DEFAULT FALSE,
                    
                    -- Discovery metadata
                    discovery_method VARCHAR(100),
                    discovery_date TIMESTAMP,
                    confidence_score FLOAT,
                    
                    -- Jurisdiction associations
                    jurisdictions JSONB,
                    
                    -- Quality flags
                    is_verified BOOLEAN DEFAULT FALSE,
                    is_government BOOLEAN DEFAULT NULL,
                    flagged_as_junk BOOLEAN DEFAULT FALSE,
                    flag_reason TEXT,

                    -- About-tab featured links (parsed from public /about HTML)
                    channel_external_links JSONB,
                    channel_external_links_fetched_at TIMESTAMPTZ,
                    channel_description TEXT,
                    view_count BIGINT,
                    
                    -- Metadata
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_video_check TIMESTAMP,
                    notes TEXT
                );
            """)
            
            # Create indexes
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_channels_channel_id 
                ON bronze.bronze_events_channels(channel_id);
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_channels_in_localview 
                ON bronze.bronze_events_channels(in_localview);
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_channels_is_government 
                ON bronze.bronze_events_channels(is_government);
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_channels_flagged 
                ON bronze.bronze_events_channels(flagged_as_junk);
            """)
            
            self.conn.commit()
            logger.success("✓ Ensured bronze.bronze_events_channels table exists")
            
        except Exception as e:
            self.conn.rollback()
            logger.warning(f"Note: {e}")
        finally:
            cursor.close()
    
    def upsert_channel(
        self,
        channel_id: str,
        channel_url: str,
        channel_title: str,
        channel_type: str,
        jurisdiction_id: str,
        jurisdiction_name: str,
        state_code: str,
        discovery_method: str = 'jurisdictions_details',
        confidence_score: float = None
    ):
        """Upsert channel information into bronze.bronze_events_channels."""
        cursor = self.conn.cursor()
        
        try:
            # bronze_events_localview has no channel_id; link LocalView rows (datasource_id = video_id)
            # to a channel via int_localview_youtube_video_channels (dbt) or bronze_event_youtube.
            in_localview = False
            for probe_sql, probe_params in (
                (
                    """
                    SELECT EXISTS(
                        SELECT 1
                        FROM bronze.bronze_events_localview lv
                        INNER JOIN intermediate.int_localview_youtube_video_channels m
                            ON m.video_id = lv.datasource_id
                        WHERE lv.datasource = 'localview'
                          AND m.channel_id = %s
                    )
                    """,
                    (channel_id,),
                ),
                (
                    """
                    SELECT EXISTS(
                        SELECT 1
                        FROM bronze.bronze_events_localview lv
                        INNER JOIN bronze.bronze_event_youtube y
                            ON y.video_id = lv.datasource_id
                        WHERE lv.datasource = 'localview'
                          AND y.channel_id = %s
                    )
                    """,
                    (channel_id,),
                ),
            ):
                try:
                    cursor.execute(probe_sql, probe_params)
                    if cursor.fetchone()[0]:
                        in_localview = True
                        break
                except Exception as exc:
                    logger.debug("LocalView channel probe skipped: {}", exc)
            
            # Prepare jurisdiction data
            jurisdiction_data = {
                'jurisdiction_id': jurisdiction_id,
                'jurisdiction_name': jurisdiction_name,
                'state_code': state_code
            }
            
            cursor.execute("""
                INSERT INTO bronze.bronze_events_channels (
                    channel_id, channel_url, channel_title, channel_type,
                    in_localview, in_jurisdictions_details,
                    discovery_method, discovery_date, confidence_score,
                    jurisdictions, last_updated
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, TRUE,
                    %s, CURRENT_TIMESTAMP, %s,
                    %s::jsonb, CURRENT_TIMESTAMP
                )
                ON CONFLICT (channel_id) DO UPDATE SET
                    channel_title = COALESCE(EXCLUDED.channel_title, bronze.bronze_events_channels.channel_title),
                    channel_type = COALESCE(EXCLUDED.channel_type, bronze.bronze_events_channels.channel_type),
                    in_localview = EXCLUDED.in_localview OR bronze.bronze_events_channels.in_localview,
                    in_jurisdictions_details = TRUE,
                    discovery_method = COALESCE(EXCLUDED.discovery_method, bronze.bronze_events_channels.discovery_method),
                    confidence_score = COALESCE(EXCLUDED.confidence_score, bronze.bronze_events_channels.confidence_score),
                    jurisdictions = CASE
                        WHEN bronze.bronze_events_channels.jurisdictions IS NULL THEN %s::jsonb
                        WHEN NOT bronze.bronze_events_channels.jurisdictions @> %s::jsonb 
                        THEN bronze.bronze_events_channels.jurisdictions || %s::jsonb
                        ELSE bronze.bronze_events_channels.jurisdictions
                    END,
                    last_updated = CURRENT_TIMESTAMP
            """, (
                channel_id, channel_url, channel_title, channel_type,
                in_localview,
                discovery_method, confidence_score,
                json.dumps([jurisdiction_data]),
                json.dumps([jurisdiction_data]),
                json.dumps([jurisdiction_data]),
                json.dumps([jurisdiction_data])
            ))
            
            self.conn.commit()
            
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error upserting channel {channel_id}: {e}")
        finally:
            cursor.close()
    
    @staticmethod
    def _is_youtube_api_quota_error(exc: Exception) -> bool:
        msg = str(exc)
        return (
            "quotaExceeded" in msg
            or "youtube.quota" in msg
            or "exceeded your" in msg.lower()
        )

    @staticmethod
    def _extract_channel_id_from_youtube_html(
        html: str,
        *,
        final_url: str = "",
    ) -> Optional[str]:
        """
        Parse ``UC…`` from public channel page HTML (ytInitialData), no API quota.

        Includes ``subscribeEndpoint.channelIds`` (e.g. @OfficialBaldwin → UCeV9EK3GqBVa6tgCjpIzXlA).
        """
        if not html:
            return None
        normalized = html.replace("\\/", "/")
        for url in (final_url,):
            m = _CHANNEL_ID_RE.search(url or "")
            if m:
                return m.group(1)
        counts: Counter[str] = Counter()
        for _label, pattern in _HTML_CHANNEL_ID_PATTERNS:
            for match in pattern.finditer(normalized):
                cid = match.group(1)
                if cid.startswith("UC") and len(cid) >= 24:
                    counts[cid] += 3 if _label == "subscribeEndpoint.channelIds" else 1
        if not counts:
            return None
        cid, _hits = counts.most_common(1)[0]
        return cid

    def _youtube_cookie_header(self) -> Optional[str]:
        path = (self.cookies_file or "").strip()
        if not path or not Path(path).is_file():
            return None
        try:
            from http.cookiejar import MozillaCookieJar

            jar = MozillaCookieJar(path)
            jar.load(ignore_discard=True, ignore_expires=True)
            parts = [
                f"{c.name}={c.value}"
                for c in jar
                if "youtube.com" in (c.domain or "")
            ]
            return "; ".join(parts) if parts else None
        except Exception as exc:
            logger.debug("Could not load cookies for channel page fetch: {}", exc)
            return None

    def _resolve_handle_via_page_html(self, handle: str) -> Optional[str]:
        """GET ``/@handle`` (and /videos) and scrape embedded channel id from page source."""
        if not handle:
            return None
        return self._resolve_channel_page_html(f"https://www.youtube.com/@{handle}", f"@{handle}")

    def _resolve_channel_page_html(self, base_url: str, label: str) -> Optional[str]:
        """GET a channel page (``/@handle``, ``/user/Name``, ``/c/Name``; also /videos and
        /about) and scrape the embedded UC channel id from the page source."""
        base_url = (base_url or "").strip().rstrip("/")
        if not base_url:
            return None
        try:
            import httpx
        except ImportError:
            return None

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        }
        cookie_header = self._youtube_cookie_header()
        if cookie_header:
            headers["Cookie"] = cookie_header

        for suffix in ("", "/videos", "/about"):
            page_url = f"{base_url}{suffix}"
            require_vpn()  # outside the try: a VPN drop must stop the run (#488)
            try:
                with httpx.Client(
                    follow_redirects=True,
                    timeout=30.0,
                    headers=headers,
                ) as client:
                    resp = client.get(page_url)
                    resp.raise_for_status()
                cid = self._extract_channel_id_from_youtube_html(
                    resp.text,
                    final_url=str(resp.url),
                )
                if cid:
                    logger.info(
                        "Resolved {} → {} from page HTML ({})",
                        label,
                        cid,
                        suffix or "/",
                    )
                    return cid
            except Exception as exc:
                logger.debug("Page fetch failed for {}{}: {}", label, suffix, exc)
        return None

    def _resolve_handle_without_api(self, handle: str) -> Optional[str]:
        """yt-dlp tab extract, then HTML ytInitialData (subscribeEndpoint, channelId, …)."""
        if not handle:
            return None
        for suffix in ("/videos", "/streams", ""):
            tab_url = f"https://www.youtube.com/@{handle}{suffix}"
            entries, _ = self.scraper._ytdlp_extract_tab_entries(tab_url, max_results=3)
            for entry in entries:
                cid = str(entry.get("channel_id") or "").strip()
                if cid.startswith("UC"):
                    return cid
            if entries:
                uploader_id = str((entries[0] or {}).get("uploader_id") or "").strip()
                if uploader_id.startswith("UC"):
                    return uploader_id
        return self._resolve_handle_via_page_html(handle)

    def resolve_channel_id_from_url(self, channel_url: str) -> Tuple[Optional[str], str]:
        """Resolve a UC channel id from ``/channel/UC…``, ``@handle``, ``/user/`` or ``/c/`` URLs."""
        url = (channel_url or "").strip()
        if not url:
            return None, url

        match = _CHANNEL_ID_RE.search(url)
        if match:
            channel_id = match.group(1)
            return channel_id, f"https://www.youtube.com/channel/{channel_id}"

        handle_match = _HANDLE_RE.search(url)
        if handle_match:
            handle = handle_match.group(1)

            channel_id = self._resolve_handle_without_api(handle)
            if channel_id:
                return channel_id, f"https://www.youtube.com/channel/{channel_id}"

            if (
                not self.resolve_channels_ytdlp
                and not self._youtube_api_quota_exceeded
                and self.scraper.youtube
            ):
                try:
                    response = (
                        self.scraper.youtube.channels()
                        .list(part="id", forHandle=handle)
                        .execute()
                    )
                    items = response.get("items") or []
                    if items:
                        channel_id = str(items[0]["id"])
                        return channel_id, f"https://www.youtube.com/channel/{channel_id}"
                except Exception as exc:
                    if self._is_youtube_api_quota_error(exc):
                        rotate = getattr(self.scraper, "_rotate_key_after_quota", None)
                        if rotate is None or not rotate(f"forHandle @{handle}"):
                            self._youtube_api_quota_exceeded = True
                            self.scraper.use_ytdlp_fallback = True
                            logger.error(
                                "YouTube Data API quota exceeded on every key — resolving @{} via yt-dlp only",
                                handle,
                            )
                    else:
                        logger.debug("forHandle lookup failed for @{}: {}", handle, exc)

            logger.debug("Could not resolve channel id for @{} (yt-dlp + page HTML + API)", handle)

        legacy_match = _LEGACY_CHANNEL_RE.search(url)
        if legacy_match:
            kind, name = legacy_match.group(1).lower(), legacy_match.group(2)
            channel_id = self._resolve_channel_page_html(
                f"https://www.youtube.com/{kind}/{name}", f"/{kind}/{name}"
            )
            if channel_id:
                return channel_id, f"https://www.youtube.com/channel/{channel_id}"
            logger.debug("Could not resolve channel id for /{}/{} (page HTML)", kind, name)

        return None, url

    _SCRAPED_CHANNEL_TABLES = {
        "counties-scraped": "bronze.bronze_jurisdictions_counties_scraped",
        "municipalities-scraped": "bronze.bronze_jurisdictions_municipalities_scraped",
    }

    def _ensure_scraped_youtube_channel_id_column(self, table: str) -> None:
        if table in self._scraped_channel_id_columns_ready:
            return
        from scrapers.youtube.schema_guard import missing_columns, set_local_lock_timeout

        schema, _, name = table.partition(".")
        if not missing_columns(self.conn, schema, name, ("youtube_channel_id",)):
            self.conn.commit()
            self._scraped_channel_id_columns_ready.add(table)
            return
        cursor = self.conn.cursor()
        try:
            set_local_lock_timeout(cursor)
            cursor.execute(
                f"""
                ALTER TABLE {table}
                ADD COLUMN IF NOT EXISTS youtube_channel_id TEXT
                """
            )
            self.conn.commit()
            self._scraped_channel_id_columns_ready.add(table)
        finally:
            cursor.close()

    def persist_scraped_channel_resolution(
        self,
        *,
        table: str,
        geoid: str,
        channel_id: str,
        canonical_url: str,
    ) -> bool:
        """Write resolved ``UC…`` id and canonical channel URL when id was missing."""
        if not self.persist_scraped_channel_ids:
            return False
        gid = (geoid or "").strip()
        cid = (channel_id or "").strip()
        curl = (canonical_url or "").strip()
        if not gid or not cid.startswith("UC"):
            return False
        if not curl.startswith("http"):
            curl = f"https://www.youtube.com/channel/{cid}"

        self._ensure_scraped_youtube_channel_id_column(table)
        cursor = self.conn.cursor()
        try:
            # Bump discovered_at so Discover-stage Last activity
            # (MAX(discovered_at) on bronze_jurisdictions_*_scraped) moves as
            # each channel load lands (#740).
            cursor.execute(
                f"""
                UPDATE {table}
                SET youtube_channel_id = %s,
                    youtube_channel_url = %s,
                    discovered_at = NOW()
                WHERE geoid = %s
                  AND (
                        youtube_channel_id IS NULL
                        OR BTRIM(youtube_channel_id) = ''
                  )
                """,
                (cid, curl, gid),
            )
            updated = cursor.rowcount > 0
            self.conn.commit()
            if updated:
                logger.info(
                    "Persisted youtube_channel_id on {} geoid={} (was empty)",
                    table.split(".")[-1],
                    gid,
                )
            return updated
        except Exception as exc:
            self.conn.rollback()
            logger.warning(
                "Failed to persist youtube_channel_id on {} geoid={}: {}",
                table,
                gid,
                exc,
            )
            return False
        finally:
            cursor.close()

    def backfill_scraped_channel_ids(
        self,
        *,
        channel_source: str,
        states_filter: Optional[List[str]] = None,
        jurisdiction_id: Optional[str] = None,
    ) -> int:
        """Resolve and persist ``youtube_channel_id`` for scraped rows that only have a URL."""
        table = self._SCRAPED_CHANNEL_TABLES.get(channel_source)
        if not table:
            logger.warning("backfill_scraped_channel_ids: unsupported source {}", channel_source)
            return 0

        self._ensure_scraped_youtube_channel_id_column(table)
        cursor = self.conn.cursor(cursor_factory=RealDictCursor)
        query = f"""
            SELECT geoid, jurisdiction_id, BTRIM(youtube_channel_url) AS youtube_channel_url,
                   BTRIM(youtube_channel_id) AS youtube_channel_id
            FROM {table}
            WHERE youtube_channel_url IS NOT NULL
              AND BTRIM(youtube_channel_url) <> ''
              AND (
                    youtube_channel_id IS NULL
                    OR BTRIM(youtube_channel_id) = ''
              )
        """
        params: list[Any] = []
        if states_filter:
            query += " AND upper(btrim(usps::text)) = ANY(%s)"
            params.append([s.upper() for s in states_filter])
        if jurisdiction_id:
            query += " AND jurisdiction_id = %s"
            params.append(jurisdiction_id.strip())
        query += " ORDER BY usps, geoid"

        cursor.execute(query, params)
        rows = cursor.fetchall()
        cursor.close()

        updated = 0
        skipped = 0
        for row in rows:
            url = str(row["youtube_channel_url"] or "").strip()
            channel_id, canonical_url = self.resolve_channel_id_from_url(url)
            if not channel_id:
                skipped += 1
                logger.warning(
                    "backfill skip {} — could not resolve {}",
                    row.get("jurisdiction_id") or row.get("geoid"),
                    url,
                )
                continue
            if self.persist_scraped_channel_resolution(
                table=table,
                geoid=str(row["geoid"]),
                channel_id=channel_id,
                canonical_url=canonical_url,
            ):
                updated += 1

        logger.info(
            "backfill_scraped_channel_ids: {} updated, {} skipped (of {} rows)",
            updated,
            skipped,
            len(rows),
        )
        return updated

    def get_jurisdictions_from_counties_scraped(
        self,
        states_filter: Optional[List[str]] = None,
        jurisdiction_id: Optional[str] = None,
    ) -> List[Dict]:
        """County jurisdictions with ``youtube_channel_url`` on ``bronze_jurisdictions_counties_scraped``."""
        cursor = self.conn.cursor(cursor_factory=RealDictCursor)
        query = """
            SELECT
                s.geoid,
                s.usps AS state_code,
                COALESCE(j.state, s.usps) AS state,
                s.jurisdiction_id,
                -- Display name only; NULL when the id has no int_jurisdictions row.
                -- Never COALESCE to the id: it would be stored as the name (#501).
                j.name AS jurisdiction_name,
                COALESCE(j.jurisdiction_type, 'county') AS jurisdiction_type,
                BTRIM(s.youtube_channel_url) AS youtube_channel_url,
                BTRIM(s.youtube_channel_id) AS youtube_channel_id,
                s.youtube_channel_selection_method,
                s.youtube_channel_selection_confidence
            FROM bronze.bronze_jurisdictions_counties_scraped s
            LEFT JOIN intermediate.int_jurisdictions j
                ON j.jurisdiction_id = s.jurisdiction_id
            WHERE s.youtube_channel_url IS NOT NULL
              AND BTRIM(s.youtube_channel_url) <> ''
              -- A handle guess the jurisdiction's own site does not link (#535).
              AND COALESCE(s.youtube_channel_selection_method, '') <> %s
        """
        params: list[Any] = [PATTERN_MATCH_UNVERIFIED_METHOD]
        if states_filter:
            query += " AND upper(btrim(s.usps::text)) = ANY(%s)"
            params.append([s.upper() for s in states_filter])
        if jurisdiction_id:
            query += " AND s.jurisdiction_id = %s"
            params.append(jurisdiction_id.strip())
        query += " ORDER BY s.usps, s.jurisdiction_id"

        cursor.execute(query, params)
        rows = cursor.fetchall()
        cursor.close()

        _log_jurisdiction_name_misses(rows, "bronze.bronze_jurisdictions_counties_scraped")

        jurisdictions: List[Dict] = []
        counties_table = "bronze.bronze_jurisdictions_counties_scraped"
        for row in rows:
            channel_url = str(row["youtube_channel_url"] or "").strip()
            stored_id = str(row.get("youtube_channel_id") or "").strip()
            url_id = _channel_id_from_url(channel_url)
            if stored_id.startswith("UC"):
                channel_id = stored_id
                normalized_url = (
                    channel_url
                    if url_id == stored_id
                    else f"https://www.youtube.com/channel/{channel_id}"
                )
            elif url_id:
                channel_id = url_id
                normalized_url = f"https://www.youtube.com/channel/{channel_id}"
                self.persist_scraped_channel_resolution(
                    table=counties_table,
                    geoid=str(row["geoid"]),
                    channel_id=channel_id,
                    canonical_url=normalized_url,
                )
            else:
                channel_id, normalized_url = self.resolve_channel_id_from_url(channel_url)
                if channel_id:
                    self.persist_scraped_channel_resolution(
                        table=counties_table,
                        geoid=str(row["geoid"]),
                        channel_id=channel_id,
                        canonical_url=normalized_url,
                    )
            if not channel_id:
                logger.warning(
                    "Skipping {} — could not resolve channel id from {}",
                    row["jurisdiction_id"],
                    channel_url,
                )
                continue
            jurisdictions.append(
                {
                    "jurisdiction_id": row["jurisdiction_id"],
                    "jurisdiction_name": row["jurisdiction_name"],
                    "state_code": row["state_code"],
                    "state": row["state"],
                    "jurisdiction_type": row["jurisdiction_type"],
                    "youtube_channels": [
                        {
                            "channel_id": channel_id,
                            "channel_url": normalized_url,
                            "channel_title": row["jurisdiction_name"],
                            "channel_type": "county",
                            "discovery_method": row.get("youtube_channel_selection_method")
                            or "counties_scraped",
                            "confidence": row.get("youtube_channel_selection_confidence"),
                        }
                    ],
                    "youtube_channel_count": 1,
                }
            )

        logger.info(
            "Found {} counties with YouTube channels (source=bronze.bronze_jurisdictions_counties_scraped)",
            len(jurisdictions),
        )
        return jurisdictions

    def get_jurisdictions_from_municipalities_scraped(
        self,
        states_filter: Optional[List[str]] = None,
        jurisdiction_id: Optional[str] = None,
    ) -> List[Dict]:
        """Municipality jurisdictions with ``youtube_channel_url`` on ``bronze_jurisdictions_municipalities_scraped``."""
        cursor = self.conn.cursor(cursor_factory=RealDictCursor)
        query = """
            SELECT
                s.geoid,
                s.usps AS state_code,
                COALESCE(j.state, s.usps) AS state,
                s.jurisdiction_id,
                -- Display name only; NULL when the id has no int_jurisdictions row.
                -- Never COALESCE to the id: it would be stored as the name (#501).
                j.name AS jurisdiction_name,
                COALESCE(j.jurisdiction_type, 'municipality') AS jurisdiction_type,
                BTRIM(s.youtube_channel_url) AS youtube_channel_url,
                BTRIM(s.youtube_channel_id) AS youtube_channel_id,
                s.youtube_channel_selection_method,
                s.youtube_channel_selection_confidence
            FROM bronze.bronze_jurisdictions_municipalities_scraped s
            LEFT JOIN intermediate.int_jurisdictions j
                ON j.jurisdiction_id = s.jurisdiction_id
            WHERE s.youtube_channel_url IS NOT NULL
              AND BTRIM(s.youtube_channel_url) <> ''
              -- A handle guess the jurisdiction's own site does not link (#535).
              AND COALESCE(s.youtube_channel_selection_method, '') <> %s
        """
        params: list[Any] = [PATTERN_MATCH_UNVERIFIED_METHOD]
        if states_filter:
            query += " AND upper(btrim(s.usps::text)) = ANY(%s)"
            params.append([s.upper() for s in states_filter])
        if jurisdiction_id:
            query += " AND s.jurisdiction_id = %s"
            params.append(jurisdiction_id.strip())
        query += " ORDER BY s.usps, s.jurisdiction_id"

        cursor.execute(query, params)
        rows = cursor.fetchall()
        cursor.close()

        _log_jurisdiction_name_misses(rows, "bronze.bronze_jurisdictions_municipalities_scraped")

        jurisdictions: List[Dict] = []
        municipalities_table = "bronze.bronze_jurisdictions_municipalities_scraped"
        for row in rows:
            channel_url = str(row["youtube_channel_url"] or "").strip()
            stored_id = str(row.get("youtube_channel_id") or "").strip()
            url_id = _channel_id_from_url(channel_url)
            if stored_id.startswith("UC"):
                channel_id = stored_id
                normalized_url = (
                    channel_url
                    if url_id == stored_id
                    else f"https://www.youtube.com/channel/{channel_id}"
                )
            elif url_id:
                channel_id = url_id
                normalized_url = f"https://www.youtube.com/channel/{channel_id}"
                self.persist_scraped_channel_resolution(
                    table=municipalities_table,
                    geoid=str(row["geoid"]),
                    channel_id=channel_id,
                    canonical_url=normalized_url,
                )
            else:
                channel_id, normalized_url = self.resolve_channel_id_from_url(channel_url)
                if channel_id:
                    self.persist_scraped_channel_resolution(
                        table=municipalities_table,
                        geoid=str(row["geoid"]),
                        channel_id=channel_id,
                        canonical_url=normalized_url,
                    )
            if not channel_id:
                logger.warning(
                    "Skipping {} — could not resolve channel id from {}",
                    row["jurisdiction_id"],
                    channel_url,
                )
                continue
            jurisdictions.append(
                {
                    "jurisdiction_id": row["jurisdiction_id"],
                    "jurisdiction_name": row["jurisdiction_name"],
                    "state_code": row["state_code"],
                    "state": row["state"],
                    "jurisdiction_type": row["jurisdiction_type"],
                    "youtube_channels": [
                        {
                            "channel_id": channel_id,
                            "channel_url": normalized_url,
                            "channel_title": row["jurisdiction_name"],
                            "channel_type": "municipality",
                            "discovery_method": row.get("youtube_channel_selection_method")
                            or "municipalities_scraped",
                            "confidence": row.get("youtube_channel_selection_confidence"),
                        }
                    ],
                    "youtube_channel_count": 1,
                }
            )

        logger.info(
            "Found {} municipalities with YouTube channels (source=bronze.bronze_jurisdictions_municipalities_scraped)",
            len(jurisdictions),
        )
        return jurisdictions

    def get_jurisdictions_with_youtube(
        self,
        states_filter: Optional[List[str]] = None,
        jurisdiction_id: Optional[str] = None,
        *,
        channel_source: str = "auto",
    ) -> List[Dict]:
        """Get jurisdictions that have YouTube channels (sources: ``scrapers.youtube.catalog_channels``, #2749).

        ``counties-scraped`` / ``municipalities-scraped``: the scraped tables; for one place with no channel there,
        its stored channels instead. ``stored``: channels on the place's stored videos (not gated, not shared by
        several places). ``auto``: the union of ``intermediate.int_events_channels``, the channel registry and the
        stored channels.
        """
        if channel_source in ("counties-scraped", "municipalities-scraped"):
            if channel_source == "counties-scraped":
                rows = self.get_jurisdictions_from_counties_scraped(states_filter, jurisdiction_id=jurisdiction_id)
            else:
                rows = self.get_jurisdictions_from_municipalities_scraped(states_filter, jurisdiction_id=jurisdiction_id)
            if rows or not jurisdiction_id:
                return rows
            # The same union as `auto`, so a place the run's pre-filter counted as having a channel finds it here.
            fallback = self._union_channel_rows(states_filter, jurisdiction_id)
            if fallback:
                logger.info(
                    "No channel for {} on the {} table; using {} channel(s) from the verified, registry and stored "
                    "sources (#2749)",
                    jurisdiction_id, channel_source, fallback[0]["youtube_channel_count"],
                )
            else:
                logger.warning("No channel for {} from the {} table or any other source", jurisdiction_id, channel_source)
            return fallback
        if channel_source == "stored":
            rows = self._stored_channel_rows(states_filter, jurisdiction_id)
            logger.info("Found {} jurisdictions with YouTube channels (source=stored videos)", len(rows))
            return rows

        return self._union_channel_rows(states_filter, jurisdiction_id)

    def _union_channel_rows(self, states_filter: Optional[List[str]], jurisdiction_id: Optional[str]) -> List[Dict]:
        """``auto``: verified, registry and stored channels, merged per place (#2749)."""
        verified = self._verified_channel_rows(states_filter, jurisdiction_id)
        cursor = self.conn.cursor(cursor_factory=RealDictCursor)
        try:
            registry = catalog_channels.registry_channel_rows(cursor, states_filter, jurisdiction_id)
        except Exception:  # noqa: BLE001 - a missing or stale registry must not stop the catalog
            self.conn.rollback()
            logger.exception("Channel registry unavailable")
            registry = []
        finally:
            cursor.close()
        stored = self._stored_channel_rows(states_filter, jurisdiction_id)
        merged = catalog_channels.merge_channel_rows(verified, registry, stored)
        logger.info(
            "Found {} jurisdictions with YouTube channels ({} verified, {} registry, {} stored)",
            len(merged), len(verified), len(registry), len(stored),
        )
        return merged

    def _stored_channel_rows(self, states_filter: Optional[List[str]], jurisdiction_id: Optional[str]) -> List[Dict]:
        cursor = self.conn.cursor(cursor_factory=RealDictCursor)
        try:
            # The excluded set is one scan of the video table: computed once per loader, not per place.
            if getattr(self, "_excluded_channel_ids", None) is None:
                self._excluded_channel_ids = catalog_channels.excluded_channel_ids(cursor)
            return catalog_channels.stored_channel_rows(
                cursor, states_filter, jurisdiction_id, excluded=self._excluded_channel_ids
            )
        except Exception:  # noqa: BLE001
            self.conn.rollback()
            logger.exception("Stored channels unavailable")
            return []
        finally:
            cursor.close()

    def _verified_channel_rows(self, states_filter: Optional[List[str]], jurisdiction_id: Optional[str]) -> List[Dict]:
        """Golden verified county/municipality channels (``intermediate.int_events_channels``)."""
        cursor = self.conn.cursor(cursor_factory=RealDictCursor)
        try:
            query_int = """
                SELECT
                    j.jurisdiction_id,
                    j.name AS jurisdiction_name,
                    j.state_code,
                    j.state,
                    j.jurisdiction_type,
                    jsonb_agg(
                        DISTINCT jsonb_build_object(
                            'channel_id', ec.youtube_channel_id,
                            'channel_url', ec.youtube_channel_url,
                            'channel_title', COALESCE(NULLIF(BTRIM(ec.channel_title), ''), j.name),
                            'channel_type', 'unknown'
                        )
                    ) AS youtube_channels,
                    COUNT(DISTINCT ec.youtube_channel_id) AS youtube_channel_count
                FROM intermediate.int_events_channels ec
                INNER JOIN intermediate.int_jurisdictions j
                    ON j.jurisdiction_id = ec.jurisdiction_id
                WHERE ec.youtube_channel_id IS NOT NULL
                  AND BTRIM(ec.youtube_channel_id) <> ''
                  AND ec.jurisdiction_type IN ('county', 'municipality')
                  AND COALESCE(ec.official_meeting_confidence, 0) >= 0.55
            """

            params_int: list[Any] = []
            if states_filter:
                query_int += " AND j.state_code = ANY(%s)"
                params_int.append(states_filter)
            if jurisdiction_id:
                query_int += " AND j.jurisdiction_id = %s"
                params_int.append(jurisdiction_id.strip())

            query_int += """
                GROUP BY j.jurisdiction_id, j.name, j.state_code, j.state, j.jurisdiction_type
                HAVING COUNT(DISTINCT ec.youtube_channel_id) > 0
                ORDER BY youtube_channel_count DESC, jurisdiction_name
            """

            cursor.execute(query_int, params_int)
            return [dict(r) for r in cursor.fetchall()]
        except Exception as exc:  # noqa: BLE001
            self.conn.rollback()
            logger.warning("Verified channel source unavailable: {}", exc)
            return []
        finally:
            cursor.close()

    def is_channel_flagged(self, channel_id: str) -> tuple[bool, str]:
        """Check if channel is flagged as junk in bronze.bronze_events_channels."""
        cursor = self.conn.cursor()
        
        try:
            cursor.execute("""
                SELECT flagged_as_junk, flag_reason, is_government
                FROM bronze.bronze_events_channels
                WHERE channel_id = %s
            """, (channel_id,))
            
            result = cursor.fetchone()
            
            if result:
                flagged, reason, is_govt = result
                if flagged:
                    return True, reason or "Flagged as junk"
                if is_govt == False:  # Explicitly marked as NOT government
                    return True, "Confirmed non-government channel"
            
            return False, ""
            
        except Exception as e:
            logger.debug(f"Error checking channel flag status: {e}")
            return False, ""
        finally:
            cursor.close()
    
    def extract_channel_ids(
        self,
        youtube_channels_json: Any,
        *,
        trust_catalog: bool = False,
    ) -> List[Dict[str, Any]]:
        """Extract channel IDs and metadata from youtube_channels JSONB field.
        
        Filters to ONLY include government/official channels using:
        1. in_localview = true (verified government channels)
        2. policy_score > 0 (channels with policy/government relevance)
        3. Government-related title keywords
        
        Excludes churches, businesses, news, entertainment, etc.
        """
        if not youtube_channels_json:
            return []
        
        # INCLUDE patterns for government channels (must have at least one)
        GOVERNMENT_KEYWORDS = [
            'city', 'town', 'village', 'municipal', 'municipality',
            'county', 'parish',
            'state', 'commonwealth', 'government', 'gov',
            'council', 'commission', 'board',
            'school district', 'public schools',
            'department of', 'bureau of', 'office of'
        ]
        
        # EXCLUDE patterns for CLEARLY non-government channels
        EXCLUDE_PATTERNS = [
            'church', 'chapel', 'cathedral', 'ministry', 'ministries',  # Religious
            'bible', 'christian', 'baptist', 'methodist', 'lutheran', 'catholic',  # Religious
            'llc', 'inc', 'incorporated', 'company', 'corp',  # Business entities
            'carpet', 'floor', 'furniture', 'auto', 'car', 'truck',  # Businesses
            'software', 'tech', 'technologies',  # Software/tech companies
            'cnn', 'fox news', 'msnbc', 'nbc news', 'abc news', 'cbs news',  # Major news networks
            'news network', 'breaking news', 'live news',  # News channels
            'news.net', 'news group', 'newsgroup', 'newspaper', 'the post', ' post',  # News media
            'press', 'media', 'journalism',  # News media
            'coast to coast', 'radio', 'am official', 'fm official',  # Radio shows
            'gossip', 'rumors', 'drama', 'tea', 'free press', 'getto',  # Gossip/drama channels
            '- topic',  # YouTube auto-generated channels
            'vevo',  # Music video platform
            'last week tonight', 'john oliver', 'daily show', 'stephen colbert',  # Entertainment shows
            'podcast', 'radio show',  # Media shows
            'real estate', 'realty', 'properties',  # Real estate
        ]
        
        channels = []
        
        # Handle different JSON formats
        if isinstance(youtube_channels_json, str):
            youtube_channels_json = json.loads(youtube_channels_json)
        
        if isinstance(youtube_channels_json, list):
            for item in youtube_channels_json:
                if isinstance(item, dict):
                    # Extract channel_id from various possible field names
                    channel_id = (
                        item.get('channel_id') or 
                        item.get('channelId') or
                        item.get('id')
                    )
                    
                    channel_title = item.get('channel_title') or item.get('title', '')
                    
                    if not channel_id:
                        continue
                    
                    # Check if channel is flagged in database
                    is_flagged, flag_reason = self.is_channel_flagged(channel_id)
                    if is_flagged:
                        logger.debug(f"  Skipping flagged channel: {channel_title} - {flag_reason}")
                        continue

                    # Channels already linked in bronze.bronze_event_youtube (catalog refresh)
                    if trust_catalog:
                        channel_url = item.get('channel_url') or f"https://www.youtube.com/channel/{channel_id}"
                        channels.append({
                            'channel_id': channel_id,
                            'channel_title': channel_title or channel_id,
                            'channel_type': item.get('channel_type', 'municipal'),
                            'channel_url': channel_url,
                            'discovery_method': item.get('discovery_method'),
                            'confidence_score': item.get('confidence') or item.get('confidence_score'),
                        })
                        logger.debug(
                            "  ✓ Including catalog channel: {} ({})",
                            channel_title or channel_id,
                            channel_id,
                        )
                        continue
                    
                    # FIRST: Check exclusion patterns (hard block)
                    if channel_title:
                        title_lower = channel_title.lower()
                        if any(pattern in title_lower for pattern in EXCLUDE_PATTERNS):
                            logger.debug(f"  ❌ Excluding non-government channel: {channel_title}")
                            continue
                    
                    # SECOND: Check if channel is verified in LocalView (auto-include)
                    in_localview = item.get('in_localview', False)
                    if in_localview:
                        logger.debug(f"  ✓ Including LocalView channel: {channel_title}")
                        # This is a verified government channel, include it
                    else:
                        # NOT in LocalView - need additional validation
                        
                        # Check policy_score (only include if > 0)
                        policy_score = item.get('policy_score', 0)
                        
                        # Check if title contains government keywords
                        has_govt_keyword = False
                        if channel_title:
                            title_lower = channel_title.lower()
                            has_govt_keyword = any(keyword in title_lower for keyword in GOVERNMENT_KEYWORDS)
                        
                        # ONLY include if policy_score > 0 OR has government keywords
                        if policy_score == 0 and not has_govt_keyword:
                            logger.debug(f"  ⏭️  Skipping non-government channel: {channel_title} (policy_score={policy_score}, no govt keywords)")
                            continue
                        
                        if policy_score > 0 or has_govt_keyword:
                            logger.debug(f"  ✓ Including government channel: {channel_title} (policy_score={policy_score})")
                        else:
                            # Neither policy_score nor keywords indicate government
                            logger.debug(f"  ⏭️  Skipping unverified channel: {channel_title}")
                            continue
                    
                    # Determine channel type (#562: one canonical label per kind)
                    from scrapers.youtube.channel_type_normalize import normalize_channel_type

                    channel_type = "unknown"
                    if channel_title:
                        title_lower = channel_title.lower()
                        if any(word in title_lower for word in ["city", "town", "village", "municipal"]):
                            channel_type = "municipal"
                        elif any(word in title_lower for word in ["county"]):
                            channel_type = "county"
                        elif any(word in title_lower for word in ["state", "commonwealth"]):
                            channel_type = "state"
                        elif any(word in title_lower for word in ["school", "district", "education"]):
                            channel_type = "school"
                    channel_type = normalize_channel_type(channel_type)
                    
                    # Add channel to list
                    channel_url = item.get('channel_url') or f"https://www.youtube.com/channel/{channel_id}"
                    channels.append({
                        'channel_id': channel_id,
                        'channel_title': channel_title,
                        'channel_type': channel_type,
                        'channel_url': channel_url,
                        'discovery_method': item.get('discovery_method'),
                        'confidence_score': item.get('confidence') or item.get('confidence_score'),
                    })
        
        return channels
    
    def channel_sibling_jurisdictions(self, channel_id: str, jurisdiction_id: str) -> List[Dict[str, Any]]:
        """Other jurisdictions linked to *channel_id* (bronze videos or int_events_channels), #777.
        Empty when the channel serves only this jurisdiction or the lookup fails."""
        cursor = self.conn.cursor(cursor_factory=RealDictCursor)
        try:
            cursor.execute(
                """
                WITH links AS (
                    SELECT jurisdiction_id FROM bronze.bronze_event_youtube
                    WHERE channel_id = %(c)s AND jurisdiction_id IS NOT NULL
                    UNION
                    SELECT jurisdiction_id FROM intermediate.int_events_channels
                    WHERE youtube_channel_id = %(c)s AND jurisdiction_id IS NOT NULL
                )
                SELECT j.jurisdiction_id, j.name, j.jurisdiction_type::text AS jurisdiction_type, j.state_code
                FROM links l
                JOIN intermediate.int_jurisdictions j ON j.jurisdiction_id = l.jurisdiction_id
                WHERE l.jurisdiction_id <> %(j)s
                """,
                {"c": channel_id, "j": jurisdiction_id},
            )
            return [dict(r) for r in cursor.fetchall()]
        except Exception as exc:
            self.conn.rollback()
            logger.debug("Sibling lookup failed for channel {}: {}", channel_id, exc)
            return []
        finally:
            cursor.close()

    def video_to_event_record(
        self,
        video: Dict,
        jurisdiction_id: str,
        jurisdiction_name: Optional[str],
        jurisdiction_type: str,
        state_code: str,
        state: str,
        channel_id: str,
        channel_type: str = 'unknown'
    ) -> Dict[str, Any]:
        """Convert YouTube video metadata to bronze_event_youtube record format."""
        
        # Parse published date; meeting date may come from title (e.g. 9/23/2024 council meeting)
        event_date = None
        event_time = None
        published_at = None
        if video.get('published_at'):
            try:
                dt = pd.to_datetime(video['published_at'])
                event_time = dt.time()
                published_at = dt  # Keep full timestamp for bronze layer
            except Exception:
                pass
        title = video.get('title', 'Meeting Video')[:500]
        resolved = resolve_meeting_event_date(
            title,
            published_at=published_at,
        )
        if resolved:
            try:
                event_date = pd.to_datetime(resolved).date()
            except Exception:
                pass
        
        # Extract city from jurisdiction name if it's a city
        city = None
        if jurisdiction_type == 'city' and jurisdiction_name:
            # Remove state suffix like ", AL" from "Birmingham, AL"
            city = jurisdiction_name.split(',')[0].strip()
        
        # Use description as-is, don't append view/duration info
        description = video.get('description', '')
        
        # Construct channel URL
        channel_url = f"https://www.youtube.com/channel/{channel_id}" if channel_id else None
        
        # Generate event_id from video_id hash
        video_id = video.get('video_id')
        event_id = hash(f"youtube_{video_id}") % 2147483647 if video_id else None
        
        return {
            'event_id': event_id,
            'video_id': video_id,
            'jurisdiction_id': jurisdiction_id,
            'channel_id': channel_id,
            'channel_url': channel_url,
            'title': title,
            'description': description,
            'event_date': event_date,
            'event_time': event_time,
            'published_at': published_at,
            'jurisdiction_name': jurisdiction_name,
            'jurisdiction_type': jurisdiction_type,
            'state_code': state_code,
            'state': state,
            'city': city,
            'location': None,
            'location_description': video.get('location_description'),
            'meeting_type': video.get('meeting_type', 'YouTube Video'),
            'video_url': video.get('video_url'),
            'view_count': video.get('view_count'),
            'duration_minutes': video.get('duration_minutes'),
            'like_count': video.get('like_count'),
            'language': video.get('language', 'en'),
            'channel_type': channel_type,
            'datasource': 'youtube',
            'datasource_id': video_id,  # YouTube video ID
            'last_updated': datetime.now()
        }
    
    @staticmethod
    def _youtube_block_signal(message: str) -> bool:
        """True when YouTube/yt-dlp errors indicate IP or bot blocking."""
        u = (message or "").upper()
        return any(
            token in u
            for token in (
                "IP BLOCKED",
                "IPBLOCKED",
                "REQUEST BLOCKED",
                "REQUESTBLOCKED",
                "NOT A BOT",
                "SIGN IN TO CONFIRM",
                "429",
                "TOO MANY REQUESTS",
                "TOO MANY 429",
                "RESOURCE_EXHAUSTED",
            )
        )

    @staticmethod
    def _youtube_watch_url(video_id: str) -> str:
        vid = (video_id or "").strip()
        return f"https://www.youtube.com/watch?v={vid}" if vid else ""

    def _log_transcript_failure(
        self,
        video_id: str,
        *,
        caption_exc: Optional[BaseException] = None,
        ytdlp_detail: Optional[str] = None,
        context: str = "",
    ) -> None:
        from scrapers.youtube.transcript_api_client import (
            format_transcript_error,
            transcript_failure_hint,
        )

        parts: list[str] = []
        if caption_exc is not None:
            parts.append(f"caption API: {format_transcript_error(caption_exc)}")
        if ytdlp_detail:
            parts.append(ytdlp_detail)
        detail = " | ".join(parts) if parts else "(unknown)"
        suffix = f" ({context})" if context else ""
        logger.warning(
            "    No transcript for {}{} — {}",
            self._youtube_video_log_label(video_id),
            suffix,
            detail,
        )
        hint = transcript_failure_hint(detail)
        if hint:
            logger.warning("    Hint ({}): {}", video_id, hint)

    @classmethod
    def _youtube_video_log_label(cls, video_id: str) -> str:
        """``video_id`` plus full watch URL for log lines."""
        vid = (video_id or "").strip()
        if not vid:
            return "(no video_id)"
        return f"{vid} — {cls._youtube_watch_url(vid)}"

    @staticmethod
    def _raise_rate_limited(video_id: str, reason: str) -> None:
        url = YouTubeEventsLoader._youtube_watch_url(video_id)
        raise Exception(f"RATE_LIMITED: {reason} (video_id={video_id}, url={url})")

    @staticmethod
    def _rate_limit_detail(exc: BaseException) -> str:
        """Human-readable detail from ``_raise_rate_limited`` or similar errors."""
        msg = str(exc).strip()
        if "RATE_LIMITED:" in msg:
            msg = msg.split("RATE_LIMITED:", 1)[1].strip()
        if "(video_id=" in msg:
            msg = msg.rsplit("(video_id=", 1)[0].strip()
        if ", url=" in msg:
            msg = msg.rsplit(", url=", 1)[0].strip()
        return msg[:300] if msg else type(exc).__name__

    def _transcript_ytdlp_fallback(
        self,
        video_id: str,
        *,
        reason: str,
    ) -> Optional[Dict[str, Any]]:
        """Try yt-dlp subtitles when the caption API is blocked or throttled."""
        if not self.use_ytdlp_fallback:
            self._raise_rate_limited(video_id, reason)
        logger.warning(
            "    ⚠️ {} for {} — trying yt-dlp subtitles (no YouTube Data API quota)",
            reason,
            self._youtube_video_log_label(video_id),
        )
        ytdlp_result = self.fetch_transcript_ytdlp(video_id)
        if ytdlp_result is None:
            self._raise_rate_limited(
                video_id,
                f"{reason}; yt-dlp subtitles also failed",
            )
        return ytdlp_result

    @staticmethod
    def _is_unavailable_format_error(message: str) -> bool:
        u = (message or "").upper()
        return (
            "REQUESTED FORMAT IS NOT AVAILABLE" in u
            or "FORMAT IS NOT AVAILABLE" in u
            or "NO VIDEO FORMATS FOUND" in u
        )

    @staticmethod
    def _ytdlp_quiet_logger():
        class _QuietLogger:
            def debug(self, msg):
                return None

            def warning(self, msg):
                return None

            def error(self, msg):
                return None

        return _QuietLogger()

    @staticmethod
    def _ytdlp_has_caption_tracks(info: Optional[Dict[str, Any]]) -> bool:
        if not info:
            return False
        return bool(info.get("subtitles") or info.get("automatic_captions"))

    @staticmethod
    def _ytdlp_pick_caption_track(
        subtitles: Dict[str, Any],
        auto_captions: Dict[str, Any],
    ) -> tuple[Optional[list], bool, str]:
        """Pick manual or auto English (or first available) caption format list."""
        for lang in ("en", "en-US", "en-GB", "en-orig", "a.en", "en-orig"):
            if lang in subtitles:
                return subtitles[lang], False, lang
            if lang in auto_captions:
                return auto_captions[lang], True, lang
        for lang, track in subtitles.items():
            if str(lang).lower() == "en" or str(lang).lower().startswith("en"):
                return track, False, str(lang)
        for lang, track in auto_captions.items():
            low = str(lang).lower()
            if low == "en" or low.endswith("-en") or low.startswith("en"):
                return track, True, str(lang)
        if subtitles:
            lang = next(iter(subtitles))
            return subtitles[lang], False, str(lang)
        if auto_captions:
            lang = next(iter(auto_captions))
            return auto_captions[lang], True, str(lang)
        return None, False, "en"

    _YTDLP_SUBTITLE_EXT_ORDER = ("vtt", "srv1", "srv2", "srv3", "srt", "ttml")

    @classmethod
    def _ytdlp_pick_subtitle_url(cls, transcript_data: list) -> tuple[Optional[str], Optional[str]]:
        """Prefer VTT/XML timedtext over json3 (json3 is not WEBVTT)."""
        for ext in cls._YTDLP_SUBTITLE_EXT_ORDER:
            for fmt in transcript_data:
                if fmt.get("ext") == ext and fmt.get("url"):
                    return fmt.get("url"), ext
        if transcript_data and transcript_data[0].get("url"):
            return transcript_data[0].get("url"), transcript_data[0].get("ext")
        return None, None

    @staticmethod
    def _ytdlp_parse_subtitle_body(raw_content: str, ext: Optional[str]) -> list[Dict[str, Any]]:
        import re
        import xml.etree.ElementTree as ET

        segments: list[Dict[str, Any]] = []
        ext_l = (ext or "").lower()

        if ext_l in ("srv1", "srv2", "srv3", "ttml") or raw_content.lstrip().startswith("<?xml"):
            try:
                root = ET.fromstring(raw_content)
            except ET.ParseError:
                root = None
            if root is not None:
                for node in root.iter():
                    tag = node.tag.split("}")[-1] if "}" in node.tag else node.tag
                    if tag not in ("text", "p"):
                        continue
                    start_raw = node.attrib.get("t") or node.attrib.get("start")
                    dur_raw = node.attrib.get("d") or node.attrib.get("dur")
                    if start_raw is None:
                        continue
                    try:
                        if tag == "text":
                            start_s = float(start_raw)
                            dur_s = float(dur_raw) if dur_raw is not None else 0.0
                        else:
                            start_s = float(start_raw) / 1000.0
                            dur_s = float(dur_raw) / 1000.0 if dur_raw is not None else 0.0
                    except (TypeError, ValueError):
                        continue
                    text = "".join(node.itertext()).strip()
                    text = re.sub(r"\s+", " ", text)
                    if text:
                        segments.append({"text": text, "start": start_s, "duration": dur_s})
            if segments:
                return segments

        lines = raw_content.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if "-->" in line:
                timestamp_match = re.match(
                    r"(\d{2}:\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}\.\d{3})",
                    line,
                )
                if timestamp_match:

                    def timestamp_to_seconds(ts: str) -> float:
                        h, m, s = ts.split(":")
                        return int(h) * 3600 + int(m) * 60 + float(s)

                    start = timestamp_to_seconds(timestamp_match.group(1))
                    end = timestamp_to_seconds(timestamp_match.group(2))
                    duration = end - start
                    i += 1
                    text_lines = []
                    while i < len(lines):
                        text_line = lines[i].strip()
                        if (
                            not text_line
                            or "-->" in text_line
                            or text_line.startswith("WEBVTT")
                        ):
                            break
                        if not text_line.isdigit():
                            clean_text = re.sub(r"<[^>]+>", "", text_line)
                            if clean_text:
                                text_lines.append(clean_text)
                        i += 1
                    if text_lines:
                        segments.append({
                            "text": " ".join(text_lines),
                            "start": start,
                            "duration": duration,
                        })
            i += 1
        return segments

    def _ytdlp_transcript_opts(
        self,
        *,
        use_cookies: bool,
        relaxed: bool = False,
        proxy_override: Optional[str] = None,
        player_clients: Optional[list[str]] = None,
    ) -> Dict[str, Any]:
        """yt-dlp options for subtitle-only extraction (no video download)."""
        from scrapers.youtube.download_audio_to_drive import _yt_dlp_youtube_ejs_opts

        clients = player_clients or ["android", "web"]
        opts: Dict[str, Any] = {
            "skip_download": True,
            # Preferred mode requests subtitle metadata directly. Relaxed mode falls
            # back to generic metadata extraction when some videos reject format picks.
            "writesubtitles": not relaxed,
            "writeautomaticsub": not relaxed,
            "subtitleslangs": ["en"],
            "subtitlesformat": "vtt/best",
            "ignore_no_formats_error": True,
            "quiet": True,
            "no_warnings": True,
            "logger": self._ytdlp_quiet_logger(),
            "extractor_args": {"youtube": {"player_client": clients}},
            "user_agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "referer": "https://www.youtube.com/",
        }
        if relaxed:
            # Avoid strict subtitle/format selectors for hard-to-resolve videos.
            opts["format"] = "best/bestaudio/bestvideo"
            opts.pop("subtitlesformat", None)
        ejs = _yt_dlp_youtube_ejs_opts()
        if ejs:
            opts.update(ejs)
        if use_cookies and self.cookies_file:
            cookie_path = Path(self.cookies_file)
            if cookie_path.is_file():
                opts["cookiefile"] = str(cookie_path.resolve())
        proxy = proxy_override if proxy_override is not None else self.proxy_url
        if proxy:
            opts["proxy"] = proxy
        return opts

    @staticmethod
    def _is_proxy_connection_error(exc: BaseException) -> bool:
        name = type(exc).__name__
        if name in ("ProxyError", "ConnectionError", "ConnectTimeout"):
            return True
        msg = str(exc).lower()
        return "proxyerror" in msg or "max retries exceeded" in msg and "proxy" in msg

    def _ytdlp_extract_info_with_proxy_fallback(
        self,
        url: str,
        *,
        use_cookies: bool,
        relaxed: bool = False,
        player_clients: Optional[list[str]] = None,
        direct_only: bool = False,
    ) -> Any:
        """Run yt-dlp extract_info; on proxy failure retry once without proxy."""
        from scrapers.youtube.transcript_api_client import ytdlp_proxy_is_webshare

        if direct_only:
            proxy_attempts = [None]
        else:
            proxy_attempts = [self.proxy_url]
            if self.proxy_url and not ytdlp_proxy_is_webshare(self.proxy_url):
                proxy_attempts.append(None)
        last_err: Optional[Exception] = None
        for proxy in proxy_attempts:
            opts = self._ytdlp_transcript_opts(
                use_cookies=use_cookies,
                relaxed=relaxed,
                proxy_override=proxy,
                player_clients=player_clients,
            )
            require_vpn()
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    return ydl.extract_info(url, download=False)
            except Exception as exc:
                last_err = exc
                if proxy and self._is_proxy_connection_error(exc):
                    logger.warning(
                        "    yt-dlp ProxyError via proxy — retrying {} without proxy",
                        self._youtube_video_log_label(url.split("v=")[-1].split("&")[0]),
                    )
                    continue
                raise
        if last_err:
            raise last_err
        raise RuntimeError("yt-dlp extract_info failed with no error")

    def _ytdlp_extract_info_for_subtitles(self, url: str, video_id: str) -> Any:
        """
        Extract metadata with caption track lists populated.

        YouTube's web client often omits downloadable subs without a PO token; android
        usually exposes ``automatic_captions['en']`` even when the site UI shows CC.
        """
        last_err: Optional[Exception] = None
        attempts: list[tuple[bool, list[str], str, bool]] = [
            (False, ["android", "web"], "android+web", False),
            (False, ["android"], "android", False),
            (False, ["android"], "android-direct", True),
        ]

        for use_cookies, clients, label, direct_only in attempts:
            try:
                info = self._ytdlp_extract_info_with_proxy_fallback(
                    url,
                    use_cookies=use_cookies,
                    player_clients=clients,
                    direct_only=direct_only,
                )
                if self._ytdlp_has_caption_tracks(info):
                    logger.debug(
                        "    yt-dlp caption metadata via {} for {}",
                        label,
                        self._youtube_video_log_label(video_id),
                    )
                    return info
                logger.debug(
                    "    yt-dlp returned no subtitle tracks (client={}) for {}",
                    clients,
                    self._youtube_video_log_label(video_id),
                )
            except VpnRequiredError:
                raise
            except Exception as exc:
                last_err = exc
                err = str(exc)
                if self._is_unavailable_format_error(err):
                    try:
                        info = self._ytdlp_extract_info_with_proxy_fallback(
                            url,
                            use_cookies=use_cookies,
                            relaxed=True,
                            player_clients=clients,
                            direct_only=direct_only,
                        )
                        if self._ytdlp_has_caption_tracks(info):
                            return info
                    except VpnRequiredError:
                        raise
                    except Exception as exc_relaxed:
                        last_err = exc_relaxed
        if last_err:
            raise last_err
        raise RuntimeError("yt-dlp could not load subtitle metadata")

    def fetch_transcript_ytdlp(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Fetch transcript using yt-dlp as fallback."""
        from scrapers.youtube.transcript_api_client import format_transcript_error

        self._last_ytdlp_transcript_error = None
        try:
            url = f'https://www.youtube.com/watch?v={video_id}'
            try:
                info = self._ytdlp_extract_info_for_subtitles(url, video_id)
            except VpnRequiredError:
                raise
            except Exception as exc:
                self._last_ytdlp_transcript_error = f"yt-dlp: {format_transcript_error(exc, max_len=300)}"
                return None

            subtitles = info.get("subtitles") or {}
            auto_captions = info.get("automatic_captions") or {}
            transcript_data, is_auto, language = self._ytdlp_pick_caption_track(
                subtitles, auto_captions
            )

            if not transcript_data:
                self._last_ytdlp_transcript_error = (
                    "yt-dlp: metadata had no manual or auto captions "
                    "(browser CC can still exist — web client may need a PO token; try "
                    "--transcript-source auto or YOUTUBE_USE_WEBSHARE=0)"
                )
                return None

            subtitle_url, subtitle_ext = self._ytdlp_pick_subtitle_url(transcript_data)

            if not subtitle_url:
                self._last_ytdlp_transcript_error = (
                    "yt-dlp: caption list had no downloadable subtitle URL"
                )
                return None

            import requests

            require_vpn()
            response = requests.get(subtitle_url, timeout=10)
            response.raise_for_status()

            segments = self._ytdlp_parse_subtitle_body(response.text, subtitle_ext)
            raw_text = ' '.join([seg['text'] for seg in segments])

            if not raw_text:
                self._last_ytdlp_transcript_error = "yt-dlp: subtitle file was empty"
                return None

            return {
                'video_id': video_id,
                'raw_text': raw_text,
                'segments': segments,
                'language': language,
                'is_auto_generated': is_auto,
                'transcript_source': 'yt-dlp',
            }

        except VpnRequiredError:
            raise
        except Exception as e:
            error_msg = format_transcript_error(e)
            self._last_ytdlp_transcript_error = f"yt-dlp: {error_msg}"
            if self._youtube_block_signal(str(e)):
                logger.warning(
                    "    ⚠️ yt-dlp blocked/rate-limited for {}",
                    self._youtube_video_log_label(video_id),
                )
                self._raise_rate_limited(video_id, error_msg[:500])
            logger.debug(
                "    yt-dlp transcript error for {}: {}",
                self._youtube_video_log_label(video_id),
                error_msg,
            )
            return None
    
    def fetch_transcript(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Fetch transcript/captions for a YouTube video.

        Raises ``VpnRequiredError`` (never swallowed into a "no transcript" result)
        when the VPN tunnel is down (#488).
        """
        if not video_id:
            return None
        require_vpn()
        with _transcript_fetch_slot():
            return self._fetch_transcript_unlocked(video_id)

    def _fetch_transcript_unlocked(self, video_id: str) -> Optional[Dict[str, Any]]:
        if self.transcript_source == "ytdlp-only":
            if not self.use_ytdlp_fallback:
                logger.warning(
                    "    transcript-source=ytdlp-only but yt-dlp fallback disabled; skipping {}",
                    self._youtube_video_log_label(video_id),
                )
                return None
            result = self.fetch_transcript_ytdlp(video_id)
            if result is None:
                self._log_transcript_failure(
                    video_id,
                    ytdlp_detail=self._last_ytdlp_transcript_error,
                    context="yt-dlp only",
                )
            return result

        try:
            from scrapers.youtube.transcript_api_client import (
                fetch_transcript_from_api,
                resolve_cookies_path,
            )

            cookies_path = resolve_cookies_path(self.cookies_file)
            # Captions: Webshare via PROXY_* env in build_proxy_config (not yt-dlp proxy URL).
            return fetch_transcript_from_api(
                video_id,
                proxy_url=None,
                cookies_file=cookies_path,
            )
        except VpnRequiredError:
            raise
        except TranscriptsDisabled:
            if self.use_ytdlp_fallback:
                logger.debug(
                    "    Caption API reports disabled for {} — trying yt-dlp",
                    self._youtube_video_log_label(video_id),
                )
                result = self.fetch_transcript_ytdlp(video_id)
                if result:
                    return result
            logger.warning(
                "    Captions disabled by uploader for {}",
                self._youtube_video_log_label(video_id),
            )
            return None
        except VideoUnavailable:
            logger.warning(
                "    Video unavailable (private/deleted) for {}",
                self._youtube_video_log_label(video_id),
            )
            return None
        except IpBlocked:
            return self._transcript_ytdlp_fallback(
                video_id,
                reason="IP blocked on youtube-transcript-api (caption endpoint)",
            )
        except (NoTranscriptFound, Exception) as e:
            if type(e).__name__ in ("RequestBlocked", "IpBlocked"):
                try:
                    return self._transcript_ytdlp_fallback(
                        video_id,
                        reason=f"Request blocked on caption API ({type(e).__name__})",
                    )
                except Exception as ytdlp_exc:
                    if self._youtube_block_signal(str(ytdlp_exc)):
                        self._raise_rate_limited(video_id, str(ytdlp_exc)[:200])
                    raise
            # Fall back to yt-dlp ONLY if enabled and not rate limited
            error_msg = str(e)
            # Check for rate limiting
            if self._youtube_block_signal(error_msg):
                self._raise_rate_limited(
                    video_id,
                    f"Caption API rate limited: {error_msg[:300]}",
                )
            elif self.use_ytdlp_fallback:
                logger.debug(
                    "    youtube_transcript_api failed for {} ({}), trying yt-dlp fallback...",
                    self._youtube_video_log_label(video_id),
                    type(e).__name__,
                )
                result = self.fetch_transcript_ytdlp(video_id)
                if result is None:
                    self._log_transcript_failure(
                        video_id,
                        caption_exc=e,
                        ytdlp_detail=self._last_ytdlp_transcript_error,
                        context="caption API + yt-dlp fallback",
                    )
                return result
            else:
                self._log_transcript_failure(
                    video_id,
                    caption_exc=e,
                    context="caption API only",
                )
                return None
    
    def insert_events(self, events: List[Dict[str, Any]], batch_size: int = 500) -> int:
        """Insert events into bronze.bronze_event_youtube table."""
        if not events:
            return 0
        
        insert_query = """
            INSERT INTO bronze.bronze_event_youtube AS y (
                event_id, video_id, jurisdiction_id, channel_id, channel_url, 
                title, description, event_date, event_time, published_at,
                jurisdiction_name, jurisdiction_type, state_code, state, city,
                location, location_description, meeting_type,
                video_url, view_count, duration_minutes, like_count,
                language, channel_type, datasource, datasource_id, last_updated,
                loaded_at
            ) VALUES (
                %(event_id)s, %(video_id)s, %(jurisdiction_id)s, %(channel_id)s, %(channel_url)s,
                %(title)s, %(description)s, %(event_date)s, %(event_time)s, %(published_at)s,
                %(jurisdiction_name)s, %(jurisdiction_type)s, %(state_code)s, %(state)s, %(city)s,
                %(location)s, %(location_description)s, %(meeting_type)s,
                %(video_url)s, %(view_count)s, %(duration_minutes)s, %(like_count)s,
                %(language)s, %(channel_type)s, %(datasource)s, %(datasource_id)s, %(last_updated)s,
                NOW()
            )
            -- loaded_at is when the video was first loaded: set on insert, never on update.
            ON CONFLICT (video_id) DO UPDATE SET
                -- A video already filed under another place keeps that place unless
                -- its title names the jurisdiction being refreshed (#778): on a shared
                -- channel every linked town refreshes the same videos. Same place
                -- under another id scheme (municipality_0182992 / winfield_0182992)
                -- is matched on the trailing GEOID. Reassignment otherwise goes
                -- through the youtube_channel_attribution_override seed (#777).
                jurisdiction_id = CASE WHEN {keep} THEN y.jurisdiction_id ELSE EXCLUDED.jurisdiction_id END,
                -- NULL incoming name (id had no display name) keeps a real stored
                -- name but never keeps an id-shaped one (#501).
                jurisdiction_name = CASE WHEN {keep} THEN y.jurisdiction_name ELSE COALESCE(
                    EXCLUDED.jurisdiction_name,
                    CASE
                        WHEN y.jurisdiction_name ~ '^[a-z0-9_]+_[0-9]{{5,10}}$'
                          OR y.jurisdiction_name ~ '^c-[A-Z]{{2}}-[0-9]+$'
                          OR y.jurisdiction_name = EXCLUDED.jurisdiction_id
                        THEN NULL
                        ELSE y.jurisdiction_name
                    END
                ) END,
                jurisdiction_type = CASE WHEN {keep} THEN y.jurisdiction_type ELSE EXCLUDED.jurisdiction_type END,
                state_code = CASE WHEN {keep} THEN y.state_code ELSE EXCLUDED.state_code END,
                state = CASE WHEN {keep} THEN y.state ELSE EXCLUDED.state END,
                city = CASE WHEN {keep} THEN y.city ELSE EXCLUDED.city END,
                channel_id = EXCLUDED.channel_id,
                channel_url = EXCLUDED.channel_url,
                title = EXCLUDED.title,
                description = EXCLUDED.description,
                event_date = COALESCE(EXCLUDED.event_date, y.event_date),
                event_time = COALESCE(EXCLUDED.event_time, y.event_time),
                published_at = COALESCE(EXCLUDED.published_at, y.published_at),
                view_count = EXCLUDED.view_count,
                like_count = EXCLUDED.like_count,
                last_updated = EXCLUDED.last_updated
            RETURNING y.id, y.event_id, y.video_id
        """.format(keep=_KEEP_OTHER_PLACE_SQL)
        
        cursor = self.conn.cursor()
        inserted = 0
        event_ids = {}  # Map video_id to event_id
        
        try:
            # Insert events and collect their IDs
            for event in events:
                params = {
                    **event,
                    "shared_channel": bool(event.get("shared_channel")),
                    "title_names_jurisdiction": event_title_names_its_jurisdiction(event),
                }
                cursor.execute(insert_query, params)
                result = cursor.fetchone()
                if result:
                    db_id, event_id, video_id = result
                    if video_id:
                        event_ids[video_id] = event_id
                    inserted += 1
            
            self.conn.commit()
            
            # Fetch and insert transcripts if enabled
            if self.fetch_transcripts and event_ids:
                jurisdiction_id = (events[0].get("jurisdiction_id") or "").strip() if events else ""
                first = events[0] if events else {}
                state_code = (first.get("state_code") or "").strip() or None
                jurisdiction_type = (first.get("jurisdiction_type") or "").strip() or None
                channel_ids = self._channel_ids_from_events(events)
                primary_channel = channel_ids[0] if channel_ids else None
                channel_note = ""
                if len(channel_ids) > 1:
                    channel_note = (
                        f" (primary channel {primary_channel}; "
                        f"{len(channel_ids)} channels this batch)"
                    )
                cap_note = (
                    f", max {self.max_transcripts_per_channel} per channel"
                    if self.max_transcripts_per_channel
                    else ""
                )
                logger.info(
                    "  📝 Fetching transcripts for {} video(s) "
                    "(delay: {}s each{})…",
                    len(event_ids),
                    self.transcript_delay,
                    cap_note,
                )
                self._log_policy_transcripts_folder(
                    jurisdiction_id=jurisdiction_id or None,
                    state_code=state_code,
                    jurisdiction_type=jurisdiction_type,
                    channel_id=primary_channel,
                    channel_note=channel_note,
                )
                transcripts_inserted = self.insert_transcripts(
                    event_ids,
                    jurisdiction_id=jurisdiction_id or None,
                    state_code=state_code,
                    jurisdiction_type=jurisdiction_type,
                    channel_id=primary_channel,
                )
                logger.info("  ✓ Inserted {} transcripts", transcripts_inserted)
            elif not self.fetch_transcripts and event_ids:
                logger.info(f"  ⏭️  Skipped fetching transcripts for {len(event_ids)} videos (use --skip-transcripts=false to enable)")
            
            return inserted
            
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error inserting events: {e}")
            raise
        finally:
            cursor.close()
    
    def _limit_transcript_video_ids(
        self,
        event_ids: Dict[str, int],
        limit: int,
    ) -> Dict[str, int]:
        """Keep only the ``limit`` newest videos by ``published_at`` for caption download."""
        if limit <= 0 or len(event_ids) <= limit:
            return event_ids
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                """
                SELECT video_id
                FROM bronze.bronze_event_youtube
                WHERE video_id = ANY(%s)
                ORDER BY published_at DESC NULLS LAST, last_updated DESC NULLS LAST
                LIMIT %s
                """,
                (list(event_ids.keys()), limit),
            )
            keep = {row[0] for row in cursor.fetchall()}
        finally:
            cursor.close()
        return {vid: eid for vid, eid in event_ids.items() if vid in keep}

    def _channel_ids_from_events(self, events: List[Dict[str, Any]]) -> List[str]:
        return sorted(
            {
                str(e.get("channel_id") or "").strip()
                for e in events
                if (e.get("channel_id") or "").strip()
            }
        )

    def _policy_transcripts_dir(
        self,
        *,
        jurisdiction_id: Optional[str],
        state_code: Optional[str] = None,
        jurisdiction_type: Optional[str] = None,
        channel_id: Optional[str] = None,
    ) -> Optional[Path]:
        if not self.write_policy_cache or not (jurisdiction_id or "").strip():
            return None
        from scrapers.youtube.policy_transcript_cache import (
            resolve_policy_transcripts_dir,
        )

        return resolve_policy_transcripts_dir(
            self.policy_cache_dir,
            jurisdiction_id.strip(),
            state_code=state_code,
            jurisdiction_type=jurisdiction_type,
            channel_id=channel_id,
        )

    def _log_policy_transcripts_folder(
        self,
        *,
        jurisdiction_id: Optional[str],
        state_code: Optional[str] = None,
        jurisdiction_type: Optional[str] = None,
        channel_id: Optional[str] = None,
        channel_note: str = "",
    ) -> Optional[Path]:
        folder = self._policy_transcripts_dir(
            jurisdiction_id=jurisdiction_id,
            state_code=state_code,
            jurisdiction_type=jurisdiction_type,
            channel_id=channel_id,
        )
        if folder is None:
            return None
        logger.info(
            "  📁 Policy transcripts → {}{}",
            folder,
            channel_note,
        )
        logger.info("  🔗 file://{}", folder.as_posix())
        return folder

    def _fetch_transcript_event_rows(
        self,
        video_ids: Sequence[str],
    ) -> Dict[str, Dict[str, Any]]:
        """Bronze metadata for policy cache paths (title, dates, channel)."""
        ids = [v.strip() for v in video_ids if (v or "").strip()]
        if not ids:
            return {}
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                """
                SELECT video_id, title, event_date, published_at, channel_id, channel_url,
                       jurisdiction_id, state_code, jurisdiction_type
                FROM bronze.bronze_event_youtube
                WHERE video_id = ANY(%s)
                """,
                (ids,),
            )
            cols = [d[0] for d in cursor.description]
            out: Dict[str, Dict[str, Any]] = {}
            for row in cursor.fetchall():
                rec = dict(zip(cols, row))
                vid = str(rec.get("video_id") or "").strip()
                if not vid:
                    continue
                rec["video_url"] = f"https://www.youtube.com/watch?v={vid}"
                out[vid] = rec
            return out
        finally:
            cursor.close()

    def insert_transcripts(
        self,
        event_ids: Dict[str, int],
        *,
        jurisdiction_id: Optional[str] = None,
        state_code: Optional[str] = None,
        jurisdiction_type: Optional[str] = None,
        channel_id: Optional[str] = None,
    ) -> int:
        """Fetch and insert transcripts for events with exponential backoff on rate limits."""
        import time

        if self.max_transcripts_per_channel and len(event_ids) > self.max_transcripts_per_channel:
            before = len(event_ids)
            event_ids = self._limit_transcript_video_ids(
                event_ids, self.max_transcripts_per_channel
            )
            cap_channel = channel_id
            if jurisdiction_id and not cap_channel and event_ids:
                rows = self._fetch_transcript_event_rows(list(event_ids.keys()))
                for row in rows.values():
                    cid = str(row.get("channel_id") or "").strip()
                    if cid:
                        cap_channel = cid
                        break
            folder = self._policy_transcripts_dir(
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                jurisdiction_type=jurisdiction_type,
                channel_id=cap_channel,
            )
            if folder is not None:
                logger.info(
                    "  Transcript cap: {} of {} video(s) (--max-transcripts-per-channel {}) "
                    "→ {}",
                    len(event_ids),
                    before,
                    self.max_transcripts_per_channel,
                    folder,
                )
                logger.info("  🔗 file://{}", folder.as_posix())
            else:
                logger.info(
                    "  Transcript cap: {} of {} video(s) (--max-transcripts-per-channel {})",
                    len(event_ids),
                    before,
                    self.max_transcripts_per_channel,
                )

        if jurisdiction_id and len(event_ids) > 1:
            from scrapers.youtube.dedupe_meeting_videos import (
                dedupe_video_id_map,
                fetch_youtube_rows_for_dedupe,
                log_duplicate_skips,
            )

            meta = fetch_youtube_rows_for_dedupe(
                self.database_url,
                jurisdiction_id,
            )
            event_ids, dedupe = dedupe_video_id_map(event_ids, meta)
            title_by_id = {r["video_id"]: str(r.get("title") or "") for r in meta}
            log_duplicate_skips(dedupe, title_by_id=title_by_id)
            if not event_ids:
                return 0

        cursor = self.conn.cursor()
        inserted = 0
        rate_limit_count = 0
        consecutive_rate_limits = 0
        max_backoff = 60  # Maximum 60 seconds backoff
        
        insert_query = """
            INSERT INTO bronze.bronze_event_youtube_transcript (
                video_id, raw_text, segments, language,
                is_auto_generated, transcript_source, has_transcript, transcript_quality
            ) VALUES (
                %(video_id)s, %(raw_text)s, %(segments)s::jsonb, %(language)s,
                %(is_auto_generated)s, %(transcript_source)s, %(has_transcript)s, %(transcript_quality)s
            )
            ON CONFLICT (video_id) DO UPDATE SET
                raw_text = EXCLUDED.raw_text,
                segments = EXCLUDED.segments,
                language = EXCLUDED.language,
                is_auto_generated = EXCLUDED.is_auto_generated,
                transcript_source = EXCLUDED.transcript_source,
                has_transcript = EXCLUDED.has_transcript,
                transcript_quality = EXCLUDED.transcript_quality,
                last_updated = CURRENT_TIMESTAMP
        """
        
        try:
            items = list(event_ids.items())
            event_rows: Dict[str, Dict[str, Any]] = {}
            if self.write_policy_cache and jurisdiction_id:
                event_rows = self._fetch_transcript_event_rows(list(event_ids.keys()))

            def _fetch_transcript_safe(
                video_id: str,
            ) -> Tuple[str, Optional[Dict[str, Any]], Optional[str]]:
                try:
                    return video_id, self.fetch_transcript(video_id), None
                except VpnRequiredError:
                    raise
                except Exception as exc:
                    if "RATE_LIMITED" in str(exc):
                        return video_id, None, self._rate_limit_detail(exc)
                    logger.warning(
                        "  Transcript fetch failed for {}: {}",
                        self._youtube_video_log_label(video_id),
                        exc,
                    )
                    return video_id, None, None

            def _log_rate_limited(video_id: str, detail: str) -> None:
                nonlocal rate_limit_count, consecutive_rate_limits
                rate_limit_count += 1
                consecutive_rate_limits += 1
                logger.warning(
                    "  ⚠️  Caption throttled for {} — {} (#{} total, {} consecutive). "
                    "Tips: --transcript-source api-only --cookies youtube_cookies.txt, "
                    "--workers 1, higher --transcript-delay, or "
                    "--skip-transcripts then backfill_jurisdiction_transcripts.py",
                    self._youtube_video_log_label(video_id),
                    detail,
                    rate_limit_count,
                    consecutive_rate_limits,
                )

            def _persist_transcript(video_id: str, event_id: int, transcript_data: Dict[str, Any]) -> None:
                nonlocal inserted
                from scrapers.youtube.bronze_transcript_tracking import (
                    record_transcript_download_error,
                    record_transcript_download_success,
                )

                transcript_data = dict(transcript_data)
                caption_raw_data = transcript_data.pop("caption_raw_data", None)
                transcript_data.pop("caption_preserve_formatting", None)
                transcript_data.pop("caption_formatted", None)
                transcript_data["event_id"] = event_id
                if transcript_data.get("segments"):
                    transcript_data["segments"] = json.dumps(transcript_data["segments"])
                else:
                    transcript_data["segments"] = None
                # #470: flag means "row has caption text" — raw_text OR segments.
                from scrapers.youtube.has_transcript_flag import compute_has_transcript

                transcript_data["has_transcript"] = compute_has_transcript(
                    transcript_data.get("raw_text"),
                    transcript_data.get("segments"),
                )
                transcript_data["transcript_quality"] = (
                    "medium" if transcript_data.get("is_auto_generated") else "high"
                )
                cursor.execute(insert_query, transcript_data)
                inserted += 1
                if inserted % 10 == 0:
                    self.conn.commit()
                cache_path: Optional[Path] = None
                if (
                    self.write_policy_cache
                    and jurisdiction_id
                    and (transcript_data.get("raw_text") or "").strip()
                ):
                    from scrapers.youtube.policy_transcript_cache import (
                        write_policy_transcript_cache,
                    )

                    row = dict(event_rows.get(video_id) or {})
                    row.setdefault("video_id", video_id)
                    row.setdefault("jurisdiction_id", jurisdiction_id)
                    if state_code:
                        row.setdefault("state_code", state_code)
                    if jurisdiction_type:
                        row.setdefault("jurisdiction_type", jurisdiction_type)
                    youtube_block = {
                        k: transcript_data.get(k)
                        for k in (
                            "video_id",
                            "raw_text",
                            "language",
                            "is_auto_generated",
                            "transcript_source",
                        )
                        if k in transcript_data
                    }
                    segs = transcript_data.get("segments")
                    if isinstance(segs, str):
                        try:
                            segs = json.loads(segs)
                        except json.JSONDecodeError:
                            segs = None
                    youtube_block["segments"] = segs
                    try:
                        cache_path = write_policy_transcript_cache(
                            self.policy_cache_dir,
                            jurisdiction_id=jurisdiction_id,
                            state_code=state_code or str(row.get("state_code") or ""),
                            row=row,
                            yt=youtube_block,
                            caption_raw_data=caption_raw_data,
                            jurisdiction_type=jurisdiction_type
                            or row.get("jurisdiction_type"),
                        )
                    except Exception as cache_exc:
                        logger.warning(
                            "  Policy cache write failed for {}: {}",
                            self._youtube_video_log_label(video_id),
                            cache_exc,
                        )
                        record_transcript_download_error(
                            self.conn,
                            video_id,
                            str(cache_exc),
                            commit=False,
                        )
                        return
                try:
                    record_transcript_download_success(
                        self.conn,
                        video_id,
                        cache_path,
                        commit=False,
                    )
                except Exception as track_exc:
                    logger.warning(
                        "  bronze transcript tracking update failed for {}: {}",
                        self._youtube_video_log_label(video_id),
                        track_exc,
                    )

            if self.transcript_workers > 1 and len(items) > 1:
                batch_size = self.transcript_workers
                for batch_start in range(0, len(items), batch_size):
                    batch = items[batch_start : batch_start + batch_size]
                    if batch_start > 0 and consecutive_rate_limits == 0:
                        time.sleep(self.transcript_delay)
                    try:
                        with ThreadPoolExecutor(max_workers=len(batch)) as pool:
                            results = list(
                                pool.map(lambda pair: _fetch_transcript_safe(pair[0]), batch)
                            )
                    except ValueError as exc:
                        if "closed file" not in str(exc).lower():
                            raise
                        logger.warning(
                            "  Parallel transcript fetch hit closed stderr; "
                            "retrying batch sequentially"
                        )
                        results = [_fetch_transcript_safe(pair[0]) for pair in batch]
                    for (video_id, event_id), (vid, transcript_data, err) in zip(batch, results):
                        if err:
                            _log_rate_limited(vid, err)
                            from scrapers.youtube.bronze_transcript_tracking import (
                                record_transcript_download_error,
                            )

                            record_transcript_download_error(
                                self.conn, vid, err, commit=False
                            )
                            if consecutive_rate_limits >= 5:
                                logger.error(
                                    f"  ❌ Too many consecutive rate limits ({consecutive_rate_limits}), stopping transcript fetching"
                                )
                                return inserted
                            continue
                        if transcript_data:
                            consecutive_rate_limits = 0
                            _persist_transcript(vid, event_id, transcript_data)
                        else:
                            from scrapers.youtube.bronze_transcript_tracking import (
                                record_transcript_download_error,
                            )

                            detail = self._last_ytdlp_transcript_error or "no transcript returned"
                            record_transcript_download_error(
                                self.conn, vid, detail, commit=False
                            )
                self.conn.commit()
                return inserted

            for i, (video_id, event_id) in enumerate(items, 1):
                base_delay = self.transcript_delay
                if consecutive_rate_limits > 0:
                    backoff_delay = min(base_delay * (2 ** consecutive_rate_limits), max_backoff)
                    logger.warning(
                        f"  ⏱️  Backing off {backoff_delay:.1f}s due to {consecutive_rate_limits} consecutive rate limits..."
                    )
                    time.sleep(backoff_delay)
                elif i > 1:
                    time.sleep(base_delay)

                _, transcript_data, err = _fetch_transcript_safe(video_id)
                if err:
                    _log_rate_limited(video_id, err)
                    from scrapers.youtube.bronze_transcript_tracking import (
                        record_transcript_download_error,
                    )

                    record_transcript_download_error(
                        self.conn, video_id, err, commit=False
                    )
                    if consecutive_rate_limits >= 5:
                        logger.error(
                            f"  ❌ Too many consecutive rate limits ({consecutive_rate_limits}), stopping transcript fetching"
                        )
                        break
                    continue
                if transcript_data:
                    consecutive_rate_limits = 0
                    _persist_transcript(video_id, event_id, transcript_data)
                else:
                    from scrapers.youtube.bronze_transcript_tracking import (
                        record_transcript_download_error,
                    )

                    detail = self._last_ytdlp_transcript_error or "no transcript returned"
                    record_transcript_download_error(
                        self.conn, video_id, detail, commit=False
                    )
            
            # Final commit
            self.conn.commit()
            
            # Report rate limiting if it occurred
            if rate_limit_count > 0:
                logger.warning(f"  ⚠️  Total rate limits encountered: {rate_limit_count}")
                logger.warning(f"  💡 Consider increasing --transcript-delay (current: {self.transcript_delay}s)")
            
            return inserted

        except VpnRequiredError:
            # Keep the transcripts already saved, then stop the run (#488).
            self.conn.commit()
            raise
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error inserting transcripts: {e}")
            return inserted
        finally:
            cursor.close()
    
    def get_most_recent_video_date(self, jurisdiction_id: str, channel_id: str) -> Optional[datetime]:
        """Get the most recent video insertion timestamp for a specific channel within a jurisdiction.
        
        Uses last_updated timestamp instead of event_date since event_date may be NULL
        for videos without proper date parsing.
        """
        cursor = self.conn.cursor()
        
        try:
            # Get the most recent last_updated timestamp for this specific channel
            cursor.execute("""
                SELECT MAX(last_updated) 
                FROM bronze.bronze_event_youtube 
                WHERE jurisdiction_id = %s
                AND channel_id = %s
                AND datasource = 'youtube'
                AND video_url IS NOT NULL
            """, (jurisdiction_id, channel_id))
            
            result = cursor.fetchone()
            if result and result[0]:
                # last_updated is already a datetime, just make it timezone-aware
                if result[0].tzinfo is None:
                    # If naive, assume UTC
                    return result[0].replace(tzinfo=timezone.utc)
                else:
                    return result[0]
            return None
            
        finally:
            cursor.close()
    
    def process_jurisdiction(self, jurisdiction: Dict) -> int:
        """Process all YouTube channels for a single jurisdiction."""
        jurisdiction_id = jurisdiction['jurisdiction_id']
        # Never store an id as the display name (#501). The bronze fallback source
        # re-reads names from bronze_event_youtube itself, so an id written once
        # would otherwise be copied forward on every refresh.
        jurisdiction_name = display_jurisdiction_name(
            jurisdiction.get('jurisdiction_name'), jurisdiction_id
        )
        if jurisdiction_name is None:
            logger.warning(
                "No display name for jurisdiction_id={} (got {!r}); storing jurisdiction_name NULL",
                jurisdiction_id,
                jurisdiction.get('jurisdiction_name'),
            )
        state_code = jurisdiction['state_code']
        state = jurisdiction['state']
        jurisdiction_type = jurisdiction['jurisdiction_type']
        
        logger.info(f"Processing: {jurisdiction_name or jurisdiction_id}, {state_code}")
        
        # Extract channel IDs from JSONB (trust bronze catalog — skip policy_score gate on refresh)
        channels = self.extract_channel_ids(
            jurisdiction['youtube_channels'],
            trust_catalog=True,
        )
        
        if not channels:
            logger.warning(f"  No valid channels found in youtube_channels field")
            return 0
        
        logger.info(f"  Found {len(channels)} YouTube channel(s)")
        
        # Collect all events from all channels
        all_events = []
        
        for channel in channels:
            channel_id = channel['channel_id']
            channel_title = channel.get('channel_title', 'Unknown Channel')
            # The channel queries fill channel_title with the jurisdiction's name when
            # the real title is unknown. Never store that in the channel catalog: it
            # makes any channel read as the jurisdiction's own (#514, #515).
            catalog_channel_title = real_channel_title(channel_title, jurisdiction_name)
            channel_url = channel.get('channel_url', f"https://www.youtube.com/channel/{channel_id}")
            from scrapers.youtube.channel_type_normalize import normalize_channel_type

            channel_type = normalize_channel_type(channel.get("channel_type", "unknown"))
            discovery_method = str(channel.get('discovery_method') or 'jurisdictions_details').strip() or 'jurisdictions_details'
            confidence_score_raw = channel.get('confidence_score')
            confidence_score = None
            if confidence_score_raw not in (None, ""):
                try:
                    confidence_score = float(confidence_score_raw)
                except (TypeError, ValueError):
                    confidence_score = None
            
            # Track this channel in bronze.bronze_events_channels
            self.upsert_channel(
                channel_id=channel_id,
                channel_url=channel_url,
                channel_title=catalog_channel_title,
                channel_type=channel_type,
                jurisdiction_id=jurisdiction_id,
                jurisdiction_name=jurisdiction_name,
                state_code=state_code,
                discovery_method=discovery_method,
                confidence_score=confidence_score,
            )
            
            logger.info(f"  Fetching videos from: {channel_title} ({channel_id})")
            
            # Get most recent video insertion timestamp for THIS SPECIFIC CHANNEL
            most_recent_date = None
            if not self.force_full_fetch:
                most_recent_date = self.get_most_recent_video_date(jurisdiction_id, channel_id)
                if most_recent_date:
                    logger.info(f"    Last video added to database: {most_recent_date.strftime('%Y-%m-%d %H:%M:%S')}")
            
            try:
                # Determine published_after date (use most recent date for incremental fetching)
                published_after = None
                if self.days_lookback:
                    published_after = datetime.now(timezone.utc) - timedelta(days=self.days_lookback)
                    logger.info(f"    Filtering videos from last {self.days_lookback} days")
                elif most_recent_date:
                    # Incremental: only fetch videos newer than what we have for this channel
                    # Note: This compares insertion timestamp with video publish date
                    # Videos published before last insertion are likely already in DB
                    published_after = most_recent_date
                    logger.info(f"    Incremental: fetching videos published after {most_recent_date.strftime('%Y-%m-%d')}")
                    logger.info(f"    Incremental: fetching videos newer than {most_recent_date.date()}")
                
                # Get videos from channel
                videos = self.scraper.get_channel_videos(
                    channel_id=channel_id,
                    max_results=self.max_videos,
                    published_after=published_after
                )
                
                if not videos:
                    logger.info(f"    No new videos found (already up to date)")
                    continue

                title_regex = getattr(self, "title_regex", None)  # tests may build the loader without __init__
                if title_regex is not None:
                    videos, skipped_title = filter_videos_by_title(videos, title_regex)
                    if skipped_title:
                        logger.info(
                            "    Filtered out {} video(s) whose title does not match {!r}",
                            skipped_title,
                            title_regex.pattern,
                        )
                    if not videos:
                        logger.info("    No videos match the title filter")
                        continue

                if self.min_duration_seconds > 0:
                    min_minutes = self.min_duration_seconds / 60.0
                    eligible_videos: List[Dict[str, Any]] = []
                    skipped_short = 0
                    unknown_duration = 0
                    for video in videos:
                        raw_duration = video.get('duration_minutes')
                        if raw_duration in (None, ""):
                            unknown_duration += 1
                            eligible_videos.append(video)
                            continue
                        try:
                            duration_minutes = float(raw_duration)
                        except (TypeError, ValueError):
                            unknown_duration += 1
                            eligible_videos.append(video)
                            continue
                        if duration_minutes <= 0:
                            unknown_duration += 1
                            eligible_videos.append(video)
                            continue
                        if duration_minutes < min_minutes:
                            skipped_short += 1
                            continue
                        eligible_videos.append(video)

                    if skipped_short > 0:
                        logger.info(
                            "    Filtered out {} short video(s) under {}s",
                            skipped_short,
                            self.min_duration_seconds,
                        )
                    if unknown_duration > 0:
                        logger.debug(
                            "    {} video(s) had unknown duration; kept for safety",
                            unknown_duration,
                        )
                    videos = eligible_videos

                if not videos:
                    logger.info(
                        "    No eligible videos after min-duration filter (%ss)",
                        self.min_duration_seconds,
                    )
                    continue

                # A shared channel (county news, regional media) posts several
                # governments' meetings; leave a video whose title names another
                # jurisdiction linked to this channel to that jurisdiction (#777).
                siblings = self.channel_sibling_jurisdictions(channel_id, jurisdiction_id)
                videos, skipped_other = split_videos_naming_other_government(
                    videos,
                    jurisdiction_name=jurisdiction_name,
                    jurisdiction_type=jurisdiction_type,
                    state_code=state_code,
                    siblings=siblings,
                )
                if skipped_other:
                    logger.info(
                        "    Skipped {} video(s) whose title names another jurisdiction on this channel, e.g. {!r} -> {}",
                        len(skipped_other),
                        skipped_other[0][0].get("title"),
                        skipped_other[0][1],
                    )
                if not videos:
                    continue

                logger.info(f"    Retrieved {len(videos)} new videos")
                
                # Convert videos to event records
                for video in videos:
                    event = self.video_to_event_record(
                        video=video,
                        jurisdiction_id=jurisdiction_id,
                        jurisdiction_name=jurisdiction_name,
                        jurisdiction_type=jurisdiction_type,
                        state_code=state_code,
                        state=state,
                        channel_id=channel_id,
                        channel_type=channel.get('channel_type', 'unknown')
                    )
                    # Re-crawls of a shared channel keep each video's place (#778).
                    event["shared_channel"] = bool(siblings)
                    all_events.append(event)
                
            except VpnRequiredError:
                raise
            except Exception as e:
                logger.error(f"    Error fetching videos from channel {channel_id}: {e}")
                continue
        
        # Insert all events for this jurisdiction
        if all_events:
            inserted = self.insert_events(all_events)
            if inserted > 0:
                logger.success(f"  ✓ Inserted {inserted:,} new events")
            else:
                logger.info(f"  No new events to insert (all videos already exist)")
            return inserted
        else:
            logger.info(f"  No new videos found for this jurisdiction")
        
        return 0
    
    def run(
        self,
        states_filter: Optional[List[str]] = None,
        jurisdiction_id: Optional[str] = None,
        *,
        channel_source: str = "auto",
        workers: int = 1,
    ):
        """Run the full loading process."""
        logger.info("=" * 80)
        logger.info("YOUTUBE EVENTS LOADER")
        logger.info("=" * 80)
        logger.info(f"Database: {self.database_url.split('@')[1] if '@' in self.database_url else 'localhost'}")
        logger.info(f"Max videos per channel: {self.max_videos}")
        logger.info(f"Min video duration: {self.min_duration_seconds}s")
        
        if self.fetch_transcripts:
            logger.info(f"Fetch transcripts: YES (delay: {self.transcript_delay}s between fetches)")
            from scrapers.youtube.transcript_api_client import (
                resolve_webshare_filter_ip_locations,
                resolve_webshare_proxy_credentials,
            )

            ws_user, _ = resolve_webshare_proxy_credentials()
            if ws_user:
                ws_locations = resolve_webshare_filter_ip_locations()
                if ws_locations:
                    logger.info(
                        "Caption proxy: Webshare residential, rotate pool: {}",
                        ", ".join(ws_locations),
                    )
                else:
                    logger.info(
                        "Caption proxy: Webshare residential (PROXY_USER_NAME / PROXY_PASSWORD)"
                    )
            elif self.proxy_url or (os.getenv("YOUTUBE_TRANSCRIPT_PROXY") or "").strip():
                logger.info("Caption proxy: YOUTUBE_TRANSCRIPT_PROXY / --proxy")
            if ws_user and self.proxy_url and "webshare.io" in (self.proxy_url or ""):
                logger.info(
                    "Caption API + yt-dlp: Webshare (PROXY_USER_NAME); "
                    "set YOUTUBE_YTDLP_USE_WEBSHARE=0 to keep yt-dlp on direct egress"
                )
            elif ws_user:
                logger.info(
                    "Caption API: Webshare (PROXY_USER_NAME); yt-dlp: {} "
                    "(set YOUTUBE_YTDLP_USE_WEBSHARE=0 for direct yt-dlp only)",
                    (self.proxy_url or "direct").split("@")[-1][:80],
                )
            if self.proxy_url and self.scraper.use_ytdlp_fallback:
                logger.info("yt-dlp proxy: {}", self.proxy_url.split("@")[-1][:80])
            elif self.scraper.use_ytdlp_fallback:
                logger.info(
                    "yt-dlp proxy: none (direct + --cookies); set PROXY_* for Webshare "
                    "or YOUTUBE_HTTPS_PROXY for a generic proxy"
                )
            if self.transcript_source == "api-only":
                logger.info(
                    "Caption path: youtube-transcript-api only "
                    "(https://github.com/jdepoix/youtube-transcript-api; cookies/proxy recommended)"
                )
            elif self.transcript_source == "ytdlp-only":
                logger.info("Caption path: yt-dlp subtitles only")
            elif self.use_ytdlp_fallback:
                logger.info(
                    "Caption path: youtube-transcript-api first, yt-dlp subtitles on failure"
                )
            else:
                logger.info("Caption path: youtube-transcript-api only (--no-ytdlp-fallback)")
            logger.warning("⚠️  Transcript fetching may hit rate limits. Use --skip-transcripts to load events only.")
        else:
            logger.info("Fetch transcripts: NO (skipped - faster load, no rate limits)")
            logger.info("💡 Run backfill_transcripts.py later to add transcripts")
        
        logger.info(f"Incremental mode: {not self.force_full_fetch}")
        if self.days_lookback:
            logger.info(f"Only videos from last {self.days_lookback} days")
        if states_filter:
            logger.info(f"States filter: {', '.join(states_filter)}")
        if jurisdiction_id:
            logger.info(f"Jurisdiction filter: {jurisdiction_id}")
        logger.info(f"Channel source: {channel_source}")
        if self.resolve_channels_ytdlp or not self.youtube_api_key:
            logger.info("Video catalog: yt-dlp (YouTube Data API optional / quota-safe)")
        else:
            logger.info("Video catalog: YouTube Data API with yt-dlp fallback")
        if workers > 1:
            logger.info(f"Jurisdiction workers: {workers}")
            if self.fetch_transcripts:
                logger.info(
                    "Transcript fetches are serialized globally (one video at a time) "
                    "while counties run in parallel — use --skip-transcripts with high "
                    "--workers for fastest catalog, then re-run with --workers 1 for captions"
                )
        if self.transcript_workers > 1 and self.fetch_transcripts and workers <= 1:
            logger.info(f"Transcript workers per jurisdiction: {self.transcript_workers}")
        if self.max_transcripts_per_channel and self.fetch_transcripts:
            logger.info(
                f"Max transcripts per channel: {self.max_transcripts_per_channel} (newest by published_at)"
            )
        logger.info("")
        
        start_time = datetime.now()
        
        # Get jurisdictions with YouTube channels
        jurisdictions = self.get_jurisdictions_with_youtube(
            states_filter,
            jurisdiction_id=jurisdiction_id,
            channel_source=channel_source,
        )
        
        if not jurisdictions:
            logger.warning("No jurisdictions found with YouTube channels")
            return
        
        total_inserted = 0
        workers = max(1, int(workers or 1))
        if workers == 1:
            for i, jurisdiction in enumerate(jurisdictions, 1):
                require_vpn()  # re-checked (at most every 120 s) before each jurisdiction
                logger.info(f"\n[{i}/{len(jurisdictions)}] Processing jurisdiction...")
                total_inserted += self.process_jurisdiction(jurisdiction)
        else:
            loader_kwargs = self._parallel_loader_kwargs(workers)
            completed = 0
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {
                    pool.submit(
                        _process_jurisdiction_worker,
                        self.database_url,
                        jurisdiction,
                        loader_kwargs,
                    ): jurisdiction
                    for jurisdiction in jurisdictions
                }
                for future in as_completed(futures):
                    jurisdiction = futures[future]
                    completed += 1
                    try:
                        inserted = future.result()
                        total_inserted += inserted
                        log_progress(
                            "[{}/{}] {} ({}) — +{} videos",
                            completed,
                            len(jurisdictions),
                            jurisdiction.get("jurisdiction_name"),
                            jurisdiction.get("state_code"),
                            inserted,
                        )
                    except VpnRequiredError:
                        for pending in futures:
                            pending.cancel()
                        raise
                    except Exception as exc:
                        logger.error(
                            "[{}/{}] {} failed: {}",
                            completed,
                            len(jurisdictions),
                            jurisdiction.get("jurisdiction_name"),
                            exc,
                        )
        
        # Get final stats
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT 
                COUNT(*) as total_events,
                COUNT(DISTINCT jurisdiction_id) as jurisdictions_with_events,
                COUNT(DISTINCT state_code) as states,
                MIN(event_date) as earliest_date,
                MAX(event_date) as latest_date
            FROM bronze.bronze_event_youtube
        """)
        stats = cursor.fetchone()
        
        # Get transcript stats
        cursor.execute("""
            SELECT COUNT(*) FROM bronze.bronze_event_youtube_transcript
        """)
        transcript_count = cursor.fetchone()[0]
        cursor.close()
        
        duration = (datetime.now() - start_time).total_seconds()
        
        logger.info("")
        if total_inserted > 0:
            logger.success("=" * 80)
            logger.success("✓ LOADING COMPLETE")
            logger.success("=" * 80)
            logger.success(f"New events inserted this run: {total_inserted:,}")
            logger.success(f"Total YouTube events in database: {stats[0]:,}")
            logger.success(f"Total transcripts in database: {transcript_count:,}")
            logger.success(f"Jurisdictions with events: {stats[1]:,}")
            logger.success(f"States covered: {stats[2]}")
            logger.success(f"Date range: {stats[3]} to {stats[4]}")
            logger.success(f"Duration: {duration:.1f} seconds")
        else:
            logger.warning("=" * 80)
            logger.warning("NO NEW EVENT ROWS WRITTEN (NOOP RUN)")
            logger.warning("=" * 80)
            logger.info(f"New events inserted this run: {total_inserted:,}")
            logger.info(f"Total YouTube events in database: {stats[0]:,}")
            logger.info(f"Total transcripts in database: {transcript_count:,}")
            logger.info(f"Jurisdictions with events: {stats[1]:,}")
            logger.info(f"States covered: {stats[2]}")
            logger.info(f"Date range: {stats[3]} to {stats[4]}")
            logger.info(f"Duration: {duration:.1f} seconds")
        logger.info("")
        
        if total_inserted == 0:
            logger.info("No new videos found - all jurisdictions are up to date!")
        else:
            logger.info("Incremental update successful - only new videos were added.")
        
        # Provide guidance based on transcript mode
        logger.info("")
        if not self.fetch_transcripts:
            logger.info("⚡ Next step: Add transcripts (without rate limits)")
            logger.info("")
            logger.info("  Run backfill script to fetch transcripts for existing events:")
            logger.info(f"  python packages/scrapers/src/scrapers/youtube/backfill_transcripts.py --states {','.join(states_filter) if states_filter else 'AL,GA,IN,MA,MT,WA,WI'} --limit 100")
            logger.info("")
            logger.info("  💡 Backfill uses slower delays (2s) to avoid rate limits")
        elif transcript_count < stats[0]:
            missing = stats[0] - transcript_count
            logger.warning(f"⚠️  Missing transcripts: {missing:,} events don't have transcripts")
            logger.info("  Run backfill to fetch missing transcripts:")
            logger.info(f"  python packages/scrapers/src/scrapers/youtube/backfill_transcripts.py --states {','.join(states_filter) if states_filter else 'AL,GA,IN,MA,MT,WA,WI'}")
        
        logger.info("")
        logger.info("Query examples:")
        logger.info("  SELECT jurisdiction_name, COUNT(*) FROM bronze.bronze_event_youtube GROUP BY jurisdiction_name ORDER BY COUNT(*) DESC LIMIT 10")
        logger.info("  SELECT COUNT(*) FROM bronze.bronze_event_youtube_transcript")
        logger.info("")
        logger.info("View in app: http://localhost:5173/meetings")
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()

    def _parallel_loader_kwargs(self, jurisdiction_workers: int = 1) -> Dict[str, Any]:
        """Constructor kwargs for per-jurisdiction worker loaders."""
        # Nested thread pools (county workers × transcript workers) break stderr/loguru.
        transcript_workers = (
            1 if jurisdiction_workers > 1 else self.transcript_workers
        )
        if jurisdiction_workers > 1 and self.transcript_workers > 1:
            logger.info(
                "Jurisdiction workers={}: transcript_workers capped at 1 per county",
                jurisdiction_workers,
            )
        return {
            "youtube_api_key": self.youtube_api_key,
            "max_videos_per_channel": self.max_videos,
            "min_duration_seconds": self.min_duration_seconds,
            "days_lookback": self.days_lookback,
            "fetch_transcripts": self.fetch_transcripts,
            "force_full_fetch": self.force_full_fetch,
            "transcript_delay": self.transcript_delay,
            "use_ytdlp_fallback": self.use_ytdlp_fallback,
            "transcript_source": self.transcript_source,
            "cookies_file": self.cookies_file,
            "proxy_url": self.proxy_url,
            "ensure_schema_setup": False,
            "transcript_workers": transcript_workers,
            "max_transcripts_per_channel": self.max_transcripts_per_channel,
            "resolve_channels_ytdlp": self.resolve_channels_ytdlp,
            "persist_scraped_channel_ids": self.persist_scraped_channel_ids,
        }


@exit_if_vpn_off
def main():
    """Main entry point. Exits 5 when the VPN tunnel is down (#488)."""
    parser = argparse.ArgumentParser(description='Load YouTube events from jurisdictions into event')
    
    parser.add_argument(
        '--states',
        type=str,
        default=",".join(DEFAULT_PRIORITY_STATES),
        help=f'Comma-separated state codes (default: {",".join(DEFAULT_PRIORITY_STATES)})',
    )
    parser.add_argument(
        '--channel-source',
        choices=('auto', 'counties-scraped', 'municipalities-scraped', 'stored'),
        default='counties-scraped',
        help=(
            'Channel list source (default: counties-scraped). '
            'municipalities-scraped = bronze_jurisdictions_municipalities_scraped; '
            'stored = channels on the place\'s stored videos (bronze_event_youtube, not gated or shared); '
            'auto = union of verified, registry and stored (#2749). A single place (--jurisdiction-id) with no '
            'channel on its scraped table falls back to its stored channels.'
        ),
    )
    parser.add_argument(
        '--workers',
        type=int,
        default=4,
        help='Parallel jurisdiction workers (default: 4)',
    )
    parser.add_argument(
        '--transcript-workers',
        type=int,
        default=3,
        help='Parallel transcript fetches per jurisdiction batch (default: 3)',
    )

    parser.add_argument(
        '--jurisdiction-id',
        type=str,
        default='',
        help='Process only this jurisdiction (e.g. municipality_0155200 for Northport, AL)',
    )
    
    parser.add_argument(
        '--days',
        type=int,
        help='Only process videos published in the last N days'
    )
    
    parser.add_argument(
        '--max-videos',
        type=int,
        default=100,
        help='Maximum videos to catalog per channel (metadata in bronze_event_youtube; default: 100)',
    )

    parser.add_argument(
        '--max-transcripts-per-channel',
        type=int,
        default=None,
        metavar='N',
        help=(
            'Only download captions for the N newest videos per channel (by published_at). '
            'Catalog still uses --max-videos. Example: --max-videos 100 --max-transcripts-per-channel 4'
        ),
    )

    parser.add_argument(
        '--min-duration-seconds',
        type=int,
        default=120,
        help='Skip videos shorter than this many seconds (default: 120)'
    )
    
    parser.add_argument(
        '--skip-transcripts',
        action='store_true',
        help='Skip fetching video transcripts - MUCH FASTER, avoids rate limits (recommended for large loads)'
    )
    
    parser.add_argument(
        '--text-transcripts-only',
        action='store_true',
        help=(
            'Prefer youtube-transcript-api for captions (faster). '
            'Does not disable yt-dlp subtitle fallback on IP block — use --no-ytdlp-fallback for that.'
        ),
    )
    
    parser.add_argument(
        '--transcript-source',
        choices=('auto', 'api-only', 'ytdlp-only'),
        default=os.getenv('YOUTUBE_TRANSCRIPT_SOURCE', 'auto').strip().lower() or 'auto',
        help=(
            'Caption backend: auto (youtube-transcript-api then yt-dlp), '
            'api-only (jdepoix/youtube-transcript-api — use --cookies / proxy), '
            'ytdlp-only'
        ),
    )

    parser.add_argument(
        '--no-ytdlp-fallback',
        action='store_true',
        help='Same as --transcript-source api-only (legacy flag)'
    )
    
    parser.add_argument(
        '--transcript-delay',
        type=float,
        default=2.0,
        help='Delay between transcript fetches in seconds (default: 2.0, increase if rate limited)'
    )
    
    parser.add_argument(
        '--force',
        action='store_true',
        help='Force full fetch (ignore incremental mode, refetch all videos)'
    )
    
    parser.add_argument(
        '--cookies',
        type=str,
        help='Path to cookies.txt file (Netscape format) for authenticated requests. Helps bypass IP blocks. Export from browser with extension like "Get cookies.txt LOCALLY"'
    )
    
    parser.add_argument(
        '--proxy',
        type=str,
        help='Proxy URL to use for requests (e.g., http://user:pass@proxy.com:8080). Helps bypass IP blocks.'
    )

    parser.add_argument(
        '--resolve-channels-ytdlp',
        action='store_true',
        help=(
            'Resolve @handle URLs with yt-dlp only (no channels.list forHandle). '
            'Use when API quota is exhausted. Same as YOUTUBE_RESOLVE_CHANNELS_YTDLP=1.'
        ),
    )

    parser.add_argument(
        '--backfill-scraped-channel-ids',
        action='store_true',
        help=(
            'Only resolve and persist youtube_channel_id on scraped bronze tables '
            '(counties-scraped or municipalities-scraped); skip video catalog/transcripts.'
        ),
    )

    parser.add_argument(
        '--no-persist-scraped-channel-ids',
        action='store_true',
        help='Do not UPDATE bronze_jurisdictions_*_scraped with resolved youtube_channel_id.',
    )

    parser.add_argument(
        '--log-file',
        type=str,
        default='',
        help='Write detailed logs here (default: data/bronze/youtube_loader_logs/run_<timestamp>.log)',
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='DEBUG level (includes per-tab yt-dlp lines when workers=1)',
    )

    parser.add_argument(
        '--no-policy-cache',
        action='store_true',
        help=(
            'Do not write captions to data/cache/gemini_transcript_policy '
            '(main JSON + .caption_raw_data.json, preserve_formatting=True)'
        ),
    )
    parser.add_argument(
        '--policy-cache-dir',
        type=str,
        default='',
        help='Override gemini_transcript_policy cache root (default: data/cache/gemini_transcript_policy)',
    )
    parser.add_argument(
        '--target',
        choices=('dev', 'prod'),
        default='dev',
        help='Database target: dev (default) or prod (explicit opt-in)',
    )

    args = parser.parse_args()

    workers = max(1, int(args.workers or 1))
    log_path = configure_youtube_loader_logging(
        workers=workers,
        log_file=(args.log_file or '').strip() or None,
        level='DEBUG' if args.verbose else 'INFO',
    )
    logger.info('Log file: {}', log_path)

    fetch_transcripts = not args.skip_transcripts
    if workers > 1 and fetch_transcripts and args.transcript_delay < 8:
        logger.warning(
            "With --workers {} and transcripts enabled, consider --transcript-delay 10 "
            "(current: {}s) to reduce YouTube blocks",
            workers,
            args.transcript_delay,
        )

    states_filter = [s.strip().upper() for s in args.states.split(",") if s.strip()]

    transcript_source = (args.transcript_source or "auto").strip().lower()
    if args.no_ytdlp_fallback:
        transcript_source = "api-only"

    from scrapers.youtube.transcript_api_client import (
        resolve_webshare_proxy_credentials,
        resolve_ytdlp_proxy_url,
    )

    ytdlp_proxy = resolve_ytdlp_proxy_url((args.proxy or "").strip() or None)

    from core_lib.db import dsn_host

    try:
        db_url = resolve_loader_database_url(target=args.target)
    except (RuntimeError, ValueError) as exc:
        logger.error("{}", exc)
        return 2
    logger.info("Target database ({}): {}", args.target, dsn_host(db_url))

    # Initialize loader
    loader = YouTubeEventsLoader(
        database_url=db_url,
        youtube_api_key=YOUTUBE_API_KEY,
        max_videos_per_channel=args.max_videos,
        min_duration_seconds=args.min_duration_seconds,
        days_lookback=args.days,
        fetch_transcripts=fetch_transcripts,
        force_full_fetch=args.force,
        transcript_delay=args.transcript_delay,
        use_ytdlp_fallback=not args.no_ytdlp_fallback,
        transcript_source=transcript_source,
        cookies_file=args.cookies,
        proxy_url=ytdlp_proxy,
        transcript_workers=args.transcript_workers,
        max_transcripts_per_channel=args.max_transcripts_per_channel,
        resolve_channels_ytdlp=args.resolve_channels_ytdlp,
        persist_scraped_channel_ids=not args.no_persist_scraped_channel_ids,
        write_policy_cache=not args.no_policy_cache,
        policy_cache_dir=(args.policy_cache_dir or "").strip() or None,
    )
    
    jurisdiction_id = (args.jurisdiction_id or '').strip() or None

    try:
        require_vpn()
        if args.backfill_scraped_channel_ids:
            if args.channel_source not in YouTubeEventsLoader._SCRAPED_CHANNEL_TABLES:
                logger.error(
                    "--backfill-scraped-channel-ids requires --channel-source "
                    "counties-scraped or municipalities-scraped (not auto)"
                )
                return 1
            loader.backfill_scraped_channel_ids(
                channel_source=args.channel_source,
                states_filter=states_filter,
                jurisdiction_id=jurisdiction_id,
            )
            return 0

        loader.run(
            states_filter=states_filter,
            jurisdiction_id=jurisdiction_id,
            channel_source=args.channel_source,
            workers=args.workers,
        )
        return 0
    except VpnRequiredError:
        raise
    except Exception as e:
        logger.error(f"✗ Loading failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    finally:
        loader.close()


if __name__ == "__main__":
    sys.exit(main())
