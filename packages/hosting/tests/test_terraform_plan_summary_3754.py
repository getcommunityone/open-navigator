"""Plain-words Terraform plan summary (#3754): create, update, replace, destroy and no-op, on fixture plan JSON."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from hosting.azure.terraform_plan_summary import (
    COMMENT_MARKER,
    DEFAULT_LOSS,
    LOSSES,
    classify,
    count_line,
    main,
    render_markdown,
    summarize,
)

FIXTURES = Path(__file__).parent / "fixtures" / "terraform_plan"


def _plan(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


@pytest.mark.parametrize(
    ("actions", "expected"),
    [
        (["create"], "create"),
        (["update"], "update"),
        (["delete", "create"], "replace"),
        (["create", "delete"], "replace"),  # create_before_destroy is still a replace
        (["delete"], "destroy"),
        (["read"], "read"),
        (["no-op"], "no_op"),
        (["forget"], "forget"),
    ],
)
def test_classify(actions, expected):
    assert classify(actions) == expected


def test_classify_rejects_unknown_actions():
    with pytest.raises(ValueError):
        classify(["teleport"])


def test_mixed_plan_counts_and_order():
    s = summarize(_plan("mixed.json"), commit_sha="abc123def4567890")
    assert s.counts == {
        "create": 2,
        "update": 1,
        "replace": 2,
        "destroy": 1,
        "import": 0,
        "forget": 0,
        "read": 1,
        "no_op": 1,
    }
    assert count_line(s) == "2 create, 1 update in place, 2 replace, 1 destroy"
    # Replace and destroy come first; no-op and data reads aren't rows.
    assert [c.action for c in s.changes] == [
        "replace",
        "replace",
        "destroy",
        "create",
        "create",
        "update",
    ]
    assert all(c.danger for c in s.changes[:3]) and not any(
        c.danger for c in s.changes[3:]
    )
    addresses = [c.address for c in s.changes]
    assert "azurerm_resource_group.services" not in addresses
    assert "data.azurerm_client_config.current" not in addresses


def test_replace_and_destroy_say_what_they_lose():
    s = summarize(_plan("mixed.json"))
    by_addr = {c.address: c for c in s.changes}
    storage = by_addr["azurerm_storage_account.data"]
    assert storage.loses == LOSSES["azurerm_storage_account"]
    assert storage.forced_by == ["location"]
    domain = by_addr["azurerm_email_communication_service_domain.custom"]
    assert "DNS" in domain.loses and "verified" in domain.loses
    assert (
        by_addr["azurerm_key_vault.main"].loses is None
    )  # update in place loses nothing


def test_markdown_puts_red_rows_first_with_plain_words():
    md = render_markdown(
        summarize(_plan("mixed.json"), commit_sha="abc123def4567890"),
        run_url="https://x/run/1",
    )
    assert md.startswith(COMMENT_MARKER)
    assert "## Terraform plan: 2 create, 1 update in place, 2 replace, 1 destroy" in md
    assert "🔴 **3 change(s) delete something.**" in md
    rows = [line for line in md.splitlines() if line.startswith("| ") and "`" in line]
    assert rows[0].startswith("| 🔴 | replace = delete then create |")
    assert rows[2].startswith("| 🔴 | destroy |")
    assert rows[-1].startswith("|  | update in place | `azurerm_key_vault.main`")
    assert "Replaced because `location` can't change in place." in md
    assert "Commit `abc123def456`." in md
    assert "https://x/run/1" in md


def test_no_op_plan_says_no_changes():
    s = summarize(_plan("no_op.json"))
    assert count_line(s) == "0 create, 0 update in place, 0 replace, 0 destroy"
    assert s.changes == []
    assert "No changes. Azure already matches the code." in render_markdown(s)


def test_plan_without_resource_changes_is_no_op():
    assert summarize(_plan("empty.json")).changes == []


def test_unknown_type_destroy_never_claims_nothing_is_lost():
    s = summarize(_plan("unknown_type_destroy.json"))
    assert s.changes[0].loses == DEFAULT_LOSS
    md = render_markdown(s)
    assert "\\|" in md  # a pipe in the address can't break the table


def test_local_state_warns_not_the_real_change():
    md = render_markdown(summarize(_plan("mixed.json"), state_backend="local"))
    assert "The state is local, so this plan isn't the real change." in md
    with pytest.raises(ValueError):
        summarize(_plan("mixed.json"), state_backend="somewhere")


def test_cli_writes_markdown_and_json(tmp_path):
    md, js = tmp_path / "summary.md", tmp_path / "summary.json"
    assert (
        main(
            [
                str(FIXTURES / "mixed.json"),
                "--markdown",
                str(md),
                "--json",
                str(js),
                "--commit",
                "abc",
                "--state-backend",
                "local",
            ]
        )
        == 0
    )
    data = json.loads(js.read_text())
    assert data["schema_version"] == 1
    assert data["counts"]["replace"] == 2 and data["counts"]["destroy"] == 1
    assert data["state_backend"] == "local" and data["commit_sha"] == "abc"
    assert set(data["changes"][0]) == {
        "address",
        "type",
        "action",
        "danger",
        "loses",
        "forced_by",
    }
    assert md.read_text().startswith(COMMENT_MARKER)


def test_import_forget_and_deposed_are_shown():
    plan = {
        "resource_changes": [
            {
                "address": "azurerm_databricks_workspace.this[0]",
                "mode": "managed",
                "type": "azurerm_databricks_workspace",
                "change": {
                    "actions": ["no-op"],
                    "importing": {"id": "/subscriptions/x"},
                },
            },
            {
                "address": "azurerm_key_vault.old",
                "mode": "managed",
                "type": "azurerm_key_vault",
                "change": {"actions": ["forget"]},
            },
            {
                "address": "azurerm_role_assignment.me_blob",
                "mode": "managed",
                "type": "azurerm_role_assignment",
                "deposed": "00000001",
                "change": {"actions": ["delete"]},
            },
        ]
    }
    s = summarize(plan)
    assert (
        count_line(s)
        == "0 create, 0 update in place, 0 replace, 1 destroy, 1 import, 1 forget"
    )
    assert [c.action for c in s.changes] == ["destroy", "forget", "import"]
    assert s.changes[0].address == "azurerm_role_assignment.me_blob (deposed)"
    assert not s.changes[1].danger and not s.changes[2].danger
    md = render_markdown(s)
    assert "No changes" not in md
    assert "import into state (nothing changes in Azure)" in md
    assert "forget = leave Terraform's state (nothing in Azure is deleted)" in md
