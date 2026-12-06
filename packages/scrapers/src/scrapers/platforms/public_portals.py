"""Read the other public meeting vendors the survey already found.

These hosts publish a government's own agendas, minutes and video (``AGENTS.md``).
Each reader uses only the public list that vendor serves, identified as
``open-navigator``. A 403 or 429 stops that portal.

- CivicClerk: ``{tenant}.api.civicclerk.com/v1/Events``
- CivicPlus Agenda Center: ``/AgendaCenter/ViewFile/Agenda/_MMDDYYYY-<id>``
- eScribe: ``/Meeting.aspx?Id=`` and ``/VideoStream.aspx``
- Swagit: ``/videos/<id>`` on the view pages linked from the portal
- CivicWeb, IQM2, PrimeGov, NovusAGENDA, Cablecast, Municode: the surveyed page,
  keeping links whose path is a meeting, agenda, minutes or video
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime
from typing import Any, Optional
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

from bs4 import BeautifulSoup
from loguru import logger

from scrapers.platforms.granicus import parse_date
from scrapers.platforms.http import PlatformFetchError, PoliteClient, RobotsDisallowed
from scrapers.platforms.model import PlatformMeeting, PortalResult

# Platforms this module can read. YouTube, Legistar, Granicus and SuiteOne have their own readers.
READABLE = frozenset({
    "civicclerk",
    "civicplus_agenda_center",
    "escribe",
    "swagit",
    "civicweb",
    "iqm2",
    "primegov",
    "novusagenda",
    "cablecast",
    "municode_meetings",
})

_MEETING_HREF = re.compile(
    r"agenda|minutes|meeting|video|player|viewfile|calendar|event",
    re.I,
)
_AGENDA_FILE = re.compile(
    r"/AgendaCenter/ViewFile/(Agenda|Minutes)/_(\d{8})-(\d+)",
    re.I,
)
_SWAGIT_VIDEO = re.compile(r"/videos/(\d+)(?:/(agenda|download))?/?$", re.I)
_SWAGIT_VIEW = re.compile(r"/views/\d+/", re.I)
_ESCRIBE_MEETING = re.compile(r"Meeting\.aspx", re.I)
_ESCRIBE_VIDEO = re.compile(r"VideoStream\.aspx", re.I)


def _host(url: str) -> str:
    return (urlsplit(url if "//" in url else "https://" + url).hostname or "").lower()


def _abs(url: str, base: str) -> str:
    if url.startswith("//"):
        return "https:" + url
    return urljoin(base, url)


def civicclerk_tenant(url_or_host: str) -> Optional[str]:
    host = _host(url_or_host)
    if not host.endswith(".civicclerk.com"):
        return None
    tenant = host.split(".")[0]
    return None if tenant in {"www", "api", "portal"} else tenant


def meetings_from_civicclerk(
    events: list[dict[str, Any]],
    *,
    tenant: str,
    since: Optional[date] = None,
    jurisdiction_id: Optional[str] = None,
    state_code: Optional[str] = None,
) -> list[PlatformMeeting]:
    """One meeting per CivicClerk event that is still published."""
    portal = f"{tenant}.portal.civicclerk.com"
    meetings: list[PlatformMeeting] = []
    for event in events:
        if event.get("isDeleted"):
            continue
        when = _civicclerk_date(event.get("startDateTime") or event.get("eventDate"))
        if since and when and when < since:
            continue
        event_id = event.get("id")
        if event_id is None:
            continue
        youtube = (event.get("youtubeVideoId") or "").strip()
        external = (event.get("externalMediaUrl") or "").strip()
        video_url = f"https://www.youtube.com/watch?v={youtube}" if youtube else (external or None)
        if video_url and not video_url.startswith("http"):
            video_url = None
        loc = event.get("eventLocation") or {}
        location = ", ".join(
            part for part in (
                (loc.get("address2") or "").strip(),
                (loc.get("address1") or "").strip(),
                (loc.get("city") or "").strip(),
                (loc.get("state") or "").strip(),
            ) if part
        ) or None
        meetings.append(
            PlatformMeeting(
                platform="civicclerk",
                meeting_uid=f"{portal}:{event_id}",
                portal=portal,
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                body_name=(event.get("eventCategoryName") or event.get("meetingTypeName") or None),
                title=(event.get("eventName") or None),
                meeting_date=when,
                location=location,
                video_url=video_url,
                video_url_source="civicclerk" if video_url else None,
                detail_url=f"https://{portal}/event/{event_id}",
                has_video=bool(event.get("hasMedia") or video_url),
                raw={"id": event_id, "hasAgenda": bool(event.get("hasAgenda"))},
            )
        )
    return meetings


def _civicclerk_date(value: Any) -> Optional[date]:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        return parse_date(value)


def meetings_from_agenda_center(
    html: str,
    base: str,
    *,
    since: Optional[date] = None,
    jurisdiction_id: Optional[str] = None,
    state_code: Optional[str] = None,
) -> list[PlatformMeeting]:
    """Agenda and minutes files CivicPlus lists as ``ViewFile`` links. The date is in the file name."""
    host = _host(base)
    by_id: dict[str, PlatformMeeting] = {}
    for href in re.findall(r"""href=["']([^"']+)["']""", html, re.I):
        match = _AGENDA_FILE.search(href)
        if not match:
            continue
        kind, stamp, file_id = match.group(1).lower(), match.group(2), match.group(3)
        try:
            meeting_date = datetime.strptime(stamp, "%m%d%Y").date()
        except ValueError:
            meeting_date = None
        if since and meeting_date and meeting_date < since:
            continue
        url = _abs(href, base)
        meeting = by_id.get(file_id)
        if meeting is None:
            meeting = PlatformMeeting(
                platform="civicplus_agenda_center",
                meeting_uid=f"{host}:{file_id}",
                portal=host,
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                meeting_date=meeting_date,
                detail_url=url,
            )
            by_id[file_id] = meeting
        if kind == "minutes":
            meeting.minutes_url = url
        else:
            meeting.agenda_url = url
            meeting.detail_url = url
    return list(by_id.values())


def meetings_from_escribe(
    html: str,
    base: str,
    *,
    jurisdiction_id: Optional[str] = None,
    state_code: Optional[str] = None,
) -> list[PlatformMeeting]:
    """Published eScribe meetings. The listing rarely includes a date; the meeting page is the record."""
    host = _host(base)
    soup = BeautifulSoup(html, "html.parser")
    by_id: dict[str, PlatformMeeting] = {}
    for tag in soup.find_all("a", href=True):
        href = tag["href"]
        if not (_ESCRIBE_MEETING.search(href) or _ESCRIBE_VIDEO.search(href)):
            continue
        url = _abs(href, base)
        query = parse_qs(urlsplit(url).query)
        meeting_id = (query.get("Id") or query.get("MeetingId") or [None])[0]
        if not meeting_id:
            continue
        title = " ".join(tag.get_text(" ").split()) or None
        meeting = by_id.get(meeting_id)
        if meeting is None:
            meeting = PlatformMeeting(
                platform="escribe",
                meeting_uid=f"{host}:{meeting_id}",
                portal=host,
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                title=title,
                meeting_date=parse_date(title) if title else None,
                detail_url=url,
            )
            by_id[meeting_id] = meeting
        if _ESCRIBE_VIDEO.search(href):
            meeting.video_url = url
            meeting.video_url_source = "escribe"
            meeting.has_video = True
        else:
            meeting.detail_url = url
            if title and not meeting.title:
                meeting.title = title
    return list(by_id.values())


def swagit_view_paths(html: str) -> list[str]:
    """Category pages linked from a Swagit home view (``/views/<id>/<slug>``)."""
    found: list[str] = []
    for href in re.findall(r"""href=["']([^"']+)["']""", html, re.I):
        path = urlsplit(href).path
        if _SWAGIT_VIEW.search(path) and "page=" not in href and path not in found:
            found.append(path if path.startswith("/") else "/" + path)
    return found


def _parse_swagit_date(value: Any) -> Optional[date]:
    if not value or not isinstance(value, str):
        return None
    # Handle ISO-8601 timestamps like <time datetime="2026-11-24T18:00:00Z"> as well as
    # human-formatted dates ("Nov 24, 2026", "11/24/2026").
    found = _civicclerk_date(value)
    return found or parse_date(value)


def _swagit_row_date(tag: Any) -> Optional[date]:
    """Parse a Swagit meeting date from the link text or its enclosing single-meeting row (#2013).

    Swagit listings put the meeting title in ``<a>`` and the date in a sibling ``<td>``
    (classic ``<tr><td><a>Title</a></td><td>Nov 24, 2026</td>…</tr>``) or after a ``<br>``
    in the same cell (``*.new.swagit.com``). Containers holding more than one video id are
    skipped so dates never bleed across meetings.
    """
    text = " ".join(tag.get_text(" ").split())
    if text:
        found = parse_date(text)
        if found:
            return found
    row = tag.find_parent(["tr", "li", "article"])
    if row is None:
        return None
    row_ids = {
        m.group(1)
        for a in row.find_all("a", href=True)
        if (m := _SWAGIT_VIDEO.search(urlsplit(a["href"]).path))
    }
    if len(row_ids) > 1:
        return None
    for time_tag in row.find_all("time"):
        for cand in (time_tag.get("datetime"), time_tag.get_text(" ")):
            found = _parse_swagit_date(cand)
            if found:
                return found
    for cell in row.find_all(["td", "th"]):
        found = parse_date(cell.get_text(" "))
        if found:
            return found
    for part in row.stripped_strings:
        found = parse_date(part)
        if found:
            return found
    return parse_date(row.get_text(" "))


def meetings_from_swagit(
    html: str,
    base: str,
    *,
    jurisdiction_id: Optional[str] = None,
    state_code: Optional[str] = None,
) -> list[PlatformMeeting]:
    """One meeting per Swagit ``/videos/<id>`` on a view page."""
    host = _host(base)
    soup = BeautifulSoup(html, "html.parser")
    by_id: dict[str, PlatformMeeting] = {}
    for tag in soup.find_all("a", href=True):
        href = tag["href"]
        match = _SWAGIT_VIDEO.search(urlsplit(href).path)
        if not match:
            continue
        video_id, extra = match.group(1), (match.group(2) or "").lower()
        url = _abs(href, base)
        meeting = by_id.get(video_id)
        if meeting is None:
            title = " ".join(tag.get_text(" ").split()) or None
            meeting = PlatformMeeting(
                platform="swagit",
                meeting_uid=f"{host}:{video_id}",
                portal=host,
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                title=title,
                meeting_date=_swagit_row_date(tag),
                video_url=url,
                video_url_source="swagit",
                video_clip_id=video_id,
                detail_url=url,
                has_video=True,
            )
            by_id[video_id] = meeting
        elif meeting.meeting_date is None:
            meeting.meeting_date = _swagit_row_date(tag)
        if extra == "agenda":
            meeting.agenda_url = url
        elif extra == "download":
            continue
        else:
            meeting.video_url = url
            meeting.detail_url = url
    return list(by_id.values())


def meetings_from_listing(
    html: str,
    base: str,
    *,
    platform: str,
    since: Optional[date] = None,
    jurisdiction_id: Optional[str] = None,
    state_code: Optional[str] = None,
) -> list[PlatformMeeting]:
    """Links on a portal page whose path names a meeting, agenda, minutes or video."""
    host = _host(base)
    soup = BeautifulSoup(html, "html.parser")
    seen: set[str] = set()
    meetings: list[PlatformMeeting] = []
    for tag in soup.find_all("a", href=True):
        href = tag["href"]
        if href.lower().startswith(("javascript:", "#", "mailto:")):
            continue
        if not _MEETING_HREF.search(urlsplit(href).path):
            continue
        url = _abs(href, base)
        if url in seen or _host(url) not in {host, ""}:
            continue
        # Stay on this government's portal. A link out to a CDN or another host is not a meeting row.
        if _host(url) != host:
            continue
        seen.add(url)
        title = " ".join(tag.get_text(" ").split()) or None
        meeting_date = parse_date(title) if title else None
        if since and meeting_date and meeting_date < since:
            continue
        kind = url.lower()
        meetings.append(
            PlatformMeeting(
                platform=platform,
                meeting_uid=f"{host}:{hashlib.md5(url.encode()).hexdigest()[:16]}",
                portal=host,
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                title=title,
                meeting_date=meeting_date,
                agenda_url=url if "agenda" in kind else None,
                minutes_url=url if "minute" in kind else None,
                video_url=url if re.search(r"video|player", kind) else None,
                video_url_source=platform if re.search(r"video|player", kind) else None,
                detail_url=url,
                has_video=bool(re.search(r"video|player", kind)),
            )
        )
        if len(meetings) >= 200:
            break
    return meetings


async def _get(http: PoliteClient, url: str) -> str:
    page = await http.get(url)
    return page.text


async def read_portal(
    http: PoliteClient,
    *,
    platform: str,
    url: str,
    since: Optional[date] = None,
    jurisdiction_id: Optional[str] = None,
    state_code: Optional[str] = None,
    found_via: str = "survey",
    data_center: bool = False,
) -> PortalResult:
    """Read one surveyed portal. ``url`` is the page the survey stored."""
    host = _host(url)
    result = PortalResult(
        platform=platform,
        portal=host,
        portal_url=url if "://" in url else f"https://{url}",
        jurisdiction_id=jurisdiction_id,
        state_code=state_code,
        found_via=found_via,
        data_center=data_center,
    )
    try:
        if platform == "civicclerk":
            result.meetings = await _read_civicclerk(http, url, since, jurisdiction_id, state_code)
        elif platform == "swagit":
            result.meetings = await _read_swagit(http, url, jurisdiction_id, state_code)
        elif platform == "civicweb":
            schedule = f"https://{host}/Portal/MeetingSchedule.aspx"
            html = await _get(http, schedule)
            result.meetings = meetings_from_listing(
                html, schedule, platform=platform, since=since,
                jurisdiction_id=jurisdiction_id, state_code=state_code,
            )
        else:
            html = await _get(http, result.portal_url)
            if platform == "civicplus_agenda_center":
                result.meetings = meetings_from_agenda_center(
                    html, result.portal_url, since=since,
                    jurisdiction_id=jurisdiction_id, state_code=state_code,
                )
            elif platform == "escribe":
                result.meetings = meetings_from_escribe(
                    html, result.portal_url, jurisdiction_id=jurisdiction_id, state_code=state_code,
                )
            else:
                result.meetings = meetings_from_listing(
                    html, result.portal_url, platform=platform, since=since,
                    jurisdiction_id=jurisdiction_id, state_code=state_code,
                )
    except RobotsDisallowed as exc:
        result.status, result.detail = exc.status, str(exc)[:500]
        return result
    except PlatformFetchError as exc:
        result.status, result.detail = exc.status, str(exc)[:500]
        return result
    result.status = "ok" if result.meetings else "empty"
    result.detail = f"{len(result.meetings)} meetings"
    return result


async def _read_civicclerk(
    http: PoliteClient,
    url: str,
    since: Optional[date],
    jurisdiction_id: Optional[str],
    state_code: Optional[str],
) -> list[PlatformMeeting]:
    tenant = civicclerk_tenant(url)
    if not tenant:
        raise PlatformFetchError(f"{url}: not a CivicClerk host")
    meetings: list[PlatformMeeting] = []
    skip = 0
    for _ in range(5):
        query = urlencode({"$orderby": "startDateTime desc", "$top": 100, "$skip": skip})
        page_url = f"https://{tenant}.api.civicclerk.com/v1/Events?{query}"
        page = await http.get(page_url)
        try:
            payload = json.loads(page.text)
        except ValueError as exc:
            raise PlatformFetchError(f"{page_url}: not JSON") from exc
        events = payload.get("value") or []
        if not events:
            break
        batch = meetings_from_civicclerk(
            events, tenant=tenant, since=since, jurisdiction_id=jurisdiction_id, state_code=state_code,
        )
        meetings.extend(batch)
        dates = [_civicclerk_date(e.get("startDateTime")) for e in events]
        dated = [d for d in dates if d]
        if since and dated and min(dated) < since:
            break
        if len(events) < 100:
            break
        skip += 100
    logger.info("civicclerk {}: {} meetings since {}", tenant, len(meetings), since)
    return meetings


async def _read_swagit(
    http: PoliteClient,
    url: str,
    jurisdiction_id: Optional[str],
    state_code: Optional[str],
) -> list[PlatformMeeting]:
    html = await _get(http, url if "://" in url else f"https://{url}")
    base = url if "://" in url else f"https://{url}"
    direct = meetings_from_swagit(html, base, jurisdiction_id=jurisdiction_id, state_code=state_code)
    if direct:
        return direct
    meetings: list[PlatformMeeting] = []
    seen: set[str] = set()
    for path in swagit_view_paths(html)[:8]:
        view_url = _abs(path, base)
        try:
            view_html = await _get(http, view_url)
        except PlatformFetchError as exc:
            logger.info("swagit {}: {}", view_url, exc)
            continue
        for meeting in meetings_from_swagit(
            view_html, view_url, jurisdiction_id=jurisdiction_id, state_code=state_code,
        ):
            if meeting.meeting_uid in seen:
                continue
            seen.add(meeting.meeting_uid)
            meetings.append(meeting)
    return meetings
