"""Open Publica comments read for their side on data centers, not on the agenda item (#4040). No network, no database."""

from __future__ import annotations

import re

import pytest
from llm.claude import openpublica_question_side as qs

QUESTIONS = qs.topic_questions("data-centers")
SLUGS = [q.slug for q in QUESTIONS]


def reply(side: str, evidence: str | None, kind: str = "resident") -> dict:
    return {"speaker_kind": kind, "answers": [{"question": s, "side": side, "evidence": evidence} for s in SLUGS]}


def test_data_centers_is_a_question_side_topic():
    assert SLUGS and all(s.startswith("data-centers.") for s in SLUGS)
    assert "data-centers" in qs.COMMENT_PATTERNS
    # Its paid prompt (#4133) says a yes on a ban is against data centers.
    assert "data-centers" in qs.PROMPTED_TOPICS
    assert 'Backing a ban, a moratorium, a pause' in qs.system_for("data-centers", QUESTIONS)


@pytest.mark.parametrize(
    ("text", "hit"),
    [
        ("Spoke against the proposed data center on Route 9.", True),
        ("Asked about the datacenter's water use.", True),
        ("Opposed the hyperscale campus.", True),
        ("Urged the county to keep the data-centre rules.", True),
        ("Asked for more money for the senior center.", False),
        ("Asked about the data on center lane crashes.", False),
    ],
)
def test_the_comment_pattern_finds_comments_that_name_a_data_center(text, hit):
    # The pattern is a Postgres regular expression; \m and \M are word edges, \b in Python.
    pattern = qs.COMMENT_PATTERNS["data-centers"].replace(r"\m", r"\b").replace(r"\M", r"\b")
    assert bool(re.search(pattern, text, re.IGNORECASE)) is hit


@pytest.mark.parametrize(
    "text",
    [
        "Urged a yes vote on the measure to ban data centers in the county.",
        "Supported the moratorium on new data centers until the water study is done.",
        "Asked the board to pause data center approvals for a year.",
        "Spoke in favor of limits on data center noise and larger setbacks.",
        "Wants the township to prohibit data centers near homes.",
    ],
)
def test_a_yes_on_a_ban_pause_or_limit_never_counts_as_for(text):
    rows, dropped = qs.check_answer(reply("for", text), text, QUESTIONS)
    assert {r["side"] for r in rows} == {"none"}
    assert all(r["evidence"] is None for r in rows)
    assert all("ban, pause or limit" in d for d in dropped)


def test_backing_a_ban_is_kept_as_against():
    text = "Supported the moratorium on new data centers until the water study is done."
    rows, dropped = qs.check_answer(reply("against", text), text, QUESTIONS)
    assert {r["side"] for r in rows} == {"against"} and not dropped


@pytest.mark.parametrize(
    "text",
    [
        "Spoke in favor of the data center project and the jobs it brings.",
        "Asked the board to oppose the moratorium and welcome the data center.",
        "Urged the council to lift the ban on data centers in the industrial park.",
        "Said they don't want a ban on data centers; the county needs the tax base.",
    ],
)
def test_real_supporters_keep_their_side(text):
    rows, dropped = qs.check_answer(reply("for", text), text, QUESTIONS)
    assert {r["side"] for r in rows} == {"for"} and not dropped


def test_the_guard_is_only_for_data_centers():
    # On another topic "limits" can be what "for" means, so the guard leaves it alone.
    other = qs.topic_questions("entertainment")
    text = "Supported limits on stadium parking so the new ballpark gets built."
    data = {"speaker_kind": "resident", "answers": [{"question": q.slug, "side": "for", "evidence": text} for q in other]}
    rows, dropped = qs.check_answer(data, text, other)
    assert {r["side"] for r in rows} == {"for"} and not dropped
