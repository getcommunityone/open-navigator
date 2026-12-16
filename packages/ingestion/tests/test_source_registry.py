"""#1623: the data-source registry parses and every entry is valid."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from ingestion.sources.registry import COST_CLASSES, load_registry


def test_registry_loads_every_source():
    reg = load_registry()
    # Only these can be launched from the page; every other source is listed with its load dates (#4089).
    launchable = {"tpc", "localview", "openstates", "openstates_monthly", "openstates_officials"}
    assert {k for k, s in reg.items() if s.refreshable} == launchable
    assert {"irs_nonprofits", "givingtuesday_grants", "hrsa", "gdelt", "youtube", "census_boundaries"} <= set(reg)
    for s in reg.values():
        assert s.bronze_tables and all(t.startswith("bronze_") for t in s.bronze_tables)
        assert s.expected_gb >= 0
        if s.refreshable:
            assert s.cost_class in COST_CLASSES
            assert s.load_cmd[0] == "-m"
        else:
            assert not (s.download_cmd or s.schedule or s.cost_class)


def test_listed_only_source_needs_just_a_label_and_its_tables(tmp_path: Path):
    p = tmp_path / "r.yaml"
    p.write_text("- {key: a, label: A, bronze_tables: [bronze_x], loaded_column: last_updated}\n")
    s = load_registry(p)["a"]
    assert not s.refreshable and s.loaded_column == "last_updated"


def test_every_command_module_exists():
    for s in load_registry().values():
        for cmd in (s.download_cmd, s.load_cmd):
            if cmd:
                assert importlib.util.find_spec(cmd[1]) is not None, cmd[1]


@pytest.mark.parametrize(
    "body,msg",
    [
        ("- {key: a, label: A, bronze_tables: [bronze_x], load_cmd: [-m, m], cost_class: free, expected_gb: 1, docs_url: u}\n"
         "- {key: a, label: B, bronze_tables: [bronze_y], load_cmd: [-m, m], cost_class: free, expected_gb: 1, docs_url: u}\n", "duplicate"),
        ("- {key: a, label: A, bronze_tables: [bronze_x], load_cmd: [-m, m], cost_class: cheap, expected_gb: 1, docs_url: u}\n", "cost_class"),
        ("- {key: a, label: A, bronze_tables: [], load_cmd: [-m, m], cost_class: free, expected_gb: 1, docs_url: u}\n", "bronze_tables"),
        ("- {key: a, label: A, bronze_tables: [bronze_x], load_cmd: [python, x.py], cost_class: free, expected_gb: 1, docs_url: u}\n", "-m"),
        ("- {key: a, label: A, bronze_tables: [bronze_x], download_cmd: [-m, m]}\n", "load_cmd"),
        ("- {key: a, label: A, bronze_tables: [bronze_x], schedule: monthly_first}\n", "schedule"),
        ("- {key: a, label: A, bronze_tables: [bronze_x], loaded_column: 'x; y'}\n", "loaded_column"),
    ],
)
def test_invalid_entries_are_rejected(tmp_path: Path, body: str, msg: str):
    p = tmp_path / "r.yaml"
    p.write_text(body)
    with pytest.raises(ValueError, match=msg):
        load_registry(p)
