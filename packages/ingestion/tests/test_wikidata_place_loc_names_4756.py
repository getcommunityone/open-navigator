"""Library of Congress name headings for places (#4756): which places are asked, the queries, the answers, the saves."""

from __future__ import annotations

import json
import urllib.parse
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from ingestion.wikidata import place_loc_names as ln
from ingestion.wikidata.place_images import Blocked

# The parts of a real id.loc.gov answer (n81133394, Courtland, Alabama) the parser reads.
COURTLAND = [
    {"@id": "_:b1", "@type": ["http://www.loc.gov/mads/rdf/v1#Source"]},
    {
        "@id": "http://id.loc.gov/authorities/names/n81133394",
        "@type": [
            "http://www.loc.gov/mads/rdf/v1#Geographic",
            "http://www.loc.gov/mads/rdf/v1#Authority",
        ],
        "http://www.loc.gov/mads/rdf/v1#authoritativeLabel": [
            {"@value": "Courtland  (Ala.)"}
        ],
    },
    {
        "@id": "http://id.loc.gov/rwo/agents/n81133394",
        "@type": ["http://www.loc.gov/mads/rdf/v1#RWO"],
    },
]


def _cache(tmp_path: Path) -> Path:
    st = tmp_path / "AL"
    st.mkdir()
    (st / "wikidata_enrichment_city.json").write_text(
        json.dumps(
            {
                "jurisdiction_type": "city",
                "rows": [
                    {
                        "wikidata_id": "Q1",
                        "item_label": "Small",
                        "fips_code": "0100001",
                        "population": "120",
                    },
                    {
                        "wikidata_id": "Q2",
                        "item_label": "Big",
                        "fips_code": "0100002",
                        "population": "98,000",
                    },
                    {
                        "wikidata_id": "Q3",
                        "item_label": "Unknown size",
                        "fips_code": "0100003",
                    },
                    {
                        "wikidata_id": "not-an-id",
                        "item_label": "Bad",
                        "fips_code": "0100004",
                    },
                ],
            }
        )
    )
    return tmp_path


def test_largest_places_are_asked_first_and_recent_ones_are_skipped(tmp_path):
    places = list(ln.iter_cached_places(_cache(tmp_path)))
    assert [p.wikidata_id for p in places] == ["Q1", "Q2", "Q3"]
    assert places[1].state_code == "AL" and places[1].population == 98000
    assert [p.wikidata_id for p in ln.places_to_ask(places, set())] == [
        "Q2",
        "Q1",
        "Q3",
    ]
    assert [p.wikidata_id for p in ln.places_to_ask(places, {"Q2"})] == ["Q1", "Q3"]
    assert [p.wikidata_id for p in ln.places_to_ask(places, set(), limit=1)] == ["Q2"]


def test_the_query_asks_for_p244_with_the_quoted_heading_and_skips_deprecated_ids():
    q = urllib.parse.parse_qs(urllib.parse.urlparse(ln.query_url(["Q1", "Q2"])).query)[
        "query"
    ][0]
    assert (
        "wd:Q1 wd:Q2" in q
        and "ps:P244" in q
        and "pq:P1810" in q
        and "DeprecatedRank" in q
    )
    with pytest.raises(ValueError):
        ln.query_url(["Q1", "x"])
    with pytest.raises(ValueError):
        ln.query_url([f"Q{i}" for i in range(ln.BATCH + 1)])


def test_the_answer_keeps_name_ids_and_the_quoted_heading():
    item = "http://www.wikidata.org/entity/"
    payload = {
        "results": {
            "bindings": [
                {"item": {"value": item + "Q1"}, "loc": {"value": "n81133394"}},
                {
                    "item": {"value": item + "Q1"},
                    "loc": {"value": "n81133394"},
                    "namedAs": {"value": " Courtland  (Ala.)"},
                },
                {"item": {"value": item + "Q1"}, "loc": {"value": "nb2012003438"}},
                {"item": {"value": item + "Q2"}, "loc": {"value": "sh85001234"}},
                {"item": {"value": item + "bad"}, "loc": {"value": "n1234567"}},
            ]
        }
    }
    assert ln.parse_bindings(payload) == {
        "Q1": {"n81133394": "Courtland (Ala.)", "nb2012003438": None}
    }


def test_the_record_gives_the_heading_and_types_of_its_own_node():
    rec = ln.parse_loc_record("n81133394", COURTLAND)
    assert rec.heading == "Courtland (Ala.)" and rec.record_types == (
        "Geographic",
        "Authority",
    )
    assert rec.http_status == 200 and rec.node is COURTLAND[1]
    empty = ln.parse_loc_record("n81133394", [{"@id": "_:b1"}])
    assert empty.heading is None and empty.node is None
    assert (
        ln.loc_url("n81133394")
        == "https://id.loc.gov/authorities/names/n81133394.madsrdf.json"
    )
    with pytest.raises(ValueError):
        ln.loc_url("../n1")


def test_a_missing_record_is_kept_with_its_status():
    def gone(url: str) -> Any:
        raise ln.NotFound(404)

    rec = ln.fetch_record("n81133394", get_json=gone)
    assert rec.http_status == 404 and rec.heading is None and rec.record_types == ()


def test_batches_wait_between_queries_and_a_429_without_a_time_stops():
    places = [
        ln.Place(f"Q{i}", None, "AL", "city", None) for i in range(1, ln.BATCH + 2)
    ]
    slept: list[float] = []

    def ok(url: str) -> Any:
        return {"results": {"bindings": []}}

    out = list(ln.resolve_ids(places, get_json=ok, delay=7, sleep=slept.append))
    assert [len(b) for b, _ in out] == [ln.BATCH, 1] and slept == [7]

    def refused(url: str) -> Any:
        raise Blocked("query.wikidata.org answered 429", None)

    with pytest.raises(Blocked):
        list(ln.resolve_ids(places, get_json=refused, sleep=slept.append))


def test_a_429_with_a_time_is_waited_out_once_then_a_second_stops():
    calls: list[str] = []

    def once(url: str) -> Any:
        calls.append(url)
        if len(calls) == 1:
            raise Blocked("id.loc.gov answered 429", 30)
        return COURTLAND

    slept: list[float] = []
    assert (
        ln.fetch_record("n81133394", get_json=once, sleep=slept.append).heading
        == "Courtland (Ala.)"
    )
    assert slept == [30] and len(calls) == 2

    def always(url: str) -> Any:
        raise Blocked("id.loc.gov answered 429", 30)

    with pytest.raises(Blocked):
        ln.fetch_record("n81133394", get_json=always, sleep=slept.append)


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
        self.commits = 0

    def cursor(self) -> _Cur:
        return self.cur

    def commit(self) -> None:
        self.commits += 1


def test_every_asked_place_gets_its_answer_recorded_and_nothing_is_removed():
    conn = _Conn()
    at = datetime(2026, 12, 19, tzinfo=UTC)
    batch = [
        ln.Place("Q1", "Courtland", "AL", "city", "0117944"),
        ln.Place("Q2", "Other", "AL", "city", "0100002"),
    ]
    assert ln.save_ids(conn, batch, {"Q1": {"n81133394": None}}, fetched_at=at) == 1
    checks = [p for s, p in conn.cur.sql if s == ln.CHECK_SQL]
    ids = [p for s, p in conn.cur.sql if s == ln.ID_SQL]
    assert [(c[0], c[-2]) for c in checks] == [("Q1", 1), ("Q2", 0)]
    assert ids == [("Q1", "n81133394", None, at)]
    assert {s for s, _ in conn.cur.sql} == {ln.DDL, ln.CHECK_SQL, ln.ID_SQL}
    assert conn.commits == 1


def test_records_are_read_once_each_with_a_wait_between_and_saved_whole():
    conn = _Conn()
    asked: list[str] = []
    slept: list[float] = []

    def answer(url: str) -> Any:
        asked.append(url)
        return COURTLAND

    done = {"n1000000"}
    n = ln.read_records(
        conn,
        ["n1000000", "n81133394", "n81133394"],
        done=done,
        loc_delay=2,
        sleep=slept.append,
        get_json=answer,
    )
    assert n == 1 and len(asked) == 1 and slept == [] and "n81133394" in done
    ((sql, params),) = conn.cur.sql
    assert sql == ln.LOC_SQL
    assert params[:4] == (
        "n81133394",
        "Courtland (Ala.)",
        ["Geographic", "Authority"],
        200,
    )
    assert json.loads(params[4])["@id"].endswith("/n81133394")

    ln.read_records(
        conn,
        ["n81133395", "n81133396"],
        done=done,
        loc_delay=2,
        sleep=slept.append,
        get_json=answer,
    )
    assert slept == [2]


def test_our_own_population_orders_places_when_the_cache_has_none():
    places = [
        ln.Place("Q5", "Tiny", "AL", "city", "01-00005"),
        ln.Place("Q9", "Big county", "AL", "county", "01009"),
        ln.Place("Q7", "Unknown", "AL", "city", None),
    ]
    order = ln.places_to_ask(places, set(), population={"0100005": 300, "01009": 90000})
    assert [p.wikidata_id for p in order] == ["Q9", "Q5", "Q7"]


def test_api_url_and_parse_entities_match_sparql_semantics():
    url = ln.api_url(["Q1", "Q2"])
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert qs["action"] == ["wbgetentities"]
    assert qs["ids"] == ["Q1|Q2"]
    assert qs["props"] == ["claims"]
    with pytest.raises(ValueError):
        ln.api_url(["Q1", "bad"])
    with pytest.raises(ValueError):
        ln.api_url([f"Q{i}" for i in range(ln.API_BATCH + 1)])

    payload = {
        "entities": {
            "Q1": {
                "claims": {
                    "P244": [
                        {
                            "rank": "normal",
                            "mainsnak": {"datavalue": {"value": "n81133394"}},
                            "qualifiers": {
                                "P1810": [{"datavalue": {"value": " Courtland  (Ala.)"}}]
                            },
                        },
                        {
                            "rank": "deprecated",
                            "mainsnak": {"datavalue": {"value": "n99999999"}},
                        },
                        {
                            "rank": "normal",
                            "mainsnak": {"datavalue": {"value": "sh85001234"}},
                        },
                    ]
                }
            },
            "Q2": {"claims": {}},
        }
    }
    assert ln.parse_entities(payload) == {"Q1": {"n81133394": "Courtland (Ala.)"}}


def test_resolve_ids_supports_api_batch_size_and_max_batches():
    places = [ln.Place(f"Q{i}", None, "AL", "city", None) for i in range(1, 6)]
    calls: list[str] = []
    slept: list[float] = []

    def fake_api(url: str) -> Any:
        calls.append(url)
        return {"entities": {}}

    out = list(
        ln.resolve_ids(
            places,
            source="api",
            batch_size=2,
            max_batches=2,
            get_json=fake_api,
            delay=3,
            sleep=slept.append,
        )
    )
    assert [len(b) for b, _ in out] == [2, 2]
    assert len(calls) == 2 and slept == [3]
    assert all("action=wbgetentities" in u for u in calls)
    with pytest.raises(ValueError):
        list(ln.resolve_ids(places, source="api", batch_size=ln.API_BATCH + 1))


def test_get_json_429_logs_retry_after_and_body_without_chaining(monkeypatch):
    import urllib.error
    from io import BytesIO

    messages: list[str] = []
    sink_id = ln.logger.add(messages.append, format="{message}")
    err = urllib.error.HTTPError(
        "https://query.wikidata.org/sparql?query=secret",
        429,
        "Too Many Requests",
        {"Retry-After": "120"},
        BytesIO(b"Please respect the rate limit\nretry later"),
    )

    def boom(req: Any, timeout: int = 90) -> Any:
        raise err

    try:
        monkeypatch.setattr("urllib.request.urlopen", boom)
        with pytest.raises(Blocked) as exc_info:
            ln._get_json("https://query.wikidata.org/sparql?query=test")
    finally:
        ln.logger.remove(sink_id)
    assert exc_info.value.retry_after == 120.0
    assert exc_info.value.__cause__ is None
    assert any(
        "Retry-After='120'" in m and "Please respect the rate limit retry later" in m
        for m in messages
    )


def test_a_dropped_connection_gets_one_more_try_and_a_refusal_none(monkeypatch):
    import http.client
    import urllib.error
    from io import BytesIO

    asked: list[int] = []
    slept: list[float] = []

    def answers(*outcomes: Any) -> Any:
        left = list(outcomes)

        def urlopen(req: Any, timeout: int = 90) -> Any:
            asked.append(1)
            out = left.pop(0)
            if isinstance(out, Exception):
                raise out
            return BytesIO(out)

        return urlopen

    drop = http.client.IncompleteRead(b"")
    monkeypatch.setattr("urllib.request.urlopen", answers(drop, b'{"ok": 1}'))
    assert ln._get_json("https://id.loc.gov/x", sleep=slept.append) == {"ok": 1}
    assert len(asked) == 2 and slept == [ln.DROP_WAIT]

    asked.clear()
    monkeypatch.setattr("urllib.request.urlopen", answers(drop, drop))
    with pytest.raises(http.client.IncompleteRead):
        ln._get_json("https://id.loc.gov/x", sleep=slept.append)
    assert len(asked) == 2

    asked.clear()
    refused = urllib.error.HTTPError("https://id.loc.gov/x", 403, "Forbidden", {}, BytesIO(b"no"))
    monkeypatch.setattr("urllib.request.urlopen", answers(refused))
    with pytest.raises(Blocked):
        ln._get_json("https://id.loc.gov/x", sleep=slept.append)
    assert len(asked) == 1
