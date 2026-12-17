"""The paid prompt and word patterns for six more launch topics (#4133). No network, no database."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from types import SimpleNamespace

import pytest
from llm.claude import openpublica_question_side as qs

SIX = ["data-centers", "homelessness-and-shelters", "traffic-safety", "jobs-and-workforce", "short-term-rentals", "license-plate-readers"]


def picked(topic: str, text: str) -> bool:
    # The patterns are Postgres regular expressions; \m and \M are word edges, \b in Python.
    pattern = qs.COMMENT_PATTERNS[topic].replace(r"\m", r"\b").replace(r"\M", r"\b")
    return bool(re.search(pattern, text, re.IGNORECASE))


@pytest.mark.parametrize(
    ("topic", "text", "hit"),
    [
        ("homelessness-and-shelters", "Urged funding for homeless services this winter.", True),
        ("homelessness-and-shelters", "Opposed the emergency shelter on Fifth Street.", True),
        ("homelessness-and-shelters", "Asked the city to clear the encampment by the river.", True),
        ("homelessness-and-shelters", "Said the animal shelter refused 42 cats.", False),
        ("homelessness-and-shelters", "Asked for a bus shelter on Main Street.", False),
        ("traffic-safety", "Asked for speed humps on Elm Street.", True),
        ("traffic-safety", "Opposed the protected bike lanes downtown.", True),
        ("traffic-safety", "Asked for stoplights at the school entrance.", True),
        ("traffic-safety", "Asked the city to speed up the permit.", False),
        ("jobs-and-workforce", "Opposed the tax abatement for the developer.", True),
        ("jobs-and-workforce", "Spoke against the TIF district.", True),
        ("jobs-and-workforce", "Asked for prevailing wage on the library job.", True),
        ("jobs-and-workforce", "Called the nuisance abatement program illegal.", False),
        ("jobs-and-workforce", "Asked for more workforce housing.", False),
        ("short-term-rentals", "Supported a cap on STRs.", True),
        ("short-term-rentals", "Complained about the Airbnb next door.", True),
        ("short-term-rentals", "Asked about long-term rentals on the strip.", False),
        ("license-plate-readers", "Asked the council to end the Flock contract.", True),
        ("license-plate-readers", "Asked how many ALPRs the police have.", True),
        ("license-plate-readers", "Said birds flocked to the pond.", False),
    ],
)
def test_the_patterns_pick_the_right_comments(topic, text, hit):
    assert picked(topic, text) is hit


@pytest.mark.parametrize("topic", SIX)
def test_every_question_of_a_topic_is_explained_in_its_prompt(topic):
    questions = qs.topic_questions(topic)
    notes = qs.TOPIC_NOTES[topic]
    for q in questions:
        assert q.slug.split(".", 1)[1] in notes or "Every question" in notes
    system = qs.system_for(topic, questions)
    assert notes in system and all(q.verb in system for q in questions)
    assert "pickleball" not in system


def test_entertainments_prompt_and_stored_answers_stay_as_they_were():
    questions = qs.topic_questions("entertainment")
    assert qs.prompt_version("entertainment") == "op-question-side-v2"
    assert qs.system_for("entertainment", questions) == qs.build_system(questions)


@pytest.mark.parametrize("topic", SIX)
def test_the_six_topics_have_their_own_version(topic):
    questions = qs.topic_questions(topic)
    assert qs.prompt_version(topic) == "op-question-side-v4"
    _, params = qs.select_sql(topic, questions, date(2026, 1, 1), 5, table_exists=True)
    assert "op-question-side-v4" in params and "op-question-side-v2" not in params


def answer(topic: str, slug: str, side: str, evidence: str) -> dict:
    return {"speaker_kind": "resident", "answers": [
        {"question": q.slug, "side": side if q.slug == slug else "none", "evidence": evidence if q.slug == slug else None}
        for q in qs.topic_questions(topic)
    ]}


@pytest.mark.parametrize(
    ("topic", "slug", "text", "side"),
    [
        ("license-plate-readers", "license-plate-readers.q-cameras", "Supported the ban on Flock cameras in the city.", "none"),
        ("license-plate-readers", "license-plate-readers.q-cameras", "Opposed the ban and wants the Flock cameras kept.", "for"),
        ("license-plate-readers", "license-plate-readers.q-cameras", "Wants the Flock cameras kept, with limits on sharing.", "for"),
        ("license-plate-readers", "license-plate-readers.p2-limits", "Supported a pause until limits on Flock data are adopted.", "for"),
        ("jobs-and-workforce", "jobs-and-workforce.q-project-site", "Supported the moratorium on new warehouses in town.", "none"),
        ("short-term-rentals", "short-term-rentals.q-restrict", "Supported a ban on short-term rentals near homes.", "for"),
        ("homelessness-and-shelters", "homelessness-and-shelters.q-enforcement", "Supported the ban on camping in the park.", "for"),
    ],
)
def test_a_yes_on_a_ban_is_for_only_where_the_question_is_the_ban(topic, slug, text, side):
    rows, _ = qs.check_answer(answer(topic, slug, "for", text), text, qs.topic_questions(topic))
    assert next(r["side"] for r in rows if r["proposition_slug"] == slug) == side


def test_a_paid_run_sends_the_topics_own_prompt_and_stores_its_version(monkeypatch):
    monkeypatch.setattr("llm.usage.calls.record_llm_call", lambda **_: None)
    text = "Supported a cap on STRs in the village."
    sent, saved = [], []
    store = SimpleNamespace(
        table_exists=lambda: False, ensure_table=lambda: None, save=saved.extend,
        fetch=lambda *_: [{"openpublica_meeting_comment_id": "c0", "comment_text": text, "speaker_name": None}],
    )

    def call(model, system, comment):
        sent.append(system)
        data = answer("short-term-rentals", "short-term-rentals.q-restrict", "for", text)
        return SimpleNamespace(text=json.dumps(data), input_tokens=900, output_tokens=120)

    args = argparse.Namespace(topic="short-term-rentals", since=date(2026, 1, 1), limit=5, max_usd=1.0, model=qs.DEFAULT_MODEL, dry_run=False)
    qs.run(args, store=store, call=call, check_budget=lambda **_: SimpleNamespace(allowed=True, reason=""))
    assert "RESTRICTING short-term rentals" in sent[0]
    assert {r["prompt_version"] for r in saved} == {"op-question-side-v4"}
