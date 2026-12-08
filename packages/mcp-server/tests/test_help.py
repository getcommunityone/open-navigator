"""find_help (#2294): real listings only, DV shelters never located, honest "not available", hotlines by need."""

from __future__ import annotations

import pytest
from test_tools import BASE_ROUTES, ctx_for

from navigator_mcp import help as h
from navigator_mcp import tools
from navigator_mcp.api import APIError

SHELTER = {
    "resource_id": "hsd:1", "name": "Salvation Army Center of Hope", "resource_type": "shelter",
    "service_tags": ["shelter", "men"], "address": "1 Main St", "city": "Tuscaloosa", "state_code": "AL",
    "phone": "205-555-0100", "website_url": "https://example.org", "latitude": 33.2, "longitude": -87.5,
    "location_withheld": False, "distance_miles": 1.2, "source": "homelessshelterdirectory",
    "source_url": "https://www.homelessshelterdirectory.org/x", "attribution": "HomelessShelterDirectory.org",
    "as_of": "2026-12-01",
}
DV = {**SHELTER, "resource_id": "hsd:2", "name": "Safe House", "address": "secret", "location_withheld": True,
      "distance_miles": 3.4, "service_tags": ["shelter", "women", "domestic_violence"]}


def _routes(body):
    return BASE_ROUTES + [("/api/homeless-resources", {}, body)]


def test_shelter_by_place_returns_real_rows_with_source():
    ctx, api = ctx_for(_routes({"available": True, "total": 2, "items": [SHELTER, DV]}))
    out = h.find_help(ctx, "tuscaloosa_0177256", "shelter")
    path, params = api.calls[-1]
    assert path == "/api/homeless-resources"
    assert params["jurisdiction_id"] == "tuscaloosa_0177256" and params["tag"] == "shelter"
    assert out["available"] is True and out["total"] == 2 and out["version"] == h.FIND_HELP_VERSION
    first = out["items"][0]
    assert first["source"] == "HomelessShelterDirectory.org" and first["source_url"] and first["as_of"] == "2026-12-01"
    assert out["hotlines"][0]["phone"] == "211"
    assert out["know_before_you_go"]["title"] == "Know before you go"  # #2573: appointment tips
    assert "where_inside" in first  # #2581: suite or floor when the source gave one


def test_where_inside_passes_through_and_never_for_withheld():
    ctx, _ = ctx_for(_routes({"available": True, "total": 2, "items": [{**SHELTER, "where_inside": "Suite 201"},
                                                                         {**DV, "where_inside": "Suite 9"}]}))
    out = h.find_help(ctx, "tuscaloosa_0177256", "shelter")
    assert out["items"][0]["where_inside"] == "Suite 201"
    assert out["items"][1]["where_inside"] is None


def test_domestic_violence_shelter_never_has_address_or_distance():
    ctx, _ = ctx_for(_routes({"available": True, "total": 1, "items": [DV]}))
    item = h.find_help(ctx, "tuscaloosa_0177256", "women")["items"][0]
    assert item["location_withheld"] is True
    assert item["address"] is None and item["distance_miles"] is None
    assert item["phone"] and item["city"] == "Tuscaloosa"


def test_point_search_passes_coordinates_for_the_call_only():
    ctx, api = ctx_for(_routes({"available": True, "total": 1, "items": [SHELTER]}))
    out = h.find_help(ctx, "tuscaloosa_0177256", "food", latitude=33.21, longitude=-87.57)
    params = api.calls[-1][1]
    assert params["lat"] == 33.21 and params["lon"] == -87.57 and params["tag"] == "food_pantry"
    assert "jurisdiction_id" not in params
    assert "33.21" not in str(out)  # the person's location isn't echoed back


def test_empty_result_points_to_211_and_invents_nothing():
    ctx, _ = ctx_for(_routes({"available": True, "total": 0, "items": []}))
    out = h.find_help(ctx, "tuscaloosa_0177256", "pets_allowed")
    assert out["available"] is True and out["items"] == []
    assert "211" in out["note"]


def test_unpublished_table_is_not_available():
    ctx, _ = ctx_for(_routes({"available": False, "total": 0, "items": [], "note": "Not available yet."}))
    out = h.find_help(ctx, "tuscaloosa_0177256", "shelter")
    assert out["available"] is False and out["items"] == [] and "211" in out["note"]


@pytest.mark.parametrize("need", ["mental_health", "addiction"])
def test_crisis_needs_without_a_source_give_988_first(need):
    ctx, api = ctx_for(BASE_ROUTES)
    out = h.find_help(ctx, "tuscaloosa_0177256", need)
    assert out["available"] is False and out["items"] == []
    assert out["hotlines"][0]["phone"] == "988"
    assert "988" in out["note"]
    assert not any(p == "/api/homeless-resources" for p, _ in api.calls)


def test_jobs_not_available_yet_says_which_issue():
    ctx, _ = ctx_for(BASE_ROUTES)
    out = h.find_help(ctx, "tuscaloosa_0177256", "jobs")
    assert out["available"] is False and "#2356" in out["note"]


def test_api_failure_is_unavailable_not_an_error():
    class Boom:
        def get_json(self, path, params=None):
            if path == "/api/homeless-resources":
                raise APIError("503")
            return dict(BASE_ROUTES[0][2]) if path.endswith("/bodies") else None

    from navigator_mcp.places import PlaceResolver

    api = Boom()
    ctx = tools.Ctx(api=api, places=PlaceResolver(api))
    out = h.find_help(ctx, "tuscaloosa_0177256", "shelter")
    assert out["available"] is False and "211" in out["note"]


def test_bad_need_and_half_a_point_are_tool_errors():
    ctx, _ = ctx_for(BASE_ROUTES)
    with pytest.raises(tools.ToolError, match="need must be one of"):
        h.find_help(ctx, "tuscaloosa_0177256", "parking")
    with pytest.raises(tools.ToolError, match="both latitude and longitude"):
        h.find_help(ctx, "tuscaloosa_0177256", "food", latitude=33.0)
