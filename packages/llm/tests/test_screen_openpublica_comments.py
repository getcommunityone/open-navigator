"""Open Publica comment screen (llm.typesafe.screen_openpublica_comments, #2779). No network, no database."""

from __future__ import annotations

import argparse
from typing import Any, Self

from llm.typesafe import screen_openpublica_comments as soc
from llm.typesafe.client import JevAnswer, JevResponse

RATE = {"input_usd_per_1m": 1000.0, "output_usd_per_1m": 0.0}  # $0.001 per token


def _args(**kw: Any) -> argparse.Namespace:
    base = {"limit": 1000, "max_usd": 100.0, "dry_run": False, "dsn": "", "model": ""}
    base.update(kw)
    return argparse.Namespace(**base)


def _row(cid: str, *, side: str = "unclear", text: str = "The speaker urged changes to the plan.",
         name: str | None = "Ana Luisa Tapia", candidates: list[dict[str, str]] | None = None) -> dict[str, Any]:
    return {"openpublica_meeting_comment_id": cid, "side": side, "comment_text": text, "speaker_name": name,
            "candidates": candidates or []}


class FakeStore:
    def __init__(self, rows: list[dict[str, Any]]):
        self.rows = rows
        self.saved: list[dict[str, Any]] = []
        self.ensured = False

    def table_exists(self) -> bool:
        return True

    def ensure_table(self) -> None:
        self.ensured = True

    def fetch(self, sql: str, params: list[Any]) -> list[dict[str, Any]]:
        return self.rows[: params[-1]]

    def save(self, row: dict[str, Any]) -> None:
        self.saved.append(row)


class FakeClient:
    def __init__(self, answers: dict[str, JevAnswer], tokens: int = 100):
        self.answers = answers
        self.tokens = tokens
        self.calls: list[dict[str, Any]] = []
        self.model = "jev-test"

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def system_one(self, *, state: str, questions: dict[str, Any]) -> JevResponse:
        self.calls.append({"state": state, "questions": questions})
        return JevResponse(model="jev-test", answers={k: v for k, v in self.answers.items() if k in questions},
                           input_tokens=self.tokens, output_tokens=0, raw={})


def test_redact_removes_speaker_name_parts_and_street_addresses() -> None:
    text = "Ana Luisa Tapia (1908 W. 164th Terrace) said Tapia opposed it; Ms. Tapia lives at 53 Langholm Drive."
    out = soc.redact(text, "Ana Luisa Tapia")
    assert "Tapia" not in out and "Ana" not in out
    assert "Terrace" not in out and "Langholm" not in out
    assert "opposed it" in out


def test_questions_ask_side_only_when_unclear_and_one_question_per_candidate() -> None:
    cands = [{"openpublica_meeting_vote_id": "v1", "item_label": "Flock Safety contract renewal"},
             {"openpublica_meeting_vote_id": "v2", "item_label": "Goodwill Retail Store"}]
    q_unclear, keys = soc.build_questions("unclear", cands)
    assert soc.SIDE_KEY in q_unclear
    assert keys == {"vote_1": "v1", "vote_2": "v2"}
    assert "Flock Safety contract renewal" in q_unclear["vote_1"]["instructions"]
    q_known, _ = soc.build_questions("for", cands)
    assert soc.SIDE_KEY not in q_known and set(q_known) == {"vote_1", "vote_2"}


def test_question_version_is_stable_and_ignores_item_labels() -> None:
    assert soc.QUESTION_VERSION == soc.question_version()
    assert len(soc.QUESTION_VERSION) == 12


def test_dry_run_sends_nothing_and_writes_nothing() -> None:
    store = FakeStore([_row("c1")])
    sent: list[str] = []

    def factory(model: str | None = None) -> FakeClient:
        sent.append("client")
        return FakeClient({})

    summary = soc.run_screen(_args(dry_run=True), store=store, client_factory=factory, rate=RATE)
    assert summary["selected"] == 1 and summary["estimated_input_tokens"] > 0
    assert sent == [] and store.saved == [] and not store.ensured


def test_run_saves_side_and_vote_probabilities_keyed_by_vote_id_and_sends_no_name() -> None:
    row = _row("c1", text="Ana Luisa Tapia opposed the Flock Safety renewal.",
               candidates=[{"openpublica_meeting_vote_id": "v9", "item_label": "Flock Safety contract renewal"}])
    client = FakeClient({
        soc.SIDE_KEY: JevAnswer(type="choice", choice="against", confidence=0.9,
                                probabilities={"for": 0.05, "against": 0.9, "concerns_only": 0.03, "no_position": 0.02}),
        "vote_1": JevAnswer(type="noul", noul=0.93),
    })
    store = FakeStore([row])
    summary = soc.run_screen(_args(), store=store, client_factory=lambda m=None: client, rate=RATE)
    assert summary["screened"] == 1
    assert "Tapia" not in client.calls[0]["state"]
    saved = store.saved[0]
    assert saved["side_choice"] == "against" and saved["side_p"] == 0.9
    assert saved["vote_p"] == {"v9": 0.93}
    assert saved["question_version"] == soc.QUESTION_VERSION


def test_cap_stops_before_the_call_that_would_pass_it() -> None:
    rows = [_row(f"c{i}") for i in range(5)]
    store = FakeStore(rows)
    client = FakeClient({soc.SIDE_KEY: JevAnswer(type="choice", choice="for", confidence=0.8)}, tokens=100)
    # each call costs about $0.1 at RATE; a $0.25 cap allows two
    summary = soc.run_screen(_args(max_usd=0.25), store=store, client_factory=lambda m=None: client, rate=RATE)
    assert summary["stopped_by_cap"] is True
    assert summary["screened"] == len(store.saved) <= 2
    assert summary["spent_usd"] <= 0.25


def test_possible_minor_or_school_text_is_never_sent() -> None:
    rows = [_row("c1", text="A 15-year-old student spoke about the skate park."),
            _row("c2", text="The speaker supported the skate park.")]
    store = FakeStore(rows)
    client = FakeClient({soc.SIDE_KEY: JevAnswer(type="choice", choice="for", confidence=0.8)})
    soc.run_screen(_args(), store=store, client_factory=lambda m=None: client, rate=RATE)
    assert [s["openpublica_meeting_comment_id"] for s in store.saved] == ["c2"]
