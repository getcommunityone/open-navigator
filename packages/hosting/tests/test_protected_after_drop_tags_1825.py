"""The protected_after_drop tag and the nightly_safe selector (#1825) stay equal to the plan's protected list."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
PLAN = REPO / "web_docs" / "docs" / "development" / "bronze-rebuild-plan-2026-11-30.md"
PROJECT = REPO / "dbt_project" / "dbt_project.yml"
SELECTORS = REPO / "dbt_project" / "selectors.yml"
TAG = "protected_after_drop"
# Models on the 2026-11-30 plan that were later removed from the project. #237 (owner, 2026-12-16): local_legislation
# replaced the never-filled ordinance marts, so they and their staging models are gone.
# #4190: mdm_bridge_person_address removed — private parcel owners must not be bridged to home addresses.
RETIRED = {
    "ordinances",
    "ordinance_amendments",
    "stg_ordinances",
    "stg_ordinance_amendments",
    "mdm_bridge_person_address",
}
# Models on the plan released from protection since, each with its reason. #4589: platform_meeting reads only
# bronze_platform_meeting, which the platform readers write and which only grows (398,272 rows against gold's 37,889
# on 2026-12-18), so it is rebuilt every night.
RELEASED = {"platform_meeting"}
# #4582 (owner, 2026-12-18, option 1): the incremental topic models only add, re-tag and merge rows for transcripts
# they scan, so a run can't wipe them the way a table swap can. hosting.topic_nightly builds them by name each morning,
# after the guarded nightly_meetings build; they stay out of nightly_safe, which runs before event_documents moves.
RELEASED_TOPIC = {
    "int_transcript_keyword_topic",
    "int_transcript_keyword_scan",
    "topic_transcript_link",
}
# #5103 (owner, 2026-12-23): the counts every map and share reads. Their inputs (the topic links and the meeting list)
# are rebuilt every morning, so holding these two back only left the maps behind the record. hosting.topic_nightly
# builds them by name; its row-count check fails the run if either loses more than 10% of its rows.
RELEASED_COUNTS = {"topic_meeting_year", "recorded_meeting_year"}
# #5735 (owner, 2026-12-30): channel-discovered YouTube videos land in bronze_event_youtube with a blank
# jurisdiction_id; holding this back froze new videos out of meeting_video_jurisdiction and Reels (1,192 high-mention
# videos dropped between 2026-12-01 and 2026-12-16). Its inputs are bronze tables and scraped channel maps, and
# hosting.topic_nightly counts intermediate tables before and after, failing if any loses more than 10% of its rows.
RELEASED_YOUTUBE_JUR = {"int_event_youtube__jurisdiction_resolved"}
# #5986 (owner, 2026-12-31): event_place_geocoded is materialized as an indexed table so spatial lookups avoid scanning
# partitioned event_place (~1.24s -> ~63ms locally). llm.mentions.referenced.nightly rebuilds it before event_place_home
# so new bronze.place_geocode_cache entries land nightly.
RELEASED_GEOCODED_PLACES = {"event_place_geocoded"}
NIGHTLY_END_MODELS = {
    "meeting_browse",
    "event_decision",
    "event_meeting_document",
    "job_claim",
    "data_center_site",
    "data_center_agenda_item",
    "area_concern",
}


def plan_list() -> list[str]:
    text = PLAN.read_text()
    block = text.split("<summary>The 316 protected models", 1)[1].split(
        "</details>", 1
    )[0]
    return re.findall(r"^- `([^`]+)`", block, re.MULTILINE)


def tagged_models() -> set[str]:
    """Every model the dbt project config tags protected_after_drop (keys nested under folder keys)."""
    models = yaml.safe_load(PROJECT.read_text())["models"]["open_navigator_dbt"]
    out: set[str] = set()

    def walk(node: dict) -> None:
        for key, value in node.items():
            if not isinstance(value, dict) or key.startswith("+"):
                continue
            if TAG in (value.get("+tags") or []):
                out.add(key)
            walk(value)

    walk(models)
    return out


def test_every_model_on_the_plan_is_tagged_and_nothing_else():
    names = plan_list()
    assert len(names) == len(set(names)) == 316
    assert tagged_models() == (
        set(names)
        - RETIRED
        - RELEASED
        - RELEASED_TOPIC
        - RELEASED_COUNTS
        - RELEASED_YOUTUBE_JUR
        - RELEASED_GEOCODED_PLACES
    )


def test_nightly_safe_is_the_nightly_selection_minus_the_tag():
    selectors = {
        s["name"]: s for s in yaml.safe_load(SELECTORS.read_text())["selectors"]
    }
    union = selectors["nightly_safe"]["definition"]["union"]
    parents = {
        u["value"]
        for u in union
        if u.get("method") == "fqn" and u.get("parents") is True
    }
    assert parents == NIGHTLY_END_MODELS
    excludes = [e for u in union if "exclude" in u for e in u["exclude"]]
    assert {"method": "tag", "value": TAG} in excludes


def test_released_models_are_built_every_night():
    selectors = {
        s["name"]: s for s in yaml.safe_load(SELECTORS.read_text())["selectors"]
    }
    union = selectors["nightly_safe"]["definition"]["union"]
    named = {u["value"] for u in union if u.get("method") == "fqn"}
    assert RELEASED <= named
    assert not (RELEASED & tagged_models())


def test_released_topic_models_are_built_by_the_topic_nightly():
    from hosting.topic_nightly import NIGHTLY_MODELS

    assert RELEASED_TOPIC <= set(NIGHTLY_MODELS)
    assert not (RELEASED_TOPIC & tagged_models())
    assert not (set(NIGHTLY_MODELS) & tagged_models())


def test_released_meeting_counts_are_built_by_the_topic_nightly():
    from hosting.topic_nightly import NIGHTLY_MODELS

    assert RELEASED_COUNTS <= set(NIGHTLY_MODELS)
    assert not (RELEASED_COUNTS & tagged_models())


def test_released_youtube_jurisdiction_is_built_by_the_topic_nightly():
    from hosting.topic_nightly import NIGHTLY_MODELS

    assert RELEASED_YOUTUBE_JUR <= set(NIGHTLY_MODELS)
    assert not (RELEASED_YOUTUBE_JUR & tagged_models())


def test_released_geocoded_places_are_built_by_the_places_nightly():
    from llm.mentions.referenced import nightly

    assert RELEASED_GEOCODED_PLACES <= set(nightly.HOME_MODELS)
    assert not (RELEASED_GEOCODED_PLACES & tagged_models())
