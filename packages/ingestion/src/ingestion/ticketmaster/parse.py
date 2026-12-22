"""Ticketmaster Discovery JSON to flat rows (#4556). Only what the site shows is kept, plus the raw object in bronze."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class TicketmasterVenue:
    ticketmaster_venue_id: str
    name: str
    address: str | None
    city: str | None
    state_code: str | None
    postal_code: str | None
    latitude: float | None
    longitude: float | None


@dataclass(frozen=True)
class TicketmasterEvent:
    ticketmaster_event_id: str
    name: str
    event_url: str | None
    local_date: date | None
    local_time: str | None
    date_tbd: bool
    status_code: str | None
    ticketmaster_venue_id: str | None
    classification_segment: str | None
    raw: dict[str, Any]


def _float(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _text(v: Any) -> str | None:
    s = str(v).strip() if v is not None else ""
    return s or None


def parse_venue(obj: dict[str, Any]) -> TicketmasterVenue | None:
    vid, name = _text(obj.get("id")), _text(obj.get("name"))
    if not vid or not name or obj.get("test"):
        return None
    loc = obj.get("location") or {}
    return TicketmasterVenue(
        ticketmaster_venue_id=vid,
        name=name,
        address=_text((obj.get("address") or {}).get("line1")),
        city=_text((obj.get("city") or {}).get("name")),
        state_code=_text((obj.get("state") or {}).get("stateCode")),
        postal_code=_text(obj.get("postalCode")),
        latitude=_float(loc.get("latitude")),
        longitude=_float(loc.get("longitude")),
    )


_TIME = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)(:[0-5]\d)?$")


def parse_event(obj: dict[str, Any]) -> TicketmasterEvent | None:
    eid, name = _text(obj.get("id")), _text(obj.get("name"))
    if not eid or not name or obj.get("test"):
        return None
    dates = obj.get("dates") or {}
    start = dates.get("start") or {}
    try:
        local_date = (
            date.fromisoformat(start["localDate"]) if start.get("localDate") else None
        )
    except ValueError:
        local_date = None
    raw_time = _text(start.get("localTime"))
    m = _TIME.match(raw_time or "")
    local_time = (
        f"{m.group(1)}:{m.group(2)}"
        if m and not start.get("timeTBA") and not start.get("noSpecificTime")
        else None
    )
    venues = (obj.get("_embedded") or {}).get("venues") or []
    classes = obj.get("classifications") or []
    primary = next(
        (c for c in classes if c.get("primary")), classes[0] if classes else {}
    )
    url = _text(obj.get("url"))
    return TicketmasterEvent(
        ticketmaster_event_id=eid,
        name=name,
        event_url=url if url and re.match(r"^https?://", url, re.IGNORECASE) else None,
        local_date=local_date,
        local_time=local_time,
        date_tbd=bool(start.get("dateTBD") or start.get("dateTBA")),
        status_code=_text((dates.get("status") or {}).get("code")),
        ticketmaster_venue_id=_text(venues[0].get("id")) if venues else None,
        classification_segment=_text((primary.get("segment") or {}).get("name")),
        raw=obj,
    )
