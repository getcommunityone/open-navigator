"""#773: the analyze loop stops at the first Gemini 402 (exit 4) instead of trying every jurisdiction.

Runs the real ``analyze_one`` and ``run_analyze`` shell functions, cut out of
``youtube_run_priority_states_last_n.sh``, with a fake interpreter that exits with a code chosen per jurisdiction. No
network, no database, no model.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from api.routes import batch_jobs as bj

SCRIPT = Path(__file__).resolve().parents[1] / "packages/scrapers/scripts/youtube_run_priority_states_last_n.sh"
STOP_LINE = "STOP: Gemini billing exhausted (402); skipping the remaining jurisdictions"
JURISDICTIONS = ("spring_lake_3764180", "statesville_3764740", "smithfield_3762520", "wendell_3771860")


def _function(name: str) -> str:
    """The text of one top-level shell function: from ``name() {`` to the closing brace in column 0."""
    match = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", SCRIPT.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL)
    assert match, f"{name} not found in {SCRIPT.name}"
    return match.group(0)


def _stop_file_lines() -> str:
    """The script's own lines that name the stop file."""
    lines = [ln for ln in SCRIPT.read_text(encoding="utf-8").splitlines() if ln.startswith("ANALYZE_BILLING_STOP_FILE=")]
    assert lines, "the script does not set ANALYZE_BILLING_STOP_FILE"
    return "\n".join(lines)


def _run(tmp_path: Path, exit_codes: dict[str, int], *, parallel: int = 1) -> tuple[subprocess.CompletedProcess, list[str]]:
    """Run ``run_analyze`` over JURISDICTIONS. Returns the process and the jurisdictions the interpreter was started for."""
    started = tmp_path / "started.txt"
    fake_python = tmp_path / "fake_python.sh"
    cases = "\n".join(f"    {jid}) exit {code} ;;" for jid, code in exit_codes.items())
    fake_python.write_text(
        "#!/bin/bash\n"
        'jid=""\n'
        'while (( $# )); do [[ "$1" == "--jurisdiction-id" ]] && jid="$2"; shift; done\n'
        f'echo "$jid" >> "{started}"\n'
        f'case "$jid" in\n{cases}\n  esac\n'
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
        "append_jev_analyze_flags() { :; }\n"
        f"list_jurisdictions() {{ printf '{listing}'; }}\n"
        f"{_function('analyze_one')}\n{_function('run_analyze')}\n"
        "run_analyze\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        ["bash", "--noprofile", "--norc", str(harness)], capture_output=True, text=True, timeout=60, check=False
    )
    seen = started.read_text(encoding="utf-8").split() if started.exists() else []
    return proc, seen


def test_exit_4_stops_the_stage_after_the_first_jurisdiction(tmp_path: Path) -> None:
    proc, seen = _run(tmp_path, {jid: 4 for jid in JURISDICTIONS})
    assert proc.returncode == 0, proc.stderr
    assert seen == [JURISDICTIONS[0]]
    assert proc.stderr.count(STOP_LINE) == 1
    assert "skipped for" not in proc.stderr and "failed for" not in proc.stderr
    assert (tmp_path / "analyze_billing_stop").is_file()
    # The stage's log ends with the STOP line, and the dashboard's Billing banner (#765) reads it.
    assert (proc.stdout + proc.stderr).strip().splitlines()[-1] == STOP_LINE
    assert bj._BILLING_EXHAUSTED_RE.search(STOP_LINE)


def test_a_stop_in_the_middle_keeps_what_ran_before_it(tmp_path: Path) -> None:
    proc, seen = _run(tmp_path, {JURISDICTIONS[1]: 4})
    assert seen == list(JURISDICTIONS[:2])
    assert proc.stderr.count(STOP_LINE) == 1


def test_parallel_workers_start_no_new_jurisdiction_after_the_stop(tmp_path: Path) -> None:
    proc, seen = _run(tmp_path, {jid: 4 for jid in JURISDICTIONS}, parallel=2)
    assert proc.returncode == 0, proc.stderr
    # At most PARALLEL start: the loop waits for one of them before a third, and by then the stop file exists. (Only
    # one starts when it finishes before the loop reaches the second.)
    assert 1 <= len(seen) <= 2 and set(seen) <= set(JURISDICTIONS[:2])
    assert proc.stderr.count(STOP_LINE) == 1


def test_a_stop_file_left_by_an_earlier_run_does_not_block_this_one(tmp_path: Path) -> None:
    (tmp_path / "analyze_billing_stop").write_text("", encoding="utf-8")
    proc, seen = _run(tmp_path, {})
    assert seen == list(JURISDICTIONS)
    assert STOP_LINE not in proc.stderr
    assert not (tmp_path / "analyze_billing_stop").exists()


@pytest.mark.parametrize(
    ("code", "warning"),
    [
        (1, "WARN: Analyze skipped for spring_lake_3764180 (usually no captions/analysis yet)"),
        (2, "WARN: Analyze failed for spring_lake_3764180 (exit 2)"),
        (5, "WARN: Analyze failed for spring_lake_3764180 (exit 5)"),
    ],
)
def test_other_exit_codes_keep_their_warning_and_the_loop_goes_on(tmp_path: Path, code: int, warning: str) -> None:
    proc, seen = _run(tmp_path, {JURISDICTIONS[0]: code})
    assert seen == list(JURISDICTIONS)
    assert warning in proc.stderr
    assert STOP_LINE not in proc.stderr
    assert not (tmp_path / "analyze_billing_stop").exists()


def test_the_stop_file_name_without_run_dir_is_this_runs_own(tmp_path: Path) -> None:
    """Analyze and reports stages run at once as two processes (Run all); one must not read the other's stop."""
    command = f'set -u; unset RUN_DIR; TMPDIR="{tmp_path}"\n{_stop_file_lines()}\necho "$ANALYZE_BILLING_STOP_FILE $$"'
    out = subprocess.run(
        ["bash", "--noprofile", "--norc", "-c", command], capture_output=True, text=True, timeout=30, check=True
    ).stdout.split()
    assert out[0] == f"{tmp_path}/analyze_billing_stop.{out[1]}"


def test_each_mode_skips_analysis_once_the_stop_file_exists() -> None:
    body = _function("run_each_jurisdiction")
    assert body.count('if [[ ! -e "$ANALYZE_BILLING_STOP_FILE" ]]; then') == 2
    assert 'rm -f "$ANALYZE_BILLING_STOP_FILE"' in body
