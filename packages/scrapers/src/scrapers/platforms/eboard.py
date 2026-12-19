"""Read public school board meetings from eBoard / Simbli (simbli.eboardsolutions.com) (#4575).

Simbli serves each district's public meeting list as a plain HTML table at
``https://simbli.eboardsolutions.com/SB_Meetings/SB_MeetingListing.aspx?S=<site_id>``.

Every published public meeting row carries an ``onclick`` handler:
- ``ViewMeeting("<site_id>","<meeting_id>","1",...)`` ->
  ``/SB_Meetings/ViewMeeting.aspx?S=<site_id>&MID=<meeting_id>``
- ``ViewMinutes("<site_id>","<meeting_id>","PUBLISHED",...)`` ->
  ``/SB_Meetings/ViewMeeting.aspx?S=<site_id>&MID=<meeting_id>&T=1``

No login is involved. Unpublished meetings and unpublished minutes are left out
(``minutes_url = None`` when minutes status is not ``PUBLISHED``). One listing
request per site; meeting HTML pages are read by :mod:`scrapers.platforms.doctext`.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Optional
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup

from scrapers.platforms.dates import all_dates
from scrapers.platforms.http import PlatformFetchError, PoliteClient
from scrapers.platforms.model import PlatformMeeting, PortalResult

PLATFORM = "eboard"
READABLE = frozenset({PLATFORM})
HOST = "simbli.eboardsolutions.com"

_VIEW_MEETING_RE = re.compile(
    r'ViewMeeting\(\s*"(?P<sid>\d+)"\s*,\s*"(?P<mid>\d+)"\s*,\s*"(?P<status>[^"]*)"',
    re.IGNORECASE,
)
_VIEW_MINUTES_RE = re.compile(
    r'ViewMinutes\(\s*"(?P<sid>\d+)"\s*,\s*"(?P<mid>\d+)"\s*,\s*"(?P<status>[^"]*)"',
    re.IGNORECASE,
)
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2}\s*(?:AM|PM))\b", re.IGNORECASE)


def site_id(url_or_id: str | None) -> str | None:
    """Extract numeric ``S`` site id from an ``eboardsolutions.com`` URL or bare digit string."""
    raw = (url_or_id or "").strip()
    if raw.isdigit():
        return raw
    if not raw:
        return None
    parts = urlsplit(raw if "//" in raw else "https://" + raw)
    host = (parts.hostname or "").lower()
    if not (host == "eboardsolutions.com" or host.endswith(".eboardsolutions.com")):
        return None
    params = {k.lower(): v for k, v in parse_qs(parts.query).items()}
    vals = params.get("s") or []
    sid = vals[0].strip() if vals else ""
    return sid if sid.isdigit() else None


def portal_name(sid: str) -> str:
    """Portal key in bronze: every district shares one host, so include site id."""
    return f"{HOST}/{sid}"


def listing_url(sid: str) -> str:
    return f"https://{HOST}/SB_Meetings/SB_MeetingListing.aspx?S={sid}"


def meeting_url(sid: str, mid: str, *, minutes: bool = False) -> str:
    suffix = "&T=1" if minutes else ""
    return f"https://{HOST}/SB_Meetings/ViewMeeting.aspx?S={sid}&MID={mid}{suffix}"


def _clean_text(node) -> Optional[str]:
    if node is None:
        return None
    text = " ".join(node.get_text(" ", strip=True).split())
    return text or None


def parse_meetings(
    html: str,
    *,
    sid: str,
    since: date | None = None,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
) -> list[PlatformMeeting]:
    """Parse published past and upcoming meetings from a Simbli ``SB_MeetingListing.aspx`` page."""
    soup = BeautifulSoup(html, "html.parser")
    portal = portal_name(sid)
    by_uid: dict[str, PlatformMeeting] = {}

    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 2:
            continue

        vm_match = None
        title_link = None
        minutes_status: Optional[str] = None
        for a in tr.find_all("a", onclick=True):
            handler = a.get("onclick") or ""
            if vm_match is None:
                m = _VIEW_MEETING_RE.search(handler)
                if m:
                    vm_match = m
                    title_link = a
                    continue
            if minutes_status is None:
                mm = _VIEW_MINUTES_RE.search(handler)
                if mm:
                    minutes_status = mm.group("status").strip().upper()
        if vm_match is None:
            continue
        if vm_match.group("status").strip() != "1":
            continue

        row_sid = vm_match.group("sid")
        mid = vm_match.group("mid")
        if row_sid != sid:
            continue

        when_text = _clean_text(tds[0]) or ""
        dates = sorted(all_dates(when_text))
        if not dates:
            continue
        when = dates[0]
        if since and when < since:
            continue

        time_match = _TIME_RE.search(when_text)
        meeting_time = time_match.group(1).upper() if time_match else None
        title = _clean_text(title_link)
        body = _clean_text(tds[3]) if len(tds) >= 4 else None

        detail = meeting_url(sid, mid)
        mins = meeting_url(sid, mid, minutes=True) if minutes_status == "PUBLISHED" else None
        uid = f"{portal}:{mid}"
        by_uid[uid] = PlatformMeeting(
            platform=PLATFORM,
            meeting_uid=uid,
            portal=portal,
            jurisdiction_id=jurisdiction_id,
            state_code=state_code,
            body_name=body,
            title=title,
            meeting_date=when,
            meeting_time=meeting_time,
            agenda_url=detail,
            minutes_url=mins,
            detail_url=detail,
            raw={
                "site_id": sid,
                "meeting_id": mid,
                "minutes_status": minutes_status,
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
    """Read one eBoard / Simbli site's public meeting listing (one HTTP GET)."""
    sid = site_id(url)
    result = PortalResult(
        platform=PLATFORM,
        portal=portal_name(sid) if sid else url,
        portal_url=listing_url(sid) if sid else url,
        jurisdiction_id=jurisdiction_id,
        state_code=state_code,
        found_via=found_via,
        data_center=data_center,
    )
    if sid is None:
        result.status, result.detail = "error", "not an eBoard/Simbli URL with ?S=<site_id>"
        return result
    try:
        resp = await http.get(listing_url(sid))
    except PlatformFetchError as exc:
        result.status, result.detail = exc.status, str(exc)[:500]
        return result
    result.meetings = parse_meetings(
        resp.text, sid=sid, since=since, jurisdiction_id=jurisdiction_id, state_code=state_code
    )
    result.status = "ok" if result.meetings else "empty"
    result.detail = f"{len(result.meetings)} meetings from {listing_url(sid)}"
    return result
