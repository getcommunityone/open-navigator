"""get_service (#2294): the official portal and steps from public_service_link, or an honest "no checked source"."""

from __future__ import annotations

import pytest
from test_tools import BASE_ROUTES, ctx_for

from navigator_mcp import help as h
from navigator_mcp import tools

TUSC_311 = {
    "jurisdiction_id": "tuscaloosa_0177256", "service": "311", "service_name": "Tuscaloosa 311", "scope": "local",
    "portal_url": "https://www.tuscaloosa.com/tuscaloosa311",
    "steps": ["Dial 311 within City limits, or call 205-248-5311.", "Submit a request using the form on the page."],
    "documents": [], "fees_text": None, "phone": "311 or 205-248-5311",
    "source_url": "https://www.tuscaloosa.com/tuscaloosa311", "checked_date": "2026-12-07", "stale": False,
    "notes": None, "state_code": "AL", "state": "Alabama",
}
BOAT = {**TUSC_311, "service": "boat_registration", "service_name": "Alabama boat registration", "scope": "state",
        "fees_text": None, "stale": True, "checked_date": "2025-06-01"}


def _routes(body):
    return BASE_ROUTES + [("/api/public-services", {}, body)]


def test_returns_the_official_portal_steps_and_source():
    ctx, api = ctx_for(_routes({"available": True, "items": [TUSC_311]}))
    out = h.get_service(ctx, "tuscaloosa_0177256", "311")
    path, params = api.calls[-1]
    assert path == "/api/public-services"
    assert params == {"jurisdiction_id": "tuscaloosa_0177256", "service": "311"}
    assert out["available"] is True and out["version"] == h.GET_SERVICE_VERSION
    assert out["portal_url"].startswith("https://www.tuscaloosa.com") and len(out["steps"]) == 2
    assert out["source_url"] and out["checked_date"] == "2026-12-07"
    assert out["fees"] is None  # the page gives none; never estimated


def test_state_service_and_stale_row_say_so():
    ctx, _ = ctx_for(_routes({"available": True, "items": [BOAT]}))
    out = h.get_service(ctx, "tuscaloosa_0177256", "boat_registration")
    notes = " ".join(out["notes"])
    assert "over a year ago" in notes and "same for every place" in notes


def test_no_checked_source_invents_nothing():
    ctx, _ = ctx_for(_routes({"available": True, "items": [], "note": "No checked source for this service here yet."}))
    out = h.get_service(ctx, "tuscaloosa_0177256", "boat_registration")
    assert out["available"] is False and "portal_url" not in out
    assert "checked official source" in out["note"]


def test_the_tool_and_the_api_list_the_same_services():
    from pathlib import Path

    # Read as text: this package doesn't import the API.
    route = (Path(__file__).resolve().parents[3] / "api/routes/public_services.py").read_text(encoding="utf-8")
    listed = route.split("SERVICES = (", 1)[1].split(")", 1)[0]
    assert tuple(part.strip().strip('"') for part in listed.split(",") if part.strip()) == h.PUBLIC_SERVICES
    assert set(h.SERVICE_LABELS) == set(h.SERVICES)  # every service has plain words for "we have no checked source"


@pytest.mark.parametrize("asked", ["local_code", "Local code", "business license", "short-term rental", "trash"])
def test_a_link_without_steps_says_so(asked):
    row = {**TUSC_311, "service": h._service_key(asked), "service_name": "Municipal Code", "steps": [], "phone": None,
           "portal_url": "https://library.municode.com/al/tuscaloosa", "checked_date": "2026-12-16"}
    ctx, api = ctx_for(_routes({"available": True, "items": [row]}))
    out = h.get_service(ctx, "tuscaloosa_0177256", asked)
    assert api.calls[-1][1]["service"] == h._service_key(asked)
    assert out["available"] is True and out["steps"] == [] and out["fees"] is None
    notes = " ".join(out["notes"])
    assert "no steps or fees" in notes and "official page's own words" not in notes


def test_unpublished_table_is_not_available():
    ctx, _ = ctx_for(_routes({"available": False, "items": []}))
    assert h.get_service(ctx, "tuscaloosa_0177256", "311")["available"] is False


def test_unknown_service_is_a_tool_error():
    ctx, _ = ctx_for(BASE_ROUTES)
    with pytest.raises(tools.ToolError, match="service must be one of"):
        h.get_service(ctx, "tuscaloosa_0177256", "file_my_taxes")


# --- care services (#2897): the same links and 911 notice as GET /api/help/care-links -------------------------------

NOTICE = "In an emergency, call 911 or go to the nearest emergency room. Don't wait on a website."
DCH = {
    "facility_name": "DCH Regional Medical Center", "ccn": "010092",
    "links": [
        {"link_kind": "er_wait", "label": "Posted emergency room wait", "url_or_phone": "https://example.org/er-wait",
         "publisher": "health_system", "checked_on": "2026-12-01"},
        {"link_kind": "phone", "label": "Call to ask if they're running behind", "url_or_phone": "205-555-0100",
         "publisher": "facility", "checked_on": "2026-12-01"},
    ],
    "fallback": None,
}
PHONE_ONLY = {
    "facility_name": "Clinic A", "ccn": None,
    "links": [{"link_kind": "phone", "label": "Call", "url_or_phone": "205-555-0101", "publisher": "facility",
               "checked_on": "2026-12-01"}],
    "fallback": "Clinic A posts no wait or booking page we could check. Call 205-555-0101 and ask if they're running behind.",
}


def _care_routes(body, kind="er"):
    return BASE_ROUTES + [("/api/help/care-links", {"kind": kind}, body)]


def test_care_service_returns_links_in_order_with_the_911_notice_first():
    ctx, api = ctx_for(_care_routes({"available": True, "facilities": [DCH]}))
    out = h.get_service(ctx, "tuscaloosa_0177256", "emergency room")
    path, params = api.calls[-1]
    assert path == "/api/help/care-links"
    assert params == {"jurisdiction_id": "tuscaloosa_0177256", "kind": "er"}
    assert out["service"] == "emergency_room" and out["available"] is True
    assert out["emergency_notice"] == NOTICE and out["notes"][0] == NOTICE
    assert "isn't medical advice" in out["not_medical_advice"]
    kinds = [link["link_kind"] for link in out["facilities"][0]["links"]]
    assert kinds == ["er_wait", "phone"]  # the API's order is kept
    assert all(link["checked_on"] for link in out["facilities"][0]["links"])


@pytest.mark.parametrize("service,kind", [("urgent care", "urgent"), ("Urgent-Care", "urgent"), ("doctor", "clinic")])
def test_care_service_names_map_to_the_api_kind(service, kind):
    ctx, api = ctx_for(_care_routes({"available": True, "facilities": [PHONE_ONLY]}, kind))
    out = h.get_service(ctx, "tuscaloosa_0177256", service)
    assert api.calls[-1][1]["kind"] == kind
    assert out["facilities"][0]["fallback"].startswith("Clinic A posts no wait")  # phone fallback, not an empty promise


def test_care_service_without_links_says_so_and_keeps_the_notice():
    ctx, _ = ctx_for(_care_routes({"available": False, "facilities": [], "note": "Wait-time and booking links aren't loaded yet."}))
    out = h.get_service(ctx, "tuscaloosa_0177256", "emergency_room")
    assert out["available"] is False and out["facilities"] == []
    assert out["emergency_notice"] == NOTICE and "aren't loaded yet" in out["note"]


def test_care_service_api_error_still_gives_the_notice():
    from navigator_mcp.api import APIError

    ctx, api = ctx_for(BASE_ROUTES)

    def boom(path, params=None):
        if path == "/api/help/care-links":
            raise APIError("CommunityOne Navigator API error 500 on /api/help/care-links")
        return type(api).get_json(api, path, params)

    api.get_json = boom
    out = h.get_service(ctx, "tuscaloosa_0177256", "urgent_care")
    assert out["available"] is False and out["emergency_notice"] == NOTICE and "unavailable" in out["note"]
