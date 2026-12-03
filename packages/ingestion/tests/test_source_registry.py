"""#1623: the data-source registry parses and every entry is valid."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from ingestion.sources.registry import COST_CLASSES, load_registry


def test_registry_loads_the_three_initial_sources():
    reg = load_registry()
    assert set(reg) == {"tpc", "localview", "openstates"}
    for s in reg.values():
        assert s.cost_class in COST_CLASSES
        assert s.bronze_tables and all(t.startswith("bronze_") for t in s.bronze_tables)
        assert s.load_cmd and s.load_cmd[0] == "-m"
        assert s.expected_gb >= 0


@pytest.mark.xfail(reason="localview downloader lands in Task 5", strict=False)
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
    ],
)
def test_invalid_entries_are_rejected(tmp_path: Path, body: str, msg: str):
    p = tmp_path / "r.yaml"
    p.write_text(body)
    with pytest.raises(ValueError, match=msg):
        load_registry(p)
