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

from navigator_mcp.scripts import (
    DO_AVOID_NOTE,
    GO_PURPOSES,
    GUIDANCE_KEYS,
    GUIDE_CREDITS,
    ROLES,
    SCRIPTS_VERSION,
    family_member_guide,
    know_before_you,
    know_before_you_go,
    render_resident,
    role_guide,
    self_support_guide,
)

ACTIONS_VERSION = "1.1.0"
MAPS_DIR = "https://www.google.com/maps/dir/"
TRAVEL_MODES = ("driving", "walking", "bicycling", "transit")
CHANNELS = ("call", "text", "email")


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
    purpose: str | None = None,
) -> dict[str, Any]:
    if purpose is not None and purpose not in GO_PURPOSES:
        raise ActionError(f"purpose must be one of: {', '.join(GO_PURPOSES)}")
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
        **({"know_before_you_go": know_before_you_go(purpose)} if purpose else {}),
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
    """The resident_to_official scripts (templates in navigator_mcp.scripts, #2526)."""
    who = (official or {}).get("name") or "the council"
    office = (official or {}).get("office")
    to = f"{who}, {office}" if office and who != "the council" else who
    return render_resident(place_name, topic_name, to, who, _meeting_line(meeting))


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
        "scripts_version": SCRIPTS_VERSION,
        "role": "resident_to_official",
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


FAMILY_NEEDS = ("mental_health", "addiction")


def _split_guidance(out: dict[str, Any], include: bool, role: str) -> dict[str, Any]:
    """Move guidance out of the top level (#2573): `script` stays the words to send, and guidance never rides in it.
    Each role's do and avoid lists (#2582) join it."""
    for k in ("do", "avoid"):
        if ROLES[role].get(k):
            out[k] = [dict(x) for x in ROLES[role][k]]
    guidance = {k: out.pop(k) for k in GUIDANCE_KEYS if out.get(k)}
    if "do" in guidance or "avoid" in guidance:
        guidance["note"] = DO_AVOID_NOTE
    out.pop("check_in_text", None)  # the same words as `script` on the text channel
    out["guidance_available"] = bool(guidance)
    if include and guidance:
        out["guidance"] = {"title": know_before_you([out["channel"]]), **guidance}
    return out


def get_script(
    role: str,
    channel: str | None = None,
    *,
    official: str | None = None,
    need: str | None = None,
    issue: Any = None,
    help_for: Any = None,
    include_guidance: bool = True,
) -> dict[str, Any]:
    """A script for one role (#2526). ``issue`` is a callable returning the local_issue result (resident_to_official);
    ``help_for(need)`` returns find_help results near the place, or None when no place was given (family_member)."""
    if role not in ROLES:
        raise ActionError(f"role must be one of: {', '.join(ROLES)}")
    spec = ROLES[role]
    channel = channel or spec["channels"][0]
    if channel not in spec["channels"]:
        raise ActionError(f"role {role} supports: {', '.join(spec['channels'])}")
    if role == "resident_to_official":
        if issue is None:
            raise ActionError("resident_to_official needs a place and a topic.")
        out = contact_script(issue(), channel, official)
        out["source"] = spec["source"]
        out.setdefault("channel", channel)
        return _split_guidance(out, include_guidance, role)
    if role == "self_seeking_support":
        return _split_guidance({
            "version": ACTIONS_VERSION,
            "scripts_version": SCRIPTS_VERSION,
            "role": role,
            "channel": channel,
            "label": spec["label"],
            **self_support_guide(),
            "notes": [
                "If you are in danger now, call 911.",
                "Nothing you share here is asked for or kept by Open Navigator.",
            ],
        }, include_guidance, role)
    if role in GUIDE_CREDITS:  # the three roles from outside training resources (#2540)
        g = role_guide(role)
        notes = ["Nothing about the person you are helping is asked for or kept.", "In an emergency, call 911."]
        resources: list[dict[str, Any]] = []
        if role == "helping_someone_homeless":
            found = help_for("shelter") if help_for is not None else None
            if found is not None:
                resources = list(found.get("results") or found.get("items") or [])
                extra = list(found.get("notes") or []) + ([found["note"]] if found.get("note") else [])
                notes.extend(n for n in extra if n not in notes)
            else:
                notes.append("Give a place to add shelters near it, with directions.")
        templates = g.pop("templates")
        return _split_guidance({
            "version": ACTIONS_VERSION,
            "scripts_version": SCRIPTS_VERSION,
            "role": role,
            "channel": channel,
            "label": spec["label"],
            **g,
            "script": templates.get(channel),
            "resources": resources,
            "notes": notes,
        }, include_guidance, role)
    # family_member
    need = need or "mental_health"
    if need not in FAMILY_NEEDS:
        raise ActionError(f"need must be one of: {', '.join(FAMILY_NEEDS)}")
    guide = family_member_guide()
    notes = [
        "Nothing about your loved one is asked for or kept.",
        "In an emergency, call 911. For a mental health or substance use crisis, call or text 988.",
    ]
    resources: list[dict[str, Any]] = []
    found = help_for(need) if help_for is not None else None
    if found is not None:
        resources = [r for r in found.get("results") or found.get("items") or [] if r.get("kind") != "hotline"]
        extra = list(found.get("notes") or []) + ([found["note"]] if found.get("note") else [])
        notes.extend(n for n in extra if n not in notes)
    else:
        notes.append("Give a place to add treatment options near it, with directions.")
    return _split_guidance({
        "version": ACTIONS_VERSION,
        "scripts_version": SCRIPTS_VERSION,
        "role": role,
        "channel": channel,
        "label": spec["label"],
        **guide,
        "script": guide["check_in_text"] if channel == "text" else None,
        "need": need,
        "resources": resources,
        "notes": notes,
    }, include_guidance, role)
