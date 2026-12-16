"""ingestion.law_areas.boundaries (#3102): the seed, the query and paging. No network."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from ingestion.law_areas import boundaries as b
from ingestion.shelters.open_data import StopFetching

SEEDS = Path(__file__).resolve().parents[3] / "dbt_project/seeds"


class _Resp:
    def __init__(self, doc, status=200):
        self.text, self.status_code = json.dumps(doc), status

    def raise_for_status(self):
        assert self.status_code < 400


class _Client:
    def __init__(self, *pages):
        self.pages, self.asked = list(pages), []

    def get(self, url, params):
        self.asked.append((url, params))
        return self.pages.pop(0)


LAYER = {
    "layer_id": "x",
    "layer_url": "https://e.org/FeatureServer/4",
    "where_clause": "kind='H'",
}


def test_reads_every_page_with_the_layers_filter():
    c = _Client(
        _Resp({"features": [{"id": 1}, {"id": 2}], "exceededTransferLimit": True}),
        _Resp({"features": [{"id": 3}]}),
    )
    assert [f["id"] for f in b.fetch_layer(c, LAYER, delay=0)] == [1, 2, 3]
    assert [p["resultOffset"] for _, p in c.asked] == [0, 2]
    assert {p["where"] for _, p in c.asked} == {"kind='H'"}


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_stops_the_layer(status):
    c = _Client(_Resp({}, status))
    with pytest.raises(StopFetching):
        b.fetch_layer(c, LAYER, delay=0)
    assert len(c.asked) == 1


def test_every_rule_cites_its_law_and_uses_a_known_type():
    with (SEEDS / "place_law_area_rule.csv").open(encoding="utf-8") as f:
        rules = list(csv.DictReader(f))
    with (SEEDS / "law_rule_type.csv").open(encoding="utf-8") as f:
        types = {(r["topic_slug"], r["rule_type"]) for r in csv.DictReader(f)}
    places = {
        ly["jurisdiction_id"]
        for ly in b.read_layers(SEEDS / "law_area_boundary_layer.csv")
    }
    assert rules
    for r in rules:
        assert (r["topic_slug"], r["rule_type"]) in types
        assert r["section_cite"] and r["law_url"].startswith("https://")
        assert r["jurisdiction_id"] in places
