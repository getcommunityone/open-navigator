"""The nightly Open Publica build runs after the pull, through the dbt lock, and never rebuilds protected models (#4231)."""

from __future__ import annotations

import configparser
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
UNITS = ROOT / "packages" / "ingestion" / "systemd"


def _unit(name: str) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    parser.optionxform = str
    parser.read(UNITS / name)
    return parser


def test_pull_starts_the_build_only_when_it_succeeds():
    pull = _unit("openpublica-nightly.service")
    assert pull["Unit"]["OnSuccess"] == "openpublica-build.service"
    # the pull's own command is unchanged: a failed build can't fail the pull
    assert "ingestion.openpublica.load --nightly" in pull["Service"]["ExecStart"]


def test_build_goes_through_the_lock_and_skips_when_busy():
    build = _unit("openpublica-build.service")
    service = build["Service"]
    assert service["Type"] == "oneshot"
    command = service["ExecStart"]
    assert (
        "-m hosting.dbt_guard --wait-minutes 5 -- run --selector openpublica_nightly"
        in command
    )
    # dbt_guard exits 75 when another build holds the lock: a skipped night, not a failed unit
    assert service["SuccessExitStatus"] == "75"
    assert service["WorkingDirectory"].endswith("/dbt_project")
    # started by the pull, never on a timer of its own
    assert not (UNITS / "openpublica-build.timer").exists()


def test_selector_leaves_out_protected_models():
    selectors = yaml.safe_load((ROOT / "dbt_project" / "selectors.yml").read_text())[
        "selectors"
    ]
    nightly = next(s for s in selectors if s["name"] == "openpublica_nightly")
    union = nightly["definition"]["union"]
    excludes = [e for item in union if "exclude" in item for e in item["exclude"]]
    assert {"method": "tag", "value": "protected_after_drop"} in excludes
    names = {item.get("value") for item in union if "method" in item}
    assert "*openpublica*" in names and "meeting_source_map" in names
