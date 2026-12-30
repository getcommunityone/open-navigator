"""Read the other public meeting vendors the survey already found.

These hosts publish a government's own agendas, minutes and video (``AGENTS.md``).
Each reader uses only the public list that vendor serves, identified as
``open-navigator``. A 403 or 429 stops that portal.

- CivicClerk: ``{tenant}.api.civicclerk.com/v1/Events``
- CivicPlus Agenda Center: ``/AgendaCenter/ViewFile/Agenda/_MMDDYYYY-<id>``; the board and title come from the list
  and the link's words (#5716)
- eScribe: ``/Meeting.aspx?Id=`` and ``/VideoStream.aspx``
- Swagit: ``/videos/<id>`` on the view pages linked from the portal
- Municode Meetings (``<place>-<st>.municodemeetings.com``): every page of the portal's meeting table,
  in :mod:`scrapers.platforms.municode` (#4433).
- PrimeGov (``<tenant>.primegov.com``): the portal's upcoming and yearly meeting lists, in
  :mod:`scrapers.platforms.primegov` (#5748).
- CivicWeb, IQM2, Cablecast: the surveyed page,
  keeping links whose path is a meeting, agenda, minutes or video.
  NovusAGENDA's listing parser is the same, but the crawl does not open those
  hosts: every one refused the connection (#3237).
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime
from html.parser import HTMLParser
from typing import Any, Optional
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup
from loguru import logger

from scrapers.platforms import municode, primegov
from scrapers.platforms.dates import all_dates, url_date
from scrapers.platforms.granicus import parse_date
from scrapers.platforms.http import PlatformFetchError, PoliteClient, RobotsDisallowed
from scrapers.platforms.model import PlatformMeeting, PortalResult

# Platforms this module can read. YouTube, Legistar, Granicus and SuiteOne have their own readers.
# NovusAGENDA is not in the crawl (#3237). On 2026-12-11 all 12 surveyed hosts failed
# before a page was read (`robots.txt unreachable ... ConnectError`). On 2026-12-15
# https://capecoral.novusagenda.com/robots.txt still died in the TLS handshake
# (SSL_ERROR_SYSCALL). The listing parser below still reads a saved page.
DROPPED = frozenset({"novusagenda"})
READABLE = frozenset({
    "civicclerk",
    "civicplus_agenda_center",
    "escribe",
    "swagit",
    "civicweb",
    "iqm2",
    "primegov",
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
# A file link's accessible name: "January 22, 2026, Agricultural Commission Agenda. View Agenda" (#5716).
_AGENDA_LABEL = re.compile(
    r"^\s*[A-Za-z]+\.? \d{1,2}, \d{4},\s*(.*?)\.\s*(?:View [A-Za-z ]+|Minutes|Media)\s*$", re.DOTALL
)
# A CivicPlus portal row's ``detail`` ends with this once its board names have been read; ``--missing-board`` resumes
# by skipping those portals (#5716).
BOARD_NOTE = "with a board"
_SWAGIT_VIDEO = re.compile(r"/videos/(\d+)(?:/(agenda|download))?/?$", re.I)
_SWAGIT_VIEW = re.compile(r"/views/\d+/", re.I)
_ESCRIBE_MEETING = re.compile(r"Meeting\.aspx", re.I)
_ESCRIBE_VIDEO = re.compile(r"VideoStream\.aspx", re.I)
_CIVICCLERK_MAX_PAGES = 60
# Containers that hold many meetings: a link's own row stops below these (#3562).
_LIST_TAGS = frozenset({"table", "tbody", "thead", "ul", "ol", "body", "html", "[document]", "main", "form"})
_ROW_DEPTH = 5
_ROW_MAX_CHARS = 1500  # a meeting's row is short; a longer block is a list of meetings or a page section


def link_date(tag: Any, url: Optional[str] = None) -> Optional[date]:
    """The meeting date for one listing link (#3562).

    In order: the link's text or its ``title``/``aria-label``; a date written in its URL
    (``.../Agenda_12022025.pdf``); then the nearest enclosing row that names exactly one date.
    Climbing stops at a list container, a block longer than a row, or the first ancestor naming
    two or more dates, so one meeting's date never bleeds onto another's link.
    """
    for text in (tag.get_text(" "), tag.get("title"), tag.get("aria-label")):
        if text:
            found = parse_date(" ".join(str(text).split()))
            if found:
                return found
    found = url_date(url)
    if found:
        return found
    node = tag
    for _ in range(_ROW_DEPTH):
        node = node.parent
        if node is None or node.name in _LIST_TAGS:
            return None
        text = node.get_text(" ")
        if len(text) > _ROW_MAX_CHARS:
            return None
        dates = all_dates(text)
        if len(dates) == 1:
            return dates.pop()
        if dates:
            return None
    return None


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


def civicclerk_file_url(file_entry: dict[str, Any], tenant: str) -> Optional[str]:
    """Download URL for one CivicClerk ``publishedFiles`` entry (#2011).

    CivicClerk's portal SPA downloads published files from the tenant's OData endpoint
    ``/v1/Meetings/GetMeetingFileStream(fileId=<id>,plainText=false)`` (confirmed live to
    return ``200 application/pdf``; joining ``publishedFiles[].url`` onto the portal host
    returns the SPA HTML shell). Falls back to an already-absolute ``streamUrl`` / ``url``
    only when ``fileId`` is absent.
    """
    raw_id = file_entry.get("fileId")
    file_id: Optional[int] = None
    if isinstance(raw_id, int) and not isinstance(raw_id, bool) and raw_id > 0:
        file_id = raw_id
    elif isinstance(raw_id, str) and raw_id.strip().isdigit() and int(raw_id.strip()) > 0:
        file_id = int(raw_id.strip())
    if file_id is not None:
        return (
            f"https://{tenant}.api.civicclerk.com/v1/Meetings/"
            f"GetMeetingFileStream(fileId={file_id},plainText=false)"
        )
    for key in ("streamUrl", "url"):
        val = (file_entry.get(key) or "").strip() if isinstance(file_entry.get(key), str) else ""
        if val.startswith(("https://", "http://")):
            return val
    return None


def _civicclerk_event_files(event: dict[str, Any], tenant: str) -> tuple[Optional[str], Optional[str]]:
    """Extract ``(agenda_url, minutes_url)`` from a CivicClerk event's ``publishedFiles`` (#2011)."""
    agenda_cands: list[tuple[int, str]] = []
    minutes_cands: list[tuple[int, str]] = []
    for entry in event.get("publishedFiles") or []:
        if not isinstance(entry, dict):
            continue
        url = civicclerk_file_url(entry, tenant)
        if not url:
            continue
        ftype = " ".join(str(entry.get("type") or "").lower().split())
        fname = " ".join(str(entry.get("name") or "").lower().split())
        if "minute" in ftype:
            minutes_cands.append((0, url))
        elif "synopsis" in ftype:
            minutes_cands.append((1, url))
        elif ftype == "agenda":
            agenda_cands.append((0, url))
        elif ftype == "agenda packet":
            agenda_cands.append((1, url))
        elif "agenda" in ftype:
            agenda_cands.append((2, url))
        elif ftype in ("", "other"):
            if "minute" in fname:
                minutes_cands.append((1, url))
            elif "synopsis" in fname:
                minutes_cands.append((2, url))
            elif "agenda" in fname:
                agenda_cands.append((3, url))
    agenda_url = min(agenda_cands, key=lambda x: x[0])[1] if agenda_cands else None
    minutes_url = min(minutes_cands, key=lambda x: x[0])[1] if minutes_cands else None
    return agenda_url, minutes_url


_CIVICCLERK_CANCELED_RE = re.compile(r"\bcancell?ed\b", re.I)
_CIVICCLERK_NOTICE_CANCELED_RE = re.compile(r"^\s*(?:notice[:\s-]+)?(?:meeting\s+)?cancell?ed\b", re.I)


def _flag_is_true(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "t", "1", "yes"}
    return False


def _civicclerk_is_canceled(event: dict[str, Any]) -> bool:
    """True when CivicClerk marks an event as cancelled via flag, status, title, or notice (#5293)."""
    if any(_flag_is_true(event.get(k)) for k in ("isCanceled", "isCancelled", "is_canceled")):
        return True
    status = str(event.get("status") or event.get("eventStatus") or "").strip().lower()
    if status in {"canceled", "cancelled"}:
        return True
    name = event.get("eventName")
    if isinstance(name, str) and _CIVICCLERK_CANCELED_RE.search(name):
        return True
    notice = event.get("eventNotice")
    if isinstance(notice, str) and _CIVICCLERK_NOTICE_CANCELED_RE.search(notice):
        return True
    return False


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
        video_url = video_url or _civicclerk_hosted_video(event)
        agenda_url, minutes_url = _civicclerk_event_files(event, tenant)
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
                agenda_url=agenda_url,
                minutes_url=minutes_url,
                video_url=video_url,
                video_url_source="civicclerk" if video_url else None,
                detail_url=f"https://{portal}/event/{event_id}",
                has_video=bool(event.get("hasMedia") or video_url),
                raw={
                    "id": event_id,
                    "hasAgenda": bool(event.get("hasAgenda") or agenda_url),
                    "hasMedia": bool(event.get("hasMedia") or video_url),
                    "isCanceled": _civicclerk_is_canceled(event),
                },
            )
        )
    return meetings


def _civicclerk_hosted_video(event: dict[str, Any]) -> Optional[str]:
    """The recording CivicClerk itself hosts for a meeting it says has media (#5753); only an https address counts."""
    if not event.get("hasMedia"):
        return None
    for key in ("mediaSourcePathMp4", "mediaStreamPath", "mediaSourcePath"):
        url = str(event.get(key) or "").strip()
        if url.startswith("https://"):
            return url
    return None


def _civicclerk_date(value: Any) -> Optional[date]:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        return parse_date(value)


def _words(parts: list[str]) -> str | None:
    return " ".join("".join(parts).split()) or None


class _AgendaCenterNames(HTMLParser):
    """The board and title each Agenda Center file is listed under (#5716).

    A board is one ``div.listing`` with its name in an ``h2``; each file in it is a ``tr.catAgendaRow``. The title is
    the words of the row's agenda link (not the ``Agenda`` button in the download menu), or else the link's accessible
    name without the date and ``View Agenda``. Anything the page doesn't say stays ``None``.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.files: dict[str, dict[str, str | None]] = {}  # file id -> board, words, label
        self._divs: list[dict[str, str | None] | None] = []  # one per open div; a dict for a board's list
        self._heading: list[str] | None = None
        self._in_row = False
        self._menu = 0  # open <li>: the download menu
        self._link: tuple[str, bool, str] | None = None  # file id, is the row's agenda link, accessible name
        self._link_words: list[str] = []

    def _board_list(self) -> dict[str, str | None] | None:
        return next((d for d in reversed(self._divs) if d is not None), None)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "div":
            classes = (dict(attrs).get("class") or "").split()
            self._divs.append({"board": None} if "listing" in classes else None)
        elif tag == "h2":
            listing = self._board_list()
            if listing is not None and listing["board"] is None:
                self._heading = []
        elif tag == "tr":
            self._in_row = "catAgendaRow" in (dict(attrs).get("class") or "").split()
            self._menu = 0
        elif tag == "li":
            self._menu += 1
        elif tag == "a" and self._in_row:
            found = dict(attrs)
            match = _AGENDA_FILE.search(found.get("href") or "")
            if match:
                main = match.group(1).lower() == "agenda" and not self._menu
                self._link = (match.group(3), main, found.get("aria-label") or "")
                self._link_words = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "div" and self._divs:
            self._divs.pop()
        elif tag == "h2" and self._heading is not None:
            listing = self._board_list()
            if listing is not None:
                listing["board"] = _words(self._heading)
            self._heading = None
        elif tag == "tr":
            self._in_row = False
        elif tag == "li" and self._menu:
            self._menu -= 1
        elif tag == "a" and self._link is not None:
            file_id, main, accessible_name = self._link
            entry = self.files.setdefault(file_id, {"board": None, "words": None, "label": None})
            listing = self._board_list()
            entry["board"] = entry["board"] or (listing or {}).get("board")
            if main:
                entry["words"] = entry["words"] or _words(self._link_words)
            label = _AGENDA_LABEL.match(accessible_name)
            if label:
                entry["label"] = entry["label"] or _words([label.group(1)])
            self._link = None

    def handle_data(self, data: str) -> None:
        if self._heading is not None:
            self._heading.append(data)
        if self._link is not None:
            self._link_words.append(data)


def agenda_center_names(html: str) -> dict[str, tuple[str | None, str | None]]:
    """``file id -> (body_name, title)`` for the files an Agenda Center page lists in its rows."""
    reader = _AgendaCenterNames()
    reader.feed(html)
    reader.close()
    return {file_id: (f["board"], f["words"] or f["label"]) for file_id, f in reader.files.items()}


def meetings_from_agenda_center(
    html: str,
    base: str,
    *,
    since: Optional[date] = None,
    jurisdiction_id: Optional[str] = None,
    state_code: Optional[str] = None,
) -> list[PlatformMeeting]:
    """Agenda and minutes files CivicPlus lists as ``ViewFile`` links. The date is in the file name.

    ``body_name`` and ``title`` come from the list the file is in (:func:`agenda_center_names`, #5716).
    """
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
    try:
        names = agenda_center_names(html)
    except Exception as exc:  # noqa: BLE001 - names are extra: a page the parser can't take keeps its files
        logger.warning("{}: could not read the board names ({!r})", host, exc)
        names = {}
    for file_id, meeting in by_id.items():
        meeting.body_name, meeting.title = names.get(file_id, (None, None))
    return list(by_id.values())


def meetings_from_escribe(
    html: str,
    base: str,
    *,
    jurisdiction_id: Optional[str] = None,
    state_code: Optional[str] = None,
) -> list[PlatformMeeting]:
    """Published eScribe meetings. The date comes from the link, its URL or its row (:func:`link_date`)."""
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
                meeting_date=link_date(tag, url),
                detail_url=url,
            )
            by_id[meeting_id] = meeting
        elif meeting.meeting_date is None:
            meeting.meeting_date = link_date(tag, url)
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
        meeting_date = link_date(tag, url)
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
        elif platform == "municode_meetings" and municode.is_portal_host(host):
            # Every page of the portal's table, with its agenda, packet and minutes files (#4433).
            result.portal_url = municode.portal_root(url)
            result.meetings = await municode.read_meetings(
                http, url, since=since, jurisdiction_id=jurisdiction_id, state_code=state_code,
            )
        elif platform == "primegov":
            result.portal_url = primegov.portal_url(host)
            result.meetings = await primegov.read_meetings(
                http, host, since=since, jurisdiction_id=jurisdiction_id, state_code=state_code,
            )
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
    if platform == "civicplus_agenda_center":
        named = sum(1 for m in result.meetings if m.body_name)
        # Files but no board may mean the names weren't read: without the note, --missing-board reads the page again.
        if named or not _AGENDA_FILE.search(html):
            result.detail += f", {named} {BOARD_NOTE}"
    return result


async def _read_civicclerk(
    http: PoliteClient,
    url: str,
    since: Optional[date],
    jurisdiction_id: Optional[str],
    state_code: Optional[str],
    *,
    max_pages: int = _CIVICCLERK_MAX_PAGES,
) -> list[PlatformMeeting]:
    tenant = civicclerk_tenant(url)
    if not tenant:
        raise PlatformFetchError(f"{url}: not a CivicClerk host")
    api_host = f"{tenant}.api.civicclerk.com"
    # CivicClerk returns 15 events/page with @odata.nextLink. Omit $top because OData
    # decrements $top across nextLinks and would stop after $top total events (#2011).
    query = urlencode({"$orderby": "startDateTime desc"})
    next_url: Optional[str] = f"https://{api_host}/v1/Events?{query}"
    meetings: list[PlatformMeeting] = []
    seen_uids: set[str] = set()
    seen_urls: set[str] = set()
    truncated = False
    for _ in range(max_pages):
        if not next_url or next_url in seen_urls:
            break
        seen_urls.add(next_url)
        page = await http.get(next_url)
        try:
            payload = json.loads(page.text)
        except ValueError as exc:
            raise PlatformFetchError(f"{next_url}: not JSON") from exc
        if not isinstance(payload, dict):
            raise PlatformFetchError(f"{next_url}: expected a JSON object")
        events = payload.get("value") or []
        if not events:
            next_url = None
            break
        batch = meetings_from_civicclerk(
            events, tenant=tenant, since=since, jurisdiction_id=jurisdiction_id, state_code=state_code,
        )
        for m in batch:
            if m.meeting_uid not in seen_uids:
                seen_uids.add(m.meeting_uid)
                meetings.append(m)
        # Stop once every startDateTime on the page (the OData sort key) is older than `since`.
        # Checking startDateTime (all < since) tolerates an isolated null/out-of-order row.
        sort_dates = [_civicclerk_date(e.get("startDateTime")) for e in events if isinstance(e, dict)]
        dated = [d for d in sort_dates if d]
        if since and dated and all(d < since for d in dated):
            next_url = None
            break
        raw_next = payload.get("@odata.nextLink")
        if not isinstance(raw_next, str) or not raw_next.strip():
            next_url = None
            break
        candidate = _abs(raw_next.strip(), next_url)
        parts = urlsplit(candidate)
        if parts.scheme not in ("https", "http") or (parts.hostname or "").lower() != api_host:
            logger.warning("civicclerk {}: ignoring off-host/non-HTTP nextLink {}", tenant, candidate)
            next_url = None
            break
        # Normalize http -> https so an Azure proxy nextLink never downgrades TLS or splits robots cache.
        next_url = urlunsplit(("https", parts.netloc, parts.path, parts.query, ""))
    else:
        truncated = bool(next_url and next_url not in seen_urls)
    if truncated:
        logger.warning("civicclerk {}: stopped at max_pages={} with more pages available", tenant, max_pages)
    logger.info("civicclerk {}: {} meetings since {} ({} pages)", tenant, len(meetings), since, len(seen_urls))
    return meetings


async def _read_swagit(
    http: PoliteClient,
    url: str,
    jurisdiction_id: Optional[str],
    state_code: Optional[str],
) -> list[PlatformMeeting]:
    html = await _get(http, url if "://" in url else f"https://{url}")
    base = url if "://" in url else f"https://{url}"
    view_paths = swagit_view_paths(html)
    on_view_page = bool(_SWAGIT_VIEW.search(urlsplit(base).path.rstrip("/") + "/"))
    # A bare host can answer with a demo listing (2014 rows); when it links view pages,
    # the views are the city's real meetings, so read those and not the home page (#5113).
    if on_view_page or not view_paths:
        direct = meetings_from_swagit(html, base, jurisdiction_id=jurisdiction_id, state_code=state_code)
        if direct:
            return direct
    meetings: list[PlatformMeeting] = []
    seen: set[str] = set()
    for path in view_paths[:8]:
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
