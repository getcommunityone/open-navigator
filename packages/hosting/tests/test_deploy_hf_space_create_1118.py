"""#1118: the deploy script creates the Space with a command line the ``hf`` CLI accepts.

``hf repo create`` was removed in huggingface_hub 2.x (the group is ``hf repos``), and ``--space_sdk`` was never an
option (``--space-sdk`` is). The script ends the line with ``|| true``, so a first deploy to a new Space skipped
creating it without stopping. The command line is parsed by the installed CLI with ``--help`` added, so nothing is
sent to the Hub: no network, no token.
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

DEPLOY = Path(__file__).resolve().parents[1] / "scripts" / "huggingface" / "deploy-huggingface.sh"
HF = Path(sys.executable).parent / "hf"


def _create_command() -> list[str]:
    """The script's own Space-creation line, as an argv, with the shell variables given stand-in values."""
    lines = [
        ln for ln in DEPLOY.read_text(encoding="utf-8").splitlines() if re.match(r"\s*hf\s+repos?\s+create\b", ln)
    ]
    assert len(lines) == 1, f"expected one Space-creation line in {DEPLOY.name}, found {len(lines)}"
    line = lines[0].split("||")[0]
    line = line.replace("${HF_USERNAME}", "some-user").replace("${SPACE_NAME}", "some-space")
    assert "$" not in line, f"a shell variable the test does not know: {line}"
    return shlex.split(line)


def test_the_space_is_created_with_hf_repos_create() -> None:
    argv = _create_command()
    assert argv[:3] == ["hf", "repos", "create"]
    assert argv[3] == "some-user/some-space"
    assert argv[4:] == ["--repo-type", "space", "--space-sdk", "docker", "--exist-ok"]


@pytest.mark.skipif(not HF.is_file(), reason="the hf CLI (huggingface_hub) is not installed next to this Python")
def test_the_installed_hf_cli_accepts_the_command_line() -> None:
    """A wrong group or option name makes the CLI exit 2 before it prints help; a good line exits 0."""
    argv = _create_command()
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_UPDATE_CHECK": "1", "HF_TOKEN": ""}
    done = subprocess.run(
        [str(HF), *argv[1:], "--help"], capture_output=True, text=True, timeout=60, check=False, env=env
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Usage: hf repos create" in done.stdout
    assert "No such" not in done.stdout + done.stderr
