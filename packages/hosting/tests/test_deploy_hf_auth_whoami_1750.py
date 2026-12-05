"""Regression tests for #1750: HF deploy script uses `hf auth whoami`."""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
DEPLOY_SCRIPT = (
    REPO_ROOT / "packages" / "hosting" / "scripts" / "huggingface" / "deploy-huggingface.sh"
)


def test_deploy_script_uses_hf_auth_whoami() -> None:
    """Neither `hf whoami` nor `huggingface-cli` auth checks remain in the script."""
    text = DEPLOY_SCRIPT.read_text(encoding="utf-8")
    assert not re.search(r"\bhf\s+whoami\b", text), "Found obsolete `hf whoami` in deploy script"
    assert len(re.findall(r"\bhf\s+auth\s+whoami\b", text)) == 2


def test_hf_auth_commands_parse_with_installed_cli() -> None:
    """Every `hf auth <subcommand>` invoked in the script is accepted by the installed CLI."""
    hf_bin = shutil.which("hf")
    if hf_bin is None:
        pytest.skip("hf CLI not installed in PATH")

    text = DEPLOY_SCRIPT.read_text(encoding="utf-8")
    subcommands = sorted(set(re.findall(r"\bhf\s+(auth\s+[a-z0-9-]+)", text)))
    assert subcommands, "Expected at least one `hf auth` command in deploy script"

    for subcmd in subcommands:
        proc = subprocess.run(
            [hf_bin, *subcmd.split(), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"`hf {subcmd} --help` failed: {proc.stderr}"


def test_logged_in_user_without_hf_token_passes_auth_check(tmp_path: Path) -> None:
    """A logged-in user without HF_TOKEN passes the `hf auth whoami` check."""
    text = DEPLOY_SCRIPT.read_text(encoding="utf-8")
    match = re.search(
        r"(# Authenticate with HuggingFace.*?^fi$)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    assert match is not None, "Could not locate auth block in deploy script"
    auth_block = match.group(1)

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_hf = fake_bin / "hf"
    fake_hf.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1" = "auth" ] && [ "$2" = "whoami" ]; then\n'
        '  echo "test-user"\n'
        "  exit 0\n"
        "fi\n"
        "exit 2\n",
        encoding="utf-8",
    )
    fake_hf.chmod(fake_hf.stat().st_mode | stat.S_IEXEC)

    env = os.environ.copy()
    env.pop("HF_TOKEN", None)
    env["PATH"] = f"{fake_bin}:{env.get('PATH', '')}"

    proc = subprocess.run(
        ["bash", "-c", auth_block],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "Already authenticated as: test-user" in proc.stdout
