"""#2993: DRY_RUN=1 never writes the model-usage logs to the warehouse.

Runs the real ``load_usage_logs`` shell function, cut out of ``youtube_run_priority_states_last_n.sh``, with a fake
interpreter that records its arguments, and calls the loader's dry run with the database driver blocked. No network,
no database, no model.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "packages/scrapers/scripts/youtube_run_priority_states_last_n.sh"
)
DRY_RUN_LINE = "DRY_RUN: counting model-usage log rows only; nothing is written to bronze.bronze_llm_call (#2993)"


def _function(name: str) -> str:
    """The text of one top-level shell function: from ``name() {`` to the closing brace in column 0."""
    match = re.search(
        rf"^{name}\(\) \{{\n.*?^\}}\n",
        SCRIPT.read_text(encoding="utf-8"),
        re.MULTILINE | re.DOTALL,
    )
    assert match, f"{name} not found in {SCRIPT.name}"
    return match.group(0)


def _run(
    tmp_path: Path, step: str, dry_run: str
) -> tuple[subprocess.CompletedProcess, list[str]]:
    """Run ``load_usage_logs`` for one step. Returns the process and each interpreter call's arguments."""
    calls = tmp_path / "calls.txt"
    fake_python = tmp_path / "fake_python.sh"
    fake_python.write_text(f'#!/bin/bash\necho "$*" >> "{calls}"\n', encoding="utf-8")
    fake_python.chmod(0o755)
    harness = tmp_path / "harness.sh"
    harness.write_text(
        "set -euo pipefail\n"
        f'PYTHON="{fake_python}"\n'
        f'STEP="{step}"\n'
        f'DRY_RUN="{dry_run}"\n' + _function("load_usage_logs") + "load_usage_logs\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        ["bash", str(harness)], check=False, capture_output=True, text=True, timeout=30
    )
    lines = calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []
    return proc, lines


def test_the_script_runs_the_usage_step_through_the_function() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    assert re.search(r"^load_usage_logs$", text, re.MULTILINE)
    # Every call to the loader is inside the function, so DRY_RUN reaches all of them.
    outside = text.replace(_function("load_usage_logs"), "")
    code = [ln for ln in outside.splitlines() if not ln.lstrip().startswith("#")]
    assert not any("llm.usage.load_bronze" in ln for ln in code)


@pytest.mark.parametrize(
    "step", ["each", "all", "analyze", "reports-light", "analyze-full"]
)
def test_dry_run_only_counts_and_says_so(tmp_path: Path, step: str) -> None:
    proc, calls = _run(tmp_path, step, "1")
    assert proc.returncode == 0, proc.stderr
    assert calls == ["-m llm.usage.load_bronze --dry-run"]
    assert DRY_RUN_LINE in proc.stdout


def test_a_real_run_loads(tmp_path: Path) -> None:
    proc, calls = _run(tmp_path, "each", "")
    assert proc.returncode == 0, proc.stderr
    assert calls == ["-m llm.usage.load_bronze"]
    assert "DRY_RUN" not in proc.stdout


@pytest.mark.parametrize("step", ["catalog", "captions", "list"])
def test_steps_without_model_calls_skip_the_loader(tmp_path: Path, step: str) -> None:
    for dry_run in ("1", ""):
        proc, calls = _run(tmp_path, step, dry_run)
        assert proc.returncode == 0, proc.stderr
        assert calls == []


def test_loader_dry_run_never_opens_the_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from llm.usage import load_bronze

    (tmp_path / "llm_calls_2026-12-10.jsonl").write_text(
        json.dumps({"llm_call_id": "a", "model": "m"}) + "\n", encoding="utf-8"
    )
    # Importing the driver would fail, so a dry run that reached the insert path would raise.
    monkeypatch.setitem(sys.modules, "psycopg2", None)
    monkeypatch.setitem(sys.modules, "psycopg2.extras", None)
    counts = load_bronze.load(tmp_path, dry_run=True)
    assert counts == {"llm_calls_read": 1, "gpu_runs_read": 0}
    assert not any(k.endswith("_inserted") for k in counts)
