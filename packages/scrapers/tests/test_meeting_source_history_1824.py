"""Dated meeting-source history (#1824). No network, no database."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

import httpx

from scrapers.discovery import meeting_source_history as h
from scrapers.discovery import survey_meeting_sources as sms
from scrapers.platforms import run as platform_run
from scrapers.platforms.http import PoliteClient

JID = "tuscaloosa_0177256"
T0 = datetime(2026, 12, 7, tzinfo=timezone.utc)
SUITEONE = "https://tuscaloosaal.suiteonemedia.com"
CIVICCLERK = "https://tuscaloosaal.portal.civicclerk.com/"


def _row(platform: str, url: str, **kw: Any) -> dict[str, Any]:
    base = {"jurisdiction_id": JID, "platform": platform, "url": url, "found_on": None, "first_seen_at": T0,
            "last_ok_at": None, "last_checked_at": None, "last_status": None, "ended_at": None, "end_reason": None}
    return {**base, **kw}


def test_source_id_is_md5_of_government_platform_url():
    assert h.meeting_source_id(JID, "civicclerk", CIVICCLERK) == h.meeting_source_id(JID, "civicclerk", CIVICCLERK)
    assert h.meeting_source_id(JID, "civicclerk", CIVICCLERK) != h.meeting_source_id(JID, "suiteone", CIVICCLERK)
    assert len(h.meeting_source_id(JID, "x", "y")) == 32


def test_a_move_closes_the_old_row_and_opens_the_new_one():
    existing = [_row("suiteone", SUITEONE, last_status="moved")]
    plan = h.plan_survey(JID, existing, [h.FoundSource("civicclerk", CIVICCLERK, "https://www.tuscaloosa.com/meetings")], T0)
    assert [r["platform"] for r in plan.opened] == ["civicclerk"]
    assert plan.opened[0]["first_seen_at"] == T0 and plan.opened[0]["ended_at"] is None
    assert [r["platform"] for r in plan.closed] == ["suiteone"]
    assert plan.closed[0]["ended_at"] == T0 and plan.closed[0]["end_reason"] == "moved"
    assert len(plan.rows()) == 2  # nothing is deleted: both rows are written


def test_a_source_still_working_is_not_closed_when_unseen():
    existing = [_row("granicus", "https://x.granicus.com", last_status="ok")]
    plan = h.plan_survey(JID, existing, [], T0)
    assert plan.closed == [] and plan.opened == []


def test_blocked_source_closes_only_when_the_site_no_longer_links_it():
    existing = [_row("suiteone", SUITEONE, last_status="blocked")]
    assert h.plan_survey(JID, existing, [h.FoundSource("suiteone", SUITEONE)], T0).closed == []
    closed = h.plan_survey(JID, existing, [], T0).closed
    assert closed[0]["end_reason"] == "blocked"


def test_a_closed_row_is_never_reopened_by_a_survey():
    existing = [_row("suiteone", SUITEONE, ended_at=T0, end_reason="moved", last_status="moved")]
    plan = h.plan_survey(JID, existing, [h.FoundSource("suiteone", SUITEONE)], T0)
    assert plan.opened == [] and plan.touched == [] and plan.closed == []
    assert plan.still_linked_closed == [h.meeting_source_id(JID, "suiteone", SUITEONE)]


def test_survey_without_sources_opens_nothing_and_none_platform_is_skipped():
    plan = h.plan_survey(JID, [], [h.FoundSource("none", "https://city.gov")], T0)
    assert plan.rows() == []


def test_vendor_home_redirect_is_moved():
    assert h.classify_fetch(SUITEONE, 200, "https://suiteonemedia.com/") == "moved"  # another host
    assert h.classify_fetch("https://a.example.com/Events", 200, "https://a.example.com/") == "moved"  # host root
    assert h.classify_fetch(SUITEONE, 404, SUITEONE) == "moved"
    assert h.classify_fetch(SUITEONE, 200, SUITEONE) == "ok"
    assert h.classify_fetch("https://www.a.com/x", 200, "https://a.com/x") == "ok"  # www is the same host
    assert h.classify_fetch(SUITEONE, 500) == "error"


def test_403_and_429_are_blocked_and_portal_results_map():
    assert h.classify_fetch(SUITEONE, 403) == "blocked"
    assert h.classify_fetch(SUITEONE, 429) == "blocked"
    assert h.classify_portal_result("blocked") == "blocked"
    assert h.classify_portal_result("robots_disallowed") == "blocked"
    assert h.classify_portal_result("error", "x: HTTP 404") == "moved"
    assert h.classify_portal_result("ok") == "ok" and h.classify_portal_result("empty") == "empty"
    assert h.classify_portal_result("error", "timeout") == "error"


def test_read_records_outcome_on_its_row():
    row = _row("civicclerk", CIVICCLERK)
    ok = h.apply_read(row, "ok", T0)
    assert ok["last_ok_at"] == T0 and ok["last_checked_at"] == T0 and ok["last_status"] == "ok"
    gone = h.apply_read(ok, "moved", datetime(2026, 12, 8, tzinfo=timezone.utc))
    assert gone["last_ok_at"] == T0 and gone["last_status"] == "moved"
    assert h.needs_resurvey([gone]) and not h.needs_resurvey([ok])


def test_a_403_is_never_retried():
    calls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(403, text="<html>Forbidden</html>", headers={"content-type": "text/html"})

    http = PoliteClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), min_interval_s=0, use_vpn_bypass=False)
    status, _ = asyncio.run(platform_run.probe_source(http, SUITEONE + "/Events"))
    assert status == "blocked"
    assert calls.count("/Events") == 1


def test_probe_classifies_a_vendor_home_redirect_as_moved():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.host == "tuscaloosaal.suiteonemedia.com":
            return httpx.Response(302, headers={"location": "https://suiteonemedia.com/"})
        return httpx.Response(200, text="<html>home</html>", headers={"content-type": "text/html"})

    http = PoliteClient(
        httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True),
        min_interval_s=0, use_vpn_bypass=False,
    )
    status, _ = asyncio.run(platform_run.probe_source(http, SUITEONE))
    assert status == "moved"


def test_seed_closes_suiteone_and_opens_civicclerk():
    by_platform = {s["platform"]: s for s in h.SEED_SOURCES}
    assert by_platform["suiteone"]["ended_at"] == datetime(2026, 11, 15, tzinfo=timezone.utc)
    assert by_platform["suiteone"]["end_reason"] == "moved"
    assert by_platform["civicclerk"]["ended_at"] is None
    assert by_platform["civicclerk"]["first_seen_at"] == datetime(2026, 12, 4, tzinfo=timezone.utc)
    assert {s["jurisdiction_id"] for s in h.SEED_SOURCES} == {JID}
    assert "COALESCE" in h._SEED_UPSERT and "ON CONFLICT (meeting_source_id)" in h._SEED_UPSERT  # idempotent


def test_run_history_targets_read_current_sources_only():
    rows = [_row("civicclerk", CIVICCLERK), _row("suiteone", SUITEONE)]
    targets, by_portal, unread = platform_run.history_targets(rows, "AL")
    assert [(t.platform, t.portal, t.state_code, t.jurisdiction_id) for t in targets] == [
        ("civicclerk", "tuscaloosaal.portal.civicclerk.com", "AL", JID)
    ]
    assert [r["platform"] for r in unread] == ["suiteone"]
    assert by_portal[("civicclerk", "tuscaloosaal.portal.civicclerk.com")]["url"] == CIVICCLERK


def test_survey_gate_still_requires_government_and_state_on_vendor_pages():
    gov = sms.Government("abilene_1", "1", "Abilene", "TX", "Texas", "municipality")
    assert not sms.vendor_page_matches("<title>Invalid parameters</title>", "https://abilenetx.legistar.com/", gov)
    # Only what the survey accepted reaches the history: no sources, no new rows.
    assert h.plan_survey("abilene_1", [], [], T0).opened == []
