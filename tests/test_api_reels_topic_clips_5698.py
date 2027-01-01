"""Topic clips beside decision clips in Reels (#5698). The DB layer is mocked: the rows are test stand-ins."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

from api import reel_search
from api.routes import reel_map, reels
from tests.test_api_reel_map_5525 import _Conn as _MapConn
from tests.test_api_reel_map_5525 import _get as _map
from tests.test_api_reel_map_5525 import _row as _map_row
from tests.test_api_reels_5432 import (  # noqa: F401  (``_no_officials_load`` is an autouse fixture)
    DECISIONS,
    SAFE,
    _Conn,
    _get,
    _no_officials_load,
    _row,
)

BOTH = ["decision", "topic"]
DATA_CENTERS = {"slug": "data-centers", "name": "Data centers"}


@pytest.fixture(autouse=True)
def _nothing_filtered_yet(monkeypatch):
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})


def _topic_row(reel_id: str = "topic-1", *topics: dict[str, str], **over: Any) -> dict[str, Any]:
    """A row of ``reel`` of kind topic, as the table holds it: no decision, and json text as asyncpg gives it."""
    said = topics or (DATA_CENTERS,)
    return _row(
        reel_id,
        **{
            "kind": "topic", "event_decision_id": None, "headline": said[0]["name"], "outcome": None, "vote_yes": None,
            "vote_no": None, "topics": json.dumps(list(said)), "topic_mentions": 6,
            "matched_phrases": ["data center", "server farm"], **over,
        },
    )  # fmt: skip


class _KindConn(_Conn):
    """Answers as the bound ``kinds`` would: the one list among a query's values."""

    def _asked(self, params: tuple[Any, ...]) -> list[dict[str, Any]]:
        kinds = next(p for p in params if isinstance(p, list))
        return [r for r in self.rows if r["kind"] in kinds]

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        return self._asked(params)

    async def fetchval(self, sql, *params):
        self.calls.append((sql, params))
        return len(self._asked(params))


def test_without_kinds_the_list_is_decisions_only(monkeypatch) -> None:
    conn = _KindConn([_row("d1"), _topic_row()])
    body = _get(monkeypatch, conn).json()
    assert ([i["reel_id"] for i in body["items"]], body["total"], body["kinds"]) == (["d1"], 1, DECISIONS)
    for sql, params in conn.calls:
        assert "c.kind = ANY($1::text[])" in sql and params[0] == DECISIONS
    assert "decision_clip c" not in " ".join(sql for sql, _ in conn.calls)


@pytest.mark.parametrize("kinds", ["decision,topic", "topic,decision", "topic, decision,topic"])
def test_both_kinds_are_one_list_and_one_total(monkeypatch, kinds) -> None:
    conn = _KindConn([_row("d1"), _topic_row()])
    body = _get(monkeypatch, conn, kinds=kinds).json()
    assert ([i["kind"] for i in body["items"]], body["total"], body["kinds"]) == (BOTH, 2, BOTH)
    (count_sql, count_params), (sql, params) = conn.calls
    assert count_params == (BOTH,) and params == (BOTH, 12, 0)
    source, where = count_sql.removeprefix("SELECT count(*) ").split(" WHERE ", 1)
    assert f"{source}{reels._DECISION_LATERAL} WHERE {where} ORDER BY " in sql
    # ``kinds`` alone is not a choice: one clip from each meeting still comes first.
    assert "ORDER BY (c.kind <> 'decision'), c.meeting_clip_number, c.meeting_date DESC NULLS LAST, c.reel_id" in sql


@pytest.mark.parametrize("path", ["list", "overview", "meetings/7"])
@pytest.mark.parametrize("kinds", ["", ",", "decisions", "topic,vote", "decision,", "Topic"])
def test_an_unknown_or_empty_kind_is_422_and_reads_nothing(monkeypatch, path, kinds) -> None:
    if path == "list":
        conn: Any = _Conn([_row()], total=1)
        r = _get(monkeypatch, conn, kinds=kinds)
    else:
        conn = _MapConn(meeting=[_map_row()])
        r = _map(monkeypatch, conn, f"{path}?kinds={kinds}")
    assert r.status_code == 422
    assert conn.calls == []


def test_a_topic_clip_is_not_a_decision(monkeypatch) -> None:
    item = _get(monkeypatch, _KindConn([_topic_row()]), kinds="topic").json()["items"][0]
    assert [item[k] for k in ("event_decision_id", "outcome", "vote_yes", "vote_no", "theme", "summary")] == [None] * 6
    assert (item["reel_id"], item["kind"], item["headline"]) == ("topic-1", "topic", "Data centers")
    assert (item["player"], item["media_url"]) == ("youtube", None)
    assert (item["topics"], item["topic_mentions"]) == ([DATA_CENTERS], 6)
    assert item["matched_phrases"] == ["data center", "server farm"]


def test_an_open_publica_file_clip_serves_player_file_and_media_url(monkeypatch) -> None:
    url = "https://archive.org/download/op-9/meeting.mp4"
    row = _topic_row(
        "topic-op-9",
        video_id="openpublica:9",
        event_meeting_id=None,
        player="file",
        media_url=url,
    )
    item = _get(monkeypatch, _KindConn([row]), kinds="topic").json()["items"][0]
    assert (item["video_id"], item["player"], item["media_url"]) == ("openpublica:9", "file", url)
    # A YouTube clip never leaks a stray media_url even if one is passed.
    yt = _get(monkeypatch, _KindConn([_topic_row(player="youtube", media_url=url)]), kinds="topic").json()["items"][0]
    assert (yt["player"], yt["media_url"]) == ("youtube", None)


def test_a_decision_clip_carries_its_topics_too(monkeypatch) -> None:
    conn = _Conn([_row(topics=json.dumps([DATA_CENTERS]))], total=1)
    item = _get(monkeypatch, conn).json()["items"][0]
    assert (item["topics"], item["topic_mentions"], item["matched_phrases"]) == ([DATA_CENTERS], None, [])
    sql = conn.calls[1][0]
    assert "FROM reel_topic rt JOIN civicsearch_topic ct ON ct.topic_id = rt.topic_id WHERE rt.reel_id = c.reel_id" in sql
    assert "json_build_object('slug', ct.query_id, 'name', ct.name) ORDER BY ct.name" in sql


def test_the_topic_filter_reads_the_topics_of_both_kinds(monkeypatch) -> None:
    conn = _Conn([_topic_row()], total=1, topic={"topic_id": 100001, "query_id": "data-centers"})
    body = _get(monkeypatch, conn, topic="data-centers", kinds="decision,topic").json()
    (count_sql, count_params), (sql, params) = conn.calls
    for text in (count_sql, sql):
        assert "FROM reel c JOIN reel_topic t ON t.reel_id = c.reel_id" in text
        assert "t.topic_id = $1::int" in text and "c.kind = ANY($2::text[])" in text and SAFE in text
    assert count_params == (100001, BOTH) and params == (100001, BOTH, 12, 0)
    assert (body["topic"], body["total"]) == ("data-centers", 1)


def test_a_meeting_plays_both_kinds_in_the_order_they_happened(monkeypatch) -> None:
    conn = _Conn([_row(), _topic_row()], total=2)
    _get(monkeypatch, conn, meeting=7, kinds="decision,topic")
    sql, params = conn.calls[1]
    assert "ORDER BY c.window_start_seconds, c.reel_id LIMIT $3 OFFSET $4" in sql
    assert params == (7, BOTH, 12, 0)


def test_a_clip_with_no_meeting_page_is_listed(monkeypatch) -> None:
    conn = _Conn([_topic_row(event_meeting_id=None, body_name=None)], total=1)
    r = _get(monkeypatch, conn, kinds="topic")
    assert r.status_code == 200
    item = r.json()["items"][0]
    assert (item["event_meeting_id"], item["body_name"], item["video_id"]) == (None, None, "abcdefghijk")


def test_a_town_with_no_meeting_page_is_in_the_overview(monkeypatch) -> None:
    town = {
        "jurisdiction_name": "Testville", "state_code": "MA", "state": "Massachusetts", "jurisdiction_id": "testville_2500000",
        "moments": 2, "meetings": 1, "latest_meeting_id": None, "latest_video_id": "abcdefghijk", "latest_date": date(2026, 12, 1),
    }  # fmt: skip
    body = _map(monkeypatch, _MapConn(total=2, towns=[town]), "overview?kinds=topic").json()
    assert body["towns"] == [{**town, "latest_date": "2026-12-01"}]
    assert (body["kinds"], body["total"], body["themes"]) == (["topic"], 2, [])
    # Recordings are counted, so a town with no meeting page isn't at 0, and only a real page is named.
    assert "count(DISTINCT c.video_id) AS meetings" in reel_map._towns_sql(False, False)
    # ... and only one with a decision, which is what its map draws.
    assert "FILTER (WHERE c.event_meeting_id IS NOT NULL AND c.kind = 'decision'))[1] AS latest_meeting_id" in reel_map._towns_sql(False, False)


@pytest.mark.parametrize(("query", "kinds"), [("", DECISIONS), ("?kinds=topic", ["topic"]), ("?kinds=decision,topic", BOTH)])
def test_the_overview_counts_with_the_lists_kinds_and_filter(monkeypatch, query, kinds) -> None:
    conn = _MapConn(total=5, topics=[{**DATA_CENTERS, "moments": 5}])
    body = _map(monkeypatch, conn, f"overview{query}").json()
    count_sql, _, params = reels._queries(None, None, kinds=kinds)
    # The total, the meetings and the dates come from one read of the list's own count.
    assert conn.calls[0] == (reel_map._span_sql(count_sql), tuple(params))
    assert "count(*) AS total" in conn.calls[0][0] and conn.calls[0][0].endswith(count_sql.removeprefix("SELECT count(*)"))
    assert (body["kinds"], body["total"]) == (kinds, 5)
    assert body["topics"] == [{**DATA_CENTERS, "moments": 5}]
    for sql, sent in conn.calls[1:]:
        assert "c.kind = ANY($1::text[])" in sql and sent == (kinds,) and SAFE in sql and "FROM reel c" in sql


def test_the_overview_narrowed_by_theme_and_date_counts_what_the_list_holds(monkeypatch) -> None:
    """#5643: the map's topic and date menus. The total is the list's own; the menus' counts follow the date only."""
    conn = _MapConn(total=5, topics=[])
    assert _map(monkeypatch, conn, "overview?kinds=decision&theme=Parks&since=2026-12-01").status_code == 200
    since = date(2026, 12, 1)
    count_sql, _, params = reels._queries(None, None, "Parks", kinds=DECISIONS, since=since)
    assert conn.calls[0] == (reel_map._span_sql(count_sql), tuple(params)) and since in params
    (themes, themes_sent), (topics, topics_sent), (towns, towns_sent) = conn.calls[1:]
    assert "c.meeting_date >= $2::date" in themes and themes_sent == (DECISIONS, since)
    assert "c.meeting_date >= $2::date" in topics and topics_sent == (DECISIONS, since)
    assert "d.primary_theme = $2::text" in towns and "c.meeting_date >= $3::date" in towns
    assert towns_sent == (DECISIONS, "Parks", since)
    assert _map(monkeypatch, _MapConn(), "overview?since=yesterday").status_code == 422


def test_a_topic_is_counted_as_its_slug_lists_it() -> None:
    """Old themes share slugs with curated topics, and ``?topic=<slug>`` lists the highest id only."""
    sql = reel_map._topics_sql(False)
    assert "ct.topic_id = (SELECT max(x.topic_id) FROM civicsearch_topic x WHERE x.query_id = ct.query_id)" in sql
    assert "ORDER BY count(*) DESC, ct.name" in sql


def test_a_meeting_of_the_topic_map_takes_kinds(monkeypatch) -> None:
    topic = _map_row(
        "topic-1", kind="topic", event_decision_id=None, headline="Data centers", outcome=None, vote_yes=None, vote_no=None,
        primary_theme=None, body_name=None, window_start_seconds=1.0, topics=json.dumps([DATA_CENTERS]), topic_mentions=4,
        matched_phrases=["data center"],
    )  # fmt: skip
    conn = _MapConn(meeting=[topic, _map_row()])
    body = _map(monkeypatch, conn, "meetings/7?kinds=decision,topic").json()
    assert [(m["kind"], m["event_decision_id"], m["place"], m["officials"]) for m in body["moments"]] == [
        ("topic", None, None, []),
        ("decision", "d1", None, []),
    ]
    # The decision still names the body, though the topic clip plays first.
    assert body["meeting"]["body_name"] == "City Council"
    assert [p[-1] for sql, p in conn.calls if "FROM reel c" in sql] == [BOTH, BOTH]


def test_the_topic_map_shows_decisions_only_unless_asked(monkeypatch) -> None:
    conn = _MapConn(meeting=[_map_row()])
    _map(monkeypatch, conn, "meetings/7")
    assert [p[-1] for sql, p in conn.calls if "FROM reel c" in sql] == [DECISIONS, DECISIONS]
    assert "c.event_meeting_id IS NOT NULL" in reel_map._TOWN_MEETINGS_SQL
    # One row a meeting, even where its two kinds of clip have two dates.
    assert "GROUP BY c.event_meeting_id\n" in reel_map._TOWN_MEETINGS_SQL


@pytest.mark.parametrize("q", ["data centers", "data center mobile", "water"])
def test_a_search_finds_a_topic_clip_by_its_topics(monkeypatch, q) -> None:
    other = {"slug": "water-management", "name": "Water management"}
    rows = [_topic_row("topic-1", DATA_CENTERS, other, jurisdiction_name="Mobile"), _row("d1")]
    body = _get(monkeypatch, _Conn(rows, total=2), q=q, kinds="decision,topic").json()
    assert ([i["reel_id"] for i in body["items"]], body["total"]) == (["topic-1"], 1)
    # The headline is marked when it has the words; a topic it isn't named after quotes nothing.
    marked = {"data centers": "<mark>Data</mark> <mark>centers</mark>", "data center mobile": "<mark>Data</mark> <mark>center</mark>s"}
    assert body["items"][0]["matched_text"] == marked.get(q)


def test_a_decision_is_found_by_its_topic(monkeypatch) -> None:
    rows = [_row("d1", topics=json.dumps([DATA_CENTERS])), _row("d2")]
    body = _get(monkeypatch, _Conn(rows, total=2), q="data centers").json()
    assert [(i["reel_id"], i["matched_text"]) for i in body["items"]] == [("d1", None)]


def test_a_topic_does_not_find_a_shortened_name(monkeypatch) -> None:
    rows = [_row(headline="Variance granted to Johnathan Pemberton", topics=json.dumps([DATA_CENTERS]))]
    body = _get(monkeypatch, _Conn(rows, total=1), q="data pemberton").json()
    assert (body["items"], body["total"]) == ([], 0)


def test_two_topic_clips_with_the_same_words_stay_two_in_a_search(monkeypatch) -> None:
    """They have no decision id to tell them apart: what the filter served is kept by ``reel_id``."""
    rows = [_topic_row("topic-1"), _topic_row("topic-2")]
    for _ in range(2):
        body = _get(monkeypatch, _Conn(rows, total=2), q="data", kinds="topic").json()
        assert [i["reel_id"] for i in body["items"]] == ["topic-1", "topic-2"]


@pytest.mark.parametrize("params", [{}, {"q": "council"}])
def test_an_unsafe_topic_clip_is_left_out(monkeypatch, params) -> None:
    bad = _topic_row("bad", {"slug": "strip-clubs", "name": "Strip club licenses"})
    conn = _Conn([bad, _topic_row("good")], total=2)
    body = _get(monkeypatch, conn, kinds="topic", **params).json()
    assert ([i["reel_id"] for i in body["items"]], body["total"]) == (["good"], 1)
    assert all(SAFE in sql for sql, _ in conn.calls)


@pytest.mark.parametrize("path", ["overview?kinds=decision,topic", "meetings/7?kinds=topic"])
def test_an_unpublished_table_is_unavailable_never_the_old_one(monkeypatch, path) -> None:
    conn = _MapConn(fail=True)
    assert _map(monkeypatch, conn, path).status_code == 503
    assert _get(monkeypatch, _Conn(fail=True), kinds="topic").status_code == 503
    assert all("decision_clip" not in sql for sql, _ in conn.calls)


def test_a_search_leaves_out_topic_clips_without_the_words_in_the_database(monkeypatch) -> None:
    """The words are bound, never in the SQL, and only narrow what is read: decisions are all still read (their words are filtered)."""
    conn = _Conn([_topic_row("topic-1")], total=1)
    _get(monkeypatch, conn, q="Data, centers", kinds="decision,topic")
    ((sql, params),) = conn.calls
    assert "c.kind <> 'topic' OR concat_ws(" in sql and "ILIKE $2::text" in sql and "ILIKE $3::text" in sql and "centers" not in sql
    assert params == (BOTH, "%data%", "%centers%", None, 0)
    conn = _Conn([_row()], total=1)
    _get(monkeypatch, conn, q="data")
    assert "ILIKE $2::text" not in conn.calls[0][0]
