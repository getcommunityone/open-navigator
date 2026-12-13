"""Meeting lookup (#3422): parser, matcher, prompt, queue shape and the threaded submit, all on fixtures and fakes."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from ingestion.meeting_lookup import assistant, matcher, pairs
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
        "Top 5" in p
        and "Alabama" in p
        and "place | body | date (YYYY-MM-DD) | link" in p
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
