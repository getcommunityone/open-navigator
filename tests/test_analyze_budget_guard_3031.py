"""#3031: the analyze launcher checks the spending budget before any paid model call.

Runs the real ``analyze_one`` and ``run_analyze`` shell functions, cut out of
``youtube_run_priority_states_last_n.sh``, with a fake interpreter. ``-m llm.usage.budget`` answers with the exit
code chosen per test (0 fits, 3 over budget); the analysis module only records which jurisdiction it was started
for. No network, no database, no model.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from api.routes import batch_jobs as bj

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "packages/scrapers/scripts/youtube_run_priority_states_last_n.sh"
)
JURISDICTIONS = ("spring_lake_3764180", "statesville_3764740", "smithfield_3762520")


def _function(name: str) -> str:
    match = re.search(
        rf"^{name}\(\) \{{\n.*?^\}}\n",
        SCRIPT.read_text(encoding="utf-8"),
        re.MULTILINE | re.DOTALL,
    )
    assert match, f"{name} not found in {SCRIPT.name}"
    return match.group(0)


def _stop_file_lines() -> str:
    return "\n".join(
        ln
        for ln in SCRIPT.read_text(encoding="utf-8").splitlines()
        if ln.startswith("ANALYZE_BILLING_STOP_FILE=")
    )


def _run(
    tmp_path: Path,
    *,
    budget_exit: int,
    env_lines: str = "",
    parallel: int = 1,
) -> tuple[subprocess.CompletedProcess, list[str], list[str]]:
    """Returns the process, the jurisdictions analysis started for, and the models the budget was asked about."""
    started = tmp_path / "started.txt"
    asked = tmp_path / "budget_models.txt"
    fake_python = tmp_path / "fake_python.sh"
    fake_python.write_text(
        "#!/bin/bash\n"
        'if [[ "$1" == "-m" && "$2" == "llm.usage.budget" ]]; then\n'
        '  shift 2\n'
        '  while (( $# )); do [[ "$1" == "--model" ]] && echo "$2" >> "' + str(asked) + '"; shift; done\n'
        + (
            "  echo 'skipped: daily budget 0'\n  echo 'daily (all steps): $0.00 of $0.00'\n"
            if budget_exit
            else '  echo "within budget"\n'
        )
        + f"  exit {budget_exit}\n"
        "fi\n"
        'jid=""\n'
        'while (( $# )); do [[ "$1" == "--jurisdiction-id" ]] && jid="$2"; shift; done\n'
        f'echo "$jid" >> "{started}"\n'
        "exit 0\n",
        encoding="utf-8",
    )
    fake_python.chmod(0o755)
    listing = "".join(f"NC\\t{jid}\\t{jid}\\tcity\\n" for jid in JURISDICTIONS)
    harness = tmp_path / "harness.sh"
    harness.write_text(
        "#!/bin/bash\nset -euo pipefail\n"
        f'PYTHON="{fake_python}"\nN=10\nPARALLEL={parallel}\nSTATES=NC\nRUN_DIR="{tmp_path}"\n'
        f"{_stop_file_lines()}\n"
        f"{env_lines}\n"
        "append_jev_analyze_flags() { :; }\n"
        f"list_jurisdictions() {{ printf '{listing}'; }}\n"
        f"{_function('analyze_one')}\n{_function('run_analyze')}\n"
        "run_analyze\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        ["bash", "--noprofile", "--norc", str(harness)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    seen = started.read_text(encoding="utf-8").split() if started.exists() else []
    models = asked.read_text(encoding="utf-8").split() if asked.exists() else []
    return proc, seen, models


def test_over_budget_calls_no_paid_model_and_exits_0(tmp_path: Path) -> None:
    proc, seen, models = _run(tmp_path, budget_exit=3)
    assert proc.returncode == 0, proc.stderr
    assert seen == []  # no analysis started: no paid call
    assert models == ["claude-haiku-5-5"]  # asked once; the stop file holds the rest
    assert proc.stderr.count("STOP: budget: skipped: daily budget 0 (claude-haiku-5-5, exit 3)") == 1
    assert "daily (all steps): $0.00 of $0.00" in proc.stderr
    assert (tmp_path / "analyze_billing_stop").is_file()
    # A budget stop is not Gemini's 402: the dashboard must not tell the owner to top up credits.
    assert not bj._BILLING_EXHAUSTED_RE.search(proc.stderr)


def test_parallel_workers_start_no_paid_call_over_budget(tmp_path: Path) -> None:
    proc, seen, _models = _run(tmp_path, budget_exit=3, parallel=2)
    assert proc.returncode == 0, proc.stderr
    assert seen == []
    assert proc.stderr.count("STOP: budget:") == 1


def test_within_budget_runs_every_jurisdiction(tmp_path: Path) -> None:
    proc, seen, models = _run(tmp_path, budget_exit=0)
    assert proc.returncode == 0, proc.stderr
    assert seen == list(JURISDICTIONS)
    assert models == ["claude-haiku-5-5"] * len(JURISDICTIONS)  # checked before every jurisdiction
    assert "STOP: budget" not in proc.stderr


def test_a_broken_check_also_stops(tmp_path: Path) -> None:
    proc, seen, _models = _run(tmp_path, budget_exit=1)
    assert proc.returncode == 0
    assert seen == []
    assert "STOP: budget: check failed:" in proc.stderr and "exit 1" in proc.stderr


def test_dry_run_skips_the_check(tmp_path: Path) -> None:
    proc, seen, models = _run(tmp_path, budget_exit=3, env_lines="DRY_RUN=1")
    assert proc.returncode == 0, proc.stderr
    assert models == []
    assert seen == list(JURISDICTIONS)


def test_full_tier_asks_about_the_gemini_model(tmp_path: Path) -> None:
    _proc, _seen, models = _run(
        tmp_path,
        budget_exit=0,
        env_lines="ANALYZE_TIER=full\nGEMINI_FLASH_LITE_MODEL=gemini-3.1-flash-lite",
    )
    assert set(models) == {"gemini-3.1-flash-lite"}


def test_light_model_override_is_what_the_budget_checks(tmp_path: Path) -> None:
    _proc, _seen, models = _run(tmp_path, budget_exit=0, env_lines="LIGHT_MODEL=claude-sonnet-5-5")
    assert set(models) == {"claude-sonnet-5-5"}


def test_full_tier_falls_back_to_the_governance_model_like_the_worker(tmp_path: Path) -> None:
    _proc, _seen, models = _run(
        tmp_path, budget_exit=0, env_lines="ANALYZE_TIER=full\nGOVERNANCE_GENAI_MODEL=gemini-3.1-flash-lite"
    )
    assert set(models) == {"gemini-3.1-flash-lite"}
