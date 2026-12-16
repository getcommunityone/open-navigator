"""Open Publica comments read against a topic's own questions (#3933). No network, no database."""

from __future__ import annotations

import argparse
import json
from datetime import date
from types import SimpleNamespace

import pytest
from llm.claude import openpublica_question_side as qs

QUESTIONS = qs.topic_questions("entertainment")
SPORTS, PICKLEBALL, EVENTS = (q.slug for q in QUESTIONS)
TEXT = "Asked the city to turn the pickleball courts at the park back into tennis courts."


def reply(kind="resident", **sides):
    answers = [
        {"question": q.slug, "side": sides.get(q.slug, ("none", None))[0], "evidence": sides.get(q.slug, ("none", None))[1]}
        for q in QUESTIONS
    ]
    return {"speaker_kind": kind, "answers": answers}


AGAINST = {PICKLEBALL: ("against", "pickleball courts at the park back into tennis courts")}


class Store:
    def __init__(self, texts, exists=False):
        self.rows = [
            {"openpublica_meeting_comment_id": f"c{i}", "comment_text": t, "speaker_name": "Jane Example"}
            for i, t in enumerate(texts)
        ]
        self.exists, self.made, self.saved = exists, False, []

    def table_exists(self):
        return self.exists

    def ensure_table(self):
        self.made = True

    def fetch(self, sql, params):
        self.sql, self.params = sql, params
        return self.rows

    def save(self, rows):
        self.saved += rows


def args(**kw):
    base = {"topic": "entertainment", "since": date(2026, 1, 1), "limit": 100, "max_usd": 1.0,
            "model": qs.DEFAULT_MODEL, "dry_run": False, "export": None, "answers": None}
    return argparse.Namespace(**{**base, **kw})


def allow(**_):
    return SimpleNamespace(allowed=True, reason="within budget")


def answering(data, sent=None):
    def call(model, system, text):
        if sent is not None:
            sent.append(text)
        return SimpleNamespace(text=json.dumps(data), input_tokens=900, output_tokens=120)

    return call


@pytest.fixture(autouse=True)
def usage_log(monkeypatch):
    rows = []
    monkeypatch.setattr("llm.usage.calls.record_llm_call", lambda **kw: rows.append(kw))
    return rows


def test_a_side_is_kept_with_the_comments_own_words():
    rows, dropped = qs.check_answer(reply(**AGAINST), TEXT, QUESTIONS)
    assert [(r["proposition_slug"], r["side"]) for r in rows] == [(SPORTS, "none"), (PICKLEBALL, "against"), (EVENTS, "none")]
    assert rows[1]["evidence"] in TEXT
    assert dropped == []


def test_made_up_evidence_drops_the_side():
    rows, dropped = qs.check_answer(reply(**{PICKLEBALL: ("against", "pickleball is far too loud for us")}), TEXT, QUESTIONS)
    assert (rows[1]["side"], rows[1]["evidence"]) == ("none", None)
    assert len(dropped) == 1


@pytest.mark.parametrize("kind", ["official_or_staff", "applicant", "unclear"])
def test_only_a_resident_gets_a_side(kind):
    rows, dropped = qs.check_answer(reply(kind, **AGAINST), TEXT, QUESTIONS)
    assert {r["side"] for r in rows} == {"none"}
    assert len(dropped) == 1


@pytest.mark.parametrize(
    "bad",
    [
        {**reply(), "speaker_kind": "mayor"},
        {**reply(), "answers": reply()["answers"][:2]},
        {**reply(), "answers": [*reply()["answers"][:2], reply()["answers"][0]]},
        {**reply(), "answers": "none"},
        reply(**{PICKLEBALL: ("support", None)}),
    ],
)
def test_an_answer_that_breaks_the_format_is_not_kept(bad):
    with pytest.raises(ValueError):
        qs.check_answer(bad, TEXT, QUESTIONS)


def test_names_and_addresses_are_replaced_and_possible_minors_never_sent():
    sent = []
    store = Store(["Jane Example of 12 Oak Street opposed the arena.", "A 9th grade student asked for a stadium."])
    qs.run(args(), store=store, call=answering(reply(), sent), check_budget=allow)
    assert len(sent) == 1
    assert "Jane" not in sent[0] and "Oak Street" not in sent[0]


def test_one_row_per_question_is_saved_and_the_call_is_logged(usage_log):
    store = Store([TEXT])
    out = qs.run(args(), store=store, call=answering(reply(**AGAINST)), check_budget=allow)
    assert [r["proposition_slug"] for r in store.saved] == [SPORTS, PICKLEBALL, EVENTS]
    assert {r["prompt_version"] for r in store.saved} == {qs.PROMPT_VERSION}
    assert out["answered"] == 1 and out["spent_usd"] > 0
    assert [(r["stage"], r["is_ok"]) for r in usage_log] == [(qs.STAGE, True)]


def test_over_budget_sends_nothing_and_writes_nothing():
    sent = []
    store = Store([TEXT])
    seen = {}

    def refuse(**kw):
        seen.update(kw)
        return SimpleNamespace(allowed=False, reason="skipped: monthly claude-haiku-5-5 budget $45.00 reached")

    out = qs.run(args(), store=store, call=answering(reply(), sent), check_budget=refuse)
    assert (sent, store.made, store.saved) == ([], False, [])
    assert "reached" in out["stopped"]
    assert seen["stage"] == qs.STAGE and seen["estimate_usd"] > 0


def test_the_cap_holds_the_worst_case():
    sent = []
    one = qs.usd(qs.DEFAULT_MODEL, qs.input_tokens(qs.build_system(QUESTIONS), TEXT), qs.MAX_OUTPUT_TOKENS)
    out = qs.run(args(max_usd=one * 8.5), store=Store([TEXT] * 40), call=answering(reply(), sent), check_budget=allow)
    assert 0 < len(sent) < 40
    assert out["spent_usd"] <= one * 8.5
    assert "--max-usd" in out["stopped"]


def test_a_dry_run_sends_nothing():
    sent = []
    store = Store([TEXT])
    out = qs.run(args(dry_run=True), store=store, call=answering(reply(), sent))
    assert (sent, store.made, out["comments"]) == ([], False, 1)
    assert 0 < out["expected_usd"] < out["worst_usd"]


def test_failed_calls_are_logged_and_stop_the_run(usage_log):
    def broken(*_):
        raise ConnectionError("down")

    store = Store([TEXT] * 40)
    out = qs.run(args(), store=store, call=broken, check_budget=allow)
    assert out["failed"] == qs.MAX_FAILURES_IN_A_ROW
    assert store.saved == [] and "in a row" in out["stopped"]
    assert all(not r["is_ok"] for r in usage_log)


def test_a_comment_already_answered_is_not_selected_again():
    first, p1 = qs.select_sql("entertainment", QUESTIONS, date(2026, 1, 1), 5, table_exists=False)
    again, p2 = qs.select_sql("entertainment", QUESTIONS, date(2026, 1, 1), 5, table_exists=True)
    assert qs.TABLE not in first and qs.TABLE in again
    assert first.count("%s") == len(p1) and again.count("%s") == len(p2)
    assert qs.PROMPT_VERSION in p2


# #4029: the same comments read outside a paid run, in an agent session.

HEALTH = [q.slug for q in qs.topic_questions("access-to-health-care")]
FLUORIDE = "water-fluoridation.p1-fluoridate"
HEALTH_TEXT = "Jane Example asked the council to stop adding fluoride to the city water."


def health_answer(cid="c0", side="against", evidence="stop adding fluoride to the city water"):
    sided = {"question": FLUORIDE, "side": side, "evidence": evidence}
    rest = [{"question": s, "side": "none", "evidence": None} for s in HEALTH if s != FLUORIDE]
    return {"id": cid, "speaker_kind": "resident", "answers": [sided, *rest]}


def test_the_export_is_redacted_and_stores_nothing(tmp_path):
    out = tmp_path / "comments.jsonl"
    store = Store([HEALTH_TEXT, "A 9th grade student spoke about fluoride."])
    assert qs.export(args(topic="access-to-health-care", export=str(out)), store=store)["comments"] == 1
    line = json.loads(out.read_text())
    assert line["id"] == "c0" and "Jane" not in line["text"] and "fluoride" in line["text"]
    assert (store.made, store.saved) == (False, [])


def test_session_answers_get_the_same_checks_and_say_who_read_them(tmp_path):
    f = tmp_path / "answers.jsonl"
    f.write_text("\n".join(json.dumps(a) for a in [health_answer("c0"), health_answer("c1", evidence="made up words here"), health_answer("gone")]))
    store = Store([HEALTH_TEXT, HEALTH_TEXT, HEALTH_TEXT])
    out = qs.load_answers(args(topic="access-to-health-care", answers=str(f), model="an agent session"), store=store)
    sides = {(r["openpublica_meeting_comment_id"], r["side"]) for r in store.saved if r["proposition_slug"] == FLUORIDE}
    assert sides == {("c0", "against"), ("c1", "none")}
    assert {(r["prompt_version"], r["model"]) for r in store.saved} == {(qs.SESSION_VERSION, "an agent session")}
    assert (out["answered"], out["dropped_sides"], out["unknown"], out["unanswered"]) == (2, 1, 1, 1)


def test_a_comment_answered_twice_is_refused(tmp_path):
    f = tmp_path / "answers.jsonl"
    f.write_text("\n".join(json.dumps(health_answer()) for _ in range(2)))
    with pytest.raises(SystemExit, match="twice"):
        qs.load_answers(args(topic="access-to-health-care", answers=str(f)), store=Store([HEALTH_TEXT]))


def test_a_topic_the_paid_prompt_was_not_written_for_is_never_sent():
    sent = []
    with pytest.raises(SystemExit, match="--export"):
        qs.run(args(topic="access-to-health-care"), store=Store([HEALTH_TEXT]), call=answering(reply(), sent), check_budget=allow)
    assert sent == []


def test_answers_need_to_say_who_read_them():
    with pytest.raises(SystemExit):
        qs.main(["--topic", "access-to-health-care", "--answers", "x.jsonl"])
