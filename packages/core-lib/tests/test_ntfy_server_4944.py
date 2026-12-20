"""Self-hosted ntfy server unit and config: private by default, loopback only, pinned image (#4944)."""

from __future__ import annotations

import re
from pathlib import Path

SYSTEMD = Path(__file__).resolve().parents[1] / "systemd"
UNIT = (SYSTEMD / "ntfy-server.service").read_text()
CONFIG = (SYSTEMD / "ntfy-server.yml").read_text()


def _settings(text: str) -> dict[str, str]:
    """Top-level `key: value` lines of the ntfy server.yml, comments skipped."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].rstrip()
        if not line or line.startswith(" "):
            continue
        key, _, value = line.partition(":")
        out[key.strip()] = value.strip().strip('"')
    return out


def test_port_is_published_on_loopback_only():
    ports = re.findall(r"^\s*-p\s+(\S+)", UNIT, flags=re.MULTILINE)
    assert ports, "the unit publishes the server's port"
    assert all(p.startswith("127.0.0.1:") for p in ports), ports


def test_image_is_pinned_to_a_release():
    image = re.search(r"binwiederhier/ntfy(:\S+)?", UNIT)
    assert image and image.group(1), "image has a tag"
    assert re.fullmatch(r":v\d+\.\d+\.\d+", image.group(1)), image.group(0)


def test_nobody_reads_or_writes_without_a_login():
    s = _settings(CONFIG)
    assert s["auth-default-access"] == "deny-all"
    assert s["enable-signup"] == "false"
    assert s["auth-file"].startswith("/var/lib/ntfy/")


def test_no_relay_through_ntfy_sh_and_no_secret_in_git():
    s = _settings(CONFIG)
    assert "upstream-base-url" not in s, (
        "Android only: no message passes through ntfy.sh"
    )
    for text in (UNIT, CONFIG):
        assert "tk_" not in text, "tokens live in the auth file, never in git"
        assert not re.search(r"(?i)password\s*[:=]", text)


def test_data_and_base_url_stay_outside_git():
    assert "-v %h/.local/share/open-navigator/ntfy:/var/lib/ntfy" in UNIT
    assert "EnvironmentFile=-%h/.config/open-navigator/ntfy/server.env" in UNIT
    assert "NTFY_BASE_URL=${NTFY_BASE_URL}" in UNIT
    assert "base-url" not in _settings(CONFIG), "base-url comes from server.env"
