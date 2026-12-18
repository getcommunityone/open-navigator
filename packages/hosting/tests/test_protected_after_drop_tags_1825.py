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
# bronze_platform_meeting, which the platform readers write and which only grows (388,534 rows against gold's 38,889
# on 2026-12-18), so it is rebuilt every night.
RELEASED = {"platform_meeting"}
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
    assert tagged_models() == set(names) - RETIRED - RELEASED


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
