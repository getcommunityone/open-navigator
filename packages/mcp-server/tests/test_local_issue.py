"""local_issue (#2294): what a government said, decided and scheduled on a topic; groups; officials at official contact."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
from test_tools import BASE_ROUTES, ctx_for

from navigator_mcp import help as h
from navigator_mcp import tools
from navigator_mcp.api import APIError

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
