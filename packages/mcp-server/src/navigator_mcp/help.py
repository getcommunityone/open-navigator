"""Help near a place: the ``find_help`` tool (#2294).

Design: ``web_docs/docs/development/help-agent-design.md``. One need per call. The answer is real listings from
``GET /api/homeless-resources`` (shelters, food, health centers, benefit offices; each with its source and date), the
public crisis lines that fit the need (211, 988), or ``available: false`` with what to do instead. Nothing is invented.

Privacy: a ``latitude``/``longitude`` the person gives is passed to the API for this one call and is not kept, logged
or returned. Domestic violence shelters never come back with an address or a distance.
"""

from __future__ import annotations

import math
import re
from typing import Any

from navigator_mcp.actions import directions_url, trip_plan
from navigator_mcp.api import APIError
from navigator_mcp.scripts import know_before_you_go

FIND_HELP_VERSION = "1.2.0"

# need -> the service tag in homeless_resource.service_tags
NEED_TAGS: dict[str, str] = {
    "shelter": "shelter",
    "food": "food_pantry",
    "health_care": "health_care",
    "women": "women",
    "pets_allowed": "pets_allowed",
    "benefits": "benefits_help",
}
# Needs in the design whose source isn't loaded yet (follow-up issues).
NOT_YET: dict[str, str] = {
    "mental_health": "SAMHSA treatment locations, #2354",
    "addiction": "SAMHSA treatment locations, #2354",
    "dental": "HRSA dental services, not loaded yet",
    "jobs": "jobs near a place, #2356",
}
NEEDS = tuple(NEED_TAGS) + tuple(NOT_YET)
# How a need reads in a sentence ("No food help found in Tuscaloosa").
NEED_LABELS: dict[str, str] = {
    "shelter": "shelters",
    "food": "food help",
    "health_care": "health centers",
    "women": "women's shelters or services",
    "pets_allowed": "places that take pets",
    "benefits": "benefits offices",
    "mental_health": "mental health care",
    "addiction": "addiction treatment",
    "dental": "dental care",
    "jobs": "job listings",
}

LINE_211 = {
    "name": "211",
    "kind": "hotline",
    "phone": "211",
    "url": "https://www.211.org",
    "what": "Local help with housing, food, utilities and more, from a person who knows the area.",
}
LINE_988 = {
    "name": "988 Suicide & Crisis Lifeline",
    "kind": "hotline",
    "phone": "988",
    "url": "https://988lifeline.org",
    "what": "Call or text 988, any time, for mental health or substance use crisis support.",
}
# Crisis Text Line (#2530): the name, keyword and number exactly as its brand guidelines give them.
LINE_CRISIS_TEXT = {
    "name": "Crisis Text Line",
    "kind": "hotline",
    "phone": None,
    "text": "Text HOME to 741741",
    "url": "https://www.crisistextline.org/",
    "what": "Free, 24/7 and confidential, with a volunteer Crisis Counselor. Text HOLA to 741741 in Spanish.",
}
CRISIS_NEEDS = {"mental_health", "addiction"}
DEFAULT_RADIUS_MILES = 25.0


def _hotlines(need: str) -> list[dict[str, Any]]:
    return [LINE_988, LINE_CRISIS_TEXT, LINE_211] if need in CRISIS_NEEDS else [LINE_211]


def faith_label(is_faith_based: Any, affiliation: Any) -> str | None:
    """The neutral label shown next to a faith-based provider's name (#2319): "Faith-based (Catholic Charities)".

    None when the flag isn't true (unknown is not "secular", and nothing is said). Describes the organization only.
    """
    if is_faith_based is not True:
        return None
    return f"Faith-based ({affiliation})" if affiliation else "Faith-based"


def _item(row: dict[str, Any]) -> dict[str, Any]:
    withheld = bool(row.get("location_withheld"))
    return {
        "name": row.get("name"),
        # #2319: the organization's faith-based flag (true, or null when unknown) and named network; never a ranking.
        "faith_based": True if row.get("is_faith_based") is True else None,
        "faith_affiliation": row.get("faith_affiliation") if row.get("is_faith_based") is True else None,
        "faith_label": faith_label(row.get("is_faith_based"), row.get("faith_affiliation")),
        "kind": row.get("resource_type"),
        "url": row.get("website_url"),
        "phone": row.get("phone"),
        # A domestic violence shelter keeps its location private: city only, never a street or a distance.
        "address": None if withheld else row.get("address"),
        # #2581: the suite, floor or building the source wrote; null when it names none.
        "where_inside": None if withheld else row.get("where_inside"),
        # #2522: a Google Maps directions link; never for a withheld (domestic violence) location.
        "directions_url": None if withheld else directions_url(
            row.get("name"), row.get("address"), row.get("city"), row.get("state_code"),
            row.get("latitude"), row.get("longitude"),
        ),
        # #2565: "Plan your trip": a link per travel mode, and the place's own phone to ask about parking. Never for a
        # withheld (domestic violence) location.
        "trip": None if withheld else trip_plan(
            row.get("name"), row.get("address"), row.get("city"), row.get("state_code"),
            row.get("latitude"), row.get("longitude"), office_phone=row.get("phone"), kind="service",
        ),
        "city": row.get("city"),
        "state_code": row.get("state_code"),
        "service_tags": list(row.get("service_tags") or []),
        "location_withheld": withheld,
        "distance_miles": None if withheld else row.get("distance_miles"),
        "source": row.get("attribution") or row.get("source"),
        "source_url": row.get("source_url"),
        "as_of": row.get("as_of"),
    }


def _local_homeless_contact(ctx, jurisdiction_id: str) -> dict[str, Any] | None:
    """HUD's referral contact for the place's Continuum of Care (#5239); None when there is none or it can't be read."""
    try:
        body = ctx.api.get_json("/api/homeless-resources/continuum-of-care", {"jurisdiction_id": jurisdiction_id})
    except APIError:
        return None
    coc = (body or {}).get("continuum_of_care") or {}
    phone, email = coc.get("contact_phone"), coc.get("contact_email")
    if not coc.get("coc_name") or not (phone or email):
        return None
    year = coc.get("contact_year")
    return {
        "name": coc["coc_name"],
        "kind": "homelessness_referral",
        "role": coc.get("contact_title"),
        "phone": f"{phone} ext. {coc['contact_phone_ext']}" if phone and coc.get("contact_phone_ext") else phone,
        "email": email,
        "what": "The local group that coordinates homelessness help. Ask where to start for shelter or housing."
        + (f" This contact is from HUD's {year} list and may have changed; 211 can also connect you." if year else ""),
        "as_of": year,
        "source": "U.S. Department of Housing and Urban Development (HUD)",
        "source_url": coc.get("source_url"),
    }


def find_help(
    ctx,
    place: str,
    need: str,
    latitude: float | None = None,
    longitude: float | None = None,
    limit: int = 5,
) -> dict[str, Any]:
    """Places that help with one need, in or near a place, with hotlines; or an honest "not available"."""
    from navigator_mcp.tools import ToolError, _place, _with_attribution

    need = (need or "").strip().lower()
    if need not in NEEDS:
        raise ToolError(f"need must be one of: {', '.join(NEEDS)}")
    if (latitude is None) != (longitude is None):
        raise ToolError("Give both latitude and longitude, or neither.")
    limit = max(1, min(int(limit), 20))
    where = _place(ctx, place)
    out: dict[str, Any] = {
        "version": FIND_HELP_VERSION,
        "need": need,
        "place": {"jurisdiction_id": where.jurisdiction_id, "name": where.name, "state": where.state},
        "available": False,
        "total": 0,
        "items": [],
        "hotlines": _hotlines(need),
    }
    if need == "shelter":
        out["local_contact"] = _local_homeless_contact(ctx, where.jurisdiction_id)

    if need in NOT_YET:
        out["note"] = (
            f"We don't have local listings for {NEED_LABELS[need]} yet ({NOT_YET[need]}). "
            + ("Call or text 988 now if this is a crisis; " if need in CRISIS_NEEDS else "")
            + "211 can connect you to local help."
        )
        return _with_attribution(out)

    params: dict[str, Any] = {"tag": NEED_TAGS[need], "limit": limit}
    if latitude is not None:
        params.update(lat=latitude, lon=longitude, radius_miles=DEFAULT_RADIUS_MILES)
    else:
        params["jurisdiction_id"] = where.jurisdiction_id
    try:
        body = ctx.api.get_json("/api/homeless-resources", params)
    except APIError as exc:
        out["note"] = f"Help listings are unavailable right now ({exc}). Call 211 or visit 211.org."
        return _with_attribution(out)

    if not body or not body.get("available"):
        out["note"] = "Help listings aren't available yet. Call 211 or visit 211.org."
        return _with_attribution(out)

    items = [_item(r) for r in body.get("items") or []]
    out.update(available=True, total=int(body.get("total") or len(items)), items=items)
    if not items:
        out["note"] = (
            f"No {NEED_LABELS[need]} found "
            + (f"within {DEFAULT_RADIUS_MILES:.0f} miles. " if latitude is not None else f"in {where.name}. ")
            + "Call 211 or visit 211.org for local help."
        )
    elif out["total"] > len(items):
        out["note"] = f"Showing the first {len(items)} of {out['total']}."
    if items:
        out["know_before_you_go"] = know_before_you_go("appointment")  # #2573
    return _with_attribution(out, ["Each item names its source; check hours and eligibility with the place itself."])


# --- local_issue (#2294, step 2) -------------------------------------------------------------------------------------

# 1.1.0 (#2523): a ``sites`` section for data-centers; 1.2.0 (#2565): a ``trip`` on each upcoming meeting
LOCAL_ISSUE_VERSION = "1.2.0"
# The active curated topics (dbt_project/seeds/topic_activation.csv). A test keeps this list in step with the seed.
ACTIVE_TOPICS: tuple[str, ...] = (
    "data-centers",
    "license-plate-readers",
    "short-term-rentals",
    "homelessness-and-shelters",
    "traffic-safety",
    "access-to-health-care",
    "jobs-and-workforce",
    "entertainment",
)


def _section(fetch, shape) -> dict[str, Any]:
    """One answer section: ``{available, total, items}`` from the API, or ``available: false`` when it fails."""
    try:
        body = fetch()
    except APIError as exc:
        return {"available": False, "total": 0, "items": [], "note": f"Unavailable right now ({exc})."}
    items, total = shape(body or {})
    return {"available": True, "total": total, "items": items}


def _meetings(body: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    items = [
        {
            "title": m.get("title"),
            "date": m.get("date"),
            "government": m.get("jurisdiction_name") or m.get("city"),
            "excerpt": m.get("excerpt"),
            "video_url": m.get("video_url"),
        }
        for m in body.get("items") or []
    ]
    return items, int(body.get("total") or len(items))


def _decisions(body: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    # Decisions on the topic only, not the ones that mention it in passing. Speakers are left out: the answer is what
    # was decided and where to read it.
    items = [
        {
            "title": d.get("title"),
            "outcome": d.get("outcome"),
            "date": d.get("meeting_date"),
            "government": d.get("jurisdiction_name"),
            "meeting": d.get("meeting_name"),
            "excerpt": d.get("excerpt"),
            # An item with no debate, or an Open Publica vote, has no page of its own: open its meeting (#6071).
            "url": d.get("decision_url") or d.get("meeting_url"),
        }
        for d in body.get("on_topic") or []
    ]
    return items, int(body.get("on_topic_total") or len(items))


def _upcoming(body: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    items = [
        {
            "kind": u.get("kind"),
            "date": u.get("date"),
            "time": u.get("time"),
            "body": u.get("body_name"),
            "government": u.get("jurisdiction_name"),
            "title": u.get("title"),
            "location": u.get("location"),
            "tentative": bool(u.get("tentative")),
            "source_url": u.get("source_url"),
            "source": u.get("source_label"),
        }
        for u in body.get("items") or []
    ]
    return items, int(body.get("total") or len(items))


def _groups(body: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    if not body.get("available"):
        return [], 0
    items = [
        {"name": g.get("name"), "area": g.get("area"), "url": g.get("website_url"), "about": g.get("description")}
        for g in body.get("groups") or []
    ]
    return items, int(body.get("total") or len(items))


def _officials(body: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    # Official contact details only, as the source gives them (contact_official).
    items = [
        {
            "name": o.get("name"),
            "office": o.get("office"),
            "district": o.get("district"),
            "phone": o.get("phone"),
            "email": o.get("email"),
            "contact_url": o.get("contact_url"),
        }
        for o in body.get("officials") or []
    ]
    return items, len(items)


# --- data center sites (#2523) ---------------------------------------------------------------------------------------

SITES_RADIUS_MILES = 50.0
_EARTH_MILES = 3958.8


def _miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in miles (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * _EARTH_MILES * math.asin(math.sqrt(a))


def _norm(name: str | None) -> str:
    return re.sub(r"\s+(county|parish|borough|city|town)$", "", (name or "").strip().lower())


def _site(row: dict[str, Any], distance: float | None) -> dict[str, Any]:
    source, licence = row.get("source_name"), row.get("license")
    return {
        "name": row.get("name"),
        "operator": row.get("operator"),
        "status": row.get("status"),
        "city": row.get("city"),
        "county": row.get("county"),
        "state_code": row.get("state_code"),
        "address": row.get("address"),
        "directions_url": directions_url(
            row.get("name"), row.get("address"), row.get("city"), row.get("state_code"),
            row.get("latitude"), row.get("longitude"),
        ),
        "distance_miles": None if distance is None else round(distance, 1),
        "source": source,
        "license": licence,
        "source_url": row.get("source_url"),
        # The credit to show with the site (CC BY 4.0 asks for it; citations.md, "Facility inventories").
        "credit": ", ".join(p for p in (source, licence) if p) or None,
    }


def _sites_section(ctx, where, limit: int, latitude: float | None, longitude: float | None) -> dict[str, Any]:
    """Data center sites in the place (by its city or county), or nearest-first to coordinates the person gave.

    The coordinates are used for this one call: not kept, logged or returned.
    """
    if not where.state_code:
        return {"available": False, "total": 0, "items": [], "note": "Sites are listed by state; this place has none."}
    try:
        body = ctx.api.get_json("/api/data-centers/site-points", {"state": where.state_code}) or {}
    except APIError as exc:
        return {"available": False, "total": 0, "items": [], "note": f"Unavailable right now ({exc})."}
    if not body.get("available"):
        return {"available": False, "total": 0, "items": [], "note": "Data center sites aren't published yet."}
    rows = [r for r in body.get("items") or [] if r.get("latitude") is not None and r.get("longitude") is not None]
    if latitude is not None and longitude is not None:
        near = sorted(
            ((d, r) for r in rows if (d := _miles(latitude, longitude, float(r["latitude"]), float(r["longitude"])))
             <= SITES_RADIUS_MILES),
            key=lambda t: (t[0], t[1].get("name") or ""),
        )
        items = [_site(r, d) for d, r in near[:limit]]
        out: dict[str, Any] = {"available": True, "total": len(near), "items": items, "order": "nearest_first"}
        if not near:
            out["note"] = f"No mapped data center sites within {SITES_RADIUS_MILES:.0f} miles."
        return out
    key = _norm(where.name)
    field = "county" if where.is_county else "city"
    hits = sorted((r for r in rows if _norm(r.get(field)) == key), key=lambda r: r.get("name") or "")
    out = {"available": True, "total": len(hits), "items": [_site(r, None) for r in hits[:limit]], "order": "by_name"}
    if not hits:
        out["note"] = (
            f"No mapped data center sites in {where.name}; {where.state or where.state_code} has {len(rows)}. "
            "Give a latitude and longitude to list the nearest."
        )
    return out


def local_issue(
    ctx,
    place: str,
    topic: str,
    limit: int = 5,
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict[str, Any]:
    """What a local government has said, decided and scheduled on one topic, who works on it and who decides."""
    from navigator_mcp.tools import ToolError, _place, _with_attribution

    slug = (topic or "").strip().lower()
    if slug not in ACTIVE_TOPICS:
        raise ToolError(f"topic must be one of: {', '.join(ACTIVE_TOPICS)}")
    if (latitude is None) != (longitude is None):
        raise ToolError("Give both latitude and longitude, or neither.")
    limit = max(1, min(int(limit), 10))
    where = _place(ctx, place)
    scope = {"state": where.state_code, "city": where.name}
    out: dict[str, Any] = {
        "version": LOCAL_ISSUE_VERSION,
        "topic": slug,
        "place": {"jurisdiction_id": where.jurisdiction_id, "name": where.name, "state": where.state},
    }

    try:
        status = ctx.api.get_json(f"/api/topics/{slug}/status") or {}
    except APIError as exc:
        out.update(available=False, note=f"Topics are unavailable right now ({exc}).")
        return _with_attribution(out)
    topic_id = status.get("topic_id")
    if status.get("status") != "active" or topic_id is None:
        out.update(available=False, note=f"The topic {slug!r} isn't available yet.")
        return _with_attribution(out)
    out["topic_name"] = status.get("name")

    get = ctx.api.get_json
    out["said"] = _section(lambda: get(f"/api/topics/{topic_id}/meetings", {**scope, "limit": limit}), _meetings)
    out["decided"] = _section(lambda: get(f"/api/topics/{topic_id}/decisions", {**scope, "limit": limit}), _decisions)
    out["next"] = _section(lambda: get(f"/api/topics/{slug}/upcoming", {**scope, "limit": limit}), _upcoming)
    for m in out["next"]["items"]:  # #2522: directions to the meeting place, when the source gives one
        m["directions_url"] = directions_url(m.get("body"), m.get("location"), m.get("government") or where.name,
                                             where.state_code)
        # #2565: "Plan your trip" beside the old link. The upcoming record carries no parking sentence, office phone
        # or online sign-up flag yet, so parking is left out and the arrival note shows.
        m["trip"] = trip_plan(m.get("body"), m.get("location"), m.get("government") or where.name, where.state_code,
                              kind="meeting" if (m.get("kind") or "meeting") == "meeting" else "service")
    out["groups"] = _section(lambda: get(f"/api/topics/{slug}/local-groups", scope), _groups)
    out["who_decides"] = _section(
        lambda: get("/api/officials/contacts", {**scope, "limit": limit}) if where.state_code else {}, _officials
    )
    sections = ["said", "decided", "next", "groups", "who_decides"]
    if slug == "data-centers":  # #2523: the sites themselves, with directions and their source's credit
        out["sites"] = _sites_section(ctx, where, limit, latitude, longitude)
        sections.append("sites")
    out["available"] = any(out[k]["available"] for k in sections)
    if out["next"]["items"]:
        out["know_before_you_go"] = know_before_you_go("meeting")  # #2573

    notes = [
        "To comment, open the next meeting's agenda (its source link): it gives the public comment rules.",
        "Officials are listed at their official contact only.",
    ]
    if out.get("sites", {}).get("items"):
        notes.append("Each data center site names its source and licence; credit it when you show the site.")
    if not any(out[k]["items"] for k in ("said", "decided", "next")):
        notes.insert(0, f"We found no meetings, decisions or upcoming items on this topic in {where.name}.")
    return _with_attribution(out, notes)


# --- get_service (#2294, step 3) -------------------------------------------------------------------------------------

GET_SERVICE_VERSION = "1.2.0"
# The services we hold official links for (#2357, #5588), the same list as the API's. public_service_link holds a row per place and
# service.
PUBLIC_SERVICES: tuple[str, ...] = (
    "311",
    "boat_registration",
    "local_code",
    "permits",
    "business_license",
    "trash",
    "short_term_rental",
    "property_tax",
)
# Care services (#2897): where to check a wait or book a visit, from /api/help/care-links. Links only, never live numbers.
CARE_SERVICES: dict[str, str] = {"emergency_room": "er", "urgent_care": "urgent", "doctor": "clinic"}
SERVICES: tuple[str, ...] = PUBLIC_SERVICES + tuple(CARE_SERVICES)
SERVICE_LABELS = {
    "311": "a 311 or city service request line",
    "boat_registration": "boat registration",
    "local_code": "the local code of ordinances",
    "permits": "building and other permits",
    "business_license": "business licenses",
    "trash": "trash and garbage collection",
    "short_term_rental": "short-term rentals",
    "property_tax": "property tax",
    "emergency_room": "emergency room waits",
    "urgent_care": "urgent care waits",
    "doctor": "doctor's or clinic appointments",
}
# The same words as the API's notice (api/routes/care_links.py): every care answer starts with it, even on an error.
EMERGENCY_NOTICE = "In an emergency, call 911 or go to the nearest emergency room. Don't wait on a website."
NOT_MEDICAL_ADVICE = "This isn't medical advice. Wait times change quickly; the facility's own page or phone is the source."


def _service_key(service: str) -> str:
    """'Urgent care', 'urgent-care' and 'urgent_care' are the same service."""
    return "_".join((service or "").strip().lower().replace("-", " ").split())


def _care_service(ctx, where, service: str) -> dict[str, Any]:
    """Ways to check a wait or book a visit near a place (#2897), with the 911 notice first. Nothing about the person."""
    from navigator_mcp.tools import _with_attribution

    out: dict[str, Any] = {
        "version": GET_SERVICE_VERSION,
        "service": service,
        "place": {"jurisdiction_id": where.jurisdiction_id, "name": where.name, "state": where.state},
        "emergency_notice": EMERGENCY_NOTICE,
        "not_medical_advice": NOT_MEDICAL_ADVICE,
        "available": False,
        "facilities": [],
    }
    notes = [EMERGENCY_NOTICE, NOT_MEDICAL_ADVICE]
    try:
        body = ctx.api.get_json(
            "/api/help/care-links", {"jurisdiction_id": where.jurisdiction_id, "kind": CARE_SERVICES[service]}
        )
    except APIError as exc:
        out["note"] = f"Wait-time and booking links are unavailable right now ({exc}). Call the facility to ask."
        return _with_attribution(out, notes)
    body = body or {}
    facilities = []
    for f in body.get("facilities") or []:
        links = [
            {k: link.get(k) for k in ("link_kind", "label", "url_or_phone", "publisher", "checked_on")}
            for link in f.get("links") or []
            if (link.get("url_or_phone") or "").strip()
        ]
        if not links:
            continue
        facilities.append(
            {"facility_name": f.get("facility_name"), "ccn": f.get("ccn"), "links": links, "fallback": f.get("fallback")}
        )
    if not body.get("available") or not facilities:
        out["note"] = body.get("note") or (
            f"We don't have checked links for {SERVICE_LABELS[service]} in {where.name} yet. Call the facility to ask."
        )
        return _with_attribution(out, notes)
    out.update(available=True, facilities=facilities)
    notes.append("Each link is the facility's or its health system's own page, with the date we last checked it.")
    return _with_attribution(out, notes)


def get_service(ctx, place: str, service: str) -> dict[str, Any]:
    """The official portal, steps, documents and fees for one public service where a person lives."""
    from navigator_mcp.tools import ToolError, _place, _with_attribution

    service = _service_key(service)
    if service not in SERVICES:
        raise ToolError(f"service must be one of: {', '.join(SERVICES)}")
    where = _place(ctx, place)
    if service in CARE_SERVICES:
        return _care_service(ctx, where, service)
    out: dict[str, Any] = {
        "version": GET_SERVICE_VERSION,
        "service": service,
        "place": {"jurisdiction_id": where.jurisdiction_id, "name": where.name, "state": where.state},
        "available": False,
    }
    try:
        body = ctx.api.get_json("/api/public-services", {"jurisdiction_id": where.jurisdiction_id, "service": service})
    except APIError as exc:
        out["note"] = f"Service links are unavailable right now ({exc}). Check the government's own website."
        return _with_attribution(out)
    rows = (body or {}).get("items") or []
    if not body or not body.get("available") or not rows:
        out["note"] = (
            f"We don't have a checked official source for {SERVICE_LABELS[service]} in {where.name} yet. "
            "Check the government's own website"
            + (", or call 311 if the city has it." if service == "311" else ".")
        )
        return _with_attribution(out)
    r = rows[0]
    out.update(
        available=True,
        service_name=r.get("service_name"),
        scope=r.get("scope"),
        portal_url=r.get("portal_url"),
        steps=list(r.get("steps") or []),
        documents=list(r.get("documents") or []),
        fees=r.get("fees_text"),
        phone=r.get("phone"),
        source_url=r.get("source_url"),
        checked_date=r.get("checked_date"),
        notes=r.get("notes"),
    )
    if out["steps"] or out["documents"] or out["fees"]:
        notes = ["Steps and fees are the official page's own words; it is the authority. We never file or pay for you."]
    else:
        notes = ["We hold no steps or fees for this one: open the official page. We never file or pay for you."]
    if r.get("scope") == "state":
        notes.insert(0, f"This is a {where.state or 'state'} service, the same for every place in the state.")
    if r.get("stale"):
        notes.insert(0, f"Checked {r.get('checked_date')}, over a year ago: confirm on the official site.")
    return _with_attribution(out, notes)
