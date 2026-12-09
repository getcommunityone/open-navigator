"""#1951: the v4 screen. Fake Jev client, fake transcripts and DB; no network, no database."""

import argparse
import json

import pytest
from llm.typesafe import proposition_store as store
from llm.typesafe import screen_propositions as sp
from llm.typesafe.client import JevAnswer, JevError, JevResponse
from llm.typesafe.propositions import PROPOSITIONS, question_version

TOPIC = "pickleball"
PROPS = PROPOSITIONS[TOPIC]
LINES = [
    "next item pickleball courts at the park",
    "the pickleball courts would cost money",
    "the council discussed pickleball noise",
    "motion to approve the pickleball courts second all in favor aye motion carries",
    "next item pickleball and a resident said she lives at 14 Elm Street and her son Jake a student at Lincoln Elementary was hurt",
    "the pickleball courts again",
    "motion to approve second all in favor aye motion carries",
]


def segs():
    return [
        {"text": t, "start": i * 5.0, "end": i * 5.0 + 5} for i, t in enumerate(LINES)
    ]


class Cur:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.db.executed.append(sql)
        self.sql = sql

    def fetchone(self):
        if "AS not_government" in self.sql:
            return (1, 2, 3, 4)
        if "to_regclass" in self.sql:
            return (self.db.table_exists or "civicsearch" in self.sql,)
        return (json.dumps({"pickleball": 3}),)

    def fetchall(self):
        if "SELECT video_id FROM" in self.sql:
            return [("v1",)]
        return list(self.db.screened_rows)


class DB:
    def __init__(self, table_exists=True, screened_rows=()):
        self.table_exists = table_exists
        self.screened_rows = list(screened_rows)
        self.executed = []
        self.upserts = []

    def cursor(self):
        return Cur(self)

    def rollback(self):
        pass

    def commit(self):
        pass


def loader(conn, vid):
    return segs(), None


REAL_BUILD = sp.build_plan


def plan_for(db):
    return REAL_BUILD(
        db, {TOPIC: PROPS}, limit=5, loader=loader, decisions_loader=lambda c, v: []
    )


def resp(keys, label="for_only"):
    answers = {
        k: JevAnswer(
            type="choice", choice=label, probabilities={label: 0.9, "unclear": 0.1}
        )
        for k in keys
    }
    return JevResponse(
        model="jev-1.14.0", answers=answers, input_tokens=100, output_tokens=0, raw={}
    )


class FakeClient:
    model = "jev-1.14.0"

    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def system_one(self, *, state, questions):
        self.calls.append(state)
        if self.error:
            raise self.error
        return resp(
            [k for k in questions if "." in k], label="adopted" if False else "for_only"
        )


def test_plan_counts_and_privacy_applied_before_requests():
    plan = plan_for(DB())
    assert (
        plan.meetings == 1
        and plan.requests
        and plan.topics[TOPIC].requests == len(plan.requests)
    )
    sent = " ".join(r.state for r in plan.requests)
    assert "pickleball" in sent
    assert "14 Elm Street" not in sent and "Lincoln Elementary" not in sent
    assert {r.episode.episode_no for r in plan.requests} == {
        1
    }  # episode 2 has a keyword but every chunk was dropped


def test_dry_run_sends_nothing_and_writes_nothing(monkeypatch, capsys):
    db = DB(table_exists=False)
    monkeypatch.setattr("psycopg2.connect", lambda url: db, raising=False)
    monkeypatch.setattr(sp, "build_plan", lambda conn, topics, limit, **_: plan_for(conn))
    monkeypatch.setattr(sp, "jev_rate", lambda: 0.042)
    monkeypatch.setattr("llm.typesafe.screen_transcripts._database_url", lambda u: "x")
    db.set_session = lambda **k: None
    db.close = lambda: None
    monkeypatch.setattr(
        sp, "JevClient", lambda **k: pytest.fail("client built in a dry run")
    )
    monkeypatch.setattr(
        store, "upsert_readings", lambda *a: pytest.fail("write in a dry run")
    )
    monkeypatch.setattr(
        store, "create_table", lambda *a: pytest.fail("DDL in a dry run")
    )
    assert sp.main(["--topic", TOPIC, "--dry-run"]) == 0
    assert "TOTAL" in capsys.readouterr().out
    assert not any(
        s.strip().upper().startswith(("CREATE", "INSERT")) for s in db.executed
    )


def test_missing_table_means_nothing_screened():
    assert sp.already_screened(DB(table_exists=False), ["v1"]) == set()


def test_skip_already_screened():
    full = plan_for(DB())
    eps = {r.episode.episode_no for r in full.requests}
    rows = [("v1", n, p.slug, question_version(p)) for n in eps for p in PROPS]
    again = plan_for(DB(screened_rows=rows))
    assert full.requests and not again.requests


def test_paid_run_needs_max_usd_and_refuses_over_estimate(monkeypatch):
    monkeypatch.setattr(sp, "jev_rate", lambda: 0.042)
    with pytest.raises(SystemExit):
        sp.main(["--topic", TOPIC])
    db = DB()
    db.close = lambda: None
    monkeypatch.setattr("psycopg2.connect", lambda url: db, raising=False)
    monkeypatch.setattr("llm.typesafe.screen_transcripts._database_url", lambda u: "x")
    monkeypatch.setattr(sp, "build_plan", lambda conn, topics, limit, **_: plan_for(db))
    monkeypatch.setattr(
        sp, "JevClient", lambda **k: pytest.fail("client built over budget")
    )
    assert sp.main(["--topic", TOPIC, "--max-usd", "0.0000000001"]) == 2


def test_rows_reach_upsert_in_the_store_shape():
    plan = plan_for(DB())
    got = []
    out = sp.send_plan(
        DB(),
        FakeClient(),
        plan,
        max_usd=10,
        rate=0.042,
        upsert=lambda c, rows: got.extend(rows) or len(rows),
    )
    assert out["rows"] == len(got) > 0
    assert all(set(r) == set(store.COLUMNS) for r in got)
    assert {r["axis"] for r in got} <= set(store.AXES)
    assert {r["proposition_slug"] for r in got} <= {p.slug for p in PROPS}


def test_stops_at_first_402_or_429():
    plan = plan_for(DB())
    for status in (402, 429):
        client = FakeClient(error=JevError("no credit", status_code=status))
        out = sp.send_plan(
            DB(),
            client,
            plan,
            max_usd=10,
            rate=0.042,
            upsert=lambda c, r: pytest.fail("wrote"),
        )
        assert str(status) in out["stopped"] and len(client.calls) == 1


def test_args_defaults():
    ns = sp.build_parser().parse_args(["--topic", "a,b", "--dry-run"])
    assert isinstance(ns, argparse.Namespace) and ns.dry_run and ns.max_usd is None


def test_preview_shows_exactly_what_a_request_would_send():
    """--show: the passage after the privacy pre-screen, the propositions and the questions, nothing else."""
    plan = plan_for(DB())
    previews = sp.request_previews(plan, 2)
    assert 1 <= len(previews) <= 2
    p = previews[0]
    assert set(p) >= {"video_id", "episode_no", "chunk_no", "item_name", "propositions", "passage_sent", "questions", "est_tokens"}
    assert p["passage_sent"] == plan.requests[0].state
    assert "14 Elm Street" not in p["passage_sent"]
    assert p["propositions"] == [x.slug for x in plan.requests[0].props]
    assert p["questions"] == plan.requests[0].questions


def test_show_flag_parses():
    ns = sp.build_parser().parse_args(["--topic", "a", "--dry-run", "--show", "3", "--show-file", "x.json"])
    assert ns.show == 3 and ns.show_file == "x.json"


def test_localview_and_government_channels_are_read_and_skips_are_reported_by_reason():
    """2026-12-05: LocalView rows read unless junk; other rows need a government channel; undecided is its own count."""
    assert "e.datasource = 'localview' AND c.is_junk IS NOT TRUE" in sp.MEETINGS_SQL
    assert "c.is_government IS TRUE AND c.is_junk IS NOT TRUE" in sp.MEETINGS_SQL
    plan = plan_for(DB())
    assert plan.topics[TOPIC].skipped == {"junk": 1, "no_channel": 2, "undecided": 3, "not_government": 4}
    assert "1 / 2 / 3 / 4" in sp.format_plan(plan, 0.042)
