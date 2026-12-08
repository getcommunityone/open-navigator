"""Tools over a fake API: Open Publica-shaped output, id forms, scoping, and honesty about what we don't have."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

from navigator_mcp import tools
from navigator_mcp.places import PlaceResolver, openpublica_id, parse_openpublica_id

TUSC_BODIES = {
    "jurisdiction_id": "tuscaloosa_0177256",
    "jurisdiction_name": "Tuscaloosa",
    "state_code": "AL",
    "state": "Alabama",
    "bodies": [
        {"governing_body_id": "b-council", "body_name": "City Council", "body_type": "council", "is_primary": True,
         "meeting_count": 359, "first_meeting_date": "2020-01-07", "last_meeting_date": "2026-11-17", "member_count": 7},
        {"governing_body_id": "b-plan", "body_name": "Planning Commission", "body_type": "planning_commission",
         "is_primary": False, "meeting_count": 74},
    ],
}
TUSC_HIT = {"type": "jurisdiction", "title": "Tuscaloosa", "url": "/jurisdictions/0177256",
            "metadata": {"state": "Alabama", "state_code": "AL", "geoid": "0177256", "type": "city", "population": 105797}}
COUNTY_HIT = {"type": "jurisdiction", "title": "Tuscaloosa County",
              "metadata": {"state": "Alabama", "state_code": "AL", "geoid": "01125", "type": "county"}}
COUNTY_BODIES = {"jurisdiction_id": "tuscaloosa_01125", "jurisdiction_name": "Tuscaloosa County",
                 "state_code": "AL", "state": "Alabama", "bodies": []}
MEETINGS = {
    "items": [
        {"meeting_id": 14313, "title": "Tuscaloosa City Council - Nov 17, 2026", "date": "2026-11-17", "video_id": "AAAAAAAAAAA", "jurisdiction": "Tuscaloosa",
         "video_url": "https://www.youtube.com/watch?v=AAAAAAAAAAA", "decision_count": 3},
        {"meeting_id": None, "title": "Tuscaloosa Planning Commission - Nov 10, 2026", "date": "2026-11-10",
         "video_id": "BBBBBBBBBBB", "video_url": "https://www.youtube.com/watch?v=BBBBBBBBBBB"},
        {"meeting_id": 14000, "title": "Tuscaloosa City Council - Oct 6, 2026", "date": "2026-10-06", "video_id": None},
        # The API's city filter is a substring match: this one is another place and must not be credited.
        {"meeting_id": 15000, "title": "North Tuscaloosa Council", "date": "2026-11-12", "jurisdiction": "North Tuscaloosa"},
    ],
    "pagination": {"total": 4, "limit": 100, "offset": 0},
}


class FakeAPI:
    """Answers GETs from a table of (path, params-subset) -> body, and records every call."""

    def __init__(self, routes: list[tuple[str, dict[str, Any], Any]]) -> None:
        self.routes = routes
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        params = {k: v for k, v in (params or {}).items() if v is not None}
        self.calls.append((path, params))
        for p, want, body in self.routes:
            if p == path and all(params.get(k) == v for k, v in want.items()):
                return body
        return None

    def get_bytes(self, path: str, params: dict[str, Any] | None = None, max_bytes: int = 0) -> bytes:
        raise AssertionError("not used")


def ctx_for(routes):
    api = FakeAPI(routes)
    return tools.Ctx(api=api, places=PlaceResolver(api)), api


BASE_ROUTES = [
    ("/api/jurisdictions/tuscaloosa_0177256/bodies", {}, TUSC_BODIES),
    ("/api/jurisdictions/0177256/bodies", {}, TUSC_BODIES),
    ("/api/jurisdictions/01125/bodies", {}, COUNTY_BODIES),
    ("/api/search", {"types": "jurisdictions", "q": "tuscaloosa"}, {"results": {"jurisdictions": [COUNTY_HIT, TUSC_HIT]}}),
    ("/api/search", {"types": "jurisdictions", "q": "Tuscaloosa"}, {"results": {"jurisdictions": [COUNTY_HIT, TUSC_HIT]}}),
    ("/api/meetings", {"state": "AL", "city": "Tuscaloosa"}, MEETINGS),
]


# --- ids -------------------------------------------------------------------------------------------------------------


def test_openpublica_id_round_trip():
    assert openpublica_id("Tuscaloosa", "Alabama") == "tuscaloosa-alabama"
    assert openpublica_id("Sacramento County", "California") == "sacramento_county-california"
    assert parse_openpublica_id("sacramento_county-california") == ("sacramento county", "california")
    assert parse_openpublica_id("tuscaloosa_0177256") is None
    assert parse_openpublica_id("foo-notastate") is None


@pytest.mark.parametrize("gid", ["tuscaloosa_0177256", "0177256", "tuscaloosa-alabama"])
def test_every_id_form_resolves_to_our_jurisdiction_id(gid):
    ctx, _ = ctx_for(BASE_ROUTES)
    place = ctx.places.resolve(gid)
    assert place.jurisdiction_id == "tuscaloosa_0177256"
    assert place.geoid == "0177256"
    assert place.openpublica_government_id == "tuscaloosa-alabama"


def test_openpublica_id_prefers_exact_title_over_county():
    ctx, _ = ctx_for(BASE_ROUTES)
    assert ctx.places.resolve("tuscaloosa-alabama").name == "Tuscaloosa"


def test_unknown_government_is_a_tool_error():
    ctx, _ = ctx_for(BASE_ROUTES)
    with pytest.raises(tools.ToolError, match="Unknown government_id"):
        tools.get_government_info(ctx, "nowhere-alabama")


# --- governments -------------------------------------------------------------------------------------------------


def test_find_governments_by_name_is_openpublica_shaped():
    ctx, _ = ctx_for(BASE_ROUTES)
    out = tools.find_governments_by_name(ctx, "Tuscaloosa", limit=5)
    assert out["count"] == 2
    city = next(g for g in out["governments"] if g["geoid"] == "0177256")
    for key in ("account_id", "name", "city", "state", "coordinates", "categories"):
        assert key in city
    assert city["account_id"] == "tuscaloosa_0177256"
    assert city["name"] == "Tuscaloosa, Alabama"
    assert city["state"] == "alabama"
    assert city["categories"] == ["City Council", "Planning Commission"]
    assert city["coordinates"] is None  # not invented
    assert "attribution" in out


# --- meetings ---------------------------------------------------------------------------------------------------------


def test_list_recent_meetings_shape_and_ids():
    ctx, api = ctx_for(BASE_ROUTES)
    out = tools.list_recent_meetings(ctx, government_id="tuscaloosa-alabama", limit=10)
    assert out["count"] == 3 and out["page"] == 1
    m0, m1 = out["meetings"][0], out["meetings"][1]
    assert m0["meeting_id"] == "14313" and m0["page_url"].endswith("/meetings/14313")
    assert m1["meeting_id"] == "video:BBBBBBBBBBB"
    assert m0["government"] == "tuscaloosa_0177256"
    for key in ("title", "date", "category", "category_tag", "topics", "video_url", "source_url", "thumbnail_url",
                "duration_minutes", "summary_preview"):
        assert key in m0
    _path, params = next(c for c in api.calls if c[0] == "/api/meetings")
    assert params["state"] == "AL" and params["city"] == "Tuscaloosa"


def test_list_recent_meetings_body_filter_and_dates():
    ctx, _ = ctx_for(BASE_ROUTES)
    out = tools.list_recent_meetings(ctx, government_id="tuscaloosa_0177256", category_tag="b-council",
                                     start_date="2026-11-01")
    assert [m["meeting_id"] for m in out["meetings"]] == ["14313"]
    assert out["meetings"][0]["category"] == "City Council"
    assert out["meetings"][0]["category_tag"] == "b-council"
    assert any("title names the body" in n for n in out["notes"])


def test_category_tag_must_belong_to_the_place():
    ctx, _ = ctx_for(BASE_ROUTES)
    with pytest.raises(tools.ToolError, match="not a body"):
        tools.list_recent_meetings(ctx, government_id="tuscaloosa_0177256", category_tag="other")


def test_counties_get_only_their_own_meetings_not_the_states():
    statewide = {"items": [{"meeting_id": 1, "title": "Mobile Council", "date": "2026-11-01", "jurisdiction": "Mobile"}],
                 "pagination": {"total": 1}}
    ctx, api = ctx_for(BASE_ROUTES + [("/api/meetings", {"state": "AL"}, statewide)])
    out = tools.list_recent_meetings(ctx, government_id="01125")
    params = next(c[1] for c in api.calls if c[0] == "/api/meetings")
    assert params["state"] == "AL" and params["city"] == "Tuscaloosa County"
    assert out["count"] == 0


def test_other_places_with_a_similar_name_are_not_credited():
    ctx, _ = ctx_for(BASE_ROUTES)
    out = tools.list_recent_meetings(ctx, government_id="tuscaloosa_0177256")
    assert "15000" not in [m["meeting_id"] for m in out["meetings"]] and out["has_more"] is False
    stats = tools.get_government_stats(ctx, "tuscaloosa_0177256", days=365)
    assert stats["government_id"] == "tuscaloosa_0177256"


def test_too_many_governments_is_a_tool_error():
    ctx, _ = ctx_for(BASE_ROUTES)
    with pytest.raises(tools.ToolError, match="At most"):
        tools.search_meeting_content(ctx, "budget", government_ids=["0177256"] * 11)


def test_video_meeting_ids_must_be_youtube_ids():
    ctx, _ = ctx_for(BASE_ROUTES)
    with pytest.raises(tools.ToolError, match="YouTube"):
        tools.get_meeting(ctx, "video:../../stats")


def test_names_without_an_exact_match_resolve_to_nothing():
    ctx, _ = ctx_for(BASE_ROUTES)
    assert ctx.places.resolve("tusc-alabama") is None


def test_get_meeting_and_transcript_search():
    routes = BASE_ROUTES + [
        ("/api/meeting/14313", {}, {"event_meeting_id": 14313, "body_name": "City Council", "jurisdiction_name": "Tuscaloosa",
                                    "state_code": "AL", "meeting_date": "2026-11-17", "video_id": "AAAAAAAAAAA",
                                    "decisions": [{"headline": "Rezoning approved"}], "documents": []}),
        ("/api/meeting/AAAAAAAAAAA/transcript", {}, {"segments": [
            {"start": 12.0, "text": "We now take up the data center ordinance."},
            {"start": 40.5, "text": "Public comment on the ordinance."},
            {"start": 60.0, "text": "Motion carries."}]}),
    ]
    ctx, _ = ctx_for(routes)
    out = tools.get_meeting(ctx, "14313", include_transcript=True)
    assert out["meeting"]["category"] == "City Council"
    assert out["meeting"]["transcript"]["available"] is True
    hits = tools.search_meeting_transcript(ctx, "14313", "ordinance")
    assert hits["count"] == 2
    assert hits["matches"][0]["jump_url"].endswith("&t=12s")
    phrase = tools.search_meeting_transcript(ctx, "14313", '"data center"')
    assert phrase["count"] == 1
    with pytest.raises(tools.ToolError):
        tools.get_meeting(ctx, "not an id")


def test_search_is_scoped_by_state_and_city_and_strips_marks():
    search_body = {
        "results": {
            "meetings": [{"type": "meeting", "title": "Tuscaloosa City Council", "url": "/meetings/14313",
                          "description": "the <mark>data</mark> <mark>center</mark> vote",
                          "metadata": {"meeting_id": 14313, "date": "2026-11-17", "jurisdiction": "Tuscaloosa",
                                       "state_code": "AL"}}],
            "meeting_documents": [],
        },
        "pagination": {"has_next": True},
    }
    ctx, api = ctx_for(BASE_ROUTES + [("/api/search", {"types": "meetings,meeting_documents", "state": "AL",
                                                        "city": "Tuscaloosa"}, search_body)])
    out = tools.search_meeting_content(ctx, "data center", government_id="tuscaloosa_0177256")
    assert out["count"] == 1
    r = out["meetings"][0]
    assert r["meeting_id"] == "14313" and r["page_url"] == "https://www.communityone.com/meetings/14313"
    assert r["search"]["preview"] == "the data center vote"
    assert out["next_cursor"] == "2"
    params = next(c[1] for c in api.calls if c[0] == "/api/search" and c[1].get("types") != "jurisdictions")
    assert params["state"] == "AL" and params["city"] == "Tuscaloosa"
    assert "jurisdiction_id" not in params  # the API ignores it for meetings today; state/city do filter


def test_semantic_search_says_it_is_keyword():
    ctx, _ = ctx_for(BASE_ROUTES + [("/api/search", {"types": "meetings"}, {"results": {"meetings": []}})])
    out = tools.search_meetings_semantic(ctx, "housing")
    assert out["match_type"] == "keyword"
    assert any("no semantic index" in n for n in out["notes"])


def test_vocabulary_lists_bodies_as_categories():
    routes = BASE_ROUTES + [("/api/topics", {"state": "AL", "city": "Tuscaloosa"},
                             [{"topic_id": 1, "name": "Zoning", "meeting_count": 9},
                              {"topic_id": 2, "name": "Water", "meeting_count": 4}])]
    ctx, _ = ctx_for(routes)
    out = tools.discover_meeting_vocabulary(ctx, government_id="tuscaloosa_0177256", topic_limit=1)
    assert out["categories"][0] == {"name": "City Council", "category_tag": "b-council", "count": 359,
                                    "government": "tuscaloosa_0177256"}
    assert out["topics"] == [{"topic": "Zoning", "count": 9}]


def test_government_id_and_ids_are_exclusive():
    ctx, _ = ctx_for(BASE_ROUTES)
    with pytest.raises(tools.ToolError, match="not both"):
        tools.discover_meeting_vocabulary(ctx, government_id="0177256", government_ids=["0177256"])


# --- documents --------------------------------------------------------------------------------------------------------


def test_read_pdf_pages_returns_cited_pages():
    pymupdf = pytest.importorskip("pymupdf")  # only to build the fixture; the server reads with pypdf
    from navigator_mcp.documents import read_pdf_pages

    doc = pymupdf.open()
    for i in range(1, 4):
        doc.new_page().insert_text((72, 72), f"Agenda item {i}")
    pdf = doc.tobytes()
    out = read_pdf_pages(pdf, 2, 3)
    assert out["page_count"] == 3 and out["start_page"] == 2 and out["end_page"] == 3
    assert "## Page 2" in out["markdown"] and "Agenda item 3" in out["markdown"]
    assert "## Page 1" not in out["markdown"]


def test_read_document_pages_rejects_non_urls():
    ctx, _ = ctx_for(BASE_ROUTES)
    with pytest.raises(tools.ToolError):
        tools.read_document_pages(ctx, "file:///etc/passwd")


# --- the server matches the Open Publica contract ----------------------------------------------------------------------


def test_server_exposes_every_openpublica_tool_with_the_same_arguments():
    from navigator_mcp.server import build_server

    contract = json.loads((Path(__file__).parent / "fixtures" / "openpublica_tools_contract.json").read_text())
    server = build_server(api=FakeAPI([]))
    raw = server.list_tools()
    # Compare the wire form (camelCase JSON), which is what clients receive.
    wire = [t.model_dump(by_alias=True, exclude_none=True, mode="json")
            for t in (asyncio.run(raw) if asyncio.iscoroutine(raw) else raw)]
    listed = {t["name"]: t for t in wire}
    for name, spec in contract["tools"].items():
        assert name in listed, f"missing tool {name}"
        props = listed[name]["inputSchema"].get("properties", {})
        assert list(props) == spec["arguments"], name
        assert sorted(listed[name]["inputSchema"].get("required", [])) == spec["required"], name
        assert listed[name]["annotations"]["readOnlyHint"] is True
    assert {"search_documents", "read_document_pages"} <= set(listed)
