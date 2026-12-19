"""Read public school board meetings from BoardBook (meetings.boardbook.org) (#4575).

BoardBook serves each district's public meeting list as a plain HTML table at
``https://meetings.boardbook.org/Public/Organization/<org_id>``.

``robots.txt`` compliance (checked 2026-12-19):
- Allowed: ``/Public/Organization/<org>``, ``/Public/Agenda/<org>?meeting=<id>``,
  ``/Public/Minutes/<org>?meeting=<id>``, and ``/Public/PublicNotice/<org>?meeting=<id>``.
- Disallowed (NEVER requested or emitted here): ``/Public/DownloadAgenda/``,
  ``/Public/DownloadMinutes/``, ``/Public/FileViewer/``, ``/Documents/``,
  ``/Public/Book/``, ``/Public/Projector/``, and ``/Search/``.

No login is involved. One listing request per organization; the agenda and minutes
HTML pages are read by :mod:`scrapers.platforms.doctext`.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Optional
from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup

from scrapers.platforms.dates import all_dates
from scrapers.platforms.http import PlatformFetchError, PoliteClient
from scrapers.platforms.model import PlatformMeeting, PortalResult

PLATFORM = "boardbook"
READABLE = frozenset({PLATFORM})
HOST = "meetings.boardbook.org"

_ALLOWED_LINK_RE = re.compile(r"^/Public/(Agenda|Minutes|PublicNotice)/(\d+)$", re.IGNORECASE)
_ORG_PATH_RE = re.compile(r"^/Public/(?:Organization|Agenda|Minutes|PublicNotice)/(\d+)$", re.IGNORECASE)
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2}\s*(?:AM|PM))\b", re.IGNORECASE)
_HEADER_SPLIT_RE = re.compile(r"\s*[-–—]\s*", re.ASCII)


def org_id(url_or_id: str | None) -> str | None:
    """Extract numeric organization id from a BoardBook URL or bare digit string."""
    raw = (url_or_id or "").strip()
    if raw.isdigit():
        return raw
    if not raw:
        return None
    parts = urlsplit(raw if "//" in raw else "https://" + raw)
    if (parts.hostname or "").lower() != HOST:
        return None
    m = _ORG_PATH_RE.match(parts.path.rstrip("/"))
    return m.group(1) if m else None


def portal_name(org: str) -> str:
    """Portal key in bronze: every district shares one host, so include org id."""
    return f"{HOST}/{org}"


def listing_url(org: str) -> str:
    return f"https://{HOST}/Public/Organization/{org}"


def _allowed_url(href: str, base_url: str) -> tuple[str, str, str] | None:
    """Return (kind, meeting_id, absolute_url) only for robots-allowed BoardBook pages."""
    abs_url = urljoin(base_url, href.strip())
    parts = urlsplit(abs_url)
    if (parts.hostname or "").lower() != HOST:
        return None
    m = _ALLOWED_LINK_RE.match(parts.path)
    if not m:
        return None
    meeting_ids = parse_qs(parts.query).get("meeting") or []
    mid = meeting_ids[0].strip() if meeting_ids else ""
    if not mid.isdigit():
        return None
    kind = m.group(1).lower()
    clean_url = f"https://{HOST}{parts.path}?meeting={mid}"
    return kind, mid, clean_url


def _location_text(cell) -> Optional[str]:
    if cell is None:
        return None
    spans = [s.get_text(" ", strip=True) for s in cell.find_all("span", id=re.compile(r"^location"))]
    parts = [p for p in spans if p and p.lower() != "map it" and not p.startswith("[")]
    if parts:
        return ", ".join(dict.fromkeys(parts))
    return None


def _heading_body(soup: BeautifulSoup) -> Optional[str]:
    h2 = soup.find("h2")
    if h2 is None:
        return None
    text = " ".join(h2.get_text(" ", strip=True).split())
    text = re.sub(r"\s+Meetings$", "", text, flags=re.IGNORECASE).strip()
    return text or None


def parse_meetings(
    html: str,
    *,
    org: str,
    since: date | None = None,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
) -> list[PlatformMeeting]:
    """Parse past and upcoming meetings from a BoardBook ``/Public/Organization/<org>`` page."""
    soup = BeautifulSoup(html, "html.parser")
    base = listing_url(org)
    portal = portal_name(org)
    default_body = _heading_body(soup)

    table = soup.find("table", id="PublicMeetingsTable")
    if table is not None:
        rows = table.find_all("tr", class_="row-for-board") or table.find_all("tr")
    else:
        rows = soup.find_all("tr")

    by_uid: dict[str, PlatformMeeting] = {}
    for tr in rows:
        tds = tr.find_all("td")
        if len(tds) < 2:
            continue

        links: dict[str, str] = {}
        mid: Optional[str] = None
        for a in tr.find_all("a", href=True):
            parsed = _allowed_url(a["href"], base)
            if parsed is None:
                continue
            kind, link_mid, clean_url = parsed
            mid = mid or link_mid
            links.setdefault(kind, clean_url)
        if not mid or not links:
            continue

        info_text = " ".join(tds[0].get_text(" ", strip=True).split())
        dates = sorted(all_dates(info_text))
        if not dates:
            continue
        when = dates[0]
        if since and when < since:
            continue

        first_div = tds[0].find("div")
        heading = " ".join(first_div.get_text(" ", strip=True).split()) if first_div else info_text
        time_match = _TIME_RE.search(heading)
        meeting_time = time_match.group(1).upper() if time_match else None

        title: Optional[str] = None
        if " - " in heading:
            _, tail = heading.split(" - ", 1)
            title = tail.strip() or None
        elif _HEADER_SPLIT_RE.search(heading):
            parts = _HEADER_SPLIT_RE.split(heading, maxsplit=1)
            if len(parts) == 2 and parts[1].strip():
                title = parts[1].strip()
        if not title:
            title = heading or None

        meeting_type: Optional[str] = None
        mt_match = re.search(r"Meeting Type:\s*(.+)$", info_text, flags=re.IGNORECASE)
        if mt_match:
            meeting_type = mt_match.group(1).strip() or None

        loc_cell = tds[1] if len(tds) >= 3 else None
        uid = f"{portal}:{mid}"
        detail = links.get("publicnotice") or links.get("agenda") or links.get("minutes") or base
        by_uid[uid] = PlatformMeeting(
            platform=PLATFORM,
            meeting_uid=uid,
            portal=portal,
            jurisdiction_id=jurisdiction_id,
            state_code=state_code,
            body_name=default_body,
            title=title,
            meeting_date=when,
            meeting_time=meeting_time,
            location=_location_text(loc_cell),
            agenda_url=links.get("agenda"),
            minutes_url=links.get("minutes"),
            detail_url=detail,
            raw={
                "meeting_id": mid,
                "meeting_type": meeting_type,
                "public_notice_url": links.get("publicnotice"),
            },
        )
    return sorted(by_uid.values(), key=lambda m: (m.meeting_date or date.min, m.meeting_uid))


async def read_portal(
    http: PoliteClient,
    *,
    url: str,
    since: date | None = None,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
    found_via: str = "survey",
    data_center: bool = False,
) -> PortalResult:
    """Read one BoardBook organization's public meeting table (one HTTP GET)."""
    oid = org_id(url)
    result = PortalResult(
        platform=PLATFORM,
        portal=portal_name(oid) if oid else url,
        portal_url=listing_url(oid) if oid else url,
        jurisdiction_id=jurisdiction_id,
        state_code=state_code,
        found_via=found_via,
        data_center=data_center,
    )
    if oid is None:
        result.status, result.detail = "error", "not a BoardBook public organization URL"
        return result
    try:
        resp = await http.get(listing_url(oid))
    except PlatformFetchError as exc:
        result.status, result.detail = exc.status, str(exc)[:500]
        return result
    result.meetings = parse_meetings(
        resp.text, org=oid, since=since, jurisdiction_id=jurisdiction_id, state_code=state_code
    )
    result.status = "ok" if result.meetings else "empty"
    result.detail = f"{len(result.meetings)} meetings from {listing_url(oid)}"
    return result
