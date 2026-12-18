"""USGS stations loader (#4220): paging, rows keyed by the permanent identifier, one retry on a dropped connection."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import httpx
import pytest
from ingestion.usgs import structures as st

SEEN = datetime(2026, 12, 18, tzinfo=UTC)


def test_pages_are_in_a_fixed_order_and_a_state_filters():
    p = st.query_params(2000, "AL")
    assert p["orderByFields"] == "OBJECTID" and p["resultOffset"] == 2000 and p["resultRecordCount"] == st.PAGE
    assert p["where"] == "STATE = 'AL'" and p["outSR"] == 4326 and p["f"] == "geojson"
    assert st.query_params(0, None)["where"] == "1=1"


def test_rows_are_keyed_by_the_permanent_identifier_and_one_without_is_skipped():
    feats = [
        {"properties": {"permanent_identifier": "p1", "name": "Station 1"}, "geometry": {"type": "Point", "coordinates": [-87.5, 33.2]}},
        {"properties": {"permanent_identifier": "p1", "name": "Station 1 again"}, "geometry": None},
        {"properties": {"name": "No id"}, "geometry": None},
    ]
    rows = st.bronze_rows("fire_ems", feats, seen_at=SEEN)
    assert len(rows) == 1
    layer, fid, props, geom, first, last = rows[0]
    assert (layer, fid) == ("fire_ems", "p1") and json.loads(props)["name"] == "Station 1 again"
    assert geom is None and first == last == SEEN


class _Client:
    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = 0

    def get(self, url, params=None):
        self.calls += 1
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a


def test_a_dropped_connection_is_tried_once_more(monkeypatch):
    monkeypatch.setattr(st.time, "sleep", lambda s: None)
    ok = httpx.Response(200, text="{}")
    c = _Client([httpx.RemoteProtocolError("Server disconnected"), ok])
    assert st.get_with_one_retry(c, "u", {}) is ok and c.calls == 2


def test_a_second_drop_gives_up(monkeypatch):
    monkeypatch.setattr(st.time, "sleep", lambda s: None)
    c = _Client([httpx.ReadTimeout("slow"), httpx.ReadTimeout("slow")])
    with pytest.raises(httpx.ReadTimeout):
        st.get_with_one_retry(c, "u", {})
    assert c.calls == 2


def test_a_429_is_not_retried_and_stops_the_layer(monkeypatch):
    monkeypatch.setattr(st.time, "sleep", lambda s: None)
    c = _Client([httpx.Response(429, text="slow down", request=httpx.Request("GET", "https://example.invalid"))])
    with pytest.raises(st.StopFetching):
        st.fetch_layer(c, 16, state=None, delay=0)
    assert c.calls == 1


def test_paging_stops_on_a_short_page(monkeypatch):
    monkeypatch.setattr(st.time, "sleep", lambda s: None)

    def page(n):
        body = json.dumps({"features": [{"properties": {}}] * n})
        return httpx.Response(200, text=body, request=httpx.Request("GET", "https://example.invalid"))

    c = _Client([page(st.PAGE), page(3)])
    assert len(st.fetch_layer(c, 16, state="AL", delay=0)) == st.PAGE + 3 and c.calls == 2
