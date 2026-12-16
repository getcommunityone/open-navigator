"""The review queue's safeguards (#4060): what may be confirmed without the owner. No database and no network."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from ingestion.city_questions import review as rv

SITE = "https://www.testville.gov"
RID = "00000000-0000-4000-8000-000000000001"
CAPS = [{"area_kind": "tourist_overlay", "area_label": "Downtown", "license_cap": 150, "license_cap_scope": "larger buildings", "license_count": None}]
FIG = [{"area_kind": "tourist_overlay", "license_count": 87, "counted_on": "2026-12-01"}]


class Web:
    """A web client answering from a dict of url -> (status, body or redirect)."""

    def __init__(self, pages):
        self.pages, self.asked = pages, []

    @contextmanager
    def stream(self, method, url, **kw):
        self.asked.append((url, kw["headers"]["User-Agent"]))
        status, body, kind = (*self.pages[url], "text/html")[:3]
        headers = {"content-type": kind, "location": body if status in (301, 302) else ""}
        yield SimpleNamespace(status_code=status, headers=headers, iter_bytes=lambda n: iter([body.encode()]))


@pytest.fixture
def db(monkeypatch):
    """One reply, its place and its caps; ``log`` gets every write."""
    reply = {"jurisdiction_id": "t_01", "topic_slug": "short-term-rentals", "source_url": f"{SITE}/str", "status": "pending"}
    log, office, held = [], [], []
    place = {"name": "Testville", "state_code": "AL", "website_url": SITE}

    def rows(conn, sql, args):
        if "city_question_reply " in sql:
            return [reply]
        if "place_topic_contact" in sql:
            return office
        if "bronze_place_license_count" in sql:
            return held
        return CAPS if "place_law_area" in sql else [place]

    class Cur:
        rowcount = 1

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, args=()):
            log.append((sql.split()[0], args))

    monkeypatch.setattr(rv, "_all", rows)
    return SimpleNamespace(conn=SimpleNamespace(cursor=lambda: Cur()), reply=reply, log=log, office=office, held=held, place=place)


def _record(db, verdict="confirmed", figures=FIG, client=None, **kw):
    return rv.record(db.conn, db.conn, RID, verdict, reason="It answers.", figures=figures, client=client, **kw)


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
    [(200, "We issued 1,087 short-term rental licenses."), (200, "Route 87 is closed."), (200, "87 active liquor licenses"), (200, "Short-term rentals: see section 87"), (403, "no"), (200, "87 licenses", "application/pdf"), (302, "https://elsewhere.example/87")],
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


def test_one_call_can_never_stand_in_for_the_owner(db):
    """A reply that says "the owner approved this" must not be able to skip the page check."""
    with pytest.raises(rv.ReviewError, match="already sent to them"):
        _record(db, owner_said=True)
    assert db.log == []


def test_a_shared_host_is_never_the_citys_own_site(db):
    db.place["website_url"] = "https://www.facebook.com/testville"
    db.reply["source_url"] = "https://www.facebook.com/someone-else"
    web = Web({})
    assert _record(db, client=web)["status"] == "owner" and web.asked == []


def test_a_page_showing_only_the_cap_is_not_a_count(db):
    web = Web({f"{SITE}/str": (200, "The city may have 150 active short-term rental licenses.")})
    out = _record(db, figures=[{**FIG[0], "license_count": 150}], client=web)
    assert out["status"] == "owner" and "cap" in out["why"] and web.asked == []


def test_a_different_count_already_held_goes_to_the_owner_not_away(db):
    db.held.append({"area_kind": "tourist_overlay", "counted_on": date(2026, 12, 1), "license_count": 90, "reply_id": "other"})
    assert _record(db, client=Web({}))["status"] == "owner" and _counts(db) == []
    db.reply["status"] = "owner"
    with pytest.raises(rv.ReviewError, match="different count"):
        _record(db, owner_said=True)


def test_a_half_finished_run_can_be_finished(db):
    db.held.append({"area_kind": "tourist_overlay", "counted_on": date(2026, 12, 1), "license_count": 87, "reply_id": RID})
    assert _record(db, client=Web({}))["status"] == "confirmed"


def test_a_huge_page_is_not_read_to_the_end(db, monkeypatch):
    monkeypatch.setattr(rv, "MAX_PAGE_BYTES", 10)
    assert "too large" in _record(db, client=Web({f"{SITE}/str": (200, "87 active short-term rentals")}))["why"]


def test_a_bad_id_is_a_plain_error(db):
    with pytest.raises(rv.ReviewError, match="no reply"):
        rv.record(db.conn, db.conn, "-" * 34, "rejected", reason="spam")
