"""Write, call or attend (#2297, step 4): the three action tools and their identity-free conversion events.

``draft_letter`` and ``call_script`` take their recipient only from ``/api/officials/contacts`` (current officials'
official email or phone). ``attend_meeting`` reads the API's own ``calendar.ics``. Nothing is sent, called or stored:
the person does that themselves. Every missing value is null with a note, never filled in.

Events go to ``POST /api/conversion-events`` with the closed attribute list only (action, step, surface, topic_slug,
state_code, jurisdiction_id, meeting_id, calendar). No letter text, stance, name, email, phone or address is ever sent.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from loguru import logger

from navigator_mcp.actions import directions_url
from navigator_mcp.api import SITE_BASE, APIError
from navigator_mcp.help import ACTIVE_TOPICS
from navigator_mcp.tools import Ctx, ToolError, _place, _with_attribution

EVENT_PATH = "/api/conversion-events"
EVENT_KEYS = ("action", "step", "surface", "topic_slug", "state_code", "jurisdiction_id", "meeting_id", "calendar")
_MEETING_ID = re.compile(r"^(?:[0-9a-f]{32}|\d{1,10})$")
MAX_POINTS = 5
MAX_TEXT = 500


def record_event(ctx: Ctx, action: str, step: str, **attrs: str | None) -> bool:
    """Send one identity-free event. Only the closed attribute list is accepted; anything else is a bug."""
    unknown = set(attrs) - set(EVENT_KEYS)
    if unknown:
        raise ValueError(f"not an event attribute: {sorted(unknown)}")
    body = {"action": action, "step": step, "surface": "mcp", **{k: v for k, v in attrs.items() if v}}
    poster = getattr(ctx.api, "post_event", None)
    if not poster:
        return False
    try:
        return bool(poster(EVENT_PATH, body))
    except Exception as err:  # noqa: BLE001 - counting must never break the tool
        logger.warning("conversion event not sent: {}", err.__class__.__name__)
        return False


def _check_meeting_id(meeting_id: str | None) -> str | None:
    if meeting_id is None or meeting_id == "":
        return None
    mid = str(meeting_id).strip().lower()
    if not _MEETING_ID.match(mid):
        raise ToolError("meeting_id is a topic_upcoming_id (32 hex characters) or an event_meeting_id (digits).")
    return mid


def _topic(topic: str | None) -> str | None:
    if not topic:
        return None
    slug = topic.strip().lower()
    if slug not in ACTIVE_TOPICS:
        raise ToolError(f"topic must be one of: {', '.join(ACTIVE_TOPICS)}")
    return slug


def _officials(ctx: Ctx, where) -> list[dict[str, Any]]:
    """Current officials with an official contact, from the officials endpoint only."""
    if not where.state_code:
        return []
    try:
        body = ctx.api.get_json("/api/officials/contacts", {"state": where.state_code, "city": where.name, "limit": 10})
    except APIError:
        return []
    return list((body or {}).get("officials") or []) if (body or {}).get("available", True) else []


def _item(ctx: Ctx, where, slug: str | None, meeting_id: str | None) -> dict[str, Any] | None:
    """The agenda item the action is about: the meeting's calendar entry, else the topic's next upcoming item."""
    if meeting_id:
        ev = _read_ics(ctx, meeting_id)
        if ev:
            return {"title": ev["title"], "date": ev["date"], "url": ev["url"] or f"{SITE_BASE}/meetings/{meeting_id}"}
    if slug:
        try:
            body = ctx.api.get_json(f"/api/topics/{slug}/upcoming", {"state": where.state_code, "city": where.name, "limit": 1})
        except APIError:
            return None
        first = ((body or {}).get("items") or [None])[0]
        if first:
            return {"title": first.get("title"), "date": first.get("date"), "url": first.get("source_url")}
    return None


def _clean(text: str | None, limit: int = MAX_TEXT) -> str | None:
    t = re.sub(r"\s+", " ", text or "").strip()
    return t[:limit] or None


def draft_letter(
    ctx: Ctx,
    place: str,
    meeting_id: str | None = None,
    topic: str | None = None,
    stance: str | None = None,
    points: list[str] | None = None,
) -> dict[str, Any]:
    mid, slug = _check_meeting_id(meeting_id), _topic(topic)
    if not (mid or slug):
        raise ToolError("Give a meeting_id or a topic.")
    where = _place(ctx, place)
    item = _item(ctx, where, slug, mid)
    officials = [o for o in _officials(ctx, where) if o.get("email")]
    notes = ["You send this yourself, from your own email. Nothing is sent or stored by this server."]
    recipient = None
    if officials:
        o = officials[0]
        recipient = {
            "name": o.get("name"), "title": o.get("office"), "email": o.get("email"), "mailing_address": None,
            "source_url": o.get("source_url") or o.get("contact_url"),
        }
    else:
        notes.append(f"We have no official email on record for {where.name}'s officials, so there is no recipient. "
                     "Use the government's own contact page.")
    if not item:
        notes.append("We found no agenda item to name; edit the letter to say which item you mean.")
    pts = [p for p in (_clean(x, 200) for x in (points or [])[:MAX_POINTS]) if p]
    when = f" on {item['date']}" if item and item.get("date") else ""
    about = f"{item['title']}{when}" if item and item.get("title") else "an item on your agenda"
    salutation = f"Dear {recipient['title'] or ''} {recipient['name']}," if recipient else "Dear Council Members,"
    lines = [re.sub(r" +", " ", salutation), "", f"I am writing about {about} in {where.name}."]
    if _clean(stance, 200):
        lines.append(f"My view: {_clean(stance, 200)}.")
    if pts:
        lines += ["", "What I would like you to consider:"] + [f"- {p}" for p in pts]
    lines += ["", "Thank you for your time and service.", "", "[Your name]"]
    record_event(ctx, "letter", "drafted", topic_slug=slug, state_code=where.state_code,
                 jurisdiction_id=where.jurisdiction_id, meeting_id=mid)
    return _with_attribution(
        {"letter": "\n".join(lines), "recipient": recipient, "item": item, "notes": notes,
         "place": {"jurisdiction_id": where.jurisdiction_id, "name": where.name, "state_code": where.state_code}},
        None,
    )


def call_script(ctx: Ctx, place: str, meeting_id: str | None = None, topic: str | None = None) -> dict[str, Any]:
    mid, slug = _check_meeting_id(meeting_id), _topic(topic)
    if not (mid or slug):
        raise ToolError("Give a meeting_id or a topic.")
    where = _place(ctx, place)
    item = _item(ctx, where, slug, mid)
    notes = ["You call yourself. Nothing is dialled or recorded by this server."]
    officials = [o for o in _officials(ctx, where) if o.get("phone")]
    recipient, phone = None, None
    if officials:
        o = officials[0]
        phone = o["phone"]
        recipient = {"name": o.get("name"), "title": o.get("office"), "source_url": o.get("source_url") or o.get("contact_url")}
    else:
        notes.append(f"We have no official office phone on record for {where.name}'s officials. "
                     "Use the government's own contact page.")
    about = f"{item['title']}" if item and item.get("title") else "an item on the agenda"
    script = (f"Hello, my name is [your name] and I live in {where.name}. I am calling about {about}. "
              "I would like to ask: [your question or request]. Thank you.")
    record_event(ctx, "call", "script_viewed", topic_slug=slug, state_code=where.state_code,
                 jurisdiction_id=where.jurisdiction_id, meeting_id=mid)
    return _with_attribution({"phone": phone, "recipient": recipient, "script": script, "item": item, "notes": notes}, None)


# --- attend: read the API's own calendar.ics ----------------------------------------------------------------------


def _unfold(text: str) -> list[str]:
    return re.sub(r"\r?\n[ \t]", "", text).splitlines()


def _unescape(v: str) -> str:
    return re.sub(r"\\([,;\\])", r"\1", v.replace("\\n", "\n").replace("\\N", "\n"))


def _read_ics(ctx: Ctx, meeting_id: str) -> dict[str, Any] | None:
    try:
        raw = ctx.api.get_bytes(f"/api/meetings/{meeting_id}/calendar.ics", None, 1_000_000)
    except APIError:
        return None
    fields: dict[str, tuple[dict[str, str], str]] = {}
    inside = False
    for line in _unfold(raw.decode("utf-8", "replace")):
        if line == "BEGIN:VEVENT":
            inside = True
        elif line == "END:VEVENT":
            break
        elif inside and ":" in line:
            head, value = line.split(":", 1)
            name, *params = head.split(";")
            fields[name.upper()] = (dict(p.split("=", 1) for p in params if "=" in p), _unescape(value))
    start = fields.get("DTSTART")
    if not start:
        return None
    params, value = start
    all_day = params.get("VALUE") == "DATE" or "T" not in value
    day = datetime.strptime(value[:8], "%Y%m%d").date()
    starts = None if all_day else datetime.strptime(value[:15], "%Y%m%dT%H%M%S")
    zone = params.get("TZID")
    return {
        "title": fields.get("SUMMARY", ({}, ""))[1] or None,
        "date": day.isoformat(),
        "starts_at": starts.isoformat() if starts else None,
        "time_zone": zone,
        "all_day": all_day,
        "location": fields.get("LOCATION", ({}, ""))[1] or None,
        "url": fields.get("URL", ({}, ""))[1] or None,
        "description": fields.get("DESCRIPTION", ({}, ""))[1] or None,
        "_day": day,
        "_start": starts,
    }


def _calendar_links(ev: dict[str, Any]) -> tuple[str, str]:
    day: date = ev["_day"]
    start: datetime | None = ev["_start"]
    if start:
        end = start + timedelta(hours=2)  # the source gives no end time; the .ics description says so too
        g_dates = f"{start:%Y%m%dT%H%M%S}/{end:%Y%m%dT%H%M%S}"
        o_start, o_end, all_day = start.isoformat(), end.isoformat(), "false"
    else:
        g_dates = f"{day:%Y%m%d}/{day + timedelta(days=1):%Y%m%d}"
        o_start, o_end, all_day = day.isoformat(), (day + timedelta(days=1)).isoformat(), "true"
    g = {"action": "TEMPLATE", "text": ev["title"] or "Public meeting", "dates": g_dates}
    o = {"path": "/calendar/action/compose", "rru": "addevent", "subject": ev["title"] or "Public meeting",
         "startdt": o_start, "enddt": o_end, "allday": all_day}
    if ev["time_zone"]:
        g["ctz"] = ev["time_zone"]
    for params, key in ((g, "location"), (o, "location")):
        if ev["location"]:
            params[key] = ev["location"]
    if ev["description"]:
        g["details"] = o["body"] = ev["description"]
    return ("https://calendar.google.com/calendar/render?" + urlencode(g),
            "https://outlook.live.com/calendar/0/deeplink/compose?" + urlencode(o))


def attend_meeting(ctx: Ctx, meeting_id: str) -> dict[str, Any]:
    mid = _check_meeting_id(meeting_id)
    if not mid:
        raise ToolError("meeting_id is required.")
    ev = _read_ics(ctx, mid)
    if ev is None:
        raise ToolError("We have no upcoming meeting with that id to attend. A meeting that has passed can't be attended.")
    google, outlook = _calendar_links(ev)
    notes = []
    if ev["all_day"]:
        notes.append("The notice gave no clear start time, so the calendar entry is all-day. Check the agenda for the time.")
    if not ev["location"]:
        notes.append("The notice gave no location, so there is no directions link. Check the agenda.")
    record_event(ctx, "attend", "opened", meeting_id=mid)
    return _with_attribution(
        {
            "meeting_id": mid, "title": ev["title"], "date": ev["date"], "starts_at": ev["starts_at"],
            "time_zone": ev["time_zone"], "all_day": ev["all_day"], "location": ev["location"],
            "directions_url": directions_url(None, ev["location"]) if ev["location"] else None,
            "comment": None,
            "ics_url": f"{ctx.api.base_url}/api/meetings/{mid}/calendar.ics" if hasattr(ctx.api, "base_url") else None,
            "google_calendar_url": google, "outlook_calendar_url": outlook, "source_url": ev["url"],
        },
        notes + ["Check the agenda or notice (source_url) for how to give public comment and any sign-up deadline; we hold none yet."],
    )
