"""Act on what the help tools found (#2522, part of #2294 and #2297): directions, and standard call, text and email scripts.

* ``directions_url`` / ``get_directions``: a Google Maps directions link in the public Maps URLs format
  (``https://www.google.com/maps/dir/?api=1&destination=...``). Free, no key; it opens in the browser or the phone's
  Maps app. No starting point is sent: the person's device picks it, so we never handle their location.
* ``contact_script``: a standard call, text or email script to an official about one topic, built from real data
  (the topic, the next meeting with its directions link, the official's office phone or email). A call script ends
  with follow-up links to the same office: an ``sms:`` text and a ``mailto:`` email. The person's name and view stay
  as placeholders. Nothing is sent: these are text and links the person uses themselves (AGENTS.md, "Contact").
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote, urlencode

ACTIONS_VERSION = "1.0.0"
MAPS_DIR = "https://www.google.com/maps/dir/"
TRAVEL_MODES = ("driving", "walking", "bicycling", "transit")
CHANNELS = ("call", "text", "email")
NAME = "[your name]"
WHERE_YOU_LIVE = "[your street or neighborhood]"
ASK = "[what you want them to do]"


class ActionError(ValueError):
    """A bad request to an action tool."""


def directions_url(
    name: str | None = None,
    address: str | None = None,
    city: str | None = None,
    state: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    travel_mode: str | None = None,
) -> str | None:
    """A Google Maps directions link to a place, or None when there is nothing to route to.

    Coordinates win when both are given; otherwise the destination is "name, address, city, state" (blank parts
    dropped). A name alone is not routed: it is too ambiguous to send someone to.
    """
    if latitude is not None and longitude is not None:
        destination = f"{latitude:.6f},{longitude:.6f}"
    else:
        if not (address or "").strip():
            return None
        parts = [p.strip() for p in (name, address, city, state) if p and p.strip()]
        destination = ", ".join(dict.fromkeys(parts))
    params = {"api": "1", "destination": destination}
    if travel_mode:
        if travel_mode not in TRAVEL_MODES:
            raise ActionError(f"travel_mode must be one of: {', '.join(TRAVEL_MODES)}")
        params["travelmode"] = travel_mode
    return MAPS_DIR + "?" + urlencode(params, quote_via=quote)


def get_directions(
    name: str | None = None,
    address: str | None = None,
    city: str | None = None,
    state: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    travel_mode: str | None = None,
) -> dict[str, Any]:
    if (latitude is None) != (longitude is None):
        raise ActionError("Give both latitude and longitude, or neither.")
    url = directions_url(name, address, city, state, latitude, longitude, travel_mode)
    if url is None:
        raise ActionError("Give a street address (with the city if you can), or latitude and longitude.")
    destination = (
        f"{latitude:.6f},{longitude:.6f}"
        if latitude is not None
        else ", ".join(p for p in (name, address, city, state) if p)
    )
    return {
        "version": ACTIONS_VERSION,
        "directions_url": url,
        "destination": destination,
        "travel_mode": travel_mode,
        "note": "Opens Google Maps directions from the person's current location. No starting point is sent.",
    }


def _digits(phone: str | None) -> str | None:
    if not phone:
        return None
    d = re.sub(r"[^\d+]", "", phone)
    return d or None


def _sms_url(phone: str | None, body: str) -> str | None:
    d = _digits(phone)
    return f"sms:{d}?&body={quote(body)}" if d else None


def _mailto_url(email: str | None, subject: str, body: str) -> str | None:
    if not email:
        return None
    return f"mailto:{email}?subject={quote(subject)}&body={quote(body)}"


def _pick_official(officials: list[dict[str, Any]], channel: str, wanted: str | None) -> dict[str, Any] | None:
    if wanted:
        w = wanted.strip().lower()
        hits = [o for o in officials if w in (o.get("name") or "").lower() or w in (o.get("office") or "").lower()]
        officials = hits or []
    need = "email" if channel == "email" else "phone"
    with_contact = [o for o in officials if o.get(need)]
    return (with_contact or officials or [None])[0]


def _meeting_line(m: dict[str, Any] | None) -> str:
    if not m:
        return ""
    when = " ".join(p for p in (m.get("date"), m.get("time")) if p)
    where = m.get("location")
    body = m.get("body") or "The council"
    line = f"{body} meets on {when}" if when else f"{body} meets next"
    if where:
        line += f" at {where}"
    if m.get("directions_url"):
        line += f" (directions: {m['directions_url']})"
    return line + "."


def build_scripts(
    place_name: str, topic_name: str, official: dict[str, Any] | None, meeting: dict[str, Any] | None
) -> dict[str, str]:
    """The three standard scripts, with placeholders for the person's own name and view."""
    who = (official or {}).get("name") or "the council"
    office = (official or {}).get("office")
    to = f"{who}, {office}" if office and who != "the council" else who
    meeting_line = _meeting_line(meeting)
    call = (
        f"Hello, may I leave a message for {to}? My name is {NAME} and I live at {WHERE_YOU_LIVE} in {place_name}. "
        f"I'm calling about {topic_name}. I'd like {who} to {ASK}. "
        + (f"{meeting_line} I plan to follow it. " if meeting_line else "")
        + "Could you tell me the best way to stay updated? Thank you."
    )
    text = (
        f"Hi, this is {NAME}, a {place_name} resident. About {topic_name}: please {ASK}. "
        + (f"{meeting_line} " if meeting_line else "")
        + "Thank you."
    )
    email = (
        f"Dear {who},\n\nMy name is {NAME} and I live at {WHERE_YOU_LIVE} in {place_name}. "
        f"I'm writing about {topic_name}. I'd like you to {ASK}.\n\n"
        + (f"{meeting_line}\n\n" if meeting_line else "")
        + f"Thank you for your time.\n\n{NAME}"
    )
    return {"call": call, "text": text, "email": email, "subject": f"{topic_name} in {place_name}"}


def contact_script(issue: dict[str, Any], channel: str, official: str | None = None) -> dict[str, Any]:
    """A standard script from a local_issue result (#2294). Nothing is sent."""
    if channel not in CHANNELS:
        raise ActionError(f"channel must be one of: {', '.join(CHANNELS)}")
    place_name = (issue.get("place") or {}).get("name") or "my city"
    topic_name = issue.get("topic_name") or "this issue"
    officials = (issue.get("who_decides") or {}).get("items") or []
    meetings = (issue.get("next") or {}).get("items") or []
    meeting = next((m for m in meetings if m.get("kind", "meeting") == "meeting"), meetings[0] if meetings else None)
    to = _pick_official(officials, channel, official)
    s = build_scripts(place_name, topic_name, to, meeting)
    phone, email = (to or {}).get("phone"), (to or {}).get("email")
    follow_up = {"text_url": _sms_url(phone, s["text"]), "email_url": _mailto_url(email, s["subject"], s["email"])}
    notes = []
    if to is None:
        notes.append("No official contact is on record for this place yet; the script is addressed to the council.")
    elif channel == "call" and not phone:
        notes.append("No office phone is on record for this official; use the contact page or email instead.")
    elif channel == "email" and not email:
        notes.append("No office email is on record for this official; use the contact page or phone instead.")
    if meeting is None:
        notes.append("No upcoming meeting on this topic is on record, so the script doesn't name one.")
    notes.append("Fill in the bracketed parts in your own words. Nothing has been sent.")
    return {
        "version": ACTIONS_VERSION,
        "channel": channel,
        "to": None if to is None else {k: to.get(k) for k in ("name", "office", "phone", "email", "contact_url")},
        "script": s[channel],
        "subject": s["subject"] if channel == "email" else None,
        "call_url": f"tel:{_digits(phone)}" if channel == "call" and _digits(phone) else None,
        "follow_up": follow_up if channel == "call" else None,
        "text_url": follow_up["text_url"] if channel == "text" else None,
        "email_url": follow_up["email_url"] if channel == "email" else None,
        "next_meeting": None if meeting is None else {
            "date": meeting.get("date"), "time": meeting.get("time"), "body": meeting.get("body"),
            "location": meeting.get("location"), "directions_url": meeting.get("directions_url"),
            "source_url": meeting.get("source_url"),
        },
        "notes": notes,
    }
