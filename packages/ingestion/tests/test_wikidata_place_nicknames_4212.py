"""Place nicknames from Wikidata (#4212): which places are asked, the query, the answer and what is saved."""

from __future__ import annotations

import json
import urllib.parse
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from ingestion.wikidata import place_nicknames as pn
from ingestion.wikidata.place_images import Blocked


def _cache(tmp_path: Path) -> Path:
    st = tmp_path / "AL"
    st.mkdir()
    (st / "wikidata_enrichment_city.json").write_text(
        json.dumps(
            {
                "jurisdiction_type": "city",
                "rows": [
                    {"wikidata_id": "Q1", "item_label": "Testville", "fips_code": "01-00001"},
                    {"wikidata_id": "Q2", "item_label": "Other", "fips_code": "0100002"},
                    {"wikidata_id": "not-an-id", "item_label": "Bad", "fips_code": "0100003"},
                ],
            }
        )
    )
    return tmp_path


def test_census_code_follows_the_photo_rule():
    assert pn.census_code("01-00001", "city") == "0100001"
    assert pn.census_code("01001", "county") == "01001"
    assert pn.census_code("01001", "city") is None
    assert pn.census_code(None, "county") is None


def test_only_places_with_an_edition_are_asked(tmp_path):
    cache = _cache(tmp_path)
    assert [p.wikidata_id for p in pn.iter_cached_places(cache, {"0100001"})] == ["Q1"]
    assert [p.wikidata_id for p in pn.iter_cached_places(cache, None)] == ["Q1", "Q2"]


def test_the_query_asks_for_english_nicknames_and_aliases_and_skips_deprecated_ones():
    q = urllib.parse.parse_qs(urllib.parse.urlparse(pn.query_url(["Q1", "Q2"])).query)["query"][0]
    assert "wd:Q1 wd:Q2" in q and "P1449" in q and "DeprecatedRank" in q and "LANG(?nick) = 'en'" in q
    assert "skos:altLabel" in q and "BIND('alias' AS ?kind)" in q and "BIND('nickname' AS ?kind)" in q  # #4496
    with pytest.raises(ValueError):
        pn.query_url(["Q1", "x"])
    with pytest.raises(ValueError):
        pn.query_url([f"Q{i}" for i in range(pn.BATCH + 1)])


def test_the_answer_is_grouped_trimmed_and_deduplicated():
    payload = {
        "results": {
            "bindings": [
                {"item": {"value": "http://www.wikidata.org/entity/Q1"}, "nick": {"value": " T-Town "}},
                {"item": {"value": "http://www.wikidata.org/entity/Q1"}, "nick": {"value": "T-Town"}},
                {"item": {"value": "http://www.wikidata.org/entity/Q1"}, "nick": {"value": "River  City"}},
                {"item": {"value": "http://www.wikidata.org/entity/bad"}, "nick": {"value": "Nope"}},
            ]
        }
    }
    assert pn.parse_bindings(payload) == {"Q1": [("T-Town", "nickname"), ("River City", "nickname")]}


def test_an_alias_that_is_also_a_nickname_stays_a_nickname():  # #4496
    item = {"value": "http://www.wikidata.org/entity/Q1"}
    payload = {
        "results": {
            "bindings": [
                {"item": item, "nick": {"value": "T-Town"}, "kind": {"value": "alias"}},
                {"item": item, "nick": {"value": "T-Town"}, "kind": {"value": "nickname"}},
                {"item": item, "nick": {"value": "Druid City"}, "kind": {"value": "alias"}},
                {"item": item, "nick": {"value": "Odd"}, "kind": {"value": "other"}},
            ]
        }
    }
    assert pn.parse_bindings(payload) == {"Q1": [("T-Town", "nickname"), ("Druid City", "alias")]}


def test_batches_wait_between_queries_and_a_429_without_a_time_stops():
    places = [pn.Place(f"Q{i}", None, "AL", "city", None) for i in range(pn.BATCH + 1)]
    slept: list[float] = []
    calls: list[str] = []

    def ok(url: str) -> Any:
        calls.append(url)
        return {"results": {"bindings": []}}

    out = list(pn.resolve(places, get_json=ok, delay=7, sleep=slept.append))
    assert [len(b) for b, _ in out] == [pn.BATCH, 1] and slept == [7] and len(calls) == 2

    def refused(url: str) -> Any:
        raise Blocked("Wikidata answered 429", None)

    with pytest.raises(Blocked):
        list(pn.resolve(places, get_json=refused, sleep=slept.append))


class _Cur:
    def __init__(self) -> None:
        self.sql: list[tuple[str, Any]] = []

    def __enter__(self) -> _Cur:  # noqa: PYI034
        return self

    def __exit__(self, *a: object) -> None:
        return None

    def execute(self, sql: str, params: Any = None) -> None:
        self.sql.append((sql, params))


class _Conn:
    def __init__(self) -> None:
        self.cur = _Cur()
        self.committed = False

    def cursor(self) -> _Cur:
        return self.cur

    def commit(self) -> None:
        self.committed = True


def test_every_asked_place_gets_its_answer_recorded_and_nothing_else_runs():
    conn = _Conn()
    at = datetime(2026, 12, 17, tzinfo=UTC)
    batch = [pn.Place("Q1", "Testville", "AL", "city", "0100001"), pn.Place("Q2", "Other", "AL", "city", "0100002")]
    assert pn.save(conn, batch, {"Q1": [("T-Town", "alias")]}, fetched_at=at) == 1
    checks = [p for s, p in conn.cur.sql if s == pn.CHECK_SQL]
    nicks = [p for s, p in conn.cur.sql if s == pn.NICK_SQL]
    assert [(c[0], c[-2]) for c in checks] == [("Q1", 1), ("Q2", 0)]
    assert nicks == [("Q1", "T-Town", "alias", "Testville", "AL", "city", "0100001", at)]
    assert "asked_aliases = true" in pn.CHECK_SQL  # places answered before #4496 are asked again
    # Only the table set-up and the two upserts: a nickname removed from Wikidata is never removed here.
    assert {s for s, _ in conn.cur.sql} == {pn.DDL, pn.CHECK_SQL, pn.NICK_SQL}
    assert conn.committed
