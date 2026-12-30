"""#5492: GET /api/meeting-quotes/home, the quotes on Home's "What people say at meetings" row.

The pool is faked; no database. The rules that keep the row private, safe and balanced are checked twice: in the text of
the query (what Postgres is asked) and in what the route does with the rows it gets back. The query itself was run by
hand against the local warehouse (the PR says what it returned); no test here runs it.
"""

from __future__ import annotations

import asyncio
import re
from contextlib import asynccontextmanager
from datetime import date

import httpx
import pytest

import api.routes.meeting_quotes as mq
from api.content_safety import (
    UNSAFE_PG_PATTERN,
    UNSAFE_SPEECH_PG_PATTERN,
    is_unsafe,
    is_unsafe_speech,
    safe_speech_sql,
)
from api.main import app

PATH = "/api/meeting-quotes/home"
EMPTY = {"items": [], "reason": "no quotes yet", "state_code": None}


@pytest.fixture(autouse=True)
def _no_response_cache(monkeypatch):
    """The route is cached (#3540); these tests ask one path with different fake rows, so the cache is off here."""
    from core_lib.http.response_cache import ResponseCacheMiddleware

    monkeypatch.setattr(
        ResponseCacheMiddleware, "_cacheable_request", lambda self, scope: False
    )


LABELS = {"for": "Wants the cameras", "against": "Against the cameras"}


def _row(
    n: int,
    question: str,
    side: str,
    quote: str,
    *,
    topic=(100004, "Test cameras"),
    labels=None,
) -> dict:
    return {
        "meeting_reading_side_id": f"side-{n}",
        "quote": quote,
        "side": side,
        "side_label": (labels or LABELS)[side],
        "speaker_group": "public",
        "topic_id": topic[0],
        "topic_name": topic[1],
        "proposition_slug": question,
        "jurisdiction_id": "testville_0100001",
        "jurisdiction_name": "Testville",
        "state_code": "AL",
        "meeting_date": date(2026, 12, 7),
        "video_id": f"vid{n:08d}",
        "start_seconds": 60 + n,
    }


RENTALS = {
    "topic": (100003, "Test rentals"),
    "labels": {"for": "Restrict them", "against": "Against restrictions"},
}
PAIRS = [
    _row(
        1,
        "cameras.q-install",
        "for",
        "The cameras helped the department close two cases this year.",
    ),
    _row(
        2,
        "cameras.q-install",
        "against",
        "I ask the council to vote no on the cameras in our neighborhood.",
    ),
    _row(
        3,
        "rentals.q-limit",
        "against",
        "A cap would take away what many owners here depend on.",
        **RENTALS,
    ),
    _row(
        4,
        "rentals.q-limit",
        "for",
        "The council should move ahead with some form of regulation.",
        **RENTALS,
    ),
]


class FakeConn:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.calls: list[tuple[str, tuple]] = []

    async def fetch(self, sql, *a):
        self.calls.append((sql, a))
        return self.rows


class FakePool:
    def __init__(self, conn):
        self.conn = conn

    @asynccontextmanager
    async def acquire(self):
        yield self.conn


def _get(monkeypatch, conn, query=""):
    async def pool():
        return FakePool(conn)

    monkeypatch.setattr(mq, "get_db_pool", pool)

    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            return await c.get(PATH + query)

    return asyncio.run(go())


def _ids(body: dict) -> list[str]:
    return [i["meeting_reading_side_id"] for i in body["items"]]


def test_quotes_come_back_in_the_query_order_with_the_date_as_text(monkeypatch) -> None:
    conn = FakeConn(PAIRS)
    r = _get(monkeypatch, conn)
    assert r.status_code == 200
    body = r.json()
    assert body["reason"] is None
    assert _ids(body) == ["side-1", "side-2", "side-3", "side-4"]
    assert body["items"][0] == {
        "meeting_reading_side_id": "side-1",
        "quote": "The cameras helped the department close two cases this year.",
        "side": "for",
        "side_label": "Wants the cameras",
        "speaker_group": "public",
        "topic_id": 100004,
        "topic_name": "Test cameras",
        "proposition_slug": "cameras.q-install",
        "jurisdiction_id": "testville_0100001",
        "jurisdiction_name": "Testville",
        "state_code": "AL",
        "meeting_date": "2026-12-07",
        "video_id": "vid00000001",
        "start_seconds": 61,
    }
    assert body["items"][2]["side_label"] == "Against restrictions"
    # One read, no reader's value in it.
    assert conn.calls == [(mq.HOME_SQL, (None,))]


class ByState(FakeConn):
    """Answers each read by the state it asks for; a state it doesn't list has no pair."""

    def __init__(self, by_state: dict) -> None:
        super().__init__([])
        self.by_state = by_state

    async def fetch(self, sql, *a):
        self.calls.append((sql, a))
        return self.by_state.get(a[0], [])


def test_a_state_gets_its_own_quotes_and_the_answer_says_so(monkeypatch) -> None:
    """#5633: a reader with a town sees their state's quotes first."""
    conn = ByState({"AL": PAIRS[:2], None: PAIRS})
    body = _get(monkeypatch, conn, "?state=al").json()
    assert body["state_code"] == "AL" and _ids(body) == ["side-1", "side-2"]
    assert conn.calls == [(mq.HOME_SQL, ("AL",))]


def test_a_state_with_no_pair_gets_the_whole_countrys_named_as_such(monkeypatch) -> None:
    conn = ByState({"GA": PAIRS[:1], None: PAIRS})  # one side only: no pair
    body = _get(monkeypatch, conn, "?state=GA").json()
    assert body["state_code"] is None and len(_ids(body)) == 4
    assert [a for _, a in conn.calls] == [("GA",), (None,)]


def test_a_state_with_nothing_anywhere_is_empty_and_a_bad_code_is_refused(monkeypatch) -> None:
    assert _get(monkeypatch, ByState({}), "?state=GA").json() == EMPTY
    conn = ByState({})
    assert _get(monkeypatch, conn, "?state=Georgia").status_code == 400 and conn.calls == []


def test_both_quotes_of_a_pair_are_held_to_the_state() -> None:
    newest = " ".join(mq.HOME_SQL.split()).split("newest AS (")[1].split("pair AS (")[0]
    assert "($1::text IS NULL OR d.state_code = $1::text)" in newest


def test_no_quotes_is_an_empty_list_with_a_reason(monkeypatch) -> None:
    r = _get(monkeypatch, FakeConn([]))
    assert r.status_code == 200 and r.json() == EMPTY


def test_before_the_tables_exist_is_the_same_empty_answer(monkeypatch) -> None:
    class NoTable(FakeConn):
        async def fetch(self, sql, *a):
            raise mq.asyncpg.exceptions.UndefinedTableError(
                "relation meeting_reading_side does not exist"
            )

    r = _get(monkeypatch, NoTable())
    assert r.status_code == 200 and r.json() == EMPTY


def test_a_failed_read_is_503_not_an_empty_row(monkeypatch) -> None:
    class Broken(FakeConn):
        async def fetch(self, sql, *a):
            raise RuntimeError("connection lost")

    r = _get(monkeypatch, Broken())
    assert r.status_code == 503 and "items" not in r.json()


# ── Privacy (AGENTS.md, "Privacy and data ethics") ───────────────────────────────────────────────────────────────────


def test_no_item_carries_a_speaker_name(monkeypatch) -> None:
    """The speaker is never named. A name column would be served only if the model had a field for it."""
    rows = [
        dict(r, speaker_display="Pat Q.", speaker_label="S3", speaker_name="Pat Quill")
        for r in PAIRS
    ]
    body = _get(monkeypatch, FakeConn(rows)).json()
    assert len(body["items"]) == 4
    for item in body["items"]:
        assert not [
            k
            for k in item
            if "name" in k and k not in ("topic_name", "jurisdiction_name")
        ]
        assert "speaker_display" not in item and "speaker_label" not in item
        assert "Pat" not in " ".join(str(v) for v in item.values())
    assert set(mq.HomeQuote.model_fields) == {
        "meeting_reading_side_id", "quote", "side", "side_label", "speaker_group", "topic_id", "topic_name",
        "proposition_slug", "jurisdiction_id", "jurisdiction_name", "state_code", "meeting_date", "video_id",
        "start_seconds",
    }  # fmt: skip


def test_the_query_takes_only_a_public_speakers_quote_that_passed_the_resident_allowlist() -> (
    None
):
    """An official's quote keeps officials' names and a resident's shortened name ("First L."), and no served column
    says which hold none, so Home takes none of them: public speakers, filter 'kept' (nothing cut), served text only."""
    sql = " ".join(mq.HOME_SQL.split())
    assert "s.speaker_group = 'public'" in sql and "s.quote_name_filter = 'kept'" in sql
    assert "'official'" not in sql and "'staff'" not in sql and "'cut'" not in sql
    assert "s.quote_served AS quote" in sql and "s.quote_served IS NOT NULL" in sql
    for column in (
        "speaker_display",
        "speaker_label",
        "reason_words",
        "s.quote,",
        "s.quote ",
    ):
        assert column not in sql
    assert "FROM meeting_reading_side s" in sql
    for schema in ("gold.", "bronze.", "silver."):
        assert schema not in sql


def test_an_officials_quote_that_arrives_anyway_is_not_served_and_takes_its_pair(
    monkeypatch,
) -> None:
    """The Python half of the same rule: were the query ever loosened, an official's quote still can't reach Home."""
    rows = [dict(PAIRS[0], speaker_group="official"), *PAIRS[1:]]
    body = _get(monkeypatch, FakeConn(rows)).json()
    assert _ids(body) == ["side-3", "side-4"]
    assert {i["speaker_group"] for i in body["items"]} == {"public"}
    assert not mq.servable(dict(PAIRS[0], speaker_group="staff"))


def test_the_query_keeps_to_public_meetings_that_open_at_the_quote() -> None:
    sql = " ".join(mq.HOME_SQL.split())
    assert "WHERE r.is_public_meeting" in sql
    assert (
        "j.jurisdiction_type IN ('city', 'town', 'county')" in sql
    )  # never a school district
    # A YouTube id only: an Open Publica or Facebook copy has no page that opens at a second.
    assert "s.video_id ~ '^[A-Za-z0-9_-]{11}$'" in sql and "s.start_seconds > 0" in sql
    assert "d.meeting_date IS NOT NULL AND d.meeting_date <= current_date" in sql
    assert (
        f"length(s.quote_served) BETWEEN {mq.QUOTE_MIN_CHARS} AND {mq.QUOTE_MAX_CHARS}"
        in sql
    )
    assert (mq.QUOTE_MIN_CHARS, mq.QUOTE_MAX_CHARS) == (40, 160)


def test_the_id_rule_takes_a_youtube_id_and_no_other_kind_of_recording() -> None:
    rule = re.compile(r"^[A-Za-z0-9_-]{11}$")
    assert rule.match("LtdVPr6AyK4") and rule.match("_5q4nw06uRU")
    for other in ("openpublica:12345", "facebook:1234567890", "short", "elevenchars!"):
        assert not rule.match(other)


# ── Content safety (AGENTS.md, #4997) ────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "unsafe",
    [
        "They want to open an adult entertainment club next to the school.",  # a listing term
        "That is bullshit and the council knows it.",  # strong language
        "People who vote for this should be shot.",  # a threat
        "It is a damn shame what happened to that road.",  # mild, still left out: when in doubt, out
    ],
)
def test_an_unsafe_quote_is_left_out_and_takes_its_pair_with_it(
    monkeypatch, unsafe
) -> None:
    """The Python check drops the unsafe quote; the other side of that question goes too, so no side stands alone."""
    assert is_unsafe_speech(unsafe)
    rows = [dict(PAIRS[0], quote=unsafe), *PAIRS[1:]]
    body = _get(monkeypatch, FakeConn(rows)).json()
    assert _ids(body) == ["side-3", "side-4"]
    assert unsafe not in str(body)


def test_every_quote_unsafe_is_no_quotes(monkeypatch) -> None:
    rows = [dict(r, quote="Visit the online casino for free crypto.") for r in PAIRS]
    assert _get(monkeypatch, FakeConn(rows)).json() == EMPTY


def test_the_spoken_word_list_adds_to_the_listing_list_and_leaves_plain_speech_alone() -> (
    None
):
    # Everything the listing check stops, the spoken check stops too.
    assert is_unsafe("an online casino") and is_unsafe_speech("an online casino")
    # Strong language is a spoken term only: a listing (a headline, an event) is not dropped for it.
    assert is_unsafe_speech("what the hell, this is bullshit") and not is_unsafe(
        "what the hell, this is bullshit"
    )
    for plain in (
        "I urge you to vote against the installation of the cameras in our community.",
        "We don't put rules in place that take away someone's rights.",
        "The assessment of the grass on the bypass is a class issue.",
        "So let's just ban. We don't need a moratorium.",
    ):
        assert not is_unsafe_speech(plain)
    # A word inside another word is not a match.
    assert not is_unsafe_speech("Scunthorpe") and not is_unsafe_speech(
        "the cockpit of the shuttle"
    )


def test_the_query_leaves_unsafe_text_out_too() -> None:
    assert UNSAFE_SPEECH_PG_PATTERN in mq.HOME_SQL
    assert safe_speech_sql("s.quote_served") in mq.HOME_SQL
    # The spoken pattern holds every listing term, and goes into SQL between single quotes.
    assert UNSAFE_PG_PATTERN[3:-3] in UNSAFE_SPEECH_PG_PATTERN
    assert "'" not in UNSAFE_SPEECH_PG_PATTERN


# ── Balance (AGENTS.md, "show the record, never a side") ─────────────────────────────────────────────────────────────


def test_balanced_drops_a_question_with_one_side() -> None:
    lone = _row(
        9, "water.q-fluoride", "for", "Fluoride has been in our water for fifty years."
    )
    assert mq.balanced([*PAIRS, lone]) == PAIRS
    assert mq.balanced([lone]) == []


def test_a_question_that_arrives_with_one_side_is_not_served(monkeypatch) -> None:
    body = _get(monkeypatch, FakeConn(PAIRS[:3])).json()
    assert [i["side"] for i in body["items"]] == ["for", "against"]
    assert {i["proposition_slug"] for i in body["items"]} == {"cameras.q-install"}


def test_the_pick_is_fixed_in_the_query() -> None:
    sql = " ".join(mq.HOME_SQL.split())
    # A pair is the newest quote for and the newest against on one question; a question with one side makes none.
    assert (
        "PARTITION BY d.proposition_slug, d.side ORDER BY d.meeting_date DESC, d.video_id, d.start_seconds"
        in sql
    )
    assert (
        "JOIN newest a ON a.proposition_slug = f.proposition_slug AND a.side = 'against' AND a.n = 1"
        in sql
    )
    assert "WHERE f.side = 'for' AND f.n = 1" in sql
    # One question per topic, and HOME_TOPICS topics, newest pair first.
    assert (
        "PARTITION BY p.topic_id ORDER BY p.pair_date DESC, p.proposition_slug" in sql
    )
    assert f"WHERE sh.place <= {mq.HOME_TOPICS}" in sql and mq.HOME_TOPICS == 3


def test_neither_side_leads_by_rule() -> None:
    """Inside a pair the newer quote comes first. The order never looks at which side a quote took."""
    sql = " ".join(mq.HOME_SQL.split())
    order = sql[sql.rindex("ORDER BY") :]
    assert (
        order
        == "ORDER BY sh.place, n.meeting_date DESC, n.video_id, n.start_seconds, n.meeting_reading_side_id"
    )
    assert "side" not in order.replace("meeting_reading_side_id", "")


def test_each_quote_carries_the_questions_own_words_for_its_side() -> None:
    """The labels come from topic_question, the one the topic pages use; a question without both labels is not shown."""
    sql = " ".join(mq.HOME_SQL.split())
    assert (
        "CASE WHEN d.side = 'for' THEN q.for_label ELSE q.against_label END AS side_label"
        in sql
    )
    assert "JOIN topic_question q ON q.proposition_slug = d.proposition_slug" in sql
    assert (
        "nullif(btrim(q.for_label), '') IS NOT NULL AND nullif(btrim(q.against_label), '') IS NOT NULL"
        in sql
    )


def test_the_route_is_in_the_response_cache_by_its_exact_path() -> None:
    from api.main import response_cache_config

    assert PATH in response_cache_config.exact
    assert not [p for p in response_cache_config.prefixes if PATH.startswith(p)]
