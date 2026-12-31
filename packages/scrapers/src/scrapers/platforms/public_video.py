"""Read a government's public Vimeo archive.

A city that posts its meetings on Vimeo is read like a government YouTube channel
(``AGENTS.md``). Vimeo serves a public JSON list for a user, a showcase, and a
channel, and one record for a video. We keep the title, the date, and the watch
URL. Portraits, play counts, and descriptions are not stored. A 403 or 429 stops
that account. An event page does not publish a video list, so it is recorded as
empty and left alone. A single clip whose public JSON answers HTTP 404 is empty
too: the clip is not public. The same URL for a clip a user list just returned
answers 200, so the path itself is fine (#3237).

Vimeo's player lists a video's caption tracks. An English one is kept with the meeting, timed
words and all (#5919), so the recording needs no transcription. The video itself is never read.
"""

from __future__ import annotations

import json
import re
from collections.abc import Collection
from datetime import date, datetime
from typing import Any, Optional
from urllib.parse import urljoin, urlsplit

from loguru import logger

from scrapers.platforms.dates import all_dates
from scrapers.platforms.granicus import parse_captions
from scrapers.platforms.http import Blocked, PlatformFetchError, PoliteClient, RobotsDisallowed
from scrapers.platforms.model import MeetingCaption, PlatformMeeting, PortalResult

READABLE = frozenset({"vimeo"})

_SKIP = frozenset({
    "join", "upgrade", "features", "log_in", "login", "watch", "about", "blog", "help",
    # https://vimeo.com/user (no id) is Vimeo's account page, not an archive. The 11 Dec
    # crawl requested /api/v2/user/videos.json for it and got HTTP 404 (#3237).
    "user",
})
_SLUG = re.compile(r"^[A-Za-z0-9_-]+$")
_MAX_PAGES = 8
_PAGE_SIZE = 20
_TITLE_DATE_DAYS = 31
_MAX_CAPTIONS = 50  # newest first; two requests each
# "2026 Dec 2 - ...", "2026 - December 14 - ...": rewritten month first, the order dates.py reads.
_YEAR_FIRST = re.compile(r"(?<!\d)(20\d{2})[\s-]+([A-Za-z]{3,9})\.?\s+(\d{1,2})(?!\d)")


def vimeo_key(url: str) -> Optional[str]:
    """Portal key for a surveyed Vimeo URL, or None when it is not an archive.

    ``lakelandgov``, ``showcase/9027603``, ``channels/name``, ``event/1115276``,
    or a video id. A template fragment such as ``${`` is not a portal.
    """
    host = (urlsplit(url if "//" in url else "https://" + url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if host == "player.vimeo.com":
        segs = [s for s in urlsplit(url).path.split("/") if s]
        return segs[1] if len(segs) > 1 and segs[0] == "video" and segs[1].isdigit() else None
    if host != "vimeo.com":
        return None
    segs = [s for s in urlsplit(url if "//" in url else "https://" + url).path.split("/") if s]
    if not segs or segs[0] in _SKIP or not _SLUG.match(segs[0]):
        return None
    if segs[0] in ("showcase", "album") and len(segs) > 1 and segs[1].isdigit():
        return f"showcase/{segs[1]}"
    if segs[0] == "channels" and len(segs) > 1 and _SLUG.match(segs[1]):
        return f"channels/{segs[1]}"
    if segs[0] == "event" and len(segs) > 1 and segs[1].isdigit():
        return f"event/{segs[1]}"
    if segs[0].isdigit():
        return segs[0]
    return segs[0]


def _api_url(key: str, page: int) -> Optional[str]:
    """Public simple-API URL for this key. An event page has no video list."""
    if key.startswith("event/"):
        return None
    if key.startswith("showcase/"):
        base = f"https://vimeo.com/api/v2/album/{key.split('/', 1)[1]}/videos.json"
        return f"{base}?page={page}"
    if key.startswith("channels/"):
        base = f"https://vimeo.com/api/v2/channel/{key.split('/', 1)[1]}/videos.json"
        return f"{base}?page={page}"
    if key.isdigit():
        return f"https://vimeo.com/api/v2/video/{key}.json"
    return f"https://vimeo.com/api/v2/{key}/videos.json?page={page}"


def _upload_date(value: Any) -> Optional[date]:
    if not isinstance(value, str) or len(value) < 10:
        return None
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _meeting_date(title: Any, uploaded: Optional[date]) -> Optional[date]:
    """The one date in the title when it is near the upload, else the upload date.

    Chicago makes its Vimeo entry before the meeting: "2026 Dec 2 - Special City Council
    Meeting" has an upload date of 2026-12-01. A title with two dates, or one far from the
    upload (an old meeting re-posted, or a typo), keeps the upload date.
    """
    found = all_dates(_YEAR_FIRST.sub(r"\2 \3, \1", title)) if isinstance(title, str) else set()
    if len(found) == 1:
        named = next(iter(found))
        if uploaded is None or abs((named - uploaded).days) <= _TITLE_DATE_DAYS:
            return named
    return uploaded


def meetings_from_vimeo(
    videos: list[dict[str, Any]],
    *,
    portal: str,
    since: Optional[date] = None,
    jurisdiction_id: Optional[str] = None,
    state_code: Optional[str] = None,
) -> list[PlatformMeeting]:
    """One meeting per video on or after ``since``. Undated videos are kept."""
    meetings: list[PlatformMeeting] = []
    seen: set[str] = set()
    for video in videos:
        vid = video.get("id")
        if vid is None:
            continue
        clip = str(vid)
        if clip in seen:
            continue
        uploaded = _upload_date(video.get("upload_date"))
        if since and uploaded and uploaded < since:
            continue
        seen.add(clip)
        watch = video.get("url") if isinstance(video.get("url"), str) else None
        meetings.append(
            PlatformMeeting(
                platform="vimeo",
                meeting_uid=f"vimeo:{clip}",
                portal=portal,
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                title=video.get("title") if isinstance(video.get("title"), str) else None,
                meeting_date=_meeting_date(video.get("title"), uploaded),
                video_url=watch or f"https://vimeo.com/{clip}",
                video_url_source="vimeo_api",
                video_clip_id=clip,
                detail_url=watch or f"https://vimeo.com/{clip}",
                has_video=True,
                raw={"id": clip, "upload_date": video.get("upload_date"), "embed_privacy": video.get("embed_privacy")},
            )
        )
    return meetings


def caption_track(config: Any) -> Optional[tuple[str, bool]]:
    """The English caption track in a player's config, as ``(address, is it automatic)``, or None.

    One a person made comes before Vimeo's automatic one.
    """
    request = config.get("request") if isinstance(config, dict) else None
    tracks = request.get("text_tracks") if isinstance(request, dict) else None
    english = [
        t for t in tracks or []
        if isinstance(t, dict) and isinstance(t.get("url"), str) and str(t.get("lang") or "").lower().split("-")[0] == "en"
    ]
    if not english:
        return None
    auto, first = min(
        ("autogen" in str(t["lang"]).lower() or t.get("provenance") == "ai_generated", i) for i, t in enumerate(english)
    )
    return urljoin("https://player.vimeo.com/", english[first]["url"]), auto


async def fetch_caption(http: PoliteClient, clip: str) -> Optional[MeetingCaption]:
    """A video's English captions. None when it has none; a block or an error is the caller's to handle."""
    player = await http.get(f"https://player.vimeo.com/video/{clip}/config", allow_status=(404,))
    if player.status_code == 404:
        return None
    try:
        found = caption_track(json.loads(player.text))
    except ValueError:
        return None
    if not found:
        return None
    track, is_auto = found
    cues = parse_captions((await http.get(track)).text)
    if not cues:
        return None
    return MeetingCaption(
        caption_source="vimeo_vtt_auto" if is_auto else "vimeo_vtt",
        caption_url=track.split("?")[0],  # the rest is a signature that expires
        caption_format="vtt",
        raw_text=" ".join(c.text for c in cues),
        cues=cues,
    )


async def add_captions(
    http: PoliteClient, result: PortalResult, *, held: Collection[str] = (), limit: int = _MAX_CAPTIONS
) -> int:
    """Fetch the captions of a portal's newest videos whose words we don't hold; returns how many were found.

    Run after every Vimeo list is read, because a 403 or 429 here stops the host for the rest of the run. ``held`` is the
    ``meeting_uid`` of each meeting that has its words already.
    """
    # The player answers 403 for a video whose owner limits where it plays. So we never ask for one.
    wanted = [
        m for m in result.meetings
        if m.video_clip_id and m.meeting_uid not in held and m.raw.get("embed_privacy") in (None, "anywhere")
    ]
    found = 0
    for m in sorted(wanted, key=lambda x: x.meeting_date or date.min, reverse=True)[:limit]:
        try:
            m.caption = await fetch_caption(http, m.video_clip_id)
        except (Blocked, RobotsDisallowed) as exc:
            logger.warning("vimeo {}: captions stopped at {}: {}", result.portal, m.video_clip_id, exc.status)
            break
        except PlatformFetchError as exc:  # one bad video; the next run asks again
            logger.warning("vimeo {}: no captions for {}: {}", result.portal, m.video_clip_id, exc)
            continue
        found += m.caption is not None
    return found


async def read_portal(
    http: PoliteClient,
    *,
    url: str,
    since: Optional[date] = None,
    jurisdiction_id: Optional[str] = None,
    state_code: Optional[str] = None,
    found_via: str = "survey",
    data_center: bool = False,
) -> PortalResult:
    """Read one surveyed Vimeo user, showcase, channel, or video."""
    key = vimeo_key(url) or ""
    result = PortalResult(
        platform="vimeo",
        portal=key or url,
        portal_url=f"https://vimeo.com/{key}" if key else url,
        jurisdiction_id=jurisdiction_id,
        state_code=state_code,
        found_via=found_via,
        data_center=data_center,
    )
    if not key:
        result.status, result.detail = "empty", "not a Vimeo archive"
        return result
    if key.startswith("event/"):
        result.status, result.detail = "empty", "Vimeo event pages do not publish a video list"
        return result
    videos: list[dict[str, Any]] = []
    stopped: Optional[PlatformFetchError] = None
    try:
        for page in range(1, _MAX_PAGES + 1):
            api = _api_url(key, page)
            if not api:
                break
            # A lone clip id uses /api/v2/video/<id>.json. HTTP 404 means that clip is
            # not public; it is not a broken reader, and it must not stop vimeo.com (#3237).
            allow = (404,) if key.isdigit() else ()
            resp = await http.get(api, allow_status=allow)
            if resp.status_code == 404:
                result.status, result.detail = "empty", "video is not public"
                return result
            try:
                payload = json.loads(resp.text)
            except ValueError as exc:
                raise PlatformFetchError(f"{api}: not JSON") from exc
            if not isinstance(payload, list):
                raise PlatformFetchError(f"{api}: expected a list")
            videos.extend(item for item in payload if isinstance(item, dict))
            if key.isdigit() or len(payload) < _PAGE_SIZE:
                break
            dated = [_upload_date(item.get("upload_date")) for item in payload if isinstance(item, dict)]
            dated = [d for d in dated if d]
            if since and dated and min(dated) < since:
                break
    except (RobotsDisallowed, PlatformFetchError) as exc:
        # A 403 or 429 stops the account. Pages already read are kept.
        if not videos:
            result.status, result.detail = exc.status, str(exc)[:500]
            return result
        stopped = exc
    result.meetings = meetings_from_vimeo(
        videos, portal=key, since=since, jurisdiction_id=jurisdiction_id, state_code=state_code,
    )
    result.status = "ok" if result.meetings else "empty"
    result.detail = f"{len(result.meetings)} meetings"
    if stopped is not None:
        result.detail = f"{result.detail}; stopped after {stopped.status}"
    logger.info("vimeo {}: {} meetings since {}", key, len(result.meetings), since)
    return result
