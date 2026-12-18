"""Read a Municode Meetings portal (``<place>-<st>.municodemeetings.com``) (#4433).

A portal is one Drupal site per government. Its home page is a table of meetings, newest first, 25 to a page, with
older pages at ``?page=1``, ``?page=2`` and so on. Each row gives:

- the date and time (``<span class="date-display-single" content="2027-01-12T19:00:00-05:00">``);
- the meeting name (``views-field-title``);
- links to the agenda, the agenda packet and the minutes, as PDFs on Municode's file store
  (``mccmeetings.blob.core.usgovcloudapi.net``), each followed by a text copy on ``meetings.municode.com``. We keep
  the PDFs: ``meetings.municode.com`` answers with a bot check, so we never read it (AGENTS.md);
- a video link, which points at the meeting's own page on the portal, not at a video file;
- "View Details", the meeting's own page. Its address is the meeting's id: ``meeting_uid`` is
  ``<host>:<md5(detail url)[:16]>``, the same id the generic link reader gave these rows before, so a re-read
  updates them instead of adding copies. A row with no page of its own (rare) is keyed by its first file instead.

A meeting is logged from its agenda or minutes whether or not it has a video. Nothing is guessed: a field the row
doesn't carry stays ``None``. The body is not on the page apart from the meeting name, so ``body_name`` stays empty
and the name goes in ``title``.

Pacing is the portal's own robots.txt Crawl-delay (15 seconds on the portals read so far), applied by
:class:`~scrapers.platforms.http.PoliteClient`.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from typing import Any
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from loguru import logger

from scrapers.platforms.http import PoliteClient
from scrapers.platforms.model import PlatformMeeting

PLATFORM = "municode_meetings"
PORTAL_SUFFIX = ".municodemeetings.com"
# Rows per page on the portals read so far; a page with fewer is the last one.
PAGE_SIZE = 25
# Most pages read from one portal in a run: 200 pages is 5,000 meetings, far more than any portal read so far holds
# (Kingsport's history ends before page 40).
DEFAULT_MAX_PAGES = 200

# The portal's client code, in its file links: MEET-Agenda-<id>.pdf under /<code>-pubu/, and cc=<CODE> on
# meetings.municode.com. Kingsport, TN is KINGSPRTTN.
_CLIENT_CODE = re.compile(r"mccmeetings\.blob\.core\.usgovcloudapi\.net/([a-z0-9]+)-pub", re.IGNORECASE)
_CC_PARAM = re.compile(r"[?&](?:amp;)?cc=([A-Z0-9]+)", re.IGNORECASE)
_FILE_HOST = "mccmeetings.blob.core.usgovcloudapi.net"
_TEXT_HOST = "meetings.municode.com"


def is_portal_host(host: str) -> bool:
    host = (host or "").lower()
    return host.endswith(PORTAL_SUFFIX) and host != "www" + PORTAL_SUFFIX


def portal_root(url_or_host: str) -> str:
    """``https://<host>/`` for a portal address or host name."""
    s = (url_or_host or "").strip()
    host = (urlsplit(s if "//" in s else "https://" + s).hostname or "").lower()
    return f"https://{host}/"


def page_url(portal_url: str, page: int) -> str:
    root = portal_root(portal_url)
    return root if page <= 0 else f"{root}?page={page}"


def client_code(html: str) -> str | None:
    """The portal's client code from its file links (``KINGSPRTTN``), or ``None`` when the page links no file."""
    m = _CLIENT_CODE.search(html or "") or _CC_PARAM.search(html or "")
    return m.group(1).upper() if m else None


def is_meeting_list(html: str) -> bool:
    """The page is a Municode Meetings list (the portal's own table), not an error or parked page."""
    low = (html or "").lower()
    return "municode portal" in low or "views-field-field-agendas" in low or "mmportal" in low


def _when(row: Any) -> tuple[date | None, str | None]:
    span = row.find(attrs={"content": True, "class": re.compile("date-display")})
    value = span.get("content") if span is not None else None
    if value:
        try:
            dt = datetime.fromisoformat(value)
            return dt.date(), dt.strftime("%H:%M")
        except ValueError:
            pass
    text = span.get_text(" ", strip=True) if span is not None else ""
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(1)), int(m.group(2))), None
        except ValueError:
            return None, None
    return None, None


def _cell(row: Any, field: str) -> Any:
    return row.find("td", class_=re.compile(rf"views-field-{field}\b"))


def _file_link(cell: Any, base: str) -> str | None:
    """The cell's file on Municode's file store; never the meetings.municode.com text copy (bot check)."""
    if cell is None:
        return None
    for a in cell.find_all("a", href=True):
        url = urljoin(base, a["href"].replace("&amp;", "&"))
        host = (urlsplit(url).hostname or "").lower()
        if host == _TEXT_HOST:
            continue
        return url
    return None


def table_rows(html: str) -> int:
    """How many meeting rows the page's table lists, whether or not each has a link we keep."""
    soup = BeautifulSoup(html or "", "html.parser")
    return sum(1 for row in soup.find_all("tr") if _cell(row, "title") is not None)


def meetings_from_municode(
    html: str,
    portal_url: str,
    *,
    since: date | None = None,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
) -> list[PlatformMeeting]:
    """The meetings in one page of a portal's table, newest first, without those dated before ``since``."""
    base = portal_root(portal_url)
    host = urlsplit(base).hostname or ""
    soup = BeautifulSoup(html or "", "html.parser")
    meetings: list[PlatformMeeting] = []
    seen: set[str] = set()
    for row in soup.find_all("tr"):
        title_cell = _cell(row, "title")
        if title_cell is None:
            continue
        meeting_date, meeting_time = _when(row)
        if since and meeting_date and meeting_date < since:
            continue
        detail = _file_link(_cell(row, "view-node"), base)
        agenda = _file_link(_cell(row, "field-agendas"), base)
        packet = _file_link(_cell(row, "field-packets"), base)
        minutes = _file_link(_cell(row, "field-minutes"), base)
        video_page = _file_link(_cell(row, "field-video-link"), base)
        key = detail or agenda or packet or minutes
        if not key or key in seen:
            continue  # a row with no page and no file is not a meeting we can point to
        seen.add(key)
        title = " ".join(title_cell.get_text(" ").split()) or None
        raw: dict[str, Any] = {"packet_url": packet} if packet else {}
        if video_page:
            raw["video_page_url"] = video_page
        meetings.append(
            PlatformMeeting(
                platform=PLATFORM,
                meeting_uid=f"{host}:{hashlib.md5(key.encode()).hexdigest()[:16]}",
                portal=host,
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                title=title,
                meeting_date=meeting_date,
                meeting_time=meeting_time,
                agenda_url=agenda or packet,
                minutes_url=minutes,
                detail_url=detail,
                raw=raw,
                # The video link opens the meeting's own page; the video's address is not in the row.
                has_video=bool(video_page),
            )
        )
    return meetings


async def read_meetings(
    http: PoliteClient,
    portal_url: str,
    *,
    since: date | None = None,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> list[PlatformMeeting]:
    """Every meeting on a portal back to ``since``, page by page.

    Stops at an empty page, a short page (the last), a page whose rows are all older than ``since``, a page that
    repeats the one before, or ``max_pages``. A 403, 429 or bot check raises from the client and ends the read.
    """
    meetings: list[PlatformMeeting] = []
    seen: set[str] = set()
    for page in range(max_pages):
        html = (await http.get(page_url(portal_url, page))).text
        rows = meetings_from_municode(html, portal_url, jurisdiction_id=jurisdiction_id, state_code=state_code)
        listed = table_rows(html)
        new = [m for m in rows if m.meeting_uid not in seen]
        if not new:
            break
        seen.update(m.meeting_uid for m in new)
        meetings += [m for m in new if not (since and m.meeting_date and m.meeting_date < since)]
        dated = [m.meeting_date for m in new if m.meeting_date]
        if since and dated and max(dated) < since:
            break
        if listed < PAGE_SIZE:  # a short page is the last; counted before rows without a link are dropped
            break
    else:
        logger.warning("municode {}: stopped at max_pages={} with more pages available", portal_url, max_pages)
    logger.info("municode {}: {} meetings since {}", portal_root(portal_url), len(meetings), since)
    return meetings
