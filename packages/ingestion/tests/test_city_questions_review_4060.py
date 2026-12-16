"""The review queue's safeguards (#4060): what may be confirmed without the owner. No database and no network."""

from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from ingestion.city_questions import review as rv

SITE = "https://www.testville.gov"
CAPS = [{"area_kind": "tourist_overlay", "area_label": "Downtown", "license_cap": 150, "license_cap_scope": "larger buildings", "license_count": None}]
FIG = [{"area_kind": "tourist_overlay", "license_count": 87, "counted_on": "2026-12-01"}]


class Web:
    """A web client answering from a dict of url -> (status, body or redirect)."""

    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def get(self, url, **kw):
        self.asked.append((url, kw["headers"]["User-Agent"]))
        status, body, kind = (*self.pages[url], "text/html")[:3]
        headers = {"content-type": kind, "location": body if status in (301, 302) else ""}
        return SimpleNamespace(status_code=status, headers=headers, text=body, content=body.encode())


@pytest.fixture
def db(monkeypatch):
    """One reply, its place and its caps; ``log`` gets every write."""
    reply = {"jurisdiction_id": "t_01", "topic_slug": "short-term-rentals", "source_url": f"{SITE}/str", "status": "pending"}
    log, office = [], []

    def rows(conn, sql, args):
        if "city_question_reply " in sql:
            return [reply]
        if "place_topic_contact" in sql:
            return office
        return CAPS if "place_law_area" in sql else [{"name": "Testville", "state_code": "AL", "website_url": SITE}]

    class Cur:
        rowcount = 1

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, args=()):
            log.append((sql.split()[0], args))

    monkeypatch.setattr(rv, "_all", rows)
    return SimpleNamespace(conn=SimpleNamespace(cursor=lambda: Cur()), reply=reply, log=log, office=office)


def _record(db, verdict="confirmed", figures=FIG, client=None, **kw):
    return rv.record(db.conn, db.conn, "id", verdict, reason="It answers.", figures=figures, client=client, **kw)


def _counts(db):
    return [a for what, a in db.log if what == "INSERT"]


def test_the_citys_own_page_confirms(db):
    web = Web({f"{SITE}/str": (200, "<p>There are <b>87</b> active short-term rental licenses downtown.</p>")})
    assert _record(db, client=web)["status"] == "confirmed"
    (row,) = _counts(db)
    assert row[2:7] == ("tourist_overlay", date(2026, 12, 1), 87, "larger buildings", f"{SITE}/str") and row[-1] == "page_check"
    assert "open-navigator" in web.asked[0][1]


@pytest.mark.parametrize(
    "page",
    [(200, "We issued 1,087 short-term rental licenses."), (200, "Route 87 is closed."), (403, "no"), (200, "87 licenses", "application/pdf"), (302, "https://elsewhere.example/87")],
)
def test_anything_less_goes_to_the_owner_and_records_no_count(db, page):
    out = _record(db, client=Web({f"{SITE}/str": page}))
    assert out["status"] == "owner" and out["why"] and _counts(db) == []


def test_the_site_the_office_page_is_on_counts_as_the_citys_own(db):
    db.reply["source_url"] = "https://testville.com/str/count"
    web = Web({"https://testville.com/str/count": (200, "87 active short-term rental licenses")})
    assert _record(db, client=web)["status"] == "owner" and web.asked == []
    db.reply["status"] = "pending"
    db.office.append({"source_url": "https://www.testville.com/str"})
    assert _record(db, client=web)["status"] == "confirmed"


@pytest.mark.parametrize("url", [None, "https://testville.gov.evil.example/str", "http://127.0.0.1/str", "https://blog.example/87"])
def test_no_link_or_someone_elses_link_is_never_fetched(db, url):
    db.reply["source_url"] = url
    web = Web({})
    assert _record(db, client=web)["status"] == "owner" and web.asked == [] and _counts(db) == []


def test_the_owner_can_confirm_and_only_the_owner_once_it_is_theirs(db):
    db.reply.update(source_url=None, status="owner")
    with pytest.raises(rv.ReviewError, match="waiting for the owner"):
        _record(db, "rejected")
    assert _record(db, owner_said=True)["status"] == "confirmed"
    (row,) = _counts(db)
    assert row[6] == SITE and row[-1] == "owner"


def test_a_closed_reply_is_left_alone(db):
    db.reply["status"] = "confirmed"
    with pytest.raises(rv.ReviewError, match="already confirmed"):
        _record(db, "rejected", owner_said=True)
    assert db.log == []


@pytest.mark.parametrize(
    "bad",
    [
        [],
        [{**FIG[0], "area_kind": "rest_of_city"}],
        [{**FIG[0], "license_count": "87"}],
        [{**FIG[0], "license_count": True}],
        [{**FIG[0], "counted_on": "lately"}],
        [{**FIG[0], "counted_on": (date.today() + timedelta(days=2)).isoformat()}],
        [{**FIG[0], "area_kind": "everywhere"}],
    ],
)
def test_bad_figures_are_refused_even_from_the_owner(db, bad):
    with pytest.raises(rv.ReviewError):
        _record(db, figures=bad, owner_said=True)
    assert db.log == []
