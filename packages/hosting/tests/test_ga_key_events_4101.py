"""The site's key events and Google Analytics stay in step (#4101)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
from hosting.analytics import key_events as ke

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ke.EVENTS_FILE.read_text(encoding="utf-8")


class FakeGA:
    def __init__(self, held: list[str], dims: list[str] | None = None) -> None:
        self.held, self.dims, self.posts, self.deletes = held, dims or [], [], []

    def __call__(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        if method == "POST":
            self.posts.append((path, body))
            return {}
        if method == "DELETE":
            self.deletes.append(path)
            return {}
        assert method == "GET"
        path = path.split("?")[0]
        if path == "accountSummaries":
            return {
                "accountSummaries": [
                    {
                        "propertySummaries": [
                            {"property": "properties/1"},
                            {"property": "properties/2"},
                        ]
                    }
                ]
            }
        if path.endswith("dataStreams"):
            return {
                "dataStreams": [
                    {
                        "webStreamData": {
                            "measurementId": "G-OURS"
                            if "properties/2" in path
                            else "G-OTHER"
                        }
                    }
                ]
            }
        if path.endswith("keyEvents"):
            return {
                "keyEvents": [
                    {"eventName": e, "name": f"properties/2/keyEvents/{e}-id"}
                    for e in self.held
                ]
            }
        return {
            "customDimensions": [
                {"parameterName": d, "scope": "EVENT"} for d in self.dims
            ]
        }


def test_reads_the_sites_own_list() -> None:
    """The owner's list (#4121)."""
    assert ke.site_key_events(SOURCE) == [
        "take_action",
        "share_action",
        "subscribe_town_newsletter",
        "set_alert",
        "follow",
        "sign_up",
        "donation_completed",
    ]


def test_every_grouped_action_is_retired_as_a_key_event() -> None:
    actions = set(
        re.findall(
            r"^  ([a-z_]+): true,$", SOURCE.split("const ACTIONS")[1], re.MULTILINE
        )
    )
    assert len(actions) == 25
    assert set(ke.RETIRED_EVENTS) == actions | {"send_text", "subscribe"}
    assert not set(ke.RETIRED_EVENTS) & set(ke.site_key_events(SOURCE))


def test_unmarks_only_the_retired_names_and_before_adding() -> None:
    ga = FakeGA(["purchase", "someones_own", "ask_city", *ke.RETIRED_EVENTS[:27]])
    ga.held = list(dict.fromkeys(ga.held))
    _, retired, _ = ke.sync(ga, ["take_action"], "G-OURS", apply=False)
    assert set(retired) == set(ke.RETIRED_EVENTS) and not ga.deletes
    ke.sync(ga, ["take_action"], "G-OURS", apply=True)
    assert len(ga.deletes) == len(ke.RETIRED_EVENTS)
    assert not [d for d in ga.deletes if "purchase" in d or "someones_own" in d]
    assert ga.posts[0][1]["eventName"] == "take_action"


def test_the_sites_list_fits_googles_limit() -> None:
    """GA's own `purchase` takes one of the 30 places."""
    held = {*ke.site_key_events(SOURCE), *ke.GOOGLE_EVENTS}
    assert len(held) <= ke.MAX_KEY_EVENTS


def test_the_docs_list_every_key_event_and_action_code() -> None:
    doc = (ROOT / "web_docs/docs/development/analytics-events.md").read_text(
        encoding="utf-8"
    )
    section = doc.split("### Conversions (key events)")[1].split("### Engagement")[0]
    events, actions = section.split("#### Action codes")

    def names(text: str, columns: int) -> set[str]:
        rows = [r.split("|") for r in text.splitlines() if r.startswith("|")][2:]
        cells = "\n".join("|".join(r[1 : columns + 1]) for r in rows)
        return set(re.findall(r"`([a-z_]+)`", cells))

    assert names(events, 1) == set(ke.site_key_events(SOURCE))
    assert names(actions, 2) == set(ke.RETIRED_EVENTS) - {"send_text", "subscribe"}


def test_a_member_it_cannot_read_is_an_error_not_a_gap() -> None:
    with pytest.raises(ke.SyncError, match="could not read"):
        ke.site_key_events("export type KeyEvent =\n  | 'ok'\n  | `x_${Kind}`\n\n")


def test_lists_without_changing_then_adds_only_what_is_missing() -> None:
    ga = FakeGA(["a", "purchase"], ["topic"])
    assert ke.sync(ga, ["a", "b"], "G-OURS", apply=False)[0] == ["b"]
    assert ga.posts == []
    ke.sync(ga, ["a", "b"], "G-OURS", apply=True)
    assert ga.posts[0] == (
        "properties/2/keyEvents",
        {"eventName": "b", "countingMethod": "ONCE_PER_EVENT"},
    )
    assert [
        b["parameterName"] for p, b in ga.posts if p.endswith("customDimensions")
    ] == ["content_type", "state_code", "level", "method", "record_type", "action_type"]


def test_adds_nothing_when_the_result_would_pass_the_limit() -> None:
    ga = FakeGA([f"e{i}" for i in range(29)])
    with pytest.raises(ke.SyncError, match="31 key events"):
        ke.sync(ga, ["x", "y"], "G-OURS", apply=True)
    assert ga.posts == []


def test_unknown_stream_is_an_error() -> None:
    with pytest.raises(ke.SyncError, match="G-NONE"):
        ke.sync(FakeGA([]), ["a"], "G-NONE", apply=True)


def test_not_set_up_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GA_ADMIN_SERVICE_ACCOUNT", raising=False)
    assert ke.main(["--apply"]) == 1


def test_deploy_runs_it_after_the_push_and_never_fails_on_it() -> None:
    sh = (
        ROOT / "packages/hosting/scripts/huggingface/deploy-huggingface.sh"
    ).read_text(encoding="utf-8")
    assert sh.index('git push "$PUSH_URL"') < sh.index("hosting.analytics.key_events")
    step = sh.split("hosting.analytics.key_events")[1].split("fi\n")[0]
    assert "||" in step


def test_gcloud_skips_its_google_server_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """#4119: that check waits on a name that doesn't exist off a Google server."""
    seen: dict[str, Any] = {}

    def run(cmd: list[str], **kw: Any) -> Any:
        seen.update(kw)
        return subprocess.CompletedProcess(cmd, 0, stdout="token\n", stderr="")

    monkeypatch.setattr(ke.subprocess, "run", run)
    assert ke._token("sa@example.iam.gserviceaccount.com") == "token"
    assert seen["env"]["CLOUDSDK_CORE_CHECK_GCE_METADATA"] == "false"
