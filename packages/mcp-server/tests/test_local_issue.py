"""local_issue (#2294): what a government said, decided and scheduled on a topic; groups; officials at official contact."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
from navigator_mcp import help as h
from navigator_mcp import tools
from navigator_mcp.api import APIError
from test_tools import BASE_ROUTES, ctx_for

SCOPE = {"state": "AL", "city": "Tuscaloosa"}
STATUS = {"topic_id": 100005, "name": "Traffic safety", "query_id": "traffic-safety", "status": "active"}
MEETINGS = {"topic_id": 100005, "total": 7, "items": [
    {"video_id": "v1", "title": "City Council", "date": "2026-11-04", "jurisdiction_name": "Tuscaloosa",
     "excerpt": "a <mark>crosswalk</mark> on 15th Street", "video_url": "https://youtu.be/v1?t=60",
     "speaker_display_name": "Jane D."},
]}
DECISIONS = {"topic_id": 100005, "on_topic_total": 1, "in_passing_total": 4, "on_topic": [
    {"event_decision_id": "d1", "title": "Approve speed humps on Hargrove Rd", "outcome": "passed",
     "jurisdiction_name": "Tuscaloosa", "meeting_name": "City Council", "meeting_date": "2026-10-21",
     "decision_url": "/decisions/d1", "speakers": [{"name": "Jane D."}]},
], "in_passing": [{"event_decision_id": "d2", "title": "Budget", "decision_url": "/decisions/d2"}]}
UPCOMING = {"topic": "traffic-safety", "available": True, "as_of": "2026-12-07", "total": 1, "items": [
    {"upcoming_id": "u1", "kind": "meeting", "match_basis": "agenda_text", "date": "2026-12-16", "state_code": "AL",
     "body_name": "City Council", "title": "Regular meeting", "source_url": "https://tuscaloosa.gov/agenda",
     "source_label": "Agenda", "matched_text": "crosswalk"},
]}
GROUPS_NONE = {"topic_slug": "traffic-safety", "available": False, "groups": []}
OFFICIALS = {"state_code": "AL", "city": "Tuscaloosa", "available": True, "officials": [
    {"official_id": "1", "name": "Walt Maddox", "office": "Mayor", "level": "local", "phone": "205-248-5311",
     "email": None, "contact_url": "https://www.tuscaloosa.com", "state_code": "AL"},
]}


def _routes(**over):
    r = {
        "/api/topics/traffic-safety/status": STATUS,
        "/api/topics/100005/meetings": MEETINGS,
        "/api/topics/100005/decisions": DECISIONS,
        "/api/topics/traffic-safety/upcoming": UPCOMING,
        "/api/topics/traffic-safety/local-groups": GROUPS_NONE,
        "/api/officials/contacts": OFFICIALS,
    }
    r.update(over)
    return BASE_ROUTES + [(p, {}, b) for p, b in r.items()]


def test_sections_come_from_the_api_for_this_place():
    ctx, api = ctx_for(_routes())
    out = h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")
    assert out["available"] is True and out["version"] == h.LOCAL_ISSUE_VERSION
    assert out["topic_name"] == "Traffic safety"
    for path, params in api.calls:
        if path.startswith(("/api/topics/1", "/api/officials", "/api/topics/traffic-safety/")) and not path.endswith("/status"):
            assert params["state"] == "AL" and params["city"] == "Tuscaloosa", path
    assert out["said"]["total"] == 7 and out["said"]["items"][0]["video_url"].endswith("t=60")
    assert out["next"]["items"][0]["date"] == "2026-12-16" and out["next"]["items"][0]["source_url"]
    assert out["who_decides"]["items"][0]["office"] == "Mayor"
    assert any("agenda" in t for t in out["know_before_you_go"]["tips"])  # #2573: meeting tips


def test_decisions_are_on_topic_only_and_carry_no_speakers():
    ctx, _ = ctx_for(_routes())
    decided = h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")["decided"]
    assert decided["total"] == 1 and [d["url"] for d in decided["items"]] == ["/decisions/d1"]
    assert "Jane" not in str(decided)


def test_meeting_speakers_are_not_passed_on():
    ctx, _ = ctx_for(_routes())
    said = h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")["said"]
    assert "speaker" not in str(said) and "Jane" not in str(said)


def test_no_groups_is_empty_not_invented():
    ctx, _ = ctx_for(_routes())
    groups = h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")["groups"]
    assert groups["items"] == [] and groups["total"] == 0


def test_one_failing_section_does_not_sink_the_answer():
    class Flaky:
        def __init__(self, inner):
            self.inner, self.calls = inner, inner.calls

        def get_json(self, path, params=None):
            if path.endswith("/upcoming"):
                raise APIError("503")
            return self.inner.get_json(path, params)

    ctx, api = ctx_for(_routes())
    ctx = tools.Ctx(api=Flaky(api), places=ctx.places)
    out = h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")
    assert out["next"]["available"] is False and "503" in out["next"]["note"]
    assert out["said"]["available"] is True and out["available"] is True


def test_nothing_found_says_so():
    empty = {"total": 0, "items": [], "on_topic": [], "on_topic_total": 0}
    ctx, _ = ctx_for(_routes(**{
        "/api/topics/100005/meetings": empty, "/api/topics/100005/decisions": empty,
        "/api/topics/traffic-safety/upcoming": empty,
    }))
    out = h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")
    assert "found no meetings" in out["notes"][0]


def test_inactive_or_unknown_topic():
    ctx, _ = ctx_for(_routes(**{"/api/topics/traffic-safety/status": {**STATUS, "status": "inactive"}}))
    out = h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")
    assert out["available"] is False and "said" not in out
    with pytest.raises(tools.ToolError, match="topic must be one of"):
        h.local_issue(ctx, "tuscaloosa_0177256", "parking")


def test_active_topics_match_the_activation_seed():
    seed = Path(__file__).resolve().parents[3] / "dbt_project" / "seeds" / "topic_activation.csv"
    if not seed.exists():
        pytest.skip("seed not in this checkout")
    with seed.open() as f:
        active = {r["query_id"] for r in csv.DictReader(f) if r["active"].strip().lower() == "true"}
    assert set(h.ACTIVE_TOPICS) == active


# --- data center sites (#2523) ---------------------------------------------------------------------------------------

DC_STATUS = {"topic_id": 100001, "name": "Data centers", "query_id": "data-centers", "status": "active"}
SITE_POINTS = {"state_code": "AL", "available": True, "total": 3, "items": [
    {"id": "s2", "name": "Bravo Campus", "status": "planned", "latitude": 33.30, "longitude": -87.60,
     "operator": "Bravo LLC", "state_code": "AL", "city": "Tuscaloosa", "county": "Tuscaloosa", "address": None,
     "source_name": "US Data Center Registry", "license": "CC BY 4.0", "source_url": "https://example.org/s2"},
    {"id": "s1", "name": "Alpha DC", "status": "operating", "latitude": 33.21, "longitude": -87.57,
     "operator": "Alpha Inc", "state_code": "AL", "city": "tuscaloosa", "county": "Tuscaloosa",
     "address": "1 Main St", "source_name": "Epoch AI", "license": "CC BY 4.0", "source_url": "https://example.org/s1"},
    {"id": "s3", "name": "Huntsville Site", "status": "under_construction", "latitude": 34.73, "longitude": -86.59,
     "operator": None, "state_code": "AL", "city": "Huntsville", "county": "Madison", "address": None,
     "source_name": "US Data Center Registry", "license": "CC BY 4.0", "source_url": None},
]}


def _dc_routes(points=SITE_POINTS):
    return BASE_ROUTES + [
        ("/api/topics/data-centers/status", {}, DC_STATUS),
        ("/api/topics/100001/meetings", {}, {"total": 0, "items": []}),
        ("/api/topics/100001/decisions", {}, {"on_topic_total": 0, "on_topic": []}),
        ("/api/topics/data-centers/upcoming", {}, {"available": True, "total": 0, "items": []}),
        ("/api/topics/data-centers/local-groups", {}, GROUPS_NONE),
        ("/api/officials/contacts", {}, OFFICIALS),
        ("/api/data-centers/site-points", {"state": "AL"}, points),
    ]


def test_data_center_sites_in_the_place_with_credit_and_directions():
    ctx, _ = ctx_for(_dc_routes())
    out = h.local_issue(ctx, "tuscaloosa_0177256", "data-centers")
    sites = out["sites"]
    assert sites["available"] is True and sites["total"] == 2 and sites["order"] == "by_name"
    assert [s["name"] for s in sites["items"]] == ["Alpha DC", "Bravo Campus"]  # Huntsville is not in Tuscaloosa
    a = sites["items"][0]
    for key in ("name", "operator", "status", "directions_url", "source", "license"):
        assert key in a
    assert a["source"] == "Epoch AI" and a["license"] == "CC BY 4.0" and a["credit"] == "Epoch AI, CC BY 4.0"
    assert a["directions_url"].startswith("https://www.google.com/maps/dir/") and "33.210000" in a["directions_url"]
    assert a["distance_miles"] is None
    assert any("credit it" in n for n in out["notes"])


def test_data_center_sites_nearest_first_from_coordinates_not_returned():
    ctx, api = ctx_for(_dc_routes())
    out = h.local_issue(ctx, "tuscaloosa_0177256", "data-centers", latitude=33.31, longitude=-87.60)
    sites = out["sites"]
    assert sites["order"] == "nearest_first" and sites["total"] == 2  # Huntsville is beyond 50 miles
    assert [s["name"] for s in sites["items"]] == ["Bravo Campus", "Alpha DC"]
    assert sites["items"][0]["distance_miles"] < sites["items"][1]["distance_miles"]
    # The person's point is used here only: never sent to the API, never echoed back.
    assert all("lat" not in p and "latitude" not in p for _, p in api.calls)
    assert "33.31" not in str(out)


def test_data_center_sites_none_in_place_says_so():
    ctx, _ = ctx_for(_dc_routes({**SITE_POINTS, "items": SITE_POINTS["items"][2:]}))
    sites = h.local_issue(ctx, "tuscaloosa_0177256", "data-centers")["sites"]
    assert sites["available"] is True and sites["items"] == []
    assert "No mapped data center sites in Tuscaloosa" in sites["note"]


def test_data_center_sites_unpublished_or_failing_is_unavailable():
    ctx, _ = ctx_for(_dc_routes({"available": False, "items": []}))
    assert h.local_issue(ctx, "tuscaloosa_0177256", "data-centers")["sites"]["available"] is False


def test_sites_only_for_data_centers_and_coordinates_come_in_pairs():
    ctx, _ = ctx_for(_routes())
    assert "sites" not in h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")
    with pytest.raises(tools.ToolError, match="both latitude and longitude"):
        h.local_issue(ctx, "tuscaloosa_0177256", "data-centers", latitude=33.0)
