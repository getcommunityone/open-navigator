"""Meeting lookup (#3422): parser, matcher, prompt, queue shape and the threaded submit, all on fixtures and fakes."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from ingestion.meeting_lookup import assistant, matcher, pairs, store
from ingestion.meeting_lookup.matcher import Candidate, Place
from ingestion.meeting_lookup.parser import parse_answer

FIX = Path(__file__).parent / "fixtures" / "meeting_lookup"
PLACES = [
    Place("montgomery_01101", "Montgomery County", "county"),
    Place("montgomery_0151000", "Montgomery", "city"),
    Place("autauga_01001", "Autauga County", "county"),
]


def test_parse_montgomery_prose_paste():
    r = parse_answer((FIX / "montgomery_paste_2026_12_12.txt").read_text())
    got = {(m.place_text, m.body_text): (m.date_from, m.date_to) for m in r.mentions}
    assert got == {
        ("Montgomery", "City Council"): (date(2026, 11, 1), date(2026, 11, 30)),
        ("Montgomery", "County Commission"): (date(2026, 12, 1), date(2026, 12, 1)),
    }
    assert (
        len(r.unparsed) == 2
    )  # the cut-off first line and the statewide forums line: reported, not guessed
    assert any("Listening Forums" in u for u in r.unparsed)


def test_parse_month_range_in_head():
    r = parse_answer("• Montgomery County Commission (October–December 2026): talked")
    (m,) = r.mentions
    assert (m.date_from, m.date_to) == (date(2026, 10, 1), date(2026, 12, 31))


def test_parse_pipe_lines():
    text = (
        "Place | Body | Date | Link\n"
        "Montgomery | County Commission | 2026-12-01 | https://example.org/a\n"
        "Autauga County | County Commission | 2026-03-09 | [watch](https://example.org/b)\n"
        "nonsense | only two\n"
    )
    r = parse_answer(text)
    assert [(m.place_text, m.body_text, m.date_from, m.link) for m in r.mentions] == [
        ("Montgomery", "County Commission", date(2026, 12, 1), "https://example.org/a"),
        (
            "Autauga County",
            "County Commission",
            date(2026, 3, 9),
            "https://example.org/b",
        ),
    ]
    assert r.unparsed == ["nonsense | only two"]


def test_resolve_place_by_body():
    assert (
        matcher.resolve_place("Montgomery", "County Commission", PLACES)[
            0
        ].jurisdiction_id
        == "montgomery_01101"
    )
    assert (
        matcher.resolve_place("Montgomery", "City Council", PLACES)[0].jurisdiction_id
        == "montgomery_0151000"
    )
    assert (
        matcher.resolve_place("Autauga County, Alabama", None, PLACES)[
            0
        ].jurisdiction_id
        == "autauga_01001"
    )
    assert matcher.resolve_place("Nowhere", None, PLACES) == (None, "no_place")


def _fetch(jid, a, b):
    rows = [
        Candidate(
            "v1",
            date(2026, 12, 2),
            "Montgomery County Commission Formal Meeting 12-01-2026",
            "montgomery_01101",
            84,
            False,
            False,
        ),
        Candidate(
            "v2",
            date(2026, 12, 3),
            "New Hyatt Hotel Coming to Montgomery",
            "montgomery_01101",
            1,
        ),
        Candidate(
            "v3",
            date(2026, 11, 10),
            "Montgomery County Commission Work Session",
            "montgomery_01101",
            37,
            True,
            True,
        ),
        Candidate(
            "c1",
            date(2026, 11, 18),
            "Montgomery City Council Meeting",
            "montgomery_0151000",
            120,
            True,
            False,
        ),
    ]
    return [r for r in rows if r.jurisdiction_id == jid and a <= r.event_date <= b]


def test_match_single_date_and_range():
    r = parse_answer((FIX / "montgomery_paste_2026_12_12.txt").read_text())
    by_body = {
        m.body_text: matcher.match_mention(m, PLACES, _fetch) for m in r.mentions
    }
    (cc,) = by_body["County Commission"]
    assert (cc.video_id, cc.basis, cc.candidate.has_transcript) == (
        "v1",
        "date_near_body",
        False,
    )
    (cityc,) = by_body["City Council"]
    assert (cityc.video_id, cityc.basis) == ("c1", "range_body")


def test_match_not_found_reasons():
    m = parse_answer("Montgomery | County Commission | 2026-08-01 | x")
    assert (
        matcher.match_mention(m.mentions[0], PLACES, _fetch)[0].basis
        == "no_meeting_in_window"
    )
    m = parse_answer("Montgomery County | Board of Education | 2026-12-01 | x")
    assert (
        matcher.match_mention(m.mentions[0], PLACES, _fetch)[0].basis == "no_body_match"
    )


def test_range_is_capped_at_ten():
    many = lambda j, a, b: [
        Candidate(f"v{i}", date(2026, 10, 1 + i), "City Council", j) for i in range(15)
    ]
    m = parse_answer("Montgomery | City Council | October-December 2026 | x").mentions[
        0
    ]
    assert len(matcher.match_mention(m, PLACES, many)) == matcher.RANGE_CAP


def test_prompt_and_url():
    p = pairs.build_prompt("AL", "whether to approve X")
    assert (
        "Top 10" in p
        and "Alabama" in p
        and "place | body | date (YYYY-MM-DD) | recording link" in p
    )
    assert pairs.google_url(p).startswith("https://www.google.com/search?udm=50&q=")


def test_pairs_alabama_first_and_skip_answered():
    subs = [("t", "t.a", "do a"), ("t", "t.b", "do b")]
    allp = pairs.all_pairs(subs)
    assert [p.state_code for p in allp[:2]] == ["AL", "AL"]
    assert allp[0].question == "whether to do a"
    nxt = pairs.next_pairs(allp, {("AL", "t.a")}, 2)
    assert [(p.state_code, p.slug) for p in nxt] == [("AL", "t.b"), ("AK", "t.a")]


def test_meetings_file_shape():
    rows = [
        {
            "video_id": "v1",
            "place": "Montgomery County",
            "state": "AL",
            "date": date(2026, 12, 2),
            "minutes": 84,
            "title": "t",
        }
    ]
    (item,) = assistant.meetings_file(rows, "AL")
    assert item == {
        "video_id": "v1",
        "place": "Montgomery County",
        "state": "AL",
        "date": "2026-12-02",
        "minutes": 84,
        "title": "t",
    }
    json.dumps(item)


def test_summarise_counts():
    rows = [
        {
            "proposition_slug": "q",
            "video_id": "v1",
            "already_read": True,
            "place_text": "a",
            "body_text": None,
            "date_text": None,
            "link": None,
            "match_basis": "date_exact",
        },
        {
            "proposition_slug": "q",
            "video_id": None,
            "already_read": False,
            "place_text": "b",
            "body_text": None,
            "date_text": "2026",
            "link": "l",
            "match_basis": "no_place",
        },
    ]
    q = assistant.summarise("AL", rows)["questions"]["q"]
    assert (q["found"], q["matched"], q["read"], len(q["not_found"])) == (2, 1, 1, 1)


class _Cur:
    def __init__(self, log):
        self.log = log
        self.description = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.log.append((sql, params))

    def fetchone(self):
        return (7,)


class _Conn:
    def __init__(self):
        self.log = []
        self.commits = 0

    def cursor(self):
        return _Cur(self.log)

    def commit(self):
        self.commits += 1


class _Inline:
    """An executor that records the job instead of running it."""

    def __init__(self):
        self.jobs = []

    def submit(self, fn, *a):
        self.jobs.append((fn, a))


def test_submit_stores_parses_and_hands_matching_to_the_executor():
    conn, ex = _Conn(), _Inline()
    text = (FIX / "montgomery_paste_2026_12_12.txt").read_text()
    out = assistant.submit(
        conn, "al", "access-to-health-care.crisis-response", text, executor=ex
    )
    assert (
        out["answer_id"] == 7
        and out["status"] == "matching"
        and out["mentions_parsed"] == 2
    )
    assert len(out["unparsed"]) == 2
    assert conn.commits == 1 and len(ex.jobs) == 1 and ex.jobs[0][1][0] == 7
    stored = next(
        p for s, p in conn.log if "INSERT INTO bronze.bronze_meeting_lookup_answer" in s
    )
    assert stored[3] == text  # stored exactly as pasted


def test_submit_rejects_empty_and_bad_state():
    assert "error" in assistant.submit(_Conn(), "al", "x", "  ")
    assert "error" in assistant.submit(_Conn(), "ZZ", "x", "text")


def test_threaded_matching_runs_in_parallel_workers():
    from concurrent.futures import ThreadPoolExecutor

    seen = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = [
            pool.submit(
                assistant.match_answer,
                i,
                lambda: (_ for _ in ()).throw(RuntimeError("no db")),
            )
            for i in range(3)
        ]
        seen = [f.result() for f in futs]
    assert all(
        r["status"] == "error" for r in seen
    )  # failures are reported, never raised into the pool


# ---- one link per topic (#3424) ----
SUBS = [
    ("health", "health.a", "do a"),
    ("health", "health.b", "do b"),
    ("jobs", "jobs.a", "do c"),
]


def test_topic_prompt_lists_numbered_questions():
    p = pairs.build_topic_prompt("AL", ["whether to do a", "whether to do b"])
    assert p.startswith(
        "For each question below, the top 10 local government meetings in 2026 in Alabama"
    )
    assert "Q<n> | place | body | date (YYYY-MM-DD) | recording link" in p
    assert p.endswith("Q1: whether to do a. Q2: whether to do b.")


def test_topic_units_one_per_topic_and_answered_skipped():
    units = pairs.topic_units(SUBS, ["AL", "AK"])
    assert [(u.state_code, u.topic) for u in units] == [
        ("AL", "health"),
        ("AL", "jobs"),
        ("AK", "health"),
        ("AK", "jobs"),
    ]
    assert [s for s, _ in units[0].questions] == ["health.a", "health.b"]
    # a topic answer, or per-question answers covering every question, count as answered
    nxt = pairs.next_units(
        units, {("AL", "topic:health"), ("AK", "health.a"), ("AK", "health.b")}, 5
    )
    assert [(u.state_code, u.topic) for u in nxt] == [("AL", "jobs"), ("AK", "jobs")]
    # one of two per-question answers is not enough
    assert len(pairs.next_units(units, {("AL", "health.a")}, 5)) == 4


def test_parse_topic_paste_reads_q_column_and_keeps_prose():
    r = parse_answer((FIX / "topic_paste_al_health.txt").read_text())
    got = [(m.q, m.place_text, m.body_text) for m in r.mentions]
    assert got == [
        (1, "Montgomery", "City Council"),
        (1, "Montgomery", "County Commission"),
        (2, "Autauga County", "County Commission"),
        (None, "Montgomery", "City Council"),  # prose bullet: no Q number
        (3, "Nowhere", "Town Council"),
    ]
    assert r.mentions[1].link == "https://example.org/b"
    assert r.unparsed == ["Here are the meetings I found:"]


def test_old_four_field_lines_have_no_q():
    (m,) = parse_answer("Montgomery | County Commission | 2026-12-01 | x").mentions
    assert m.q is None and m.place_text == "Montgomery"


def test_mention_slugs_map_q_numbers():
    r = parse_answer((FIX / "topic_paste_al_health.txt").read_text())
    t = assistant.resolve_target("AL", None, "health", SUBS)
    assert t["answer_slug"] == "topic:health"
    # Q3 is outside the two questions, the prose line has no Q: stored with no question
    assert assistant.mention_slugs(t, r.mentions) == [
        "health.a",
        "health.a",
        "health.b",
        None,
        None,
    ]
    one = assistant.resolve_target("AL", None, "jobs", SUBS)
    assert assistant.mention_slugs(
        one, parse_answer("Montgomery | City Council | 2026-11-03 | x").mentions
    ) == ["jobs.a"]
    q = assistant.resolve_target("AL", "health.b", None, SUBS)
    assert (
        q["topic"] is None
        and assistant.mention_slugs(q, r.mentions) == ["health.b"] * 5
    )
    assert "error" in assistant.resolve_target("AL", None, "nope", SUBS)


def test_submit_topic_stores_slug_per_meeting():
    conn, ex = _Conn(), _Inline()
    text = (FIX / "topic_paste_al_health.txt").read_text()
    out = assistant.submit(
        conn, "al", None, text, topic="health", executor=ex, subquestions=SUBS
    )
    assert out["mentions_parsed"] == 5 and out["no_question"] == 2 and len(ex.jobs) == 1
    ans = next(
        p for s, p in conn.log if "INSERT INTO bronze.bronze_meeting_lookup_answer" in s
    )
    assert ans[1] == "topic:health" and ans[5] == "health" and ans[3] == text
    rows = [
        p
        for s, p in conn.log
        if "INSERT INTO bronze.bronze_meeting_lookup_meeting" in s
    ]
    assert [p[-1] for p in rows] == ["health.a", "health.a", "health.b", None, None]


def test_next_units_returns_items_and_skips_answered():
    class Cur(_Cur):
        def execute(self, sql, params=None):
            self.rows = [("AL", "topic:health")]

        def fetchall(self):
            return self.rows

    class C(_Conn):
        def cursor(self):
            return Cur(self.log)

    units = pairs.topic_units(SUBS, ["AL"])
    out = assistant.next_units(C(), count=5, units=units)
    (item,) = out["items"]
    assert item["topic"] == "jobs" and item["questions"] == [
        {"q": "Q1", "slug": "jobs.a", "question": "whether to do c"}
    ]
    assert (
        item["google_url"].startswith("https://www.google.com/search?udm=50&q=")
        and out["left"] == 0
    )


def test_summarise_groups_by_row_slug():
    base = {
        "already_read": False,
        "place_text": "a",
        "body_text": None,
        "date_text": None,
        "link": None,
        "match_basis": "x",
    }
    rows = [
        {**base, "proposition_slug": "health.a", "video_id": "v1"},
        {**base, "proposition_slug": "health.b", "video_id": None},
    ]
    q = assistant.summarise("AL", rows)["questions"]
    assert q["health.a"]["matched"] == 1 and q["health.b"]["found"] == 1


def test_group_units_sorts_complete_in_progress_and_errors():
    units = pairs.topic_units(SUBS, ["AL", "AK", "AZ"])

    def a(i, st, slug, status, found=2, matched=1, read=0):
        return {
            "answer_id": i,
            "state_code": st,
            "proposition_slug": slug,
            "status": status,
            "pasted_at": None,
            "found": found,
            "matched": matched,
            "read": read,
        }

    out = assistant.group_units(
        units,
        [
            a(1, "AL", "topic:health", "done", 5, 3, 1),
            a(2, "AL", "topic:jobs", "matching"),
            a(3, "AK", "health.a", "done"),  # with 4, covers every health question
            a(4, "AK", "health.b", "done"),
            a(5, "AK", "topic:jobs", "error"),
            a(6, "AZ", "health.a", "done"),  # one of two questions: not answered
        ],
    )
    assert [(i["state_code"], i["topic"]) for i in out["complete"]] == [
        ("AL", "health"),
        ("AK", "health"),
    ]
    al = out["complete"][0]
    assert (al["found"], al["matched"], al["read"], al["answer_ids"]) == (5, 3, 1, [1])
    assert out["complete"][1]["answer_ids"] == [3, 4]
    assert [(i["state_code"], i["topic"]) for i in out["in_progress"]] == [
        ("AL", "jobs")
    ]
    assert [(i["state_code"], i["topic"]) for i in out["errors"]] == [("AK", "jobs")]
    assert [
        (s["state_code"], s["topics_done"], s["topics_total"]) for s in out["states"]
    ] == [
        ("AL", 1, 2),
        ("AK", 1, 2),
    ]


# ---- matcher fixes (#3426) ----
def test_parenthesised_url_is_stripped_from_every_field():
    line = (
        "Q1 | Mobile, AL (https://www.google.com/search?kgmid=%2Fm%2F058cm) | City Council (https://x.org/a) "
        "| 2026-11-17 | https://mobile.example/agenda"
    )
    (m,) = parse_answer(line).mentions
    assert m.place_text == "Mobile, AL" and m.body_text == "City Council"
    assert m.link == "https://mobile.example/agenda"
    mobile = [Place("mobile_0150000", "Mobile", "city")]
    assert matcher.resolve_place(m.place_text, m.body_text, mobile)[1] == "place"


def test_body_phrase_beats_partial_word_hit():
    cands = [
        Candidate(
            "brief",
            date(2026, 11, 17),
            "Tuscaloosa Pre-Council Briefing - Nov 17, 2026",
            "t",
        ),
        Candidate(
            "cmte",
            date(2026, 11, 17),
            "Tuscaloosa City Council Committee Meeting - November 17, 2026",
            "t",
        ),
        Candidate(
            "mtg",
            date(2026, 11, 17),
            "Tuscaloosa City Council Meeting - November 17, 2026",
            "t",
        ),
    ]
    place = [Place("t", "Tuscaloosa", "city")]
    m = parse_answer(
        "Tuscaloosa | City Council | 2026-11-17 | https://t.example"
    ).mentions[0]
    (res,) = matcher.match_mention(m, place, lambda j, a, b: cands)
    assert res.video_id == "mtg"


class _SeqCur(_Cur):
    def __init__(self, log, results):
        super().__init__(log)
        self.results = results

    def execute(self, sql, params=None):
        super().execute(sql, params)
        self._last = sql

    def fetchall(self):
        return self.results.get("DISTINCT ON (d.video_id)" in self._last, [])


class _SeqConn(_Conn):
    def __init__(self, bronze, docs):
        super().__init__()
        self.results = {False: bronze, True: docs}

    def cursor(self):
        return _SeqCur(self.log, self.results)


def test_fetch_candidates_adds_event_documents_meetings_once_per_video():
    from ingestion.meeting_lookup import store

    conn = _SeqConn(
        [("v1", date(2026, 11, 17), "yt", "t", 60, True, False)],
        [
            ("v1", date(2026, 11, 17), "dup of youtube", True),
            (
                "openpublica:x",
                date(2026, 11, 17),
                "Tuscaloosa City Council Meeting",
                True,
            ),
        ],
    )
    out = store.fetch_candidates(conn, "t", date(2026, 11, 14), date(2026, 11, 20))
    assert sorted(c.video_id for c in out) == ["openpublica:x", "v1"]
    doc = next(c for c in out if c.video_id == "openpublica:x")
    assert doc.minutes is None and doc.has_transcript and doc.already_read


def test_rematch_resets_then_queues_matching():
    conn, jobs = _Conn(), []
    conn_state = [("AL",)]
    conn.cursor = lambda: type(
        "C",
        (_Cur,),
        {"fetchone": lambda self: conn_state[0], "rowcount": 3},
    )(conn.log)
    out = assistant.rematch(conn, 3, submit_job=lambda fn, *a: jobs.append((fn, a)))
    assert out == {"answer_id": 3, "status": "matching", "rows": 3}
    assert jobs == [(assistant.match_answer, (3,))] and conn.commits == 1
    sqls = " ".join(s for s, _ in conn.log)
    assert "match_basis='pending'" in sqls and "INSERT" not in sqls


class _QueueConn:
    """A fake connection: the YouTube query and the OpenPublica query each return their canned rows."""

    def __init__(self, youtube, openpublica):
        self.sets = {
            "bronze_event_youtube": youtube,
            "meeting_openpublica": openpublica,
        }

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params):
        key = (
            "meeting_openpublica"
            if "meeting_openpublica" in sql
            else "bronze_event_youtube"
        )
        self.rows = self.sets[key]
        self.description = [(k,) for k in (self.rows[0] if self.rows else {})]

    def fetchall(self):
        return [tuple(r.values()) for r in self.rows]


def test_queue_mixes_youtube_and_openpublica(tmp_path):
    youtube = [
        {
            "video_id": "yt1",
            "place": "Madison",
            "state": "AL",
            "date": date(2026, 6, 22),
            "minutes": 90,
            "title": "yt",
        }
    ]
    op = [
        {
            "meeting_id": "abc",
            "place": "Huntsville",
            "state_code": "AL",
            "meeting_date": "2026-11-05",
            "openpublica_meeting_date": None,
            "spoken_meeting_date": None,
            "title": "Huntsville City Council Regular Meeting",
            "duration_seconds": 3600.0,
            "video_url": "https://archive.org/download/x/x.mp4",
            "source_url": "https://huntsville.gov/live",
        },
        {  # no recording link: left out
            "meeting_id": "nolink",
            "place": "Pelham",
            "state_code": "AL",
            "meeting_date": "2026-11-05",
            "openpublica_meeting_date": None,
            "spoken_meeting_date": None,
            "title": "t",
            "duration_seconds": None,
            "video_url": None,
            "source_url": None,
        },
    ]
    res = assistant.queue(
        _QueueConn(youtube, op), "al", today=date(2026, 12, 12), out_dir=tmp_path
    )
    items = json.loads(Path(res["path"]).read_text())
    assert (res["meetings"], res["youtube"], res["openpublica"]) == (2, 1, 1)
    yt, opitem = items
    assert yt["video_id"] == "yt1"
    assert opitem["video_id"] == "openpublica:abc"
    assert opitem["media_url"] == "https://archive.org/download/x/x.mp4"
    assert opitem["fallback_url"] == "https://huntsville.gov/live"
    assert (opitem["place"], opitem["state"], opitem["date"], opitem["minutes"]) == (
        "Huntsville",
        "AL",
        "2026-11-05",
        60,
    )


def test_queue_takes_caption_length_and_leaves_out_a_video_with_none(tmp_path):
    """#3442: never a null length; captions fill it, and a video with neither is left out and listed."""
    base = {"place": "Athens", "state": "AL", "date": date(2026, 6, 1), "title": "t"}
    youtube = [
        {"video_id": "dur", **base, "minutes": 90, "minutes_from": "duration"},
        {"video_id": "cap", **base, "minutes": 75, "minutes_from": "captions"},
        {"video_id": "none", **base, "minutes": None, "minutes_from": None},
    ]
    res = assistant.queue(
        _QueueConn(youtube, []), "AL", today=date(2026, 12, 13), out_dir=tmp_path
    )
    items = json.loads(Path(res["path"]).read_text())
    assert [(i["video_id"], i["minutes"]) for i in items] == [("cap", 75), ("dur", 90)]
    assert res["skipped_no_length"] == ["none"] and res["length_from_captions"] == 1
    assert all(isinstance(i["minutes"], int) for i in items)


def test_queue_sql_reads_caption_end_only_when_duration_is_missing():
    sql = assistant.QUEUE_YOUTUBE_SQL
    assert "coalesce(e.duration_minutes, cap.minutes) AS minutes" in sql
    assert "ON e.duration_minutes IS NULL" in sql and "floor(" in sql


def test_fallback_prompt_is_one_short_question():
    p = pairs.build_fallback_prompt("AL", "whether to do a", 2)
    assert p == (
        "Up to 10 Alabama city council or county commission meetings in 2026 that debated whether to do a. "
        f"{pairs.RECORDING_RULE} "
        "One per line: Q2 | place | body | date (YYYY-MM-DD) | recording link"
    )


class _EmptyCur(_Cur):
    def __init__(self, log, answered):
        super().__init__(log)
        self.answered = answered

    def fetchall(self):
        return sorted(self.answered)


class _EmptyConn(_Conn):
    def __init__(self, answered=()):
        super().__init__()
        self.answered = set(answered)

    def cursor(self):
        return _EmptyCur(self.log, self.answered)


def test_record_empty_topic_returns_one_short_link_per_question():
    conn = _EmptyConn()
    out = assistant.record_empty(conn, "al", "health", subquestions=SUBS)
    assert out["status"] == "empty" and out["topic"] == "health" and conn.commits == 1
    assert [(i["q"], i["slug"]) for i in out["items"]] == [
        ("Q1", "health.a"),
        ("Q2", "health.b"),
    ]
    assert out["items"][0]["prompt"] == pairs.build_fallback_prompt(
        "AL", "whether to do a", 1
    )
    assert out["items"][0]["google_url"].startswith(
        "https://www.google.com/search?udm=50&q="
    )
    ins = next(
        p for s, p in conn.log if "INSERT INTO bronze.bronze_meeting_lookup_answer" in s
    )
    assert ins[1] == "empty:topic:health" and ins[3] == ""
    assert any(p and p[0] == "empty" for s, p in conn.log if "SET status" in s)
    assert not any("bronze_meeting_lookup_meeting" in s for s, _ in conn.log)


def test_record_empty_question_and_topic_answered_when_all_covered():
    conn = _EmptyConn({("AL", "health.a")})
    out = assistant.record_empty(conn, "AL", "health", "health.b", subquestions=SUBS)
    assert (
        out["status"] == "empty" and out["topic_answered"] is False
    )  # health.b not yet in the fake answered set
    conn = _EmptyConn({("AL", "health.a"), ("AL", "health.b")})
    out = assistant.record_empty(conn, "AL", None, "health.b", subquestions=SUBS)
    assert out["topic_answered"] is True
    assert "error" in assistant.record_empty(
        conn, "AL", None, "nope", subquestions=SUBS
    )
    assert "error" in assistant.record_empty(conn, "AL", "nope", subquestions=SUBS)
    assert "error" in assistant.record_empty(conn, "ZZ", "health", subquestions=SUBS)


def test_empty_topic_is_not_offered_again_and_report_says_google_found_none():
    conn = _EmptyConn({("AL", "empty:topic:health")})
    units = pairs.topic_units(SUBS, ["AL"])
    out = assistant.next_units(conn, count=5, units=units)
    assert [i["topic"] for i in out["items"]] == ["jobs"]
    rep = assistant.summarise("AL", [], ["health.a"])
    assert rep["questions"]["health.a"]["note"] == "Google found none"
    assert rep["questions"]["health.a"]["found"] == 0


@pytest.mark.parametrize(
    "place_name,body,title",
    [
        ("Birmingham", "City Council", "ReInvest Birmingham | Your Clear Path Forward"),
        (
            "Montgomery",
            "Montgomery City Council",
            "Montgomery Cares Media Briefing (November 19, 2026)",
        ),
        (
            "Auburn",
            "Auburn City Council",
            "Mayor's Minutes: City Council recap for July 21, 2026",
        ),
    ],
)
def test_non_meeting_titles_do_not_match(place_name, body, title):
    """#3436: the place's name is not a body word, and recaps, briefings and promos are not meetings."""
    assert not matcher.title_fits_body(title, body, place_name)
    cands = [Candidate("v", date(2026, 11, 17), title, "p")]
    m = parse_answer(
        f"{place_name} | {body} | 2026-11-17 | https://x.example"
    ).mentions[0]
    (res,) = matcher.match_mention(
        m, [Place("p", place_name, "city")], lambda j, a, b: cands
    )
    assert res.video_id is None and res.basis == "no_body_match"


def test_place_named_body_still_matches_its_meeting():
    assert matcher.title_fits_body(
        "Montgomery City Council Meeting (November 3, 2026)",
        "Montgomery City Council",
        "Montgomery",
    )
    assert matcher.title_fits_body(
        "Tuscaloosa Pre-Council Briefing - Nov 17, 2026", "City Council", "Tuscaloosa"
    )


# ---- one question at a time, and set aside (#3438) ----
def _answered_conn(rows):
    class Cur(_Cur):
        def execute(self, sql, params=None):
            super().execute(sql, params)

        def fetchall(self):
            return rows

    class C(_Conn):
        def cursor(self):
            return Cur(self.log)

    return C()


def test_next_question_walks_one_question_in_topic_order():
    units = pairs.topic_units(SUBS, ["AL"])
    out = assistant.next_question(_answered_conn([]), units=units)
    item = out["item"]
    assert item["slug"] == "health.a" and item["step"] == "Health, 1 of 2"
    assert item["prompt"].endswith(
        "One per line: Q1 | place | body | date (YYYY-MM-DD) | recording link"
    )
    assert item["google_url"].startswith("https://www.google.com/search?udm=50&q=")
    assert out["left_in_state"] == 3


def test_next_question_skips_answered_empty_and_whole_topics():
    units = pairs.topic_units(SUBS, ["AL"])
    out = assistant.next_question(_answered_conn([("AL", "health.a")]), units=units)
    assert out["item"]["slug"] == "health.b" and out["item"]["q"] == "Q2"
    out = assistant.next_question(_answered_conn([("AL", "topic:health")]), units=units)
    assert out["item"]["slug"] == "jobs.a" and out["left_in_state"] == 1
    done = [("AL", "health.a"), ("AL", "health.b"), ("AL", "jobs.a")]
    assert assistant.next_question(_answered_conn(done), units=units)["item"] is None


def test_answered_pairs_leaves_out_void_answers():
    conn = _answered_conn([])
    store.answered_pairs(conn)
    (sql, _), *_ = conn.log
    assert "status <> 'void'" in sql


def test_set_aside_marks_void_and_needs_a_reason():
    class Cur(_Cur):
        def fetchone(self):
            return ("AL",)

    class C(_Conn):
        def cursor(self):
            return Cur(self.log)

    conn = C()
    assert "error" in assistant.set_aside(conn, 2, "  ")
    out = assistant.set_aside(conn, 2, "test paste")
    assert out == {"answer_id": 2, "status": "void"}
    update = next(
        p
        for s, p in conn.log
        if s.startswith("UPDATE bronze.bronze_meeting_lookup_answer")
    )
    assert update[0] == "void" and update[1] == "set aside: test paste"
    assert not any(s.lstrip().upper().startswith("DELETE") for s, _ in conn.log)


# ---- Alaska and Louisiana (#3440) ----
AK_PLACES = [
    Place("anc_c", "Anchorage Municipality", "county"),
    Place("anc", "Anchorage municipality", "city"),
    Place("jnu_c", "Juneau City and Borough", "county"),
    Place("jnu", "Juneau city and", "city"),
    Place("ps", "Petersburg Borough", "county"),
    Place("nome", "Nome Census Area", "county"),
]


@pytest.mark.parametrize(
    "place,body,want",
    [
        ("Anchorage, Alaska", "Anchorage Assembly", "anc"),
        ("Municipality of Anchorage", "Assembly", "anc"),
        ("City and Borough of Juneau", "Assembly", "jnu"),
        ("Petersburg Borough, Alaska", "Petersburg Borough Assembly", "ps"),
        ("Nome Census Area", "", "nome"),
    ],
)
def test_alaska_place_names_resolve(place, body, want):
    hit, basis = matcher.resolve_place(place, body or None, AK_PLACES)
    assert basis == "place" and hit.jurisdiction_id == want


def test_fallback_prompt_names_the_state_local_bodies():
    assert (
        "Alaska city council or borough assembly meetings"
        in pairs.build_fallback_prompt("ak", "x")
    )
    assert (
        "Louisiana city council or parish council meetings"
        in pairs.build_fallback_prompt("LA", "x")
    )
    assert (
        "Ohio city council or county commission meetings"
        in pairs.build_fallback_prompt("OH", "x")
    )


@pytest.mark.parametrize(
    "state, wording",
    [
        ("AZ", "Arizona city council or county board of supervisors meetings"),
        ("AR", "Arkansas city council or county quorum court meetings"),
        ("TX", "Texas city council or county commissioners court meetings"),
        ("CT", "Connecticut city council or town council meetings"),
        ("HI", "Hawaii county council meetings"),
    ],
)
def test_fallback_prompt_names_each_state_county_board(state, wording):
    assert wording in pairs.build_fallback_prompt(state, "x")


# ---- recording links (#3463) ----


@pytest.mark.parametrize(
    "link",
    [
        "https://www.youtube.com/watch?v=iM4bOMbHjmo",
        "https://youtube.com/watch?feature=share&v=iM4bOMbHjmo&t=30",
        "https://youtu.be/iM4bOMbHjmo?si=x",
        "https://www.youtube.com/live/iM4bOMbHjmo",
        "https://www.youtube.com/embed/iM4bOMbHjmo",
        "https://www.youtube.com/shorts/iM4bOMbHjmo",
    ],
)
def test_youtube_video_id_forms(link):
    assert matcher.youtube_video_id(link) == "iM4bOMbHjmo"


def test_youtube_video_id_none_for_other_links():
    assert (
        matcher.youtube_video_id("https://auburnal.new.swagit.com/videos/394178")
        is None
    )
    assert matcher.youtube_video_id(None) is None


def _by_video(vid):
    held = {
        "iM4bOMbHjmo": Candidate(
            "iM4bOMbHjmo",
            date(2026, 3, 3),
            "Zoning Board",
            "montgomery_0151000",
            90,
            True,
            False,
        ),
        "otherPlace1": Candidate(
            "otherPlace1", date(2026, 3, 3), "Council", "autauga_01001", 90, True, False
        ),
    }
    return held.get(vid)


def test_a_held_youtube_link_is_used_as_is_ahead_of_the_date():
    m = parse_answer(
        "Montgomery | City Council | 2026-08-01 | https://youtu.be/iM4bOMbHjmo"
    ).mentions[0]
    (hit,) = matcher.match_mention(m, PLACES, _fetch, _by_video)
    assert (hit.video_id, hit.basis) == ("iM4bOMbHjmo", "video_link")


def test_a_youtube_link_for_another_place_falls_back_to_the_date_match():
    m = parse_answer(
        "Montgomery | City Council | 2026-08-01 | https://youtu.be/otherPlace1"
    ).mentions[0]
    (hit,) = matcher.match_mention(m, PLACES, _fetch, _by_video)
    assert (hit.video_id, hit.basis) == (None, "recording_not_in_catalog")


def test_a_recording_we_dont_hold_is_marked_and_a_news_link_is_not():
    rec = parse_answer(
        "Montgomery | City Council | 2026-08-01 | https://auburnal.new.swagit.com/videos/394178"
    ).mentions[0]
    assert (
        matcher.match_mention(rec, PLACES, _fetch, _by_video)[0].basis
        == "recording_not_in_catalog"
    )
    news = parse_answer(
        "Montgomery | City Council | 2026-08-01 | https://www.waff.com/2026/07/22/story"
    ).mentions[0]
    assert (
        matcher.match_mention(news, PLACES, _fetch, _by_video)[0].basis
        == "no_meeting_in_window"
    )


def test_prompts_ask_for_a_recording():
    assert pairs.RECORDING_RULE in pairs.build_topic_prompt("AL", ["whether to do a"])
    assert "Granicus" in pairs.RECORDING_RULE and "CivicClerk" in pairs.RECORDING_RULE


def test_current_round_is_top_10_with_recording_link_3467():
    from ingestion.meeting_lookup import pairs

    assert pairs.TOP_N == 10
    assert pairs.is_current_round(pairs.build_topic_prompt("AL", ["do a"]))
    assert pairs.is_current_round(pairs.build_prompt("AL", "do a"))
    assert pairs.is_current_round(pairs.build_fallback_prompt("AL", "do a"))
    old = "For each question below, the top 5 local government meetings in 2026 in Alabama where residents argued it."
    assert not pairs.is_current_round(
        old + " Answer ONLY as lines: Q<n> | place | body | date | link."
    )
    assert not pairs.is_current_round(
        "Top 10 meetings. Answer as place | body | date | link."
    )


def test_answered_pairs_counts_only_the_current_round_3467():
    conn = _answered_conn([])
    store.answered_pairs(conn)
    (sql, params), *_ = conn.log
    assert "recording link" in sql and params == ("%top 10 %", "%up to 10 %")


# #3510 (owner, 2026-12-13): a government's own Facebook page is an official source of its meetings.
def test_the_prompt_accepts_a_video_on_the_governments_facebook_page():
    assert "the government's own Facebook page" in pairs.RECORDING_RULE
    assert "resident's, campaign or advocacy post" in pairs.RECORDING_RULE


def test_a_facebook_video_is_a_recording_link_and_a_page_or_post_is_not():
    for link in (
        "https://www.facebook.com/MontgomeryAL/videos/1234567890/",
        "https://www.facebook.com/watch?v=1234567890",
        "https://www.facebook.com/reel/1234567890",
        "https://fb.watch/abcDEF12/",
    ):
        assert matcher.is_facebook_video(link), link
    for link in ("https://www.facebook.com/MontgomeryAL", "https://www.facebook.com/MontgomeryAL/posts/987"):
        assert not matcher.is_facebook_video(link), link
    rec = parse_answer(
        "Montgomery | City Council | 2026-08-01 | https://www.facebook.com/MontgomeryAL/videos/1234567890/"
    ).mentions[0]
    assert matcher.match_mention(rec, PLACES, _fetch, _by_video)[0].basis == "recording_not_in_catalog"
    post = parse_answer(
        "Montgomery | City Council | 2026-08-01 | https://www.facebook.com/MontgomeryAL/posts/987"
    ).mentions[0]
    assert matcher.match_mention(post, PLACES, _fetch, _by_video)[0].basis == "no_meeting_in_window"


def test_facebook_video_key_is_the_saved_recording_id():
    assert matcher.facebook_video_key("https://www.facebook.com/MontgomeryAL/videos/council-meeting/1234567890/") == "facebook:1234567890"
    assert matcher.facebook_video_key("https://www.facebook.com/watch/?v=1234567890") == "facebook:1234567890"
    assert matcher.facebook_video_key("https://fb.watch/abcDEF12/") is None
    assert matcher.facebook_video_key("https://www.facebook.com/MontgomeryAL") is None


def test_a_saved_facebook_video_matches_its_lookup_meeting():
    saved = Candidate("facebook:1234567890", date(2026, 8, 1), "City Council", "montgomery_0151000", 120, True, True)

    def by_video(vid):
        return saved if vid == "facebook:1234567890" else _by_video(vid)

    m = parse_answer(
        "Montgomery | City Council | 2026-08-01 | https://www.facebook.com/MontgomeryAL/videos/1234567890/"
    ).mentions[0]
    (hit,) = matcher.match_mention(m, PLACES, _fetch, by_video)
    assert (hit.video_id, hit.basis) == ("facebook:1234567890", "video_link")


class _FbCur:
    def __init__(self, row):
        self.row, self.sql = row, []

    def execute(self, sql, params):
        self.sql.append((sql, params))

    def fetchone(self):
        return self.row

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _FbConn:
    def __init__(self, row):
        self.cur = _FbCur(row)

    def cursor(self):
        return self.cur


def test_fetch_by_video_reads_a_saved_facebook_recording():
    conn = _FbConn(("facebook:1234567890", date(2026, 8, 1), "Council", "montgomery_0151000", 120, True))
    c = store.fetch_by_video(conn, "facebook:1234567890")
    assert c is not None and c.video_id == "facebook:1234567890" and c.already_read and c.has_transcript
    assert "bronze_manual_recording" in conn.cur.sql[0][0]
    assert store.fetch_by_video(_FbConn(None), "facebook:999") is None


def test_lookup_stores_add_columns_through_the_lock_safe_helper_2345():
    from ingestion.website_lookup import store as website_store

    # no unconditional ALTER in either DDL: it would take ACCESS EXCLUSIVE on every start
    assert "ADD COLUMN" not in store.DDL
    assert "ADD COLUMN" not in website_store.DDL
    assert store.ADDED_COLUMNS["bronze.bronze_meeting_lookup_meeting"] == {"proposition_slug": "text"}
    assert set(website_store.ANSWER_ADDED_COLUMNS) >= {"page_title", "review_verdict", "reviewed_at"}


def test_meeting_lookup_ensure_tables_adds_only_missing_columns_2345(monkeypatch):
    calls = []
    import core_lib.db.lock_safe as ls

    monkeypatch.setattr(ls, "ensure_columns", lambda conn, table, cols, **k: calls.append((table, dict(cols))))

    class Cur:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql):
            calls.append(("ddl", None))

    class Conn:
        def cursor(self):
            return Cur()

        def commit(self):
            calls.append(("commit", None))

    store.ensure_tables(Conn())
    assert [c[0] for c in calls] == [
        "ddl", "commit", "bronze.bronze_meeting_lookup_answer", "bronze.bronze_meeting_lookup_meeting",
    ]
