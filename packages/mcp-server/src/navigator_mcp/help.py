"""Help near a place: the ``find_help`` tool (#2294).

Design: ``web_docs/docs/development/help-agent-design.md``. One need per call. The answer is real listings from
``GET /api/homeless-resources`` (shelters, food, health centers, benefit offices; each with its source and date), the
public crisis lines that fit the need (211, 988), or ``available: false`` with what to do instead. Nothing is invented.

Privacy: a ``latitude``/``longitude`` the person gives is passed to the API for this one call and is not kept, logged
or returned. Domestic violence shelters never come back with an address or a distance.
"""

from __future__ import annotations

from typing import Any

from navigator_mcp.api import APIError

FIND_HELP_VERSION = "1.0.0"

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
CRISIS_NEEDS = {"mental_health", "addiction"}
DEFAULT_RADIUS_MILES = 25.0


def _hotlines(need: str) -> list[dict[str, Any]]:
    return [LINE_988, LINE_211] if need in CRISIS_NEEDS else [LINE_211]


def _item(row: dict[str, Any]) -> dict[str, Any]:
    withheld = bool(row.get("location_withheld"))
    return {
        "name": row.get("name"),
        "kind": row.get("resource_type"),
        "url": row.get("website_url"),
        "phone": row.get("phone"),
        # A domestic violence shelter keeps its location private: city only, never a street or a distance.
        "address": None if withheld else row.get("address"),
        "city": row.get("city"),
        "state_code": row.get("state_code"),
        "service_tags": list(row.get("service_tags") or []),
        "location_withheld": withheld,
        "distance_miles": None if withheld else row.get("distance_miles"),
        "source": row.get("attribution") or row.get("source"),
        "source_url": row.get("source_url"),
        "as_of": row.get("as_of"),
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
    return _with_attribution(out, ["Each item names its source; check hours and eligibility with the place itself."])
