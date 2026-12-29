"""The nightly_meetings selector (#4523) rebuilds only guarded meeting models, and the night run calls it."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
DBT = REPO / "dbt_project"
SELECTORS = DBT / "selectors.yml"
NIGHTLY = REPO / ".claude" / "commands" / "nightly-crawl.md"

# Models whose rebuild must not lose a key it already had, and the key checked.
KEY_GUARDED = {
    "events_text_search": "video_id",
    "event_documents": "video_id",
    "meeting_browse": "event_meeting_id",
}
SHRINK_GUARDED = {"recent_transcribed_meeting", "event_meeting_jurisdiction"}
# Incremental appends: they never delete a meeting, so they need no extra hook.
APPEND_ONLY = {
    "bronze_meetings_from_ai",
    "bronze_decisions_from_ai",
    "event_meeting",
    "event_decision",
}

# Built first in the same run: event_documents finds new transcripts and refreshes places and dates from it (#5067).
# A plain table rebuild; event_documents' own key guard stops a short one from removing transcripts.
SYNC_INPUTS = {"int_event_documents__meta"}


def selector_models() -> set[str]:
    selectors = yaml.safe_load(SELECTORS.read_text())["selectors"]
    (sel,) = [s for s in selectors if s["name"] == "nightly_meetings"]
    union = sel["definition"]["union"]
    assert all(
        item.get("method") == "fqn" and "parents" not in item and "children" not in item
        for item in union
    ), "nightly_meetings names each model; it must not pull in parents (views) or children"
    return {item["value"] for item in union}


def model_sql(name: str) -> str:
    (path,) = list((DBT / "models").rglob(f"{name}.sql"))
    return path.read_text()


def test_selector_is_exactly_the_guarded_models() -> None:
    assert selector_models() == set(KEY_GUARDED) | SHRINK_GUARDED | APPEND_ONLY | SYNC_INPUTS


def test_the_tables_the_sync_reads_are_built_in_the_same_run() -> None:
    """A stale int_event_documents__meta hides new transcripts and reviewed places from event_documents (#5067)."""
    sync = (DBT / "macros" / "event_documents_sync.sql").read_text()
    read = set(re.findall(r"ref\('(int_event_documents__\w+)'\)", sync + model_sql("event_documents")))
    tables = {name for name in read if "materialized='table'" in model_sql(name)}
    assert tables == SYNC_INPUTS
    assert tables <= selector_models()


def test_key_guarded_models_carry_the_post_hook() -> None:
    for name, key in KEY_GUARDED.items():
        sql = model_sql(name)
        assert f"guard_no_lost_keys('{key}'" in sql, name
        if "materialized='incremental'" in sql:
            assert "snapshot=true" in sql, f"{name}: an incremental model's check must require its snapshot"


def test_incremental_models_snapshot_their_keys_first() -> None:
    for name, key in KEY_GUARDED.items():
        sql = model_sql(name)
        if "materialized='incremental'" in sql:
            assert f"guard_keys_snapshot('{key}')" in sql, name
            # The snapshot must be an in-transaction pre-hook (a before-begin hook breaks the transaction).
            pre = sql[sql.index("pre_hook=") : sql.index("post_hook=")]
            assert "guard_keys_snapshot" in pre, name
            assert "'transaction': false" not in pre, name


def test_guard_runs_after_the_sync_hook() -> None:
    for name, sync in (
        ("event_documents", "event_documents_sync()"),
        ("events_text_search", "events_text_search_sync()"),
    ):
        sql = model_sql(name)
        assert sql.index(sync) < sql.index("guard_no_lost_keys("), name


def test_recent_list_has_the_shrink_guard() -> None:
    assert "guard_no_shrink()" in model_sql("recent_transcribed_meeting")


def test_meeting_links_carry_the_shrink_guard() -> None:
    assert "guard_no_shrink()" in model_sql("event_meeting_jurisdiction")


def test_night_run_builds_the_selector_before_publishing() -> None:
    text = NIGHTLY.read_text()
    step4 = text.split("## 4.", 1)[1].split("## 5.", 1)[0]
    assert "--selector nightly_meetings" in step4
    assert "hosting.dbt_guard" in step4.split("--selector nightly_meetings", 1)[0].rsplit("\n", 1)[-1]
