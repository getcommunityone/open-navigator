"""Headline screen (llm.typesafe.screen_news_headlines, #1803). No network, no database."""

from __future__ import annotations

import argparse
import hashlib
import json
from typing import Any, Self

import pytest
from llm.typesafe import screen_news_headlines as snh
from llm.typesafe.client import JevAnswer, JevResponse

RATE = {"input_usd_per_1m": 1000.0, "output_usd_per_1m": 0.0}  # $0.001 per token: easy arithmetic


def _args(**kw: Any) -> argparse.Namespace:
    base = {
        "limit": 2000, "max_usd": 100.0, "dry_run": False, "apply_new_wording": False, "yes": False,
        "gold": False, "dsn": "", "model": "",
    }
    base.update(kw)
    return argparse.Namespace(**base)


class FakeStore:
    """Holds stories and stored answers; honours the selection the SQL describes."""

    def __init__(self, stories: dict[str, tuple[str | None, str | None]], stored: dict[str, str] | None = None):
        self.stories = stories
        self.stored = dict(stored or {})  # news_item_id -> question_version
        self.saved: list[dict[str, Any]] = []
        self.ensured = False

    def table_exists(self) -> bool:
        return True

    def ensure_table(self) -> None:
        self.ensured = True

    def fetch(self, sql: str, params: list[Any]) -> list[dict[str, Any]]:
        if "ANY" in sql:  # gold lookup by id
            ids = params[0]
            return [{"news_item_id": i, "title": self.stories[i][0], "publisher": self.stories[i][1]}
                    for i in ids if i in self.stories]
        out = []
        for i, (title, pub) in self.stories.items():
            if not (title or "").strip():
                continue
            if "question_version <>" in sql:
                if i not in self.stored or self.stored[i] == params[0]:
                    continue
            elif "NOT EXISTS" in sql and i in self.stored:
                continue
            out.append({"news_item_id": i, "title": title, "publisher": pub})
        return out[: params[-1]]

    def save(self, row: dict[str, Any]) -> None:
        self.saved.append(row)
        self.stored[row["news_item_id"]] = row["question_version"]


class FakeClient:
    calls = 0

    def __init__(self, p: float = 0.9, tokens: int | None = 10, model: str = "jev-1.14.0") -> None:
        self.p, self.tokens, self.model = p, tokens, model
        self.seen: list[str] = []

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def system_one(self, *, state: str, questions: dict[str, Any]) -> JevResponse:
        self.seen.append(state)
        return JevResponse(
            model=self.model,
            answers={snh.QUESTION_KEY: JevAnswer(type="noul", noul=self.p)},
            input_tokens=self.tokens, output_tokens=1, raw={},
        )


def _run(store: FakeStore, client: FakeClient | None, **kw: Any) -> dict[str, Any]:
    made: list[FakeClient] = []

    def factory(model: str | None = None) -> FakeClient:
        c = client or FakeClient()
        made.append(c)
        return c

    out = snh.run_screen(_args(**kw), store=store, client_factory=factory, rate=RATE)
    out["clients_made"] = len(made)
    return out


STORIES = {
    "a": ("City council delays vote on zoning change", "Daily Post"),
    "b": ("Man arrested after downtown crash", "Daily Post"),
    "c": (None, "Daily Post"),
}


def test_build_state_holds_headline_and_outlet_only() -> None:
    state = snh.build_state("  Council votes on budget ", " The Gazette ")
    assert "Council votes on budget" in state and "The Gazette" in state
    assert "http" not in state
    assert snh.build_state("Headline", None) == "Headline"
    assert snh.build_state("", "The Gazette") == ""


def test_question_version_changes_with_wording(monkeypatch: pytest.MonkeyPatch) -> None:
    before = snh.QUESTION_VERSION
    reworded = {snh.QUESTION_KEY: {**snh.QUESTIONS[snh.QUESTION_KEY], "instructions": "other"}}
    assert snh.question_version(reworded) != before
    assert snh.question_version(snh.QUESTIONS) == before
    assert before == hashlib.sha256(json.dumps(snh.QUESTIONS, sort_keys=True).encode()).hexdigest()[:12]


def test_default_selection_excludes_any_stored_version() -> None:
    sql, params = snh.select_sql(apply_new_wording=False, limit=5)
    assert "NOT EXISTS" in sql and "question_version" not in sql
    assert snh.QUESTION_VERSION not in params and params[-1] == 5
    assert "NULLIF(TRIM(n.title)" in sql


def test_apply_new_wording_selects_only_different_version() -> None:
    sql, params = snh.select_sql(apply_new_wording=True, limit=5)
    assert "s.question_version <> %s" in sql
    assert params == [snh.QUESTION_VERSION, 5]


def test_second_run_makes_no_call() -> None:
    store = FakeStore(STORIES)
    first = _run(store, FakeClient())
    assert first["screened"] == 2 and store.ensured
    second_client = FakeClient()
    second = _run(store, second_client)
    assert second["screened"] == 0 and second_client.seen == [] and second["clients_made"] == 0


def test_older_wording_is_not_rescreened_by_default() -> None:
    store = FakeStore(STORIES, stored={"a": "oldversion00"})
    client = FakeClient()
    _run(store, client)
    assert len(client.seen) == 1 and "arrested" in client.seen[0]


def test_apply_new_wording_without_yes_sends_nothing() -> None:
    store = FakeStore(STORIES, stored={"a": "oldversion00", "b": snh.QUESTION_VERSION})
    client = FakeClient()
    out = _run(store, client, apply_new_wording=True)
    assert client.seen == [] and out["clients_made"] == 0 and store.saved == []
    assert out["selected"] == 1 and out["estimated_cost_usd"] > 0


def test_apply_new_wording_with_yes_sends_only_differing() -> None:
    store = FakeStore(STORIES, stored={"a": "oldversion00", "b": snh.QUESTION_VERSION})
    client = FakeClient()
    out = _run(store, client, apply_new_wording=True, yes=True)
    assert len(client.seen) == 1 and "zoning" in client.seen[0]
    assert out["screened"] == 1 and store.stored["a"] == snh.QUESTION_VERSION


def test_max_usd_stops_before_the_call_that_would_pass_the_cap() -> None:
    stories = {str(i): (f"Council headline {i} " * 2, "Post") for i in range(5)}
    store = FakeStore(stories)
    per_call = snh.estimate_tokens(snh.build_state(*stories["0"]))
    client = FakeClient(tokens=per_call)
    out = _run(store, client, max_usd=per_call * 0.001 * 2.5)  # room for two calls, not three
    assert len(client.seen) == 2 and out["screened"] == 2 and out["left"] == 3 and out["stopped_by_cap"]


def test_response_without_token_count_is_costed_from_text_length() -> None:
    store = FakeStore({"a": STORIES["a"]})
    out = _run(store, FakeClient(tokens=None))
    assert out["input_tokens"] == snh.estimate_tokens(snh.build_state(*STORIES["a"]))


def test_dry_run_builds_no_client_and_writes_nothing() -> None:
    store = FakeStore(STORIES)
    out = _run(store, None, dry_run=True)
    assert out["clients_made"] == 0 and store.saved == [] and not store.ensured
    assert out["selected"] == 2 and out["estimated_input_tokens"] > 0


def test_row_carries_probability_and_model() -> None:
    store = FakeStore({"a": STORIES["a"]})
    _run(store, FakeClient(p=0.77, model="jev-1.14.0"))
    row = store.saved[0]
    assert row["is_local_government_action_p"] == 0.77 and row["model"] == "jev-1.14.0"
    assert row["question_version"] == snh.QUESTION_VERSION


def test_agreement_small_case() -> None:
    labels = {"a": True, "b": True, "c": False, "d": False, "e": True}
    results = {"a": 0.9, "b": 0.2, "c": 0.7, "d": 0.1, "e": 0.5}
    out = snh.agreement(labels, results)
    assert out == {"n": 5, "accuracy": 0.6, "false_yes": 1, "false_no": 1}
    assert snh.agreement(labels, results, threshold=0.6)["false_no"] == 2
    assert snh.agreement({}, {})["n"] == 0


def test_verdict_text() -> None:
    assert snh.PASS_ACCURACY == 0.85
    assert snh.gold_verdict({"n": 20, "accuracy": 0.85}).startswith("PASS")
    assert snh.gold_verdict({"n": 20, "accuracy": 0.8}).startswith("FAIL")
    assert snh.gold_verdict({"n": 0, "accuracy": None}).startswith("FAIL")


def _gold_store() -> tuple[FakeStore, list[dict[str, Any]]]:
    store = FakeStore(STORIES)
    items = [
        {"news_item_id": "a", "title_sha256": snh.sha(STORIES["a"][0] or ""), "label": True},
        {"news_item_id": "b", "title_sha256": snh.sha(STORIES["b"][0] or ""), "label": False},
    ]
    return store, items


def test_gold_run_writes_results_not_bronze(tmp_path) -> None:
    store, items = _gold_store()
    gold_file = tmp_path / "g.json"
    gold_file.write_text(json.dumps(items))
    out_file = tmp_path / "r.json"
    res = snh.run_gold(_args(gold=True), store=store, client_factory=lambda model=None: FakeClient(p=0.9),
                       gold_file=gold_file, results_file=out_file)
    data = json.loads(out_file.read_text())
    assert data["question_version"] == snh.QUESTION_VERSION and data["model"] == "jev-1.14.0"
    assert [i["news_item_id"] for i in data["items"]] == ["a", "b"] and "run_date" in data
    assert store.saved == [] and res["n"] == 2 and res["false_yes"] == 1


def test_gold_run_stops_when_a_title_changed(tmp_path) -> None:
    store, items = _gold_store()
    items[0]["title_sha256"] = "0" * 64
    gold_file = tmp_path / "g.json"
    gold_file.write_text(json.dumps(items))
    client = FakeClient()
    with pytest.raises(SystemExit, match="changed"):
        snh.run_gold(_args(gold=True), store=store, client_factory=lambda model=None: client,
                     gold_file=gold_file, results_file=tmp_path / "r.json")
    assert client.seen == []


def test_committed_gold_run_passes() -> None:
    if not (snh.GOLD_FILE.exists() and snh.RESULTS_FILE.exists()):
        pytest.skip("gold files not written yet")
    labels = {i["news_item_id"]: bool(i["label"]) for i in snh.load_gold(snh.GOLD_FILE)}
    results = snh.load_results(snh.RESULTS_FILE)
    assert set(labels) <= set(results), "results missing gold items"
    assert json.loads(snh.RESULTS_FILE.read_text())["question_version"] == snh.QUESTION_VERSION
    out = snh.agreement(labels, results)
    assert out["n"] == len(labels) and out["accuracy"] >= snh.PASS_ACCURACY
