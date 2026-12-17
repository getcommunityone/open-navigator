"""Add-to-calendar for a public meeting (#2297): an ``.ics`` file plus Google and Outlook links.

Design: ``web_docs/docs/development/meeting-actions-and-conversions.md`` ("The calendar file").

- With a date and a time the source wrote, the event starts at that time in the place's time zone and ends two hours
  later. The source gives no end time, so the description says the end is an estimate.
- With a date only, it is an all-day event. A time is never made up.
- The time zone comes from the state, and only for a state that lies in one time zone. In a state split across zones
  (Texas, Florida, Indiana and others) we don't know the place's zone, so the time is written as local "floating" time:
  calendar apps show it at the clock time the source gave, in the reader's own zone. That is right for anyone who lives
  there and never shifts the meeting to a guessed zone.
- ``UID`` is ``meeting-<meeting_id>@open-navigator``, so adding the same meeting twice updates one entry.

Pure functions, no I/O: the API route (``api/routes/meeting_calendar.py``) and the MCP tools read the meeting and
call these.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

#: The source gives no end time; the calendar entry lasts this long and says so.
ASSUMED_DURATION = timedelta(hours=2)

END_TIME_NOTE = (
    "The end time is an estimate: the meeting notice gives only a start time."
)

#: States, DC and territories that lie wholly in one IANA time zone. A state split across zones is left out on
#: purpose (AK, AZ for the Navajo Nation, FL, ID, IN, KS, KY, MI, NE, NV, ND, OR, SD, TN, TX): its meetings get
#: floating local time rather than a guessed zone.
STATE_TIME_ZONES: dict[str, str] = {
    # Eastern
    "CT": "America/New_York",
    "DC": "America/New_York",
    "DE": "America/New_York",
    "GA": "America/New_York",
    "MA": "America/New_York",
    "MD": "America/New_York",
    "ME": "America/New_York",
    "NC": "America/New_York",
    "NH": "America/New_York",
    "NJ": "America/New_York",
    "NY": "America/New_York",
    "OH": "America/New_York",
    "PA": "America/New_York",
    "RI": "America/New_York",
    "SC": "America/New_York",
    "VA": "America/New_York",
    "VT": "America/New_York",
    "WV": "America/New_York",
    # Central
    "AL": "America/Chicago",
    "AR": "America/Chicago",
    "IA": "America/Chicago",
    "IL": "America/Chicago",
    "LA": "America/Chicago",
    "MN": "America/Chicago",
    "MO": "America/Chicago",
    "MS": "America/Chicago",
    "OK": "America/Chicago",
    "WI": "America/Chicago",
    # Mountain
    "CO": "America/Denver",
    "MT": "America/Denver",
    "NM": "America/Denver",
    "UT": "America/Denver",
    "WY": "America/Denver",
    # Pacific
    "CA": "America/Los_Angeles",
    "WA": "America/Los_Angeles",
    # Others
    "HI": "Pacific/Honolulu",
    "PR": "America/Puerto_Rico",
    "VI": "America/St_Thomas",
    "GU": "Pacific/Guam",
    "MP": "Pacific/Saipan",
    "AS": "Pacific/Pago_Pago",
}

_TIME_12H = re.compile(
    r"^\s*(\d{1,2})(?:[:.](\d{2}))?\s*([ap])\.?\s*m\.?(?=$|[^a-z])", re.IGNORECASE
)
_TIME_24H = re.compile(r"^\s*(\d{2}):(\d{2})(?::\d{2})?(?=$|[^\d])")
#: A US zone named after the time ("6:00 PM CST", "7 p.m. Eastern"). The notice's own zone wins over the state's.
_ZONE_SUFFIX = re.compile(
    r"\b(E[SD]?T|C[SD]?T|M[SD]?T|P[SD]?T|AK[SD]T|HST|Eastern|Central|Mountain|Pacific|Alaska|Hawaii)\b",
    re.IGNORECASE,
)
_ZONE_NAMES = {
    "E": "America/New_York",
    "C": "America/Chicago",
    "M": "America/Denver",
    "P": "America/Los_Angeles",
    "AK": "America/Anchorage",
    "H": "Pacific/Honolulu",
}
_NOON = re.compile(r"^\s*noon\b", re.IGNORECASE)


def state_time_zone(state_code: str | None) -> str | None:
    """The IANA zone for a state wholly in one zone, else None (unknown or split across zones)."""
    return STATE_TIME_ZONES.get((state_code or "").strip().upper()) or None


def parse_meeting_time(text: str | None) -> time | None:
    """The start time a meeting notice wrote ("6:00 PM", "6 p.m.", "18:30", "noon"), or None when it isn't one.

    Anything we can't read as one clear start time is None, and the meeting becomes an all-day entry, never a guessed
    time: "TBD", a phrase, a bare "7:00" with no am/pm (a council meeting at 7:00 is almost always 7 PM, but we don't
    guess), and a range whose start has no am/pm of its own ("6:00 to 8:00 PM"). A 24-hour time is read only in its
    unambiguous form: two-digit hour, as "18:30" or "09:00".
    """
    if not text:
        return None
    if _NOON.match(text):
        return time(12, 0)
    m = _TIME_12H.match(text)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2) or 0)
        if not 1 <= hour <= 12 or minute > 59:
            return None
        hour = hour % 12 + (12 if m.group(3).lower() == "p" else 0)
        return time(hour, minute)
    m = _TIME_24H.match(text)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        if (
            hour > 23
            or minute > 59
            or 1 <= hour <= 12
            and not m.group(1).startswith("0")
        ):
            return None  # "10:00" or "12:00" could be either half of the day
        return time(hour, minute)
    return None


def time_zone_hint(text: str | None, state_code: str | None = None) -> str | None:
    """The IANA zone a notice names after its time ("6:00 PM CST" -> America/Chicago), or None when it names none.

    Mountain time in Arizona is America/Phoenix (no daylight saving).
    """
    m = _ZONE_SUFFIX.search(text or "")
    if not m:
        return None
    word = m.group(1).upper()
    key = {"ALASKA": "AK", "HAWAII": "H"}.get(word) or (
        "AK" if word.startswith("AK") else word[0]
    )
    zone = _ZONE_NAMES.get(key)
    if zone == "America/Denver" and (state_code or "").upper() == "AZ":
        return "America/Phoenix"
    return zone


def meeting_time_zone(time_text: str | None, state_code: str | None) -> str | None:
    """The zone for a meeting: the one its notice names, else the state's when the state is wholly in one zone."""
    return time_zone_hint(time_text, state_code) or state_time_zone(state_code)


@dataclass(frozen=True)
class MeetingCalendarEvent:
    """One meeting, as the calendar entry shows it. Every field is a served value or None."""

    meeting_id: str
    meeting_date: date
    title: str
    start_time: time | None = None
    time_zone: str | None = None
    location: str | None = None
    source_url: str | None = None

    @property
    def all_day(self) -> bool:
        return self.start_time is None

    def starts_at(self) -> datetime | None:
        """Local start (tz-aware when the zone is known, naive floating time otherwise); None for all-day."""
        if self.start_time is None:
            return None
        tz = ZoneInfo(self.time_zone) if self.time_zone else None
        return datetime.combine(self.meeting_date, self.start_time, tzinfo=tz)

    def ends_at(self) -> datetime | None:
        start = self.starts_at()
        if start is None:
            return None
        # Wall-clock arithmetic, then re-attach the zone, so a meeting across a DST change still ends 2 clock hours on.
        naive_end = start.replace(tzinfo=None) + ASSUMED_DURATION
        return naive_end.replace(tzinfo=start.tzinfo)

    def description(self) -> str:
        parts = []
        if not self.all_day:
            parts.append(END_TIME_NOTE)
        if self.source_url:
            parts.append(f"Meeting notice: {self.source_url}")
        return "\n".join(parts)


# --- .ics -------------------------------------------------------------------------------------------------------------


def _escape(text: str) -> str:
    """RFC 5545 TEXT escaping."""
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\r", "\\n")
        .replace("\n", "\\n")
    )


def _fold(line: str) -> str:
    """Fold a content line at 75 octets (RFC 5545 3.1), never splitting a UTF-8 character."""
    out: list[str] = []
    current = ""
    limit = 75
    for ch in line:
        if len((current + ch).encode("utf-8")) > limit:
            out.append(current)
            current = " " + ch
            limit = 75
        else:
            current += ch
    out.append(current)
    return "\r\n".join(out)


def _offset(delta: timedelta | None) -> str:
    total = int((delta or timedelta(0)).total_seconds())
    sign = "+" if total >= 0 else "-"
    total = abs(total)
    return f"{sign}{total // 3600:02d}{(total % 3600) // 60:02d}"


def _transitions(
    zone: ZoneInfo, year: int
) -> list[tuple[datetime, timedelta, timedelta]]:
    """UTC instants in ``year`` where the zone's offset changes, with the offsets before and after."""
    found = []
    start = datetime(year, 1, 1, tzinfo=timezone.utc)
    step = timedelta(days=1)
    prev = start.astimezone(zone).utcoffset()
    t = start
    while t.year == year:
        nxt = t + step
        off = nxt.astimezone(zone).utcoffset()
        if off != prev:
            lo, hi = t, nxt  # binary search to the minute
            while hi - lo > timedelta(minutes=1):
                mid = lo + (hi - lo) / 2
                if mid.astimezone(zone).utcoffset() == prev:
                    lo = mid
                else:
                    hi = mid
            found.append((hi.replace(second=0, microsecond=0), prev, off))
            prev = off
        t = nxt
    return found


def _vtimezone(tz_name: str, year: int) -> list[str]:
    """A VTIMEZONE for ``tz_name`` covering ``year`` (RFC 5545 requires one for every TZID used)."""
    zone = ZoneInfo(tz_name)
    lines = ["BEGIN:VTIMEZONE", f"TZID:{tz_name}"]
    changes = _transitions(zone, year)
    if not changes:
        jan = datetime(year, 1, 1, 12, tzinfo=zone)
        off = _offset(jan.utcoffset())
        lines += [
            "BEGIN:STANDARD",
            f"DTSTART:{year}0101T000000",
            f"TZOFFSETFROM:{off}",
            f"TZOFFSETTO:{off}",
            f"TZNAME:{jan.tzname()}",
            "END:STANDARD",
        ]
    for instant, before, after in changes:
        kind = "DAYLIGHT" if after > before else "STANDARD"
        local_before = (instant + before).replace(
            tzinfo=None
        )  # wall clock just as the change happens, old offset
        lines += [
            f"BEGIN:{kind}",
            f"DTSTART:{local_before:%Y%m%dT%H%M%S}",
            f"TZOFFSETFROM:{_offset(before)}",
            f"TZOFFSETTO:{_offset(after)}",
            f"TZNAME:{instant.astimezone(zone).tzname()}",
            f"END:{kind}",
        ]
    lines.append("END:VTIMEZONE")
    return lines


def build_ics(event: MeetingCalendarEvent, *, now: datetime | None = None) -> str:
    """The ``text/calendar`` body for one meeting: one VEVENT, CRLF line ends, folded lines."""
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CommunityOne Navigator//Meeting calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    start, end = event.starts_at(), event.ends_at()
    if start is not None and event.time_zone:
        lines += _vtimezone(event.time_zone, event.meeting_date.year)
    lines += [
        "BEGIN:VEVENT",
        f"UID:meeting-{event.meeting_id}@open-navigator",
        f"DTSTAMP:{stamp:%Y%m%dT%H%M%SZ}",
    ]
    if start is None or end is None:
        lines += [
            f"DTSTART;VALUE=DATE:{event.meeting_date:%Y%m%d}",
            f"DTEND;VALUE=DATE:{event.meeting_date + timedelta(days=1):%Y%m%d}",
        ]
    elif event.time_zone:
        lines += [
            f"DTSTART;TZID={event.time_zone}:{start:%Y%m%dT%H%M%S}",
            f"DTEND;TZID={event.time_zone}:{end:%Y%m%dT%H%M%S}",
        ]
    else:  # floating local time
        lines += [f"DTSTART:{start:%Y%m%dT%H%M%S}", f"DTEND:{end:%Y%m%dT%H%M%S}"]
    lines.append(f"SUMMARY:{_escape(event.title)}")
    if event.location:
        lines.append(f"LOCATION:{_escape(event.location)}")
    description = event.description()
    if description:
        lines.append(f"DESCRIPTION:{_escape(description)}")
    if event.source_url:
        lines.append("URL:" + re.sub(r"[\r\n]", "", event.source_url))
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


# --- Google and Outlook links -----------------------------------------------------------------------------------------


def google_calendar_url(event: MeetingCalendarEvent) -> str:
    """Google Calendar's "add event" link with the same fields as the ``.ics``."""
    start, end = event.starts_at(), event.ends_at()
    params: dict[str, str] = {"action": "TEMPLATE", "text": event.title}
    if start is None or end is None:
        params["dates"] = (
            f"{event.meeting_date:%Y%m%d}/{event.meeting_date + timedelta(days=1):%Y%m%d}"
        )
    else:
        # Local wall-clock times; with a known zone, ctz tells Google which one. Without it, Google reads them in the
        # reader's own zone, the same as the floating .ics.
        params["dates"] = f"{start:%Y%m%dT%H%M%S}/{end:%Y%m%dT%H%M%S}"
        if event.time_zone:
            params["ctz"] = event.time_zone
    if event.location:
        params["location"] = event.location
    description = event.description()
    if description:
        params["details"] = description
    return "https://calendar.google.com/calendar/render?" + urlencode(params)


def outlook_calendar_url(event: MeetingCalendarEvent) -> str:
    """Outlook on the web's "add event" link with the same fields as the ``.ics``."""
    start, end = event.starts_at(), event.ends_at()
    params: dict[str, str] = {
        "path": "/calendar/action/compose",
        "rru": "addevent",
        "subject": event.title,
    }
    if start is None or end is None:
        params.update(
            startdt=event.meeting_date.isoformat(),
            enddt=(event.meeting_date + timedelta(days=1)).isoformat(),
            allday="true",
        )
    else:
        # isoformat carries the UTC offset when the zone is known; floating time has none.
        params.update(startdt=start.isoformat(), enddt=end.isoformat(), allday="false")
    if event.location:
        params["location"] = event.location
    description = event.description()
    if description:
        params["body"] = description
    return "https://outlook.live.com/calendar/0/deeplink/compose?" + urlencode(params)
