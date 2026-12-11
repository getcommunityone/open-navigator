"""#2579: data-request issue parsing, status precedence and the admin route."""

from __future__ import annotations

import asyncio

import httpx

import api.routes.data_requests as dr
from api.auth import require_admin
from api.main import app

BODY = """Data request to a publisher. The owner sends it.

| | |
|---|---|
| **Organization** | Erin Brockovich (Brockovich Inc.) |
| **Source** | [Brockovich data center map](https://brockovichdatacenter.com/) (community reports) |
| **Send to** | contact@brockovich.com |
| **Draft (Google Drive)** | [Data request: Erin](https://docs.google.com/document/d/abc/edit) in the folder |
| **Related** | #2557 |

## Problem
| not | table row after heading |
"""


def _issue(labels, body=BODY, **kw):
    base = {
        "number": 2578,
        "title": "ask",
        "html_url": "https://github.com/x/y/issues/2578",
        "state": "open",
        "updated_at": "2026-12-08T10:00:00Z",
        "body": body,
        "labels": [{"name": n} for n in labels],
    }
    base.update(kw)
    return base


def test_table_parse_with_source_trailing_text():
    row = dr.parse_issue(_issue(["data-request", "request: drafted"]))
    assert row.organization == "Erin Brockovich (Brockovich Inc.)"
    assert row.source == "Brockovich data center map"
    assert row.source_url == "https://brockovichdatacenter.com/"
    assert row.send_to == "contact@brockovich.com"
    assert row.draft_url == "https://docs.google.com/document/d/abc/edit"
    assert row.status == "drafted"
    assert row.state == "open"


GRANT_BODY = """Technology grant.

| | |
|---|---|
| **Organization** | Microsoft |
| **Source** | [Azure for Nonprofits](https://www.microsoft.com/en-us/nonprofits/azure) |
| **Type** | Tech grant |
| **Requested** | 2026-10-02 |
| **Granted** | 2026-10-20 |
| **Expected reply** | not known |
| **Renewal** | 2027-02-30 |
| **Value** | $2,000 a year (owner's figure) |
| **Related** | #2858, #2859 |
"""


def test_2869_dates_kind_value_related():
    row = dr.parse_issue(_issue(["data-request", "request: granted"], body=GRANT_BODY))
    assert row.kind == "grant"
    assert row.requested_on == "2026-10-02"
    assert row.granted_on == "2026-10-20"
    assert row.expected_on is None  # words, not a date
    assert row.renews_on is None  # not a real date
    assert row.value == "$2,000 a year (owner's figure)"
    assert row.related == [2858, 2859]


def test_2869_kind_fallbacks():
    assert dr.kind_of("API access", "") == "api"
    assert dr.kind_of(None, "chore(tech-grant): Adobe Express") == "grant"
    assert dr.kind_of(None, "chore(data-request): ask FracTracker") == "data"
    row = dr.parse_issue(_issue(["data-request"]))
    assert row.kind == "data" and row.related == [2557]
    assert row.requested_on is None and row.value is None


def test_missing_rows_are_null():
    row = dr.parse_issue(_issue(["data-request"], body="no table here"))
    assert row.organization is None
    assert row.source is None and row.source_url is None
    assert row.send_to is None and row.draft_url is None
    assert row.status == "unknown"


def test_status_precedence():
    f = dr.status_from_labels
    assert f(["request: drafted", "request: sent"]) == "sent"
    assert f(["request: sent", "request: replied"]) == "replied"
    assert f(["request: replied", "request: declined"]) == "declined"
    assert f(["request: declined", "request: granted"]) == "granted"
    assert f(["request: drafted", "request: no contact"]) == "no_contact"
    assert f(["request: no contact"]) == "no_contact"
    assert f(["data-request"]) == "unknown"


def test_parse_issues_skips_pull_requests_and_sorts():
    older = _issue(["request: sent"], number=1, updated_at="2026-01-01T00:00:00Z")
    newer = _issue(["request: sent"], number=2, updated_at="2026-02-01T00:00:00Z")
    pr = _issue(["request: sent"], number=3, pull_request={"url": "x"})
    assert [r.number for r in dr.parse_issues([older, pr, newer])] == [2, 1]


def _get(path):
    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            return await c.get(path)

    return asyncio.run(go())


def test_route_admin_only_caches_and_502(monkeypatch):
    dr._cache.update(at=0.0, value=None)
    assert _get("/api/data-requests").status_code in (401, 403)

    app.dependency_overrides[require_admin] = lambda: object()
    try:
        calls = {"n": 0}

        async def fake_ok():
            calls["n"] += 1
            return [_issue(["request: granted"])]

        monkeypatch.setattr(dr, "_fetch_issues", fake_ok)
        r1 = _get("/api/data-requests")
        r2 = _get("/api/data-requests")
        assert r1.status_code == 200
        assert r1.json()["requests"][0]["status"] == "granted"
        assert r2.json() == r1.json() and calls["n"] == 1

        dr._cache.update(at=0.0, value=None)

        async def fake_bad():
            raise dr.HTTPException(status_code=502, detail="GitHub returned 500")

        monkeypatch.setattr(dr, "_fetch_issues", fake_bad)
        assert _get("/api/data-requests").status_code == 502
    finally:
        app.dependency_overrides.pop(require_admin, None)
        dr._cache.update(at=0.0, value=None)


def test_response_categories_2847():
    f = dr.status_from_labels
    # Referred elsewhere outranks a plain reply; granted and declined outrank referred.
    assert f(["request: replied", "request: referred"]) == "referred"
    assert f(["request: referred", "request: declined"]) == "declined"
    assert f(["request: referred", "request: granted"]) == "granted"
    # A bounce on one address with a send that went through elsewhere stays "sent".
    assert f(["request: sent", "request: bounced"]) == "sent"
    assert f(["request: bounced"]) == "bounced"
    assert f(["request: bounced", "request: no contact"]) == "bounced"
    assert f(["request: drafted", "request: bounced"]) == "bounced"


DRAFT_WITH_TABLE_AND_IMAGES = """Tech grant follow-up. The owner sends it.

| | |
|---|---|
| **Organization** | VidNavigator |
| **Source** | [VidNavigator API](https://vidnavigator.com/) |
| **Type** | Tech grant |
| **Value** | 5 trial credits |

## Draft

| Source | What we saw |
|---|---|
| **Type** | not a tracker row |
| **Value** | 84 speakers |

![Data center votes each system found](https://media.githubusercontent.com/media/x/y/main/web_docs/static/img/data-requests/v/chart_votes.png)
"""


def test_3235_only_the_leading_table_is_read():
    """A draft's own table rows and images later in the body never change a tracker field."""
    row = dr.parse_issue(_issue(["data-request"], body=DRAFT_WITH_TABLE_AND_IMAGES))
    assert row.organization == "VidNavigator"
    assert row.source == "VidNavigator API"
    assert row.source_url == "https://vidnavigator.com/"
    assert row.kind == "grant"
    assert row.value == "5 trial credits"
    rows = dr.parse_request_table(DRAFT_WITH_TABLE_AND_IMAGES)
    assert set(rows) == {"---", "organization", "source", "type", "value"}


def test_3235_table_edges():
    """A blank line inside the table, CRLF endings and a stray pipe line before it keep every row."""
    assert dr.parse_request_table(
        "| **A** | 1 |\n\n| **B** | 2 |\n\nText\n| **C** | 3 |"
    ) == {
        "a": "1",
        "b": "2",
    }
    assert dr.parse_request_table("| **A** | 1 |\r\n| **B** | 2 |\r\n") == {
        "a": "1",
        "b": "2",
    }
    assert dr.parse_request_table("|note\n\n| **A** | 1 |") == {"a": "1"}
