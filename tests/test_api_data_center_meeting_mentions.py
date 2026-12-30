"""GET /api/data-centers/meeting-mentions (#445): data centers discussed in meeting transcripts.

The DB layer is mocked: ``get_db_pool`` returns a fake pool that records SQL and
params and returns canned rows (counts for the count query, items otherwise).
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api import topic_readings as readings
from api.routes import data_centers

PATH = "/api/data-centers/meeting-mentions"


class _Conn:
    def __init__(
        self, rows=None, counts=None, error: Exception | None = None, by_state=None, by_place=None,
        lean=None, lean_error: Exception | None = None,
        meetings=None, speakers=None, extras_error: Exception | None = None,
        lean_cols=None, bills=None, intros=None, openpublica=None, counted=False, labels=None,
    ):
        self.labels = labels or []  # #5615: meeting_labels_sql's rows, one per recording
        self.counted = counted  # #5136: whether topic_meeting is in this database
        # #1136: the lean mart's column probe and the related-bills read are kept apart from ``calls``.
        self.lean_cols = lean_cols or []
        self.bills = bills or []
        self.intros = intros or []
        self.openpublica = openpublica or []
        self.probes: list[tuple[str, tuple[Any, ...]]] = []
        self.meetings = meetings or []
        self.speakers = speakers or []
        self.extras_error = extras_error
        self.lean = lean or []
        self.lean_error = lean_error
        self.rows = rows or []
        self.by_place = by_place or []
        self.counts = counts or []
        self.by_state = by_state or []
        self.error = error
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        if "pg_attribute" in sql:
            self.probes.append((sql, params))
            return [{"column_name": c} for c in self.lean_cols]
        if sql == data_centers._COUNTED_PROBE_SQL:
            self.probes.append((sql, params))
            return [{"counted": 1}] if self.counted else []
        if sql == readings._TOPIC_PROPOSITIONS_SQL:
            self.probes.append((sql, params))
            return [{"proposition_slug": "data-centers.p1-approve-project"}] if self.labels else []
        if "topic_action" in sql:
            self.probes.append((sql, params))
            return self.labels
        if "topic_legislation_bill" in sql:
            self.probes.append((sql, params))
            return self.bills
        if "FROM meeting_passage_speaker s" in sql:
            self.probes.append((sql, params))
            return self.intros
        if "FROM meeting_openpublica o" in sql:
            self.probes.append((sql, params))
            return self.openpublica
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        if "FROM event_meeting e" in sql or "JOIN data_center_public_comment c" in sql:
            if self.extras_error:
                raise self.extras_error
            return self.meetings if "FROM event_meeting e" in sql else self.speakers
        if "data_center_meeting_lean l" in sql:
            if self.lean_error:
                raise self.lean_error
            return self.lean
        if "GROUP BY m.state_code" in sql:
            return self.by_state
        if "GROUP BY m.jurisdiction_id" in sql:
            return self.by_place
        return self.counts if "AS passages" in sql and "LIMIT" not in sql else self.rows


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


@pytest.fixture
def get(monkeypatch):
    def _get(conn: _Conn, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(data_centers, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(data_centers.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(PATH, params=params)

        return asyncio.run(go())

    return _get


def _item(**kw) -> dict[str, Any]:
    base = dict(
        data_center_meeting_mention_id="m1", video_id="7VghnjHd_1w",
        video_url="https://www.youtube.com/watch?v=7VghnjHd_1w", meeting_title="City Council Business Meeting",
        meeting_date=date(2026, 5, 26), jurisdiction_id="charlotte_3712000", jurisdiction_name="Charlotte",
        state_code="NC", state="North Carolina", passage_index=42, start_seconds=7747.466,
        evidence="we encourage you to adopt a temporary moratorium to pause <mark>data</mark> <mark>center</mark> development",
        match_terms=["data center"], match_strength="data_center", data_center_site_id=None, site_name=None,
        site_match_basis=None,
    )
    base.update(kw)
    return base


def test_city_scope_counts_evidence_and_jump(get) -> None:
    conn = _Conn(rows=[_item()], counts=[{"passages": 30, "meetings": 1, "site_specific": 0}])
    resp = get(conn, {"state": "North Carolina", "city": "Charlotte"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["scope"] == {
        "level": "city", "state_code": "NC", "state": "North Carolina", "city": "Charlotte", "jurisdiction_id": None,
        "jurisdiction_type": "city",
        "county_geoid": None,
        "county": None,
    }
    assert body["counts"] == {"passages": 30, "meetings": 1, "site_specific": 0, "by_state": [], "by_place": []}
    (item,) = body["items"]
    assert "<mark>data</mark>" in item["evidence"]
    assert item["jump_url"] == "https://www.youtube.com/watch?v=7VghnjHd_1w&t=7747s"
    items_sql, params = conn.calls[0]
    assert "m.state_code = $1" in items_sql and "btrim(m.jurisdiction_name)" in items_sql and "') = $2" in items_sql
    assert params == ("NC", "charlotte", 100)
    counts_sql, counts_params = conn.calls[1]
    assert counts_params == ("NC", "charlotte") and "LIMIT" not in counts_sql


def test_untimed_passage_has_no_jump(get) -> None:
    conn = _Conn(rows=[_item(start_seconds=None)], counts=[{"passages": 1, "meetings": 1, "site_specific": 0}])
    (item,) = get(conn).json()["items"]
    assert item["start_seconds"] is None and item["jump_url"] is None


def test_national_scope_binds_only_limit() -> None:
    scope = data_centers.build_scope(None, None, None)
    sql, params, counts_sql, counts_params = data_centers.build_mention_queries(scope, None, None, 7)
    assert "WHERE TRUE" in sql and params == [7] and counts_params == []
    assert sql.index("m.meeting_date DESC NULLS LAST") < sql.index("LIMIT $1")


def test_site_and_strength_filters_are_bound() -> None:
    scope = data_centers.build_scope("TX", None, None)
    sql, params, counts_sql, counts_params = data_centers.build_mention_queries(scope, "abc", "site_specific", 5)
    assert "m.data_center_site_id = $2" in sql and "m.match_strength = $3" in sql
    assert params == ["TX", "abc", "site_specific", 5] and counts_params == ["TX", "abc", "site_specific"]


def test_bad_strength_is_422(get) -> None:
    assert get(_Conn(), {"strength": "maybe"}).status_code == 422


def test_missing_mart_is_an_empty_list(get) -> None:
    resp = get(_Conn(error=asyncpg.exceptions.UndefinedTableError("no relation")))
    assert resp.status_code == 200 and resp.json()["items"] == [] and resp.json()["counts"]["passages"] == 0


def test_other_errors_are_500(get) -> None:
    assert get(_Conn(error=RuntimeError("boom"))).status_code == 500


def test_counts_by_state_are_real_distinct_meetings_in_scope(get) -> None:
    """#970: the Overview dot map shades each state by its own national count."""
    conn = _Conn(
        counts=[{"passages": 9, "meetings": 5, "site_specific": 1}],
        by_state=[
            {"state_code": "TX", "state": "Texas", "meetings": 3},
            {"state_code": "NC", "state": "North Carolina", "meetings": 2},
        ],
    )
    body = get(conn).json()
    assert body["counts"]["by_state"] == [
        {
            "state_code": "TX", "state": "Texas", "meetings": 3,
            "official_action_for_meetings": 0, "official_action_against_meetings": 0,
        },
        {
            "state_code": "NC", "state": "North Carolina", "meetings": 2,
            "official_action_for_meetings": 0, "official_action_against_meetings": 0,
        },
    ]
    sql, params = next(c for c in conn.calls if "GROUP BY m.state_code" in c[0])
    assert "count(DISTINCT m.video_id)" in sql and "m.state_code IS NOT NULL" in sql and params == ()

    # A state or city scope never narrows the per-state counts: the map is national and only highlights the scope,
    # so Texas is never shown as having no meetings just because the story is scoped to North Carolina.
    conn = _Conn(counts=[{"passages": 1, "meetings": 1, "site_specific": 0}])
    get(conn, {"state": "NC", "city": "Charlotte"})
    sql, params = next(c for c in conn.calls if "GROUP BY m.state_code" in c[0])
    assert "m.state_code = $" not in sql and "btrim(" not in sql and params == ()
    items_sql, items_params = conn.calls[0]
    assert "m.state_code = $1" in items_sql and items_params[:2] == ("NC", "charlotte")

    conn = _Conn(counts=[{"passages": 1, "meetings": 1, "site_specific": 1}])
    get(conn, {"strength": "site_specific"})
    sql, params = next(c for c in conn.calls if "GROUP BY m.state_code" in c[0])
    assert "m.match_strength = $1" in sql and params == ("site_specific",)


def test_by_state_is_empty_not_missing_when_none(get) -> None:
    body = get(_Conn(counts=[{"passages": 0, "meetings": 0, "site_specific": 0}])).json()
    assert body["counts"]["by_state"] == []


# #1548: every government row carries its caption cues and official meeting readings, zero when none are on record.
_NO_CAPTION_OR_OFFICIAL = {
    "caption_comments": 0, "caption_for_cues": 0, "caption_against_cues": 0,
    "official_for_meetings": 0, "official_against_meetings": 0, "official_divided_meetings": 0,
    "official_action_for_meetings": 0, "official_action_against_meetings": 0,
}


def test_by_place_only_at_state_scope_and_not_narrowed_by_city(get) -> None:
    """#1039: the state's county map gets meetings per government in the state, never narrowed to the city."""
    place = {
        "jurisdiction_id": "columbia_13073", "jurisdiction_name": "Columbia County", "jurisdiction_type": "county",
        "geoid": "13073", "latitude": 33.55, "longitude": -82.25, "meetings": 18,
    }
    conn = _Conn(by_place=[place])
    body = get(conn, {"state": "GA", "city": "Columbus"}).json()
    no_speakers = {
        "speakers_for": 0, "speakers_against": 0, "speakers_question": 0, "speakers_neutral": 0,
        **_NO_CAPTION_OR_OFFICIAL,
        "public_against_meetings": 0, "disagreement_meetings": 0,
    }
    assert body["counts"]["by_place"] == [{**place, **no_speakers}]
    sql, params = next(c for c in conn.calls if "GROUP BY m.jurisdiction_id" in c[0])
    assert params == ("GA",)
    assert "btrim(" not in sql

    conn = _Conn(by_place=[place])
    body = get(conn).json()
    assert body["counts"]["by_place"] == []
    assert not any("GROUP BY m.jurisdiction_id" in c[0] for c in conn.calls)


def test_by_place_carries_real_speaker_sums_per_government(get) -> None:
    """#1106: each government gets the speaker sums from data_center_meeting_position for its meetings."""
    place = {
        "jurisdiction_id": "chandler_0412000", "jurisdiction_name": "Chandler", "jurisdiction_type": "city",
        "geoid": "0412000", "latitude": 33.3, "longitude": -111.84, "meetings": 4,
        "speakers_for": 3, "speakers_against": 7, "speakers_question": 1, "speakers_neutral": 2,
    }
    conn = _Conn(by_place=[place])
    body = get(conn, {"state": "AZ"}).json()
    assert body["counts"]["by_place"] == [
        {**place, **_NO_CAPTION_OR_OFFICIAL, "public_against_meetings": 0, "disagreement_meetings": 0}
    ]
    sql, params = next(c for c in conn.calls if "GROUP BY m.jurisdiction_id" in c[0])
    assert params == ("AZ",)
    assert "data_center_meeting_position" in sql
    # Positions are summed per meeting first, then joined to the distinct (government, meeting) set,
    # so a meeting with many passages can't multiply its speakers.
    assert "GROUP BY p.video_id" in sql
    assert "SELECT DISTINCT m.jurisdiction_id, m.video_id" in sql
    assert "LEFT JOIN sp ON sp.jurisdiction_id = m.jurisdiction_id" in sql


_PLACES = [
    {"jurisdiction_id": "a_1", "jurisdiction_name": "A County", "jurisdiction_type": "county", "geoid": "13001",
     "latitude": None, "longitude": None, "meetings": 5},
    {"jurisdiction_id": "b_2", "jurisdiction_name": "B", "jurisdiction_type": "city", "geoid": "1300002",
     "latitude": None, "longitude": None, "meetings": 2},
]


def test_by_place_carries_jev_lean_counts(get) -> None:
    """#1117: public-against and disagreement meetings per government, over the same filtered meeting set."""
    lean = [{"jurisdiction_id": "a_1", "public_against_meetings": 3, "disagreement_meetings": 1}]
    conn = _Conn(by_place=_PLACES, lean=lean)
    body = get(conn, {"state": "GA", "city": "B"}).json()
    by_id = {p["jurisdiction_id"]: p for p in body["counts"]["by_place"]}
    assert (by_id["a_1"]["public_against_meetings"], by_id["a_1"]["disagreement_meetings"]) == (3, 1)
    assert (by_id["b_2"]["public_against_meetings"], by_id["b_2"]["disagreement_meetings"]) == (0, 0)
    sql, params = next(c for c in conn.calls if "data_center_meeting_lean" in c[0])
    assert params == ("GA",)  # the state only: never narrowed to the city
    assert "btrim(" not in sql
    # #5615: the public's side is the shared count's, once per meeting; the officials' figures are the older reading's.
    assert "count(DISTINCT s.meeting_key) FILTER (WHERE s.stance = 'against')" in sql and "l.officials_sided_against_public" in sql
    # The public's supported / mixed leans are never read: only public-against and disagreement.
    assert "public_lean" not in sql
    # #1548: the officials' own readings are served per government, apart from the public's.
    assert "l.official_lean" in sql and "official_for_meetings" in sql and "official_divided_meetings" in sql


def test_by_place_lean_missing_table_is_zero_not_a_failure(get) -> None:
    err = asyncpg.exceptions.UndefinedTableError("relation \"data_center_meeting_lean\" does not exist")
    resp = get(_Conn(by_place=_PLACES, lean_error=err), {"state": "GA"})
    assert resp.status_code == 200, resp.text
    assert all(p["public_against_meetings"] == 0 and p["disagreement_meetings"] == 0 for p in resp.json()["counts"]["by_place"])


def test_no_lean_query_without_a_state(get) -> None:
    conn = _Conn(by_place=_PLACES)
    get(conn)
    assert not any("data_center_meeting_lean" in c[0] for c in conn.calls)


# --- #1124: the card's AI summary, meeting link and speaker -----------------------------------------------------


_COUNTS = [{"passages": 1, "meetings": 1, "site_specific": 0}]


def test_card_extras_summary_link_and_speaker_present(get) -> None:
    conn = _Conn(
        rows=[_item()], counts=_COUNTS,
        meetings=[{"video_id": "7VghnjHd_1w", "event_meeting_id": 4321, "meeting_summary": "The council discussed a pause."}],
        speakers=[{"data_center_meeting_mention_id": "m1", "speaker_display_name": "Test Person", "speaker_role": "Resident",
                   "speakers": 1}],
    )
    (item,) = get(conn, {"state": "NC"}).json()["items"]
    assert item["meeting_summary"] == "The council discussed a pause."
    assert item["meeting_url"] == "/meetings/4321"
    # Privacy: never more than "First L.", even if a fuller name reached the mart.
    assert item["speaker_display_name"] == "Test P." and item["speaker_role"] == "Resident"
    sql, params = next(c for c in conn.calls if "FROM event_meeting e" in c[0])
    assert params == (["7VghnjHd_1w"],)
    sql, params = next(c for c in conn.calls if "JOIN data_center_public_comment c" in c[0])
    assert params == (["m1"],)
    # Attribution only from a verbatim quote inside the excerpt: no timing guess.
    assert "position(" in sql and "c.speaker_display_name IS NOT NULL" in sql


def test_card_extras_absent_are_null(get) -> None:
    (item,) = get(_Conn(rows=[_item()], counts=_COUNTS)).json()["items"]
    assert item["meeting_summary"] is None and item["meeting_url"] is None
    assert item["speaker_display_name"] is None and item["speaker_role"] is None


def test_card_meeting_without_summary_keeps_link_only(get) -> None:
    conn = _Conn(rows=[_item()], counts=_COUNTS, meetings=[{"video_id": "7VghnjHd_1w", "event_meeting_id": 9, "meeting_summary": None}])
    (item,) = get(conn).json()["items"]
    assert item["meeting_summary"] is None and item["meeting_url"] == "/meetings/9"


def test_card_two_speakers_matching_is_no_speaker(get) -> None:
    conn = _Conn(rows=[_item()], counts=_COUNTS, speakers=[
        {"data_center_meeting_mention_id": "m1", "speaker_display_name": "A B.", "speaker_role": "Resident", "speakers": 2},
    ])
    (item,) = get(conn).json()["items"]
    assert item["speaker_display_name"] is None and item["speaker_role"] is None


def test_card_carries_the_speakers_side_and_own_words_2457(get) -> None:
    conn = _Conn(rows=[_item()], counts=_COUNTS, speakers=[
        {"data_center_meeting_mention_id": "m1", "speaker_display_name": "Test Person", "speaker_role": "Resident",
         "speakers": 1, "stances": 1, "stance_bucket": "against",
         "stance_evidence": "  we do not want   this data center here  "},
    ])
    (item,) = get(conn).json()["items"]
    assert item["speaker_stance"] == "against"
    # Verbatim, only whitespace tidied: the record's words, never paraphrased.
    assert item["stance_evidence"] == "we do not want this data center here"
    sql, _ = next(c for c in conn.calls if "JOIN data_center_public_comment c" in c[0])
    assert "c.stance_bucket" in sql and "AS stance_evidence" in sql


def test_card_side_without_words_has_no_evidence_2457(get) -> None:
    conn = _Conn(rows=[_item()], counts=_COUNTS, speakers=[
        {"data_center_meeting_mention_id": "m1", "speaker_display_name": "A B.", "speaker_role": "Resident",
         "speakers": 1, "stances": 1, "stance_bucket": "for", "stance_evidence": "   "},
    ])
    (item,) = get(conn).json()["items"]
    assert item["speaker_stance"] == "for" and item["stance_evidence"] is None


@pytest.mark.parametrize("sp", [
    {"stances": 2, "stance_bucket": "against", "stance_evidence": "no to this"},  # the speaker's comments disagree
    {"stances": 0, "stance_bucket": None, "stance_evidence": None},  # side unknown
    {"stances": 1, "stance_bucket": "bogus", "stance_evidence": "words"},  # not a known side
    {},  # an older serving copy without the columns
])
def test_card_no_side_no_reason_2457(get, sp) -> None:
    conn = _Conn(rows=[_item()], counts=_COUNTS, speakers=[
        {"data_center_meeting_mention_id": "m1", "speaker_display_name": "A B.", "speaker_role": "Resident",
         "speakers": 1, **sp},
    ])
    (item,) = get(conn).json()["items"]
    assert item["speaker_display_name"] == "A B."
    assert item["speaker_stance"] is None and item["stance_evidence"] is None


def test_card_unattributed_passage_has_no_side_2457(get) -> None:
    (item,) = get(_Conn(rows=[_item()], counts=_COUNTS)).json()["items"]
    assert item["speaker_stance"] is None and item["stance_evidence"] is None


def test_card_extras_missing_tables_still_answer(get) -> None:
    err = asyncpg.exceptions.UndefinedColumnError("column \"meeting_summary\" does not exist")
    resp = get(_Conn(rows=[_item()], counts=_COUNTS, extras_error=err))
    assert resp.status_code == 200, resp.text
    (item,) = resp.json()["items"]
    assert item["meeting_summary"] is None and item["speaker_display_name"] is None


def test_first_l() -> None:
    assert data_centers.first_l("Audra Thompson") == "Audra T."
    assert data_centers.first_l("Audra T.") == "Audra T."
    assert data_centers.first_l("Audra") == "Audra"
    assert data_centers.first_l("  ") is None and data_centers.first_l(None) is None


# --- #1136: no-item meetings leave the maps, officials' action, related bills ----------------------------------------


def test_no_item_meetings_excluded_only_when_the_column_is_served(get) -> None:
    conn = _Conn(by_place=_PLACES, counts=_COUNTS, lean_cols=["video_id", "excluded_no_item", "official_action"])
    get(conn, {"state": "GA"})
    mention_sql = [c[0] for c in conn.calls if "FROM data_center_meeting_mention m" in c[0]]
    assert mention_sql and all("x.excluded_no_item" in sql for sql in mention_sql)

    conn = _Conn(by_place=_PLACES, counts=_COUNTS, lean_cols=["video_id", "public_against"])
    get(conn, {"state": "GA"})
    assert not any("excluded_no_item" in c[0] for c in conn.calls if "FROM data_center_meeting_mention m" in c[0])


def test_by_place_counts_officials_action_apart_from_their_lean(get) -> None:
    lean = [{"jurisdiction_id": "a_1", "public_against_meetings": 0, "disagreement_meetings": 0,
             "official_action_for_meetings": 2, "official_action_against_meetings": 1}]
    conn = _Conn(by_place=_PLACES, lean=lean)
    body = get(conn, {"state": "GA"}).json()
    by_id = {p["jurisdiction_id"]: p for p in body["counts"]["by_place"]}
    assert (by_id["a_1"]["official_action_for_meetings"], by_id["a_1"]["official_action_against_meetings"]) == (2, 1)
    assert by_id["b_2"]["official_action_for_meetings"] == 0
    sql, _ = next(c for c in conn.calls if "GROUP BY mv.jurisdiction_id" in c[0] and "data_center_meeting_lean" in c[0])
    # Read through to_jsonb so a serving copy without the column counts 0 instead of failing (#1207).
    assert "to_jsonb(l) ->> 'official_action'" in sql


def test_by_state_officials_action_honours_site_and_strength_filters(get) -> None:
    """#1603: per-state official_action counts in by_state honour site_id, strength, and exclude_no_item."""
    by_state = [
        {"state_code": "AL", "state": "Alabama", "meetings": 4},
        {"state_code": "GA", "state": "Georgia", "meetings": 2},
    ]
    lean = [{"state_code": "AL", "official_action_for_meetings": 1, "official_action_against_meetings": 2}]
    conn = _Conn(by_state=by_state, lean=lean, lean_cols=["video_id", "excluded_no_item", "official_action"])
    body = get(conn, {"site_id": "site_42", "strength": "site_specific"}).json()
    by_code = {s["state_code"]: s for s in body["counts"]["by_state"]}
    assert (by_code["AL"]["official_action_for_meetings"], by_code["AL"]["official_action_against_meetings"]) == (1, 2)
    assert (by_code["GA"]["official_action_for_meetings"], by_code["GA"]["official_action_against_meetings"]) == (0, 0)
    sql, params = next(c for c in conn.calls if "GROUP BY mv.state_code" in c[0] and "data_center_meeting_lean" in c[0])
    assert "m.data_center_site_id = $1" in sql
    assert "m.match_strength = $2" in sql
    assert "x.excluded_no_item" in sql
    assert params == ("site_42", "site_specific")
    assert "to_jsonb(l) ->> 'official_action'" in sql

    # Missing lean table on by_state degrades to 0, never a 500.
    err = asyncpg.exceptions.UndefinedTableError('relation "data_center_meeting_lean" does not exist')
    resp = get(_Conn(by_state=by_state, lean_error=err), {"site_id": "site_42"})
    assert resp.status_code == 200, resp.text
    assert all(
        s["official_action_for_meetings"] == 0 and s["official_action_against_meetings"] == 0
        for s in resp.json()["counts"]["by_state"]
    )


def test_card_carries_officials_action_and_related_bills(get) -> None:
    lean = [{"video_id": "7VghnjHd_1w", "ai_outcome": "approved", "ai_public_lean": "no_public_comment_on_data_center",
             "ai_official_action": "for"}]
    bills = [
        {"video_id": "7VghnjHd_1w", "bill_id": "b1", "identifier": "HB 1", "title": "Data center moratorium",
         "category": "restriction", "status": "pending", "url": "https://example.test/hb1"},
        {"video_id": "7VghnjHd_1w", "bill_id": "b2", "identifier": "SB 2", "title": "Sales tax exemption",
         "category": "incentive", "status": "enacted", "url": None},
        {"video_id": "7VghnjHd_1w", "bill_id": "b3", "identifier": "HB 3", "title": "Study", "category": "study",
         "status": None, "url": None},
    ]
    conn = _Conn(rows=[_item()], counts=_COUNTS, lean=lean, bills=bills)
    (item,) = get(conn).json()["items"]
    assert item["ai_official_action"] == "for"
    assert [(b["bill_id"], b["category"], b["aligns_with_title"]) for b in item["related_bills"]] == [
        ("b1", "restrict", True),
        ("b2", "incentive", False),
    ]
    _, params = next(p for p in conn.probes if "topic_legislation_bill" in p[0])
    assert params[0] == data_centers.DATA_CENTER_TOPIC_ID and params[1] == ["7VghnjHd_1w"] and params[2] == ["NC"]


def test_a_passage_says_only_what_the_shared_counts_say(get) -> None:
    """#5615: the older reading's "approved" and "against" are not shown where the shared counts leave the meeting out."""
    older = [
        {"video_id": "talk", "ai_outcome": "approved", "ai_official_action": None},
        {"video_id": "only-talk", "ai_outcome": "discussed_no_action", "ai_official_action": None},
        {"video_id": "voted", "ai_outcome": "approved", "ai_official_action": "for"},
    ]
    labels = [
        {"video_id": "talk", "public_stance": "silent", "action": None, "vote": None},
        {"video_id": "only-talk", "public_stance": None, "action": None, "vote": None},
        {"video_id": "voted", "public_stance": "against", "action": "moratorium", "vote": "blocked"},
    ]
    rows = [_item(video_id=v) for v in ("talk", "only-talk", "voted")]
    items = get(_Conn(rows=rows, counts=_COUNTS, lean=older, labels=labels)).json()["items"]
    assert [(i["ai_outcome"], i["ai_public_lean"]) for i in items] == [
        (None, "no_public_comment_on_data_center"),
        ("discussed_no_action", None),
        ("moratorium", "mostly_opposed"),
    ]


def test_card_without_bills_table_has_no_bills(get) -> None:
    class _NoBills(_Conn):
        async def fetch(self, sql: str, *params: Any):
            if "topic_legislation_bill" in sql:
                raise asyncpg.exceptions.UndefinedTableError("relation \"topic_legislation_bill\" does not exist")
            return await super().fetch(sql, *params)

    resp = get(_NoBills(rows=[_item()], counts=_COUNTS))
    assert resp.status_code == 200, resp.text
    (item,) = resp.json()["items"]
    assert item["related_bills"] == [] and item["ai_official_action"] is None


def test_caption_by_place_counts_open_publica_comments_too():
    """#2980: the map's comment counts per place add Open Publica's comments (meeting key 'openpublica:' || id), and
    the YouTube-only form leaves that table out for a database without it."""
    from api.routes.data_centers import build_caption_by_place_query

    both, _ = build_caption_by_place_query("GA", None, None)
    yt, _ = build_caption_by_place_query("GA", None, None, include_openpublica=False)
    assert "data_center_openpublica_comment" in both and "'openpublica:' || o.meeting_id" in both
    assert "data_center_openpublica_comment" not in yt and "FROM data_center_comment c" in yt


def test_openpublica_mention_gets_youtube_jump_url_and_keeps_citation(get) -> None:
    """#3064: Open Publica passages whose meeting also has a YouTube recording play YouTube via jump_url while
    keeping video_url as the Open Publica citation."""
    row = _item(
        data_center_meeting_mention_id="m_op",
        video_id="openpublica:abc123",
        video_url="https://www.openpublica.com/meetings/abc123",
        jump_url=None,
        start_seconds=95.4,
    )
    conn = _Conn(
        rows=[row],
        counts=_COUNTS,
        openpublica=[
            {
                "video_id": "openpublica:abc123",
                "youtube_id": "dQw4w9WgXcQ",
                "media_url": "https://archive.org/download/openpublica-test/dQw4w9WgXcQ.mp4",
            }
        ],
    )
    (item,) = get(conn).json()["items"]
    assert item["jump_url"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=95s"
    assert item["video_url"] == "https://www.openpublica.com/meetings/abc123"
    assert item["audio_url"] == "https://archive.org/download/openpublica-test/dQw4w9WgXcQ.mp4"


def test_openpublica_audio_url_filters_non_archive_and_http(get) -> None:
    """#3064: audio_url only accepts https://archive.org/ URLs (from row video_url or meeting_openpublica)."""
    r_arch = _item(
        data_center_meeting_mention_id="m_arch",
        video_id="openpublica:a1",
        video_url="https://archive.org/download/op-a1/clip.mp4",
        jump_url=None,
        start_seconds=42.0,
    )
    r_http = _item(
        data_center_meeting_mention_id="m_http",
        video_id="openpublica:a2",
        video_url="https://www.openpublica.com/meetings/a2",
        jump_url=None,
        start_seconds=10.0,
    )
    r_yt = _item(data_center_meeting_mention_id="m_yt", video_id="dQw4w9WgXcQ")
    conn = _Conn(
        rows=[r_arch, r_http, r_yt],
        counts=_COUNTS,
        openpublica=[
            {"video_id": "openpublica:a2", "youtube_id": None, "media_url": "http://archive.org/download/bad/x.mp4"},
        ],
    )
    items = {i["data_center_meeting_mention_id"]: i for i in get(conn).json()["items"]}
    assert items["m_arch"]["audio_url"] == "https://archive.org/download/op-a1/clip.mp4"
    assert items["m_http"]["audio_url"] is None
    assert items["m_yt"]["audio_url"] is None


def test_intro_speaker_keeps_role_without_name_and_hides_suppressed(get) -> None:
    """#3064: speaker_role is served even when no name is on file, except for suppressed speakers."""
    r1 = _item(data_center_meeting_mention_id="m_role")
    r2 = _item(data_center_meeting_mention_id="m_sup")
    intros = [
        {
            "data_center_meeting_mention_id": "m_role",
            "speaker_kind": "resident",
            "speaker_display_name": None,
            "speaker_role": "Resident",
        },
        {
            "data_center_meeting_mention_id": "m_sup",
            "speaker_kind": "suppressed",
            "speaker_display_name": None,
            "speaker_role": "Student",
        },
    ]
    conn = _Conn(rows=[r1, r2], counts=_COUNTS, intros=intros)
    items = {i["data_center_meeting_mention_id"]: i for i in get(conn).json()["items"]}
    assert items["m_role"]["speaker_display_name"] is None
    assert items["m_role"]["speaker_role"] == "Resident"
    assert items["m_sup"]["speaker_display_name"] is None
    assert items["m_sup"]["speaker_role"] is None
    assert "s.speaker_kind IS DISTINCT FROM 'suppressed'" in data_centers.MENTION_INTRO_SPEAKER_SQL


def test_openpublica_jump_url_edge_cases_and_missing_table(get) -> None:
    r_none = _item(
        data_center_meeting_mention_id="m_none",
        video_id="openpublica:id1",
        video_url="https://www.openpublica.com/meetings/id1",
        jump_url=None,
        start_seconds=None,
    )
    r_neg = _item(
        data_center_meeting_mention_id="m_neg",
        video_id="openpublica:id2",
        video_url="https://www.openpublica.com/meetings/id2",
        jump_url=None,
        start_seconds=-5.0,
    )
    r_bad = _item(
        data_center_meeting_mention_id="m_bad",
        video_id="openpublica:id3",
        video_url="https://www.openpublica.com/meetings/id3",
        jump_url=None,
        start_seconds=10.0,
    )
    conn = _Conn(
        rows=[r_none, r_neg, r_bad],
        counts=_COUNTS,
        openpublica=[
            {"video_id": "openpublica:id1", "youtube_id": "abcdefghijk"},
            {"video_id": "openpublica:id2", "youtube_id": "12345678901"},
            {"video_id": "openpublica:id3", "youtube_id": "https://granicus.example/clip/9"},
        ],
    )
    items = {i["data_center_meeting_mention_id"]: i for i in get(conn).json()["items"]}
    assert items["m_none"]["jump_url"] == "https://www.youtube.com/watch?v=abcdefghijk"
    assert items["m_neg"]["jump_url"] == "https://www.youtube.com/watch?v=12345678901"
    assert items["m_bad"]["jump_url"] is None

    class _NoOpenPublica(_Conn):
        async def fetch(self, sql: str, *params: Any):
            if "FROM meeting_openpublica o" in sql:
                raise asyncpg.exceptions.UndefinedTableError("no meeting_openpublica")
            return await super().fetch(sql, *params)

    resp = get(_NoOpenPublica(rows=[r_none], counts=_COUNTS))
    assert resp.status_code == 200
    assert resp.json()["items"][0]["jump_url"] is None


@pytest.mark.parametrize("params", [{}, {"state": "GA"}, {"state": "GA", "group": "meeting"}, {"quotes_per_state": 3}])
def test_every_list_and_count_holds_the_meetings_the_map_counts(get, params):
    """Our numbers always match (AGENTS.md, #5136): the page counted 9,863 meetings by state where the map counted 9,590."""
    conn = _Conn(by_place=_PLACES, counts=_COUNTS, lean_cols=["excluded_no_item"], counted=True)
    assert get(conn, params).status_code == 200
    mention_sql = [sql for sql, _ in conn.calls if "FROM data_center_meeting_mention m" in sql]
    assert len(mention_sql) >= 3 and all(data_centers.COUNTED_MEETING_SQL in sql for sql in mention_sql)
