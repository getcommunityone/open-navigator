"""#3031: the analyze launcher names its step to the budget check and to the worker's usage rows.

Runs the real ``analyze_one`` shell function with a fake interpreter. No network, no database, no model.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "packages/scrapers/scripts/youtube_run_priority_states_last_n.sh"


def _function(name: str) -> str:
    match = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", SCRIPT.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL)
    assert match, f"{name} not found"
    return match.group(0)


@pytest.mark.parametrize(
    ("tier", "part2", "step"),
    [("light", "", "analyze-light"), ("light", "1", "reports-light"), ("full", "", "analyze-full"), ("full", "1", "reports-full")],
)
def test_step_reaches_the_check_and_the_worker(tmp_path: Path, tier: str, part2: str, step: str) -> None:
    seen = tmp_path / "seen.txt"
    fake = tmp_path / "fake_python.sh"
    fake.write_text(
        "#!/bin/bash\n"
        'if [[ "$2" == "llm.usage.budget" ]]; then\n'
        '  while (( $# )); do [[ "$1" == "--step" ]] && echo "check:$2" >> "' + str(seen) + '"; shift; done\n'
        '  echo "within budget"; exit 0\n'
        "fi\n"
        'echo "worker:${LLM_USAGE_STEP:-}" >> "' + str(seen) + '"\n'
        "exit 0\n",
        encoding="utf-8",
    )
    fake.chmod(0o755)
    stop_line = "\n".join(
        ln for ln in SCRIPT.read_text(encoding="utf-8").splitlines() if ln.startswith("ANALYZE_BILLING_STOP_FILE=")
    )
    harness = tmp_path / "harness.sh"
    harness.write_text(
        "#!/bin/bash\nset -euo pipefail\n"
        f'PYTHON="{fake}"\nN=10\nRUN_DIR="{tmp_path}"\n{stop_line}\n'
        f'ANALYZE_TIER={tier}\nPART2_ONLY="{part2}"\n'
        "append_jev_analyze_flags() { :; }\n"
        f"{_function('analyze_one')}\n"
        "analyze_one NC test_place_nc 'Test Place'\n",
        encoding="utf-8",
    )
    proc = subprocess.run(["bash", "--noprofile", "--norc", str(harness)], capture_output=True, text=True, timeout=60, check=False)
    assert proc.returncode == 0, proc.stderr
    assert seen.read_text(encoding="utf-8").split() == [f"check:{step}", f"worker:{step}"]
