"""#3966: one bad line in ``.env`` must not stop a video step or put its contents in the log.

Runs the real ``youtube_run_priority_states_last_n.sh`` in a temporary folder with a fake interpreter. No network, no
database.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

SCRIPT = "packages/scrapers/scripts/youtube_run_priority_states_last_n.sh"
REPO = Path(__file__).resolve().parents[1]
# Not a key: a made-up word standing in for a value pasted without its name.
STRAY = "pasted-value-without-a-name"


def _run(tmp_path: Path, env_file: str) -> subprocess.CompletedProcess[str]:
    script = tmp_path / SCRIPT
    script.parent.mkdir(parents=True)
    shutil.copy(REPO / SCRIPT, script)
    (tmp_path / ".env").write_text(env_file, encoding="utf-8")
    python = tmp_path / "fake-python"
    python.write_text(
        '#!/bin/bash\necho "FIRST=${FIRST-} QUOTED=${QUOTED-} EXPORTED=${EXPORTED-} LAST=${LAST-}" >&2\n',
        encoding="utf-8",
    )
    python.chmod(0o755)
    return subprocess.run(
        ["bash", "--noprofile", "--norc", str(script), "catalog"],
        env={
            "PATH": "/usr/bin:/bin",
            "PYTHON": str(python),
            "DRY_RUN": "1",
            "STATES": "HI",
        },
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


GOOD = "# settings\nFIRST=one\n\nQUOTED='two words'\nexport EXPORTED=three\n"


def test_a_line_with_no_name_is_skipped_and_never_printed(tmp_path: Path) -> None:
    done = _run(tmp_path, f"{GOOD}{STRAY}\nLAST=four\n")
    out = done.stdout + done.stderr
    assert done.returncode == 0, out
    assert "WARNING: .env line 6 has no NAME= in front of it; skipped." in out
    assert STRAY not in out
    assert "FIRST=one QUOTED=two words EXPORTED=three LAST=four" in out


def test_a_value_with_an_unquoted_space_does_not_stop_the_job_or_print(
    tmp_path: Path,
) -> None:
    done = _run(tmp_path, f"FIRST=one\nBROKEN=a {STRAY}\nLAST=four\n")
    out = done.stdout + done.stderr
    assert done.returncode == 0, out
    assert STRAY not in out
    assert "FIRST=one" in out and "LAST=four" in out


def test_a_good_file_gives_no_warning(tmp_path: Path) -> None:
    done = _run(tmp_path, f"{GOOD}LAST=four\n")
    out = done.stdout + done.stderr
    assert done.returncode == 0, out
    assert "WARNING" not in out
    assert "FIRST=one QUOTED=two words EXPORTED=three LAST=four" in out
