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


def test_unpublished_table_is_not_available():
    ctx, _ = ctx_for(_routes({"available": False, "items": []}))
    assert h.get_service(ctx, "tuscaloosa_0177256", "311")["available"] is False


def test_unknown_service_is_a_tool_error():
    ctx, _ = ctx_for(BASE_ROUTES)
    with pytest.raises(tools.ToolError, match="service must be one of"):
        h.get_service(ctx, "tuscaloosa_0177256", "file_my_taxes")
