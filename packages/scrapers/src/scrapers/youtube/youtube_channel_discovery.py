"""
YouTube Channel Discovery & Statistics

Enhanced discovery that:
1. Finds ALL YouTube channels (not just first match)
2. Fetches channel statistics (video count, subscribers)
3. Ranks channels by activity
4. Stores all channels found

Requires YouTube Data API v3 key (optional - falls back to scraping)
"""
import asyncio
import re
import ssl
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from datetime import UTC, datetime, timedelta, timezone
from urllib.parse import quote_plus, urljoin, urlparse
import httpx
from bs4 import BeautifulSoup
from loguru import logger

from scrapers.discovery.browser_block import (
    BLOCKED_PREFIX,
    blocked_reason,
    is_blocked_reason,
)

import os

from scrapers.discovery.channel_government_mismatch import title_names_other_government
from scrapers.discovery.dead_hosts import async_get_town_site, host_is_dead
from scrapers.discovery.scrape_http import (
    async_get_with_vpn_bypass,
    is_search_engine_url,
    retry_after_seconds,
    make_scrape_async_client,
)
from scrapers.youtube.vpn_guard import VpnRequiredError, exit_if_vpn_off, require_vpn_for_url
from core_lib.http import USER_AGENT as SHARED_USER_AGENT
from scrapers.youtube.youtube_api_keys import (
    KEY_ENV,
    YouTubeKeyPool,
    api_error_summary,
    is_quota_error,
)
from scrapers.youtube.vidnavigator_search import VidNavigatorSearch, channels_from_videos, meeting_query
from scrapers.youtube.ytdlp_search import YtDlpSearch

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"
YOUTUBE_OEMBED_URL = "https://www.youtube.com/oembed"
# #772: a video id in an embed, watch or short link (anchors and iframes alike); ids are 11 characters.
_VIDEO_ID_RE = re.compile(
    r"(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?(?:[^\"'\s<>#]*?(?:&|&amp;|;))?v=)|youtu\.be/)"
    r"([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])",
    re.IGNORECASE,
)
_API_429_MAX_WAIT_SECONDS = 30.0
#: Hard wall-clock cap for one Playwright fallback call (semaphore wait, launch, navigation, teardown; #4822).
_PLAYWRIGHT_TOTAL_TIMEOUT_S = 60.0
_TLS_ERROR_MARKERS = (
    "certificate_verify_failed",
    "sslcertverificationerror",
    "certificate has expired",
    "self-signed certificate",
    "self signed certificate",
    "hostname mismatch",
    "tlsv1 alert",
)


def _is_tls_error(exc: BaseException) -> bool:
    """True when ``exc`` (or anything in its cause/context chain) is a TLS/certificate failure (#4822)."""
    seen: set[int] = set()
    cur: BaseException | None = exc
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if isinstance(cur, (ssl.SSLError, ssl.CertificateError)):
            return True
        msg = str(cur).lower()
        if any(marker in msg for marker in _TLS_ERROR_MARKERS):
            return True
        cur = cur.__cause__ or cur.__context__
    return False


@dataclass
class SiteRead:
    """One read of a government's own website (#4586): the YouTube links it gives, why it couldn't be read, and the
    videos its pages embed. ``read_site`` keeps no per-instance state, so several reads can run at once."""

    channels: list[str] = field(default_factory=list)
    status: str = ""
    embedded_video_ids: list[str] = field(default_factory=list)
    meeting_links: list[tuple[str, str]] = field(default_factory=list)
    seconds: float = 0.0


# Website hosts that hold many unrelated sites. Searching YouTube for one finds its own channels, never the place's.
SHARED_HOSTS = (
    "airnav.com", "aol.com", "dandb.com", "docs.google.com", "drive.google.com", "facebook.com", "fb.com",
    "geocities.com", "instagram.com", "librarytechnology.org", "linkedin.com", "manta.com", "sites.google.com",
    "start.cortera.com", "swcd.mo.gov", "twitter.com", "usda.gov", "x.com", "yahoo.com", "yelp.com", "youseemore.com",
    "youtube.com",
)


def is_shared_host(host: str) -> bool:
    """True when ``host`` holds many unrelated sites, so a search for it can't find one place's channel (#5664)."""
    name = (host or "").strip().lower().split(":")[0].removeprefix("www.")
    return any(name == shared or name.endswith("." + shared) for shared in SHARED_HOSTS)


def _is_search_per_day_limit(data: Any) -> bool:
    """True for the answer that means today's ``search.list`` allowance is spent ("Search Queries per day")."""
    if not isinstance(data, dict) or not isinstance(data.get("error"), dict):
        return False
    return "per day" in str(data["error"].get("message") or "").lower()


def _response_block(response: Any) -> Optional[str]:
    """``blocked_reason`` for an httpx-like response (403 / 429 / challenge page), else ``None``."""
    headers = getattr(response, "headers", None)
    try:
        header_map = dict(headers) if headers else None
    except Exception:
        header_map = None
    return blocked_reason(
        getattr(response, "status_code", None),
        getattr(response, "text", "") or "",
        header_map,
    )


class YouTubeChannelDiscovery:
    """
    Comprehensive YouTube channel discovery for government entities.
    
    Strategies:
    1. Scrape government website for embedded/linked channels
    2. Search YouTube API by government name
    3. Test common handle patterns (@CityNameAL, @CityOfName, etc.)
    4. Fetch statistics for all discovered channels
    5. Rank by video count and recency
    """
    
    # Guessed channel handles (#3342: parameterized by state code & full state name). Only the templates that ever
    # produced a kept channel stay (#4586): across the Dec 11 to 18 Discover logs, CityOf{city} 26 kept hits,
    # {city}{state} 7, {city}{state_name} 3, City{city} 1, out of 7,051 places offered each, and the order below is
    # by hits. The rest found nothing in 7,051 places each and are retired: {city}City, {city}City{state},
    # {city}City{state_name}, {city}Gov, {city}Government, Official{city}.
    CITY_HANDLE_PATTERNS = [
        "CityOf{city}",             # CityOfTuscaloosa
        "{city}{state}",            # TuscaloosaAL
        "{city}{state_name}",       # TuscaloosaAlabama
        "City{city}",               # CityTuscaloosa
    ]

    # Counties: {county}County 27 kept hits, {county}County{state} 6, of 2,558 places each. Retired with no hit in
    # 2,558 places each (#4586): {county}Co, {county}Co{state}.
    COUNTY_HANDLE_PATTERNS = [
        "{county}County",           # TuscaloosaCounty
        "{county}County{state}",    # TuscaloosaCountyAL
    ]
    
    #: VidNavigator search (#4887); ``None`` (an object built without ``__init__``) means off.
    vidnav: VidNavigatorSearch | None = None
    #: yt-dlp ``ytsearch:`` fallback (#5197); ``None`` means off.
    ytdlp_search: YtDlpSearch | None = None

    def __init__(
        self,
        youtube_api_key: str | None = None,
        vidnavigator: VidNavigatorSearch | None = None,
        ytdlp_search: YtDlpSearch | None = None,
    ):
        """
        Initialize YouTube discovery.
        
        Args:
            youtube_api_key: YouTube Data API v3 key (optional)
                            Get from: https://console.cloud.google.com/
                            Falls back to scraping if not provided
        """
        # Every configured key, rotated on quotaExceeded (#3563). ``api_key`` stays the "API is configured" flag.
        self.key_pool = YouTubeKeyPool.from_env(preferred=youtube_api_key)
        self.api_key = youtube_api_key or (KEY_ENV if self.key_pool.has_keys else None)
        self.api_calls_skipped = 0
        # #5051: VidNavigator searches that answered (a cached answer counts); a failed call doesn't.
        self.vidnav_searches_finished = 0
        # #5197: yt-dlp flat-search fallback calls that answered; a failed call doesn't.
        self.ytdlp_searches_finished = 0
        # Set once the API answers 429 or every key is out of quota: later searches are skipped for the run (#3689).
        self.api_search_stopped = False
        # VidNavigator's YouTube search, run alongside the API search (#4887); no key leaves it off.
        self.vidnav = vidnavigator if vidnavigator is not None else VidNavigatorSearch.from_env()
        # yt-dlp flat search fallback when neither Google nor VidNavigator can search (#5197).
        self.ytdlp_search = ytdlp_search if ytdlp_search is not None else YtDlpSearch.from_env()
        # #772: video ids embedded on the pages the last website scrape read (page order, no repeats)
        self.last_embedded_video_ids: list[str] = []
        # Each dict: channel_url, checked_at (UTC ISO), discovery_method,
        # outcome in found | not_found | error | skipped_invalid_url,
        # http_status?, reason?, channel_title? when found.
        self.last_channel_probe_results: List[Dict[str, Any]] = []
        # Seconds the last ``discover_channels`` call spent per phase (site_links, handles, api), for the timing log.
        self.last_phase_seconds: dict[str, float] = {}
        # Browser renders are heavy: at most this many at once, also when several sites are read together (#4586).
        self._playwright_slots: asyncio.Semaphore | None = None
        self.client = make_scrape_async_client(
            timeout=20.0,
            follow_redirects=True,
            headers={"User-Agent": SHARED_USER_AGENT},
        )
        
        # Keywords for identifying policy/meeting-focused channels
        self.policy_channel_keywords = (
            'city council', 'town council', 'county commission', 'board meeting',
            'government', 'official', 'meetings', 'public meetings', 'city tv',
            'municipal', 'civic', 'city clerk', 'legislative', 'session'
        )

    _PLACE_LSAD_SUFFIX = re.compile(
        r"\s*,?\s*(city|town|village|borough|county|cdp|municipality)\s*$",
        re.IGNORECASE,
    )

    def _compact_name_for_handles(self, raw: str) -> str:
        """
        Strip Census/LSAD-style suffixes ("Howell city" → Howell) then remove spaces/apostrophes.

        Without this, patterns like "{city}City" turn "Howell city" → Howellcity → HowellcityCity.
        """
        s = (raw or "").strip()
        if not s:
            return ""
        prev = None
        while prev != s:
            prev = s
            s = self._PLACE_LSAD_SUFFIX.sub("", s).strip()
        compact = re.sub(r"\s+", "", s).replace("'", "")
        # YouTube handles: keep only safe characters before we build URLs
        return re.sub(r"[^0-9A-Za-z_-]", "", compact)

    def _score_channel_for_policy_content(self, channel_title: str) -> int:
        """
        Score a channel based on how likely it is to contain policy/meeting content.
        
        Higher scores indicate more relevant channels.
        
        Args:
            channel_title: Channel title to score
            
        Returns:
            Score from 0-10
        """
        if not channel_title:
            return 0
        
        title_lower = channel_title.lower()
        score = 0
        
        # High relevance keywords (5 points each)
        high_priority = ['city council', 'town council', 'board meeting', 'city tv', 'county commission']
        for keyword in high_priority:
            if keyword in title_lower:
                score += 5
        
        # Medium relevance keywords (3 points each)
        medium_priority = ['government', 'official', 'meetings', 'municipal', 'public']
        for keyword in medium_priority:
            if keyword in title_lower:
                score += 3
        
        # Low relevance keywords (1 point each)
        low_priority = ['civic', 'city', 'town', 'county']
        for keyword in low_priority:
            if keyword in title_lower:
                score += 1
        
        return min(score, 10)  # Cap at 10
    
    async def discover_channels(
        self,
        city_name: Optional[str],
        state_code: str,
        county_name: Optional[str] = None,
        homepage_url: Optional[str] = None,
        *,
        skip_website_scrape: bool = False,
        skip_handle_patterns: bool = False,
        site: SiteRead | None = None,
        is_own_channel: Callable[[dict[str, Any]], bool] | None = None,
        skip_search: bool = False,
        page_prover: Any | None = None,
    ) -> List[Dict]:
        """
        Discover ALL YouTube channels for a jurisdiction.
        
        Args:
            city_name: City name (e.g., "Tuscaloosa")
            state_code: State code (e.g., "AL")
            county_name: County name (e.g., "Tuscaloosa County")
            homepage_url: Government website to scrape
            skip_website_scrape: An earlier run already read the website (#3693)
            skip_handle_patterns: An earlier run already tried the guessed handles (#4108)
            skip_website_scrape: Skip the town-site fetch when that check is already recorded (#3693).
                The YouTube search still runs, and ``homepage_url`` is still used for it.
            site: The website read already, by the caller's read pool (#4586); ``None`` reads it here.
            is_own_channel: When given, the search ends at the first channel it accepts (#4586): a channel the
                website gives skips the guessed handles and the API search, and an accepted guessed handle skips
                the API search. ``None`` runs every strategy, as before.
            skip_search: Read the website and guessed handles only; spend no YouTube or VidNavigator search (#5149).

        The order is website, guessed handles, API name search, API domain search (#4586).
            
        Returns:
            List of channel dictionaries with statistics:
            [
                {
                    "channel_url": "https://www.youtube.com/@TuscaloosaCityAL",
                    "channel_id": "UCxxx",
                    "channel_title": "City of Tuscaloosa",
                    "video_count": 245,
                    "subscriber_count": 1500,
                    "view_count": 50000,
                    "latest_upload": "2026-04-15",
                    "discovery_method": "pattern_match",
                    "confidence": 0.95
                },
                ...
            ]
        """
        resolved_city_name = city_name
        if not resolved_city_name and county_name:
            resolved_city_name = county_name.replace(" County", "").strip()
        if not resolved_city_name:
            logger.warning("No city or county name provided for YouTube discovery")
            return []

        self.last_channel_probe_results = []
        phase_seconds: dict[str, float] = {"site_links": 0.0, "handles": 0.0, "api": 0.0}
        self.last_phase_seconds = phase_seconds

        logger.info(f"Discovering YouTube channels for {resolved_city_name}, {state_code}")

        discovered = []
        tested_urls = set()

        j_display_name = (county_name or resolved_city_name or "").strip()
        can_pattern_match = bool((homepage_url or "").strip())
        # Name-only evidence (handle guesses, API name search) must not assign a
        # channel whose title or @handle names another government (#514, #515).
        j_type_for_guard = "county" if (county_name and not city_name) else "municipality"

        def is_own(channel: dict[str, Any]) -> bool:
            if is_own_channel is None:
                return False
            try:
                return bool(is_own_channel(channel))
            except Exception as exc:  # noqa: BLE001 - an unsure check never ends the search early
                logger.debug("own-channel check failed for {}: {}", channel.get("channel_url"), exc)
                return False

        found_own = False

        # Strategy 1: the government's own website, first (#4586): it gave 76% of kept channels. A restart skips a
        # site already checked (#3693). ``site`` is a read done ahead of time by the caller's pool.
        if homepage_url and not skip_website_scrape:
            started = time.monotonic()
            if site is not None:
                scraped_channels = list(site.channels)
                video_ids: list[str] | None = list(site.embedded_video_ids)
            else:
                logger.info(f"Scraping {homepage_url} for YouTube links...")
                scraped_channels = await self._scrape_website_for_channels(homepage_url)
                video_ids = None

            for url in scraped_channels:
                if url not in tested_urls:
                    tested_urls.add(url)
                    channel_info = await self._check_channel_exists(url, "website_scrape")
                    if channel_info:
                        discovered.append(channel_info)
                        logger.success(f"✓ Found: {url}")

            if not scraped_channels:
                # #772: the site links no channel, but it may embed the government's own videos
                for channel_info in await self._channels_from_embeds(
                    jurisdiction_name=j_display_name,
                    jurisdiction_type=j_type_for_guard,
                    state_code=state_code,
                    tested_urls=tested_urls,
                    video_ids=video_ids,
                ):
                    discovered.append(channel_info)
                    logger.success("✓ Found via an embedded video: {}", channel_info.get("channel_url"))
            found_own = any(is_own(c) for c in discovered)
            if found_own:
                logger.info("The website gives {}'s channel; no guessed handles or API search", j_display_name)
            phase_seconds["site_links"] += time.monotonic() - started

        # Strategy 2: guessed handles, sequential and paced; stop at the first own channel (#4586).
        patterns_to_test = (
            [] if (skip_handle_patterns or found_own)
            else self._generate_handle_patterns(resolved_city_name, state_code, county_name)
        )

        if patterns_to_test:
            logger.info(f"Testing {len(patterns_to_test)} common handle patterns...")
        started = time.monotonic()

        for handle in patterns_to_test:
            url = f"https://www.youtube.com/@{handle}"

            if url in tested_urls:
                continue
            tested_urls.add(url)

            channel_info = await self._check_channel_exists(url, "pattern_match")
            if not channel_info:
                await asyncio.sleep(0.3)
                continue

            if not can_pattern_match:
                self._record_channel_probe(
                    {
                        "channel_url": url,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "discovery_method": "pattern_match",
                        "outcome": "rejected_pattern_gate",
                        "http_status": None,
                        "reason": "no_jurisdiction_homepage_for_backlink_check",
                        "channel_id": channel_info.get("channel_id"),
                        "channel_title": (channel_info.get("channel_title") or "")[:500],
                    }
                )
                await asyncio.sleep(0.3)
                continue

            from scrapers.youtube.youtube_channel_enrich import (
                enrich_channel,
            )
            from scrapers.youtube.pattern_match_gate import (
                passes_pattern_match_gate,
            )

            try:
                enriched = await asyncio.to_thread(
                    enrich_channel,
                    channel=channel_info,
                    jurisdiction_name=j_display_name,
                    jurisdiction_state_code=state_code,
                    jurisdiction_homepage=homepage_url,
                )
            except Exception as exc:
                logger.debug("pattern_match enrich failed for {}: {}", url, exc)
                await asyncio.sleep(0.3)
                continue

            if not passes_pattern_match_gate(
                channel_title=str(enriched.get("channel_title") or ""),
                channel_description=str(enriched.get("channel_description") or ""),
                jurisdiction_name=j_display_name,
                jurisdiction_state_code=state_code,
                jurisdiction_homepage=homepage_url or "",
                external_links=enriched.get("external_links"),
                backlinks_to_jurisdiction=enriched.get(
                    "back_links_to_jurisdiction_website"
                ),
            ):
                self._record_channel_probe(
                    {
                        "channel_url": url,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "discovery_method": "pattern_match",
                        "outcome": "rejected_pattern_gate",
                        "http_status": None,
                        "reason": "missing_state_backlink_or_meeting_signal",
                        "channel_id": enriched.get("channel_id"),
                        "channel_title": (enriched.get("channel_title") or "")[:500],
                    }
                )
                await asyncio.sleep(0.3)
                continue

            other_gov = title_names_other_government(
                str(enriched.get("channel_title") or ""),
                jurisdiction_name=j_display_name,
                jurisdiction_type=j_type_for_guard,
                state_code=state_code,
                channel_url=url,
            )
            if other_gov:
                self._record_channel_probe(
                    {
                        "channel_url": url,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "discovery_method": "pattern_match",
                        "outcome": "rejected_other_government",
                        "http_status": None,
                        "reason": other_gov,
                        "channel_id": enriched.get("channel_id"),
                        "channel_title": (enriched.get("channel_title") or "")[:500],
                    }
                )
                await asyncio.sleep(0.3)
                continue

            discovered.append(enriched)
            logger.success(
                "✓ pattern_match accepted: {} (conf={})",
                url,
                enriched.get("official_meeting_confidence"),
            )

            # Rate limiting
            await asyncio.sleep(0.3)
            if is_own(enriched):
                found_own = True
                break
        phase_seconds["handles"] += time.monotonic() - started

        # Strategy 2b (#5172): look up guessed handles via channels.list?forHandle (1 unit each) before any 100-unit
        # search, with or without a website. A handle is kept only when its own page proves it belongs to this place.
        if not found_own and self.api_key and self.key_pool.has_keys:
            started = time.monotonic()
            handle_hits = await self.lookup_handles_via_api(
                resolved_city_name,
                state_code,
                county_name,
                website_url=homepage_url or "",
                page_prover=page_prover,
                include_city_patterns=bool(city_name or not county_name),
            )
            for channel in handle_hits:
                url = channel["channel_url"]
                if url not in tested_urls:
                    tested_urls.add(url)
                    discovered.append(channel)
                    logger.success("✓ Found via handle_lookup: {}", url)
                    if is_own(channel):
                        found_own = True
                        break
            phase_seconds["handles"] += time.monotonic() - started

        started = time.monotonic()
        run_api = bool(self.api_key and self.key_pool.has_keys) and not found_own and not skip_search
        domain_host = re.sub(r"^www\.", "", (urlparse(homepage_url).netloc or "").lower()) if homepage_url else ""
        use_domain_search = run_api and "." in domain_host and not is_shared_host(domain_host)
        run_vidnav = not found_own and not skip_search and self._vidnav_can_search()

        async def google_search() -> list[dict]:
            # #4686: spend at most one YouTube search per place. A place with a usable website host gets the
            # higher-precision domain search only; the name search runs only when there is no usable website.
            if use_domain_search:
                return await self._search_youtube_by_domain(homepage_url)  # type: ignore[arg-type]
            if run_api:
                logger.info(f"Searching YouTube API for '{resolved_city_name}'...")
                return await self._search_youtube_api(resolved_city_name, state_code)
            return []

        async def vidnav_search() -> list[dict]:
            if not run_vidnav:
                return []
            return await self._search_vidnavigator(
                j_display_name, state_code, is_county=bool(county_name and not city_name)
            )

        # Both searches at once (#4887); each logs its own failures and returns [] for them.
        google_channels, vidnav_channels = await asyncio.gather(google_search(), vidnav_search())

        current_for_search = getattr(self.key_pool, "current_for_search", None)
        google_available = run_api and (current_for_search is None or current_for_search() is not None)
        ytdlp_channels: list[dict] = []
        if not found_own and not skip_search and not google_available and not run_vidnav and self._ytdlp_can_search():
            ytdlp_channels = await self._search_ytdlp(
                j_display_name, state_code, is_county=bool(county_name and not city_name)
            )

        if use_domain_search:
            domain_channels = google_channels
            if domain_channels:
                logger.info(f"Domain search returned {len(domain_channels)} channel(s) for {homepage_url}")
            for channel in domain_channels:
                url = channel['channel_url']
                if url not in tested_urls:
                    tested_urls.add(url)
                    discovered.append(channel)
                    logger.success(f"✓ Found via domain search: {url}")
                else:
                    # Already discovered via another strategy — boost its confidence since
                    # the domain search corroborates it.
                    for existing in discovered:
                        if existing.get('channel_url') == url:
                            existing['discovery_method'] = 'domain_search+' + existing.get('discovery_method', '')
                            existing['confidence'] = max(existing.get('confidence', 0.0), 0.98)
                            break
        name_hits = [] if use_domain_search else [(c, "API") for c in google_channels]
        name_hits += [(c, "VidNavigator") for c in vidnav_channels]
        name_hits += [(c, "yt-dlp") for c in ytdlp_channels]
        seen_ids = {str(c.get('channel_id') or '') for c in discovered if c.get('channel_id')}
        for channel, source in name_hits:
            url = channel['channel_url']
            other_gov = title_names_other_government(
                str(channel.get('channel_title') or ''),
                jurisdiction_name=j_display_name,
                jurisdiction_type=j_type_for_guard,
                state_code=state_code,
                channel_url=url,
            )
            if other_gov:
                logger.info(
                    "✗ {} name-search hit names another government ({}): {} {}",
                    source, other_gov, channel.get('channel_title'), url,
                )
                continue
            cid = str(channel.get('channel_id') or '')
            if cid and cid in seen_ids:
                # The other search found it too: say so on the kept candidate, in its own fields, because the
                # loader ranks on ``discovery_method`` by equality (``website_scrape`` gets a bonus).
                for existing in discovered:
                    if existing.get('channel_id') == cid and source == "VidNavigator":
                        existing['vidnavigator_hits'] = channel.get('vidnavigator_hits', 0)
                        existing['also_found_by_vidnavigator'] = True
                        break
                continue
            if url not in tested_urls:
                tested_urls.add(url)
                if cid:
                    seen_ids.add(cid)
                discovered.append(channel)
                logger.success(f"✓ Found via {source}: {url}")
        phase_seconds["api"] += time.monotonic() - started

        # Deduplicate by channel_id
        seen_ids = set()
        unique_channels = []
        for channel in discovered:
            channel_id = (channel.get('channel_id') or '').strip()
            if not channel_id:
                continue
            if channel_id not in seen_ids:
                seen_ids.add(channel_id)
                unique_channels.append(channel)
        
        # Add policy relevance score to each channel
        for channel in unique_channels:
            channel['policy_score'] = self._score_channel_for_policy_content(
                channel.get('channel_title', '')
            )
        
        # Sort by policy score first (descending), then by video count (descending)
        unique_channels.sort(
            key=lambda x: (x.get('policy_score', 0), x.get('video_count', 0)),
            reverse=True
        )
        
        # Log channel rankings
        logger.success(f"✓ Total channels found: {len(unique_channels)}")
        for i, channel in enumerate(unique_channels[:5], 1):
            logger.info(
                f"  #{i}: {channel.get('channel_title', 'Unknown')} "
                f"(policy score: {channel.get('policy_score', 0)}, "
                f"videos: {channel.get('video_count', 0)})"
            )
        
        return unique_channels
    
    async def lookup_handles_via_api(
        self,
        city_name: str,
        state_code: str,
        county_name: Optional[str] = None,
        *,
        website_url: str = "",
        page_prover: Any | None = None,
        include_city_patterns: bool = True,
        max_handles: int = 5,
    ) -> List[Dict[str, Any]]:
        """Look up guessed handles through ``channels.list?forHandle`` (1 unit each) before any search (#5172).

        Works with or without a website. When ``page_prover`` is given, a handle is kept only if its own channel page
        proves it belongs to this place. When every key is out of quota, stops early with ``api_calls_skipped`` bumped
        so the caller leaves the place in the queue.
        """
        if not self.api_key or not self.key_pool.has_keys or not callable(getattr(self.key_pool, "current", None)):
            return []
        patterns = self._generate_handle_patterns(
            city_name,
            state_code,
            county_name,
            include_city_patterns=include_city_patterns,
        )[:max_handles]
        if not patterns:
            return []

        is_county = bool(county_name and not include_city_patterns)
        place_name = (county_name if is_county else city_name) or county_name or city_name
        kind = "county" if is_county else "city"
        found: List[Dict[str, Any]] = []

        for handle in patterns:
            data = await self._youtube_api_get(
                "channels",
                {"part": "snippet,statistics", "forHandle": f"@{handle}"},
                what=f"handle @{handle} for {place_name}, {state_code}",
            )
            if data is None:
                if self.key_pool.current() is None:
                    break
                continue
            items = data.get("items") or []
            if not items:
                continue
            for item in items:
                channel_id = str(item.get("id") or "").strip()
                if not channel_id:
                    continue
                snippet = item.get("snippet") or {}
                stats = item.get("statistics") or {}
                title = str(snippet.get("title") or "").strip()
                if page_prover is not None:
                    ok, reason, _page = await asyncio.to_thread(
                        page_prover.check,
                        channel_id,
                        name=place_name,
                        state_code=state_code,
                        kind=kind,
                        website_url=website_url,
                        title=title,
                        exact_title=bool(place_name and place_name.lower() in title.lower()),
                    )
                    if not ok:
                        logger.info("handle_lookup refused @{} ({}): {}", handle, channel_id, reason)
                        continue
                custom_url = str(snippet.get("customUrl") or "").strip()
                channel_url = (
                    f"https://www.youtube.com/{custom_url}"
                    if custom_url.startswith("@")
                    else f"https://www.youtube.com/channel/{channel_id}"
                )
                channel = {
                    "channel_id": channel_id,
                    "channel_url": channel_url,
                    "channel_title": title,
                    "video_count": int(stats.get("videoCount") or 0),
                    "subscriber_count": int(stats.get("subscriberCount") or 0),
                    "view_count": int(stats.get("viewCount") or 0),
                    "discovery_method": "handle_lookup",
                    "confidence": 0.9,
                }
                found.append(channel)
                return found
        return found

    def _generate_handle_patterns(
        self,
        city_name: str,
        state_code: str,
        county_name: Optional[str],
        *,
        include_city_patterns: bool = True,
    ) -> List[str]:
        """Generate common handle patterns to test."""
        patterns: List[str] = []
        seen: set[str] = set()

        def _add(pat: str) -> None:
            h = pat.strip().lstrip("@")
            if h and h not in seen:
                seen.add(h)
                patterns.append(h)

        city_clean = self._compact_name_for_handles(city_name)
        if not city_clean and not county_name:
            return []

        from scrapers.youtube.pattern_match_gate import _USPS_TO_STATE_NAME

        state_upper = (state_code or "").strip().upper()
        raw_state_name = _USPS_TO_STATE_NAME.get(state_upper, "")
        state_name_clean = "".join(w.capitalize() for w in raw_state_name.split())

        # City patterns (municipalities only — counties use county templates below).
        if include_city_patterns and city_clean:
            for pattern in self.CITY_HANDLE_PATTERNS:
                if "{state}" in pattern and not state_upper:
                    continue
                if "{state_name}" in pattern and not state_name_clean:
                    continue
                _add(pattern.format(city=city_clean, state=state_upper, state_name=state_name_clean))

        # County patterns
        if county_name:
            cn = county_name.replace("County", "").replace("county", "")
            county_clean = self._compact_name_for_handles(cn)
            if county_clean:
                for pattern in self.COUNTY_HANDLE_PATTERNS:
                    if "{state}" in pattern and not state_upper:
                        continue
                    if "{state_name}" in pattern and not state_name_clean:
                        continue
                    _add(pattern.format(county=county_clean, state=state_upper, state_name=state_name_clean))

        return patterns
    
    def _record_channel_probe(self, probe: Dict[str, Any]) -> None:
        """Append one audit row (persist via pipeline ``youtube_channel_checks`` in payload)."""
        self.last_channel_probe_results.append(probe)

    async def _check_channel_exists(
        self,
        channel_url: str,
        discovery_method: str
    ) -> Optional[Dict]:
        """
        Check if channel exists and extract statistics.

        Records one row per attempt in ``self.last_channel_probe_results`` with ``checked_at`` (UTC ISO)
        and ``outcome`` (found | not_found | error | skipped_invalid_url) for Postgres payload audit.

        Returns channel info dict or None if not found.
        """
        raw_url = channel_url or ""
        checked_at = datetime.now(timezone.utc).isoformat()

        try:
            channel_url = raw_url.strip().split()[0].rstrip(".,);]") if raw_url.strip() else ""
            if not channel_url or "youtube.com" not in channel_url.lower():
                self._record_channel_probe(
                    {
                        "channel_url": raw_url.strip()[:2048],
                        "checked_at": checked_at,
                        "discovery_method": discovery_method,
                        "outcome": "skipped_invalid_url",
                        "http_status": None,
                        "reason": "not_youtube_or_empty",
                    }
                )
                return None

            response = await async_get_with_vpn_bypass(self.client, channel_url)
            final_url = str(response.url)

            if response.status_code != 200:
                self._record_channel_probe(
                    {
                        "channel_url": channel_url,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "discovery_method": discovery_method,
                        "outcome": "not_found",
                        "http_status": response.status_code,
                        "reason": "http_non_200",
                    }
                )
                return None

            html = response.text

            # Extract channel statistics from page HTML
            stats = self._extract_channel_stats(
                html,
                final_url=final_url,
                requested_url=channel_url,
            )

            if not stats:
                self._record_channel_probe(
                    {
                        "channel_url": channel_url,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "discovery_method": discovery_method,
                        "outcome": "not_found",
                        "http_status": response.status_code,
                        "reason": "no_channel_stats_in_html",
                    }
                )
                return None

            channel_id = (stats.get("channel_id") or "").strip()
            if not channel_id:
                self._record_channel_probe(
                    {
                        "channel_url": channel_url,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "discovery_method": discovery_method,
                        "outcome": "not_found",
                        "http_status": response.status_code,
                        "reason": "channel_id_not_resolved",
                    }
                )
                return None

            title = stats.get("title", "Unknown") or "Unknown"
            self._record_channel_probe(
                {
                    "channel_url": channel_url,
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                    "discovery_method": discovery_method,
                    "outcome": "found",
                    "http_status": response.status_code,
                    "reason": None,
                    "channel_id": channel_id,
                    "channel_title": title[:500],
                    "video_count": stats.get("video_count", 0),
                }
            )

            return {
                "channel_url": final_url or channel_url,
                "channel_id": channel_id,
                "channel_title": title,
                "video_count": stats.get("video_count", 0),
                "subscriber_count": stats.get("subscriber_count", 0),
                "view_count": stats.get("view_count", 0),
                "latest_upload": stats.get("latest_upload"),
                "discovery_method": discovery_method,
                "discovered_at": datetime.now().isoformat(),
                "confidence": (
                    0.9
                    if discovery_method == "website_scrape"
                    else 0.8  # a video the government's own site embeds (#772)
                    if discovery_method == "website_embed"
                    else 0.1
                    if discovery_method == "pattern_match"
                    else 0.5
                ),
            }

        except VpnRequiredError:
            raise
        except Exception as e:
            msg = str(e)[:500]
            logger.trace(f"YouTube probe failed for {channel_url!r}: {e}")
            self._record_channel_probe(
                {
                    "channel_url": (channel_url or raw_url).strip()[:2048],
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                    "discovery_method": discovery_method,
                    "outcome": "error",
                    "http_status": None,
                    "reason": msg or "exception",
                }
            )
            return None

    def _extract_channel_id_from_url(self, url: str) -> Optional[str]:
        """Extract UC... id from a canonical /channel/<id> URL when present."""
        raw = (url or "").strip()
        if not raw:
            return None
        m = re.search(r'/channel/((?:UC)[A-Za-z0-9_-]{20,})', raw)
        if m:
            return m.group(1)
        return None
    
    def _extract_channel_stats(
        self,
        html: str,
        *,
        final_url: str = "",
        requested_url: str = "",
    ) -> Optional[Dict]:
        """
        Extract channel statistics from YouTube channel page HTML.
        
        YouTube embeds data in JavaScript objects in the page source.
        """
        stats: Dict[str, Any] = {}
        
        try:
            # YouTube frequently embeds escaped JSON with \/ path separators.
            normalized = html.replace('\\/', '/')

            # Prefer canonical/redirect URL when it already contains /channel/UC...
            cid_from_url = self._extract_channel_id_from_url(final_url) or self._extract_channel_id_from_url(requested_url)
            if cid_from_url:
                stats['channel_id'] = cid_from_url

            # Extract channel ID
            match = re.search(r'"channelId"\s*:\s*"((?:UC)[A-Za-z0-9_-]{20,})"', normalized)
            if match:
                stats['channel_id'] = match.group(1)

            # Additional channel-id patterns seen in ytInitialData / metadata payloads
            if 'channel_id' not in stats:
                match = re.search(r'"externalId"\s*:\s*"((?:UC)[A-Za-z0-9_-]{20,})"', normalized)
                if match:
                    stats['channel_id'] = match.group(1)
            if 'channel_id' not in stats:
                match = re.search(r'"browseId"\s*:\s*"((?:UC)[A-Za-z0-9_-]{20,})"', normalized)
                if match:
                    stats['channel_id'] = match.group(1)
            if 'channel_id' not in stats:
                match = re.search(r'https?://www\.youtube\.com/channel/((?:UC)[A-Za-z0-9_-]{20,})', normalized)
                if match:
                    stats['channel_id'] = match.group(1)
            if 'channel_id' not in stats:
                match = re.search(r'feeds/videos\.xml\?channel_id=((?:UC)[A-Za-z0-9_-]{20,})', normalized)
                if match:
                    stats['channel_id'] = match.group(1)
            
            # Extract channel title
            match = re.search(r'"channelMetadataRenderer".*?"title":"([^"]+)"', normalized)
            if match:
                stats['title'] = match.group(1)
            if 'title' not in stats:
                match = re.search(r'<meta\s+property="og:title"\s+content="([^"]+)"', normalized, re.IGNORECASE)
                if match:
                    stats['title'] = match.group(1)
            
            # Extract subscriber count
            # Pattern: "subscriberCountText":{"simpleText":"1.2K subscribers"}
            match = re.search(r'"subscriberCountText".*?"(?:simpleText|text)":"([\d.KMB]+)\s*subscribers?"', normalized)
            if match:
                stats['subscriber_count'] = self._parse_count(match.group(1))
            
            # Extract video count  
            # Pattern: "videosCountText":{"runs":[{"text":"245"},{"text":" videos"}]}
            match = re.search(r'"videosCountText".*?"text":"([\d,]+)"', normalized)
            if match:
                stats['video_count'] = int(match.group(1).replace(',', ''))
            
            # Alternative video count pattern
            if 'video_count' not in stats:
                match = re.search(r'(\d+)\s*videos?', normalized, re.IGNORECASE)
                if match:
                    stats['video_count'] = int(match.group(1))

            # Reject generic placeholder pages that don't resolve a real channel id.
            if not stats.get('channel_id'):
                return None
            
            return stats if stats else None
        
        except Exception as e:
            logger.debug(f"Error extracting stats: {e}")
            return None
    
    def _parse_count(self, count_str: str) -> int:
        """Parse subscriber/view counts like '1.2K', '500K', '1.5M'."""
        count_str = count_str.upper().strip()
        
        multipliers = {'K': 1_000, 'M': 1_000_000, 'B': 1_000_000_000}
        
        for suffix, multiplier in multipliers.items():
            if suffix in count_str:
                number = float(count_str.replace(suffix, ''))
                return int(number * multiplier)
        
        # No suffix = literal number
        try:
            return int(count_str.replace(',', ''))
        except:
            return 0
    
    # Site-search queries, ordered most-specific first.
    _SITE_SEARCH_QUERIES = ("youtube meeting", "youtube")

    _FOLLOWUP_ANCHOR_HINTS = (
        "video archive",
        "meeting video",
        "youtube",
        "watch meeting",
        "commission meeting",
        "live stream",
        "webcast",
        "meeting archive",
        "county commission",
        "meeting calendar",
        "agendas & minutes",
        "agendas and minutes",
    )
    _FOLLOWUP_PATH_HINTS = (
        "/commission",
        "/meetings",
        "/meeting",
        "/video",
        "/agenda",
        "/calendar",
        "/broadcast",
    )

    @staticmethod
    def _youtube_int_env(name: str, default: int) -> int:
        try:
            return max(0, int((os.getenv(name) or str(default)).strip()))
        except ValueError:
            return default

    def _collect_youtube_followup_page_urls(
        self, html: str, *, base_url: str, max_pages: int
    ) -> list[str]:
        """Same-host pages likely to link a commission YouTube channel (e.g. /commission/)."""
        if not html or max_pages <= 0:
            return []

        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            return []

        parsed_base = urlparse(base_url)
        if not parsed_base.scheme or not parsed_base.netloc:
            return []

        scored: list[tuple[int, str]] = []
        seen: set[str] = set()

        for link in soup.find_all("a", href=True):
            href = str(link.get("href") or "").strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            absolute = urljoin(base_url, href)
            parsed = urlparse(absolute)
            if parsed.scheme not in ("http", "https"):
                continue
            if parsed.netloc.lower() != parsed_base.netloc.lower():
                continue
            if self._normalize_youtube_channel_url(absolute):
                continue

            text = " ".join((link.get_text() or "").split()).lower()
            path = (parsed.path or "").lower()
            score = 0
            if any(h in text for h in self._FOLLOWUP_ANCHOR_HINTS):
                score += 10
            if any(h in path for h in self._FOLLOWUP_PATH_HINTS):
                score += 8
            if "commission" in text or "commission" in path:
                score += 6
            if "video" in text or "video" in path:
                score += 4
            if score <= 0:
                continue

            norm = f"{parsed.scheme}://{parsed.netloc}{path}".rstrip("/") or absolute
            if norm in seen:
                continue
            seen.add(norm)
            scored.append((score, absolute))

        scored.sort(key=lambda item: (-item[0], item[1]))
        return [u for _, u in scored[:max_pages]]

    async def _fetch_page_html(self, url: str) -> tuple[Optional[str], str]:
        """httpx (+ VPN bypass), then Playwright when the plain GET fails entirely.

        A ``403`` / ``429`` or a bot-challenge page is reported as ``blocked:<reason>`` and is
        **not** retried through the browser (issue #443): the caller moves on.
        """
        try:
            response = await async_get_town_site(self.client, url)
            blk = _response_block(response)
            if blk:
                logger.info(f"YouTube scrape: {url} is blocked ({blk}); skipping")
                return None, f"{BLOCKED_PREFIX}{blk}"
            if response.status_code == 200 and (response.text or "").strip():
                return response.text, ""
        except VpnRequiredError:
            raise  # never fall back to a browser on the home IP (#488)
        except Exception as exc:
            logger.debug(f"httpx fetch failed for {url}: {exc}")
            if _is_tls_error(exc):
                logger.info(f"YouTube scrape: {url} failed TLS verification; skipping browser fallback")
                return None, "fetch_failed:tls"
            if host_is_dead(url):
                return None, "fetch_failed"  # DNS / connect failed: no browser probe either (#3689)

        html = await self._fetch_search_html_via_playwright(url)
        if html:
            logger.info(f"YouTube scrape: Playwright recovered HTML for {url}")
            return html, ""
        return None, "fetch_failed"

    async def _scrape_website_for_channels(self, url: str) -> List[str]:
        """Scrape a website for YouTube channel links (see ``scrape_website_with_status``)."""
        channels, _ = await self.scrape_website_with_status(url)
        return channels

    async def scrape_website_with_status(self, url: str) -> tuple[List[str], str]:
        """``read_site`` for one caller at a time: also keeps the embedded video ids on ``last_embedded_video_ids``."""
        site = await self.read_site(url)
        self.last_embedded_video_ids = list(site.embedded_video_ids)
        return site.channels, site.status

    async def read_site(self, url: str) -> SiteRead:
        """Read a government website for YouTube links, meeting platform links, and embedded videos (#4586, #5154).

        Safe to run for several sites at once on one instance (the Discover read pool keeps it to one read per host).
        """
        started = time.monotonic()
        embeds: list[str] = []
        meeting_links: list[tuple[str, str]] = []
        channels, status = await self._read_site_links(url, embeds, meeting_links)
        return SiteRead(
            channels=channels,
            status=status,
            embedded_video_ids=embeds,
            meeting_links=meeting_links,
            seconds=time.monotonic() - started,
        )

    @staticmethod
    def extract_meeting_platform_links(html: str, base_url: str) -> list[tuple[str, str]]:
        """Extract ``(platform, canonical_url)`` pairs for known meeting platforms from already-fetched HTML (#5154)."""
        if not html:
            return []
        from scrapers.meeting_pages.find import _detect_vendor_platform

        soup = BeautifulSoup(html, "html.parser")
        out: list[tuple[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for tag in soup.find_all(["a", "iframe"]):
            raw = tag.get("href") if tag.name == "a" else tag.get("src")
            if not raw or not isinstance(raw, str):
                continue
            href = raw.strip()
            if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
                continue
            full = urljoin(base_url, href)
            if not full.startswith(("http://", "https://")):
                continue
            hit = _detect_vendor_platform(full, base_url)
            if hit is not None and hit not in seen:
                seen.add(hit)
                out.append(hit)
        return out

    async def _read_site_links(
        self, url: str, embeds: list[str], meeting_links: list[tuple[str, str]] | None = None
    ) -> tuple[list[str], str]:
        """Scrape a website for YouTube channel links; the embedded video ids go on ``embeds``.

        Returns ``(channels, homepage_error)``. ``homepage_error`` is ``""`` when the
        seed page loaded, else the fetch reason (``fetch_failed``, ``fetch_failed:tls``, ``blocked:<reason>``).
        A caller can then tell "the site links no channel" (page loaded, nothing found)
        from "the site could not be read" (#535).

        Layered fallback:

        1. Extract YouTube links from the seed page HTML (anchors, iframes, embedded URLs).
        2. If none: follow same-host commission/meeting/video pages (e.g. ``/commission/``).
        3. If none: site search via httpx (capped), then Playwright on a few search URLs.
        """
        channels: list[str] = []
        seen: set[str] = set()

        def add_embeds(html: str) -> None:
            # #772: video ids embedded on the pages read, for when no page links a channel
            for vid in self._extract_youtube_video_ids_from_html(html):
                if vid not in embeds:
                    embeds.append(vid)

        def add_meeting_links(html: str, page_url: str) -> None:
            if meeting_links is None:
                return
            for hit in self.extract_meeting_platform_links(html, page_url):
                if hit not in meeting_links:
                    meeting_links.append(hit)

        def add_channels(items: list[str]) -> None:
            for item in items:
                if item and item not in seen:
                    seen.add(item)
                    channels.append(item)

        followup_max = self._youtube_int_env("YOUTUBE_WEBSITE_FOLLOWUP_MAX", 12)
        search_http_max = self._youtube_int_env("YOUTUBE_SITE_SEARCH_HTTP_MAX", 8)
        search_pw_max = self._youtube_int_env("YOUTUBE_SITE_SEARCH_PLAYWRIGHT_MAX", 2)

        homepage_html, home_err = await self._fetch_page_html(url)
        home_status = "" if homepage_html else (home_err or "fetch_failed")
        if homepage_html:
            add_channels(self._extract_youtube_links_from_html(homepage_html, base_url=url))
            add_embeds(homepage_html)
            add_meeting_links(homepage_html, url)
        elif is_blocked_reason(home_err):
            # The host refuses automated access: record it and move on (issue #443).
            return channels, home_status
        else:
            logger.debug(f"Could not load homepage HTML for YouTube scrape: {url}")

        if channels:
            return channels, home_status

        if not homepage_html:
            # Avoid dozens of blind search/Playwright probes when the seed page never loaded.
            search_http_max = min(search_http_max, 3)
            search_pw_max = 0

        if homepage_html and followup_max > 0:
            for follow_url in self._collect_youtube_followup_page_urls(
                homepage_html, base_url=url, max_pages=followup_max
            ):
                page_html, page_err = await self._fetch_page_html(follow_url)
                if is_blocked_reason(page_err):
                    return channels, home_status
                if not page_html:
                    continue
                add_channels(self._extract_youtube_links_from_html(page_html, base_url=follow_url))
                add_embeds(page_html)
                add_meeting_links(page_html, follow_url)
                if channels:
                    logger.info(
                        "YouTube channel(s) from follow-up page {follow} (seed {seed})",
                        follow=follow_url,
                        seed=url,
                    )
                    return channels, home_status

        attempted_search_urls: list[str] = []
        blocked_search_urls: set[str] = set()
        http_attempts = 0

        if not homepage_html:
            # Never guess search URLs on a host whose homepage did not load (#3689).
            return channels, home_status

        guessed_tried = False
        for query in self._SITE_SEARCH_QUERIES:
            discovered_urls = self._discover_site_search_urls(homepage_html, base_url=url, query=query)
            # Guessed URLs are tried at most once per site, for the first query only (#3689).
            guessed_urls = [] if guessed_tried else self._build_site_search_urls(url, query=query)
            guessed_tried = True
            for search_url in (*discovered_urls, *guessed_urls):
                if self._is_search_engine_url(search_url):
                    continue
                if search_url in attempted_search_urls:
                    continue
                if http_attempts >= search_http_max:
                    break
                attempted_search_urls.append(search_url)
                http_attempts += 1
                try:
                    search_resp = await async_get_town_site(self.client, search_url)
                    if _response_block(search_resp):
                        # A 403 or 429 means stop for this host: no more search URLs, no browser (#443, #3689).
                        logger.info("YouTube scrape: {} is blocked; stopping site search on this host", search_url)
                        return channels, home_status
                    elif search_resp.status_code == 200:
                        add_channels(
                            self._extract_youtube_links_from_html(
                                search_resp.text, base_url=search_url
                            )
                        )
                except Exception as exc:
                    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
                        # Stop hammering guessed search URLs on a hanging or unreachable host (#4687).
                        logger.debug(
                            "YouTube scrape: {} transport failure ({}); stopping site search on this host",
                            search_url,
                            type(exc).__name__,
                        )
                        return channels, home_status
                    logger.trace(f"Site search scrape failed for {search_url}: {exc}")
                if channels:
                    return channels, home_status
            if http_attempts >= search_http_max:
                break

        renderable = [
            u for u in attempted_search_urls
            if u not in blocked_search_urls and not self._is_search_engine_url(u)
        ]
        for search_url in renderable[:search_pw_max]:
            html = await self._fetch_search_html_via_playwright(search_url)
            if not html:
                continue
            add_channels(self._extract_youtube_links_from_html(html, base_url=search_url))
            if channels:
                break

        return channels, home_status

    @staticmethod
    def _is_search_engine_url(url: str) -> bool:
        """A search engine page (Google, Bing, ...) is never fetched (#3689)."""
        return is_search_engine_url(url)

    def _build_site_search_urls(self, homepage_url: str, query: str) -> list[str]:
        parsed = urlparse(homepage_url)
        if not parsed.scheme or not parsed.netloc:
            return []

        base = f"{parsed.scheme}://{parsed.netloc}"
        q = quote_plus(query)
        return [
            f"{base}/search?q={q}",
            f"{base}/search?query={q}",
            f"{base}/search-results?q={q}",
            f"{base}/search-results?query={q}",
            f"{base}/?s={q}",
        ]

    # Heuristic markers used to identify a search <form> on a homepage.
    _SEARCH_FORM_HINTS = ("search", "find", "query")
    # Common names/ids for the actual text input within a search form.
    _SEARCH_INPUT_NAMES = ("q", "query", "s", "search", "searchtext", "keywords", "k")

    def _discover_site_search_urls(
        self, html: str, *, base_url: str, query: str
    ) -> list[str]:
        """Find the site's real search endpoint by inspecting homepage forms.

        Returns absolute GET URLs (form action + query string) for every
        plausible search form on the page. Returns an empty list when
        nothing search-like is found.
        """
        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            return []

        urls: list[str] = []
        seen: set[str] = set()

        for form in soup.find_all("form"):
            method = (form.get("method") or "get").strip().lower()
            if method != "get":
                # POST forms can't be replayed via a simple GET; skip.
                continue

            action = str(form.get("action") or "").strip()
            form_blob = " ".join(
                str(form.get(attr) or "") for attr in ("id", "class", "name", "role", "action")
            ).lower()
            if not any(hint in form_blob for hint in self._SEARCH_FORM_HINTS):
                # Form doesn't self-identify as search-related; skip to
                # avoid hitting login/newsletter endpoints with our query.
                if not any(hint in action.lower() for hint in self._SEARCH_FORM_HINTS):
                    continue

            input_name = self._pick_search_input_name(form)
            if not input_name:
                continue

            action_url = urljoin(base_url, action) if action else base_url
            extras = self._collect_hidden_form_params(form, exclude=input_name)
            params = [(input_name, query), *extras]
            qs = "&".join(f"{quote_plus(k)}={quote_plus(v)}" for k, v in params)
            full_url = f"{action_url}?{qs}" if qs else action_url
            if full_url not in seen:
                seen.add(full_url)
                urls.append(full_url)

        return urls

    def _pick_search_input_name(self, form: Any) -> Optional[str]:
        """Return the most likely search-input name within ``form``."""
        text_inputs: list[tuple[int, str]] = []
        for inp in form.find_all("input"):
            itype = (inp.get("type") or "text").strip().lower()
            if itype not in ("text", "search", ""):
                continue
            name = (inp.get("name") or "").strip()
            if not name:
                continue
            # Lower score = better match (we sort ascending).
            lowered = name.lower()
            try:
                priority = self._SEARCH_INPUT_NAMES.index(lowered)
            except ValueError:
                priority = len(self._SEARCH_INPUT_NAMES)
            text_inputs.append((priority, name))

        if not text_inputs:
            return None
        text_inputs.sort(key=lambda item: item[0])
        return text_inputs[0][1]

    def _collect_hidden_form_params(
        self, form: Any, *, exclude: str
    ) -> list[tuple[str, str]]:
        """Return hidden ``<input>`` name/value pairs so we replay the form intact."""
        params: list[tuple[str, str]] = []
        for inp in form.find_all("input"):
            itype = (inp.get("type") or "").strip().lower()
            if itype != "hidden":
                continue
            name = (inp.get("name") or "").strip()
            if not name or name == exclude:
                continue
            value = str(inp.get("value") or "")
            params.append((name, value))
        return params

    async def _fetch_search_html_via_playwright(self, url: str) -> Optional[str]:
        """Render ``url`` with Playwright; return HTML or ``None`` on failure.

        Used as the final tier of site-search fallback when the static
        HTML returned by httpx contained no YouTube channel links — many
        municipal sites (CivicPlus, Granicus) render search results via
        JavaScript so the link list is invisible without a browser.
        """
        if self._is_search_engine_url(url):
            logger.warning("Refusing to fetch a search engine page: {}", url)
            return None
        require_vpn_for_url(url)  # a YouTube page only through the VPN (#488)
        try:
            from scrapers.discovery.meetings_playwright_fetch import (
                fetch_html_via_playwright,
                playwright_fallback_enabled,
            )
        except ImportError:
            return None

        if not playwright_fallback_enabled():
            return None

        user_agent = self.client.headers.get(
            "User-Agent",
            SHARED_USER_AGENT,
        )
        slots = getattr(self, "_playwright_slots", None)
        if slots is None:
            slots = asyncio.Semaphore(max(1, self._youtube_int_env("YOUTUBE_PLAYWRIGHT_CONCURRENCY", 1)))
            self._playwright_slots = slots
        timeout_s = _PLAYWRIGHT_TOTAL_TIMEOUT_S

        async def _load() -> tuple[Optional[str], str, str]:
            # The limit starts once this page has a browser: a page that waits in line is still opened (#5185).
            async with slots:
                return await asyncio.wait_for(
                    fetch_html_via_playwright(url, timeout_ms=20_000, user_agent=user_agent),
                    timeout=timeout_s,
                )

        try:
            html, reason, _final = await _load()
        except TimeoutError:
            logger.warning("Playwright site-search timed out after {:.0f}s for {}", timeout_s, url)
            return None
        except Exception as exc:
            logger.trace(f"Playwright site-search fetch failed for {url}: {exc}")
            return None

        if not html:
            logger.trace(f"Playwright site-search produced no html for {url}: {reason}")
            return None
        return html

    def _extract_youtube_links_from_html(self, html: str, *, base_url: str) -> list[str]:
        channels: list[str] = []
        seen: set[str] = set()

        def _add(candidate: str) -> None:
            normalized = self._normalize_youtube_channel_url(candidate)
            if normalized and normalized not in seen:
                seen.add(normalized)
                channels.append(normalized)

        if not (html or "").strip():
            return channels

        for match in re.finditer(
            r"https?://(?:www\.)?youtube\.com/(?:channel/[A-Za-z0-9_-]+|@[A-Za-z0-9_-]+|user/[A-Za-z0-9_-]+|c/[A-Za-z0-9_-]+)",
            html,
            re.IGNORECASE,
        ):
            _add(match.group(0))

        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            return channels

        for link in soup.find_all("a", href=True):
            href = str(link.get("href") or "").strip()
            _add(urljoin(base_url, href))

        for tag in soup.find_all(["iframe", "embed"]):
            for attr in ("src", "data-src", "href"):
                raw = str(tag.get(attr) or "").strip()
                if raw:
                    _add(urljoin(base_url, raw))

        return channels

    def _extract_youtube_video_ids_from_html(self, html: str) -> list[str]:
        """Video ids in ``/embed/<id>``, ``watch?v=<id>``, ``youtu.be/<id>`` and ``youtube-nocookie.com/embed/<id>``
        links, anchors and iframes alike, without repeats, in page order (#772)."""
        out: list[str] = []
        for m in _VIDEO_ID_RE.finditer(html or ""):
            if m.group(1) not in out:
                out.append(m.group(1))
        return out

    async def _channel_from_video_id(self, video_id: str) -> str | None:
        """The channel that uploaded ``video_id``: YouTube oEmbed's ``author_url``, normalized; ``None`` when oEmbed
        has no answer (a private, removed or non-embeddable video, or any refusal). Through the VPN guard (#488)."""
        watch = f"https://www.youtube.com/watch?v={video_id}"
        url = f"{YOUTUBE_OEMBED_URL}?url={quote_plus(watch)}&format=json"
        require_vpn_for_url(url)
        try:
            response = await async_get_with_vpn_bypass(self.client, url)
        except VpnRequiredError:
            raise
        except Exception as exc:  # noqa: BLE001 - one video's lookup must not stop discovery
            logger.debug("oEmbed failed for {}: {}", video_id, exc)
            return None
        if response.status_code != 200:
            logger.debug("oEmbed HTTP {} for {}", response.status_code, video_id)
            return None
        try:
            author_url = str((response.json() or {}).get("author_url") or "")
        except ValueError:
            return None
        return self._normalize_youtube_channel_url(author_url)

    async def _channels_from_embeds(
        self,
        *,
        jurisdiction_name: str,
        jurisdiction_type: str,
        state_code: str,
        tested_urls: set[str],
        video_ids: list[str] | None = None,
    ) -> list[dict]:
        """Channels of up to ``YOUTUBE_EMBED_RESOLVE_MAX`` (default 3, ``0`` off) videos the site embeds (``video_ids``, or
        the last site ``scrape_website_with_status`` read),
        each with ``discovery_method`` ``website_embed`` (#772). A channel whose title names another government (a news
        station's video on a county page) is left out (#514, #515)."""
        limit = self._youtube_int_env("YOUTUBE_EMBED_RESOLVE_MAX", 3)
        found: list[dict] = []
        ids = self.last_embedded_video_ids if video_ids is None else video_ids
        for vid in ids[:limit]:
            url = await self._channel_from_video_id(vid)
            if not url or url in tested_urls:
                continue
            tested_urls.add(url)
            info = await self._check_channel_exists(url, "website_embed")
            if not info:
                continue
            other_gov = title_names_other_government(
                str(info.get("channel_title") or ""),
                jurisdiction_name=jurisdiction_name,
                jurisdiction_type=jurisdiction_type,
                state_code=state_code,
                channel_url=url,
            )
            if other_gov:
                self._record_channel_probe(
                    {
                        "channel_url": url,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "discovery_method": "website_embed",
                        "outcome": "rejected_other_government",
                        "http_status": None,
                        "reason": other_gov,
                        "channel_id": info.get("channel_id"),
                        "channel_title": str(info.get("channel_title") or "")[:500],
                    }
                )
                logger.info("✗ Embedded video's channel names another government ({}): {}", other_gov, url)
                continue
            info["embedded_video_id"] = vid
            found.append(info)
        return found

    def _normalize_youtube_channel_url(self, url: str) -> Optional[str]:
        candidate = (url or "").strip()
        if not candidate:
            return None

        match = re.search(
            r"(?:https?://)?(?:www\.)?youtube\.com/("
            r"@[A-Za-z0-9_-]+|"
            r"channel/[A-Za-z0-9_-]+|"
            r"user/[A-Za-z0-9_-]+|"
            r"c/[A-Za-z0-9_-]+)",
            candidate,
            re.IGNORECASE,
        )
        if not match:
            return None

        return f"https://www.youtube.com/{match.group(1)}"
    
    async def _youtube_api_get(self, endpoint: str, params: Dict[str, Any], what: str) -> Optional[Dict[str, Any]]:
        """GET a YouTube Data API endpoint with the key pool (#3563).

        On ``quotaExceeded`` the key is set aside for the day and the call is retried on the next key. When every key
        is out, the call is logged as SKIPPED and ``None`` is returned, never an empty result.
        """
        url = f"{YOUTUBE_API_BASE}/{endpoint}"
        is_search = endpoint == "search"

        def pick() -> str | None:
            return self.key_pool.current_for_search() if is_search else self.key_pool.current()

        if is_search and self.api_search_stopped:
            if pick() is None:
                self.api_calls_skipped += 1  # quiet skip: the one loud line was already logged
                return None
            self.api_search_stopped = False  # a key is back (midnight Pacific reset)
            logger.info("YouTube API search resumes: a key can search again")
        waited_on: set[str] = set()
        while True:
            key = pick()
            if not key:
                self.api_calls_skipped += 1
                if is_search:
                    if self.key_pool.current() is None:  # every key is out of quota altogether: the loud line
                        self.key_pool.note_skipped(what)
                    self._stop_api_search(f"every key is out of searches or quota ({what})")
                else:
                    self.key_pool.note_skipped(what)
                return None
            response = await async_get_with_vpn_bypass(self.client, url, params={**params, "key": key})
            try:
                data = response.json()
            except Exception:  # noqa: BLE001 - an HTML error page: report it, don't parse it
                data = None
            if is_search and getattr(response, "status_code", None) == 429 and not is_quota_error(data):
                # search.list has its own allowance: it never sets the whole key aside (#3689).
                if _is_search_per_day_limit(data):
                    self.key_pool.mark_search_exhausted(key, reason="Search Queries per day")
                    continue
                name = self.key_pool.label(key)
                wait = retry_after_seconds(response, 0)
                if wait > _API_429_MAX_WAIT_SECONDS or name in waited_on:
                    # Asked to wait longer than we will, or limited again after one wait: next key.
                    until = datetime.now(UTC) + timedelta(seconds=max(wait, 60.0))
                    self.key_pool.mark_search_exhausted(key, until=until, reason="rate limited")
                    continue
                waited_on.add(name)
                await asyncio.sleep(wait)
                continue
            if is_quota_error(data) or (data is None and is_quota_error(response)):
                self.key_pool.mark_exhausted(key, f"{endpoint} for {what}")
                continue
            if not isinstance(data, dict):
                self.api_calls_skipped += 1  # a failed call is never "searched, found nothing"
                logger.error(
                    "YouTube API {} for {} answered HTTP {} with no JSON",
                    endpoint, what, getattr(response, "status_code", "?"),
                )
                return None
            if data.get("error"):
                self.api_calls_skipped += 1
                logger.error(
                    "YouTube API {} failed on {} for {}: {}",
                    endpoint, self.key_pool.label(key), what, api_error_summary(data),
                )
                return None
            return data

    def searches_spent(self) -> bool:
        """True when no search can run now: Google, VidNavigator (#4887) and yt-dlp (#5197) are all unavailable."""
        google_spent = bool(self.api_key and self.key_pool.has_keys and self.key_pool.current_for_search() is None)
        return google_spent and not self._vidnav_can_search() and not self._ytdlp_can_search()

    def _vidnav_can_search(self) -> bool:
        return self.vidnav is not None and self.vidnav.can_search()

    def _ytdlp_can_search(self) -> bool:
        return self.ytdlp_search is not None and self.ytdlp_search.can_search()

    async def _search_ytdlp(self, name: str, state_code: str, *, is_county: bool) -> list[dict]:
        """Fallback channel search through ``yt-dlp`` ``ytsearch:`` when Google and VidNavigator cannot search (#5197)."""
        query = meeting_query(name, state_code, is_county=is_county)
        videos = await self.ytdlp_search.search_videos(query) if self.ytdlp_search is not None else None
        if videos is None:
            return []
        self.ytdlp_searches_finished += 1
        grouped = channels_from_videos(videos)
        logger.info("yt-dlp search {!r}: {} video(s), {} channel(s)", query, len(videos), len(grouped))
        channels: list[dict] = []
        for hit in grouped:
            channels.append({
                **hit,
                "channel_description": "",
                "video_count": 0,
                "subscriber_count": 0,
                "view_count": 0,
                "discovery_method": "ytdlp_search",
                "confidence": 0.75,
                "ytdlp_query": query,
            })
        return channels

    async def _search_vidnavigator(self, name: str, state_code: str, *, is_county: bool) -> list[dict]:
        """Channels behind a place's meeting videos on YouTube, found through VidNavigator (#4887).

        Statistics and the description (which the acceptance gate reads for the website) come from one
        ``channels.list`` call (1 unit) when a key can answer; without one the candidate keeps its title only.
        A failed or capped search returns ``[]`` and is logged by the client; it never counts as a finished search.
        """
        query = meeting_query(name, state_code, is_county=is_county)
        videos = await self.vidnav.search_videos(query) if self.vidnav is not None else None
        if videos is None:
            return []
        self.vidnav_searches_finished += 1
        grouped = channels_from_videos(videos)
        logger.info("VidNavigator search {!r}: {} video(s), {} channel(s)", query, len(videos), len(grouped))
        stats_by_id: dict[str, dict[str, Any]] = {}
        if grouped and self.key_pool.has_keys:
            stats_by_id = await self._channel_stats([c["channel_id"] for c in grouped], f"VidNavigator hits for {query}")
        channels: list[dict] = []
        for hit in grouped:
            item = stats_by_id.get(hit["channel_id"]) or {}
            stats = item.get("statistics") or {}
            snippet = item.get("snippet") or {}
            channels.append({
                **hit,
                "channel_title": snippet.get("title") or hit["channel_title"],
                "channel_description": snippet.get("description") or "",
                "video_count": int(stats.get("videoCount", 0) or 0),
                "subscriber_count": int(stats.get("subscriberCount", 0) or 0),
                "view_count": int(stats.get("viewCount", 0) or 0),
                "discovery_method": "vidnavigator_search",
                "confidence": 0.85,
                "vidnavigator_query": query,
            })
        return channels

    def _stop_api_search(self, reason: str) -> None:
        """Skip YouTube API searches until a key comes back; the warning is logged once per stop (#3689)."""
        if self.api_search_stopped:
            return
        self.api_search_stopped = True
        reset = self.key_pool.search_reset_time() or self.key_pool.reset_time()
        logger.warning(
            "YouTube API search stopped until {}: {}",
            reset.isoformat(timespec="minutes") if reset else "a key is back",
            reason,
        )

    async def _channel_stats(self, channel_ids: List[str], what: str) -> Dict[str, Dict[str, Any]]:
        """``channels.list`` for up to 50 ids in one call (1 unit), keyed by channel id."""
        out: Dict[str, Dict[str, Any]] = {}
        ids = [c for c in dict.fromkeys(channel_ids) if c]
        for i in range(0, len(ids), 50):
            data = await self._youtube_api_get(
                "channels",
                {"part": "statistics,snippet", "id": ",".join(ids[i:i + 50]), "maxResults": 50},
                what,
            )
            for item in (data or {}).get("items") or []:
                if item.get("id"):
                    out[item["id"]] = item
        return out

    async def _search_youtube_api(
        self,
        city_name: str,
        state_code: str
    ) -> List[Dict]:
        """
        Search YouTube API for channels matching city name (``search.list``, 100 units).

        Requires YouTube Data API v3 key. Statistics for every hit come from one ``channels.list`` call.
        """
        if not self.key_pool.has_keys:
            return []

        channels = []
        what = f"name search {city_name}, {state_code}"
        try:
            data = await self._youtube_api_get(
                "search",
                {
                    "part": "snippet",
                    "q": f"{city_name} {state_code} government",
                    "type": "channel",
                    "maxResults": 10,
                },
                what,
            )
            hits = [
                (item.get("id", {}).get("channelId"), item.get("snippet", {}).get("title", ""))
                for item in (data or {}).get("items") or []
            ]
            hits = [(cid, title) for cid, title in hits if cid]
            stats_by_id = await self._channel_stats([cid for cid, _ in hits], what) if hits else {}
            for channel_id, title in hits:
                item = stats_by_id.get(channel_id)
                if not item:
                    continue
                stats = item.get("statistics") or {}
                channels.append({
                    "channel_url": f"https://www.youtube.com/channel/{channel_id}",
                    "channel_id": channel_id,
                    "channel_title": title,
                    "video_count": int(stats.get("videoCount", 0) or 0),
                    "subscriber_count": int(stats.get("subscriberCount", 0) or 0),
                    "view_count": int(stats.get("viewCount", 0) or 0),
                    "discovery_method": "youtube_api",
                    "confidence": 0.95,
                    "channel_description": (item.get("snippet") or {}).get("description") or "",
                })

        except VpnRequiredError:
            raise
        except Exception as e:
            self.api_calls_skipped += 1  # a failed search is not "searched, found nothing"
            logger.warning(f"YouTube API search failed: {e}")

        return channels

    async def _search_youtube_by_domain(self, homepage_url: str) -> List[Dict]:
        """
        Search YouTube Data API for channels whose title/description mentions the
        jurisdiction's bare host (e.g. ``cambridgema.gov``, ``co.adams.wa.us``).

        Rationale: domains are unique; name-token searches collide ("Adams" returns
        "John Adams", "Mass B TV", etc.). A channel that puts the jurisdiction's
        website in its About text is overwhelmingly that jurisdiction's channel.

        Returns channel dicts with ``discovery_method='domain_search'`` and
        ``confidence=0.98`` when the queried host appears in the channel description,
        else ``confidence=0.85``.
        """
        if not self.key_pool.has_keys or not homepage_url:
            return []

        host = (urlparse(homepage_url).netloc or "").lower()
        host = re.sub(r"^www\.", "", host)
        if not host or "." not in host:
            return []

        channels: List[Dict[str, Any]] = []
        what = f"domain search {host}"
        try:
            search_data = await self._youtube_api_get(
                "search",
                {"part": "snippet", "q": host, "type": "channel", "maxResults": 10},
                what,
            )
            hits = [
                (item.get("id", {}).get("channelId"), item.get("snippet", {}).get("title", ""))
                for item in (search_data or {}).get("items") or []
            ]
            hits = [(cid, title) for cid, title in hits if cid]
            # Full statistics + description in one call, so we can confirm the back-link.
            stats_by_id = await self._channel_stats([cid for cid, _ in hits], what) if hits else {}
            for cid, title in hits:
                item = stats_by_id.get(cid)
                if not item:
                    continue
                stats = item.get("statistics", {})
                snippet = item.get("snippet", {})
                full_description = (snippet.get("description") or "").lower()

                domain_in_description = host in full_description
                channels.append({
                    "channel_url": f"https://www.youtube.com/channel/{cid}",
                    "channel_id": cid,
                    "channel_title": title,
                    "video_count": int(stats.get("videoCount", 0) or 0),
                    "subscriber_count": int(stats.get("subscriberCount", 0) or 0),
                    "view_count": int(stats.get("viewCount", 0) or 0),
                    "discovery_method": "domain_search",
                    "confidence": 0.98 if domain_in_description else 0.85,
                    "domain_search_host": host,
                    "domain_in_description": domain_in_description,
                    "channel_description": snippet.get("description") or "",
                })
        except VpnRequiredError:
            raise
        except Exception as e:
            self.api_calls_skipped += 1
            logger.warning(f"YouTube domain search failed for {host}: {e}")

        return channels

    async def close(self):
        """Close HTTP clients."""
        if self.vidnav is not None:
            await self.vidnav.close()
        await self.client.aclose()
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        await self.close()


# Example usage
@exit_if_vpn_off
async def main():
    """Example: Discover all Tuscaloosa YouTube channels."""
    
    # Initialize (with or without API key)
    async with YouTubeChannelDiscovery() as discovery:
        
        channels = await discovery.discover_channels(
            city_name="Tuscaloosa",
            state_code="AL",
            county_name="Tuscaloosa County",
            homepage_url="https://www.tuscaloosa.com"
        )
        
        print(f"\n{'='*70}")
        print(f"FOUND {len(channels)} YOUTUBE CHANNELS")
        print(f"{'='*70}\n")
        
        for i, channel in enumerate(channels, 1):
            print(f"{i}. {channel['channel_url']}")
            print(f"   Title: {channel['channel_title']}")
            print(f"   Videos: {channel['video_count']:,}")
            print(f"   Subscribers: {channel.get('subscriber_count', 0):,}")
            print(f"   Method: {channel['discovery_method']}")
            print()


if __name__ == "__main__":
    asyncio.run(main())
