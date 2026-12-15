"""#3043: no Jev screen asks whether or how the public spoke, and no stored question version moves.

Jev reads captions with no speaker names, so it can't tell a resident from an official (Athens, AL: "did not speak"
at 0.80-0.95 while nine residents took sides). Who spoke and which side they took come from the full-meeting
Gemini + Claude pass (#3042) instead.
"""

from __future__ import annotations

import hashlib
import json

from llm.openpublica import jev_screen as op
from llm.typesafe import propositions as P
from llm.typesafe import screen_propositions as sp
from llm.typesafe import screen_transcripts as st
from llm.typesafe import topic_lean as tl
from llm.typesafe import validate_propositions as vp
from llm.typesafe.client import JevResponse
from llm.typesafe.episodes import Episode

PUBLIC_KEYS = ("public_presence", "public_balance", "dc_public_lean", "public_lean")

# Pinned on origin/main before #3043 (sha256 of every proposition's question_version, 178 propositions), and the
# data-center screen's QUESTION_VERSION. If either moves, the next run re-reads and pays for every meeting already
# screened, and staging hides the new readings until they outnumber the old.
PROPOSITION_VERSIONS_SHA = "574adf88137f8da1"
DC_SCREEN_VERSION = "9ca6a89fe6e4"
OPEN_PUBLICA_SCREEN_VERSION = "9f8ac73bdf64"
TOPIC_LEAN_VERSIONS_SHA = "8c1d39ad87766d4a"  # every topic is also pinned one by one in test_topic_lean.py
# Propositions added after the pin, each with its own version: they have no stored readings to protect (#2102).
ADDED_SINCE_PIN = {"homelessness-and-shelters.p6-relocate-out": "6b56a72ba0b0"}


def _no_public(keys) -> None:
    sent = [k for k in keys if k.rsplit(".", 1)[-1] in PUBLIC_KEYS]
    assert not sent, sent


def _all_props():
    return [p for props in P.PROPOSITIONS.values() for p in props]


def test_proposition_screen_sends_no_public_question() -> None:
    props = _all_props()[:3]
    questions, _ = P.questions_for(props, balance=True, full=True, public=False)
    _no_public(questions)
    assert {f"{n}.{axis}" for n in (1, 2, 3) for axis in ("officials", "outcome")} <= set(questions)
    assert "items" in questions


def test_proposition_wording_of_other_questions_is_unchanged() -> None:
    props = _all_props()[:2]
    full, _ = P.questions_for(props, balance=True, full=True)
    sent, _ = P.questions_for(props, balance=False, full=True, public=False)
    assert sent == {k: v for k, v in full.items() if k.rsplit(".", 1)[-1] not in PUBLIC_KEYS}


def test_episode_requests_carry_no_public_question() -> None:
    prop = _all_props()[0]
    text = "Item 4. Public comment. The council voted 4-0."
    ep = Episode(
        video_id="vid",
        episode_no=1,
        start_s=0.0,
        end_s=60.0,
        text=text,
        chunks=(text,),
        turns=(text,),
        turns_separable=True,  # the case that used to add public_balance too
        item_name=None,
        decision_id=None,
        has_vote=True,
        is_public_hearing=False,
        has_public_comment_cue=True,
        keyword_hit=True,
        coverage_ok=True,
        truncated=False,
        dropped_chunks=0,
    )
    reqs = sp.episode_requests("vid", ep, [prop])
    assert reqs
    for r in reqs:
        _no_public(r.questions)


def test_proposition_versions_do_not_move() -> None:
    vers = {p.slug: P.question_version(p) for p in sorted(_all_props(), key=lambda p: p.slug)}
    added = {slug: vers.pop(slug) for slug in ADDED_SINCE_PIN}
    assert len(vers) == 178
    got = hashlib.sha256(json.dumps(vers, sort_keys=True).encode()).hexdigest()[:16]
    assert got == PROPOSITION_VERSIONS_SHA
    assert added == ADDED_SINCE_PIN


def test_data_center_screen_sends_no_public_lean_and_keeps_its_version() -> None:
    assert "dc_public_lean" in st.QUESTIONS  # still hashed into the version
    _no_public(st.ASKED)
    assert set(st.QUESTIONS) - set(st.ASKED) == {"dc_public_lean"}
    assert st.QUESTION_VERSION == DC_SCREEN_VERSION


def test_open_publica_screen_sends_no_public_lean() -> None:
    _no_public(op.questions_for("City Council Meeting", "City Council", "Tuscaloosa, AL"))


class _AnswersWhatIsAsked:
    model = "jev-test"

    def __init__(self) -> None:
        self.sent: list[dict] = []

    def system_one(self, *, state, questions):
        self.sent.append(dict(questions))
        answers = {
            k: {"type": "choice", "label": next(iter(q["criteria"])), "probabilities": {next(iter(q["criteria"])): 1.0}}
            for k, q in questions.items()
            if q.get("type") == "choice"
        }
        return JevResponse.from_json({"model": "jev-test", "answers": answers, "usage": {"input_tokens": 10}})


def test_topic_lean_sends_no_public_lean_and_stores_it_empty() -> None:
    client = _AnswersWhatIsAsked()
    topic = tl.TOPICS["pickleball"]
    result = tl.screen_topic_transcript(
        client,
        "vid1",
        ["Item 4 pickleball courts at Elm Park.", "Residents on noise."],
        topic,
        pattern=tl.keyword_pattern(["pickleball"]),
        chunk_chars=40,
        max_chunks=4,
    )
    assert client.sent and all("public_lean" not in q for q in client.sent)
    assert {"official_lean", "outcome"} <= set(client.sent[0])
    row = result.row()
    assert row["public_lean"] is None and row["public_lean_probabilities"] is None
    assert row["question_version"] == tl.question_version(topic)


def test_open_publica_and_topic_lean_versions_do_not_move() -> None:
    assert op.QUESTION_VERSION == OPEN_PUBLICA_SCREEN_VERSION
    vers = {slug: tl.question_version(t) for slug, t in sorted(tl.TOPICS.items())}
    assert hashlib.sha256(json.dumps(vers).encode()).hexdigest()[:16] == TOPIC_LEAN_VERSIONS_SHA


def test_data_center_screen_call_sends_no_public_lean_and_stores_it_empty() -> None:
    client = _AnswersWhatIsAsked()
    result = st.screen_transcript(client, "vid1", ["Item 4. A data center rezoning.", "The council voted 4-0."])
    assert client.sent and all("dc_public_lean" not in q for q in client.sent)
    assert {"dc_outcome", "dc_official_lean"} <= set(client.sent[0])
    row = result.row()
    assert row["dc_public_lean"] is None and row["dc_public_lean_probabilities"] is None
    assert row["question_version"] == DC_SCREEN_VERSION


def test_validation_harness_does_not_send_or_price_public_axes(monkeypatch, tmp_path) -> None:
    """The paid fixture harness (validate_propositions) leaves out the retired axes before estimating and sending."""
    sent: list[str] = []

    def fake_run_live(ff, *, model=None):
        sent.extend(i.axis for i in ff.items)
        return {v: {} for v in vp.VARIANTS}, 0, "jev-test"

    monkeypatch.setattr(vp, "run_live", fake_run_live)
    files = vp.load_topic("pickleball")
    assert any(i.axis == "public_presence" for i in files.items)  # the fixtures still hold them
    assert vp.main(["--topic", "pickleball", "--max-usd", "100", "--out-dir", str(tmp_path)]) == 0
    assert sent and not set(sent) & vp.RETIRED_AXES
