"""#787: start-all.sh clears its ports, starts unattended, and fails loudly if a service is down.

Runs a copy of the script against fake services (tiny Python web servers) on free ports, in the
no-tmux mode, so it needs no real API, Node or tmux.
"""

from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import ClassVar

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "start-all.sh"

pytestmark = pytest.mark.skipif(
    not all(shutil.which(c) for c in ("bash", "curl", "lsof")),
    reason="needs bash, curl and lsof",
)


def _free_ports(n: int) -> list[int]:
    """n different free ports (#5255).

    Every socket stays open until all n are bound. Closing each one before the next bind let the
    OS hand out the same port twice (the API and the docs both got 50395 on PR #5246).
    """
    socks = []
    try:
        for _ in range(n):
            s = socket.socket()
            s.bind(("127.0.0.1", 0))
            socks.append(s)
        return [s.getsockname()[1] for s in socks]
    finally:
        for s in socks:
            s.close()


FAKE_MAIN = """
import http.server, os, socketserver
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"api")
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
socketserver.TCPServer(("127.0.0.1", int(os.environ["START_ALL_API_PORT"])), H).serve_forever()
"""

FAKE_NPM = """#!/bin/bash
# fake npm: `run dev` is the web app, `start` is the docs site
if [ "$2" = "dev" ]; then
  [ -n "$FAKE_WEB_FAIL" ] && { echo "vite: cannot find module x"; exit 1; }
  exec {py} -m http.server "$START_ALL_WEB_PORT" --bind 127.0.0.1
else
  exec {py} -m http.server "$START_ALL_DOCS_PORT" --bind 127.0.0.1
fi
"""


FAKE_TMUX = """#!/bin/bash
# fake tmux: write down the call, do nothing, answer as tmux does when the session does not exist
echo "$*" >> "$FAKE_TMUX_LOG"
exit 1
"""

TEST_SESSION = f"start-all-test-{os.getpid()}"


def _tmux_calls(env) -> list[str]:
    log = Path(env["FAKE_TMUX_LOG"])
    return log.read_text().splitlines() if log.exists() else []


@pytest.fixture()
def sandbox(tmp_path):
    repo = tmp_path / "repo"
    (repo / ".venv" / "bin").mkdir(parents=True)
    (repo / ".venv" / "bin" / "activate").write_text("")
    (repo / "web_app" / "node_modules").mkdir(parents=True)
    (repo / "web_docs" / "node_modules").mkdir(parents=True)
    shutil.copy(SCRIPT, repo / "start-all.sh")
    hosting = repo / "packages" / "hosting" / "src" / "hosting"
    hosting.mkdir(parents=True)
    for name in ("__init__.py", "docs_launcher.py"):
        shutil.copy(ROOT / "packages/hosting/src/hosting" / name, hosting / name)
    (repo / "main.py").write_text(FAKE_MAIN)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    py = sys.executable
    (bin_dir / "python").write_text(f'#!/bin/bash\nexec {py} "$@"\n')
    (bin_dir / "npm").write_text(FAKE_NPM.replace("{py}", py))
    # A stand-in tmux, first on PATH: it records what it is asked and reaches no tmux server (#1753). Without it
    # the script found the developer's real tmux and ended their running `open-navigator` session.
    (bin_dir / "tmux").write_text(FAKE_TMUX)
    for f in bin_dir.iterdir():
        f.chmod(0o755)
    api_port, web_port, docs_port = _free_ports(3)
    ports = {"API": api_port, "WEB": web_port, "DOCS": docs_port}
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "START_ALL_NO_TMUX": "1",
        "START_ALL_SESSION": TEST_SESSION,
        "FAKE_TMUX_LOG": str(tmp_path / "tmux-calls.log"),
        "START_ALL_WAIT_SECONDS": "10",
        **{f"START_ALL_{k}_PORT": str(v) for k, v in ports.items()},
    }
    yield repo, env, ports
    for pidfile in (repo / "logs").glob("*.pid") if (repo / "logs").exists() else []:
        try:
            os.kill(int(pidfile.read_text().strip()), signal.SIGKILL)
        except (OSError, ValueError):
            pass


def _run(repo, env, *args, timeout=60):
    return subprocess.run(
        ["bash", "start-all.sh", *args],
        cwd=repo,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _status(port: int) -> str:
    out = subprocess.run(
        ["curl", "-s", "-o", "/dev/null", "-m", "2", "-w", "%{http_code}", f"http://127.0.0.1:{port}/"],
        capture_output=True,
        text=True,
    )
    return out.stdout


def test_starts_everything_unattended_and_reports_ok(sandbox):
    repo, env, ports = sandbox
    done = _run(repo, env)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "OK" in done.stdout and "FAILED" not in done.stdout
    assert _status(ports["API"]) == "200"
    assert _status(ports["WEB"]) == "200"
    assert _status(ports["DOCS"]) == "503"  # the button page, not the docs (#4382)
    assert "press Start docs" in done.stdout


def test_clears_a_stale_process_holding_a_port(sandbox):
    repo, env, ports = sandbox
    stale = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(ports["WEB"]), "--bind", "127.0.0.1"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(1)
        assert _status(ports["WEB"]) == "200"
        done = _run(repo, env)
        assert done.returncode == 0, done.stdout + done.stderr
        assert "is in use" in done.stdout
        assert stale.wait(timeout=10) is not None  # the stale process was stopped
        assert _status(ports["WEB"]) == "200"  # and a new one answers
    finally:
        stale.kill()


def test_a_dead_web_app_fails_loudly_with_its_log(sandbox):
    repo, env, _ = sandbox
    env["FAKE_WEB_FAIL"] = "1"
    env["START_ALL_WAIT_SECONDS"] = "4"
    done = _run(repo, env)
    assert done.returncode != 0
    assert "FAILED" in done.stdout and "Web app" in done.stdout
    assert "cannot find module x" in done.stdout  # the log lines are shown


def test_with_docs_starts_the_docs_and_stopping_the_launcher_stops_them(sandbox):
    repo, env, ports = sandbox
    done = _run(repo, env, "--with-docs")
    assert done.returncode == 0, done.stdout + done.stderr
    assert _status(ports["DOCS"]) == "200"
    os.kill(int((repo / "logs" / "docs.pid").read_text()), signal.SIGTERM)
    time.sleep(2)
    assert _status(ports["DOCS"]) == "000"


def test_no_docs_flag_skips_docs(sandbox):
    repo, env, ports = sandbox
    done = _run(repo, env, "--no-docs")
    assert done.returncode == 0, done.stdout + done.stderr
    assert _status(ports["DOCS"]) == "000"


def test_running_twice_replaces_the_first_copy(sandbox):
    repo, env, ports = sandbox
    assert _run(repo, env).returncode == 0
    first = int((repo / "logs" / "api.pid").read_text().strip())
    assert _run(repo, env).returncode == 0
    second = int((repo / "logs" / "api.pid").read_text().strip())
    assert first != second
    with pytest.raises(OSError):
        os.kill(first, 0)  # the old API is gone
    assert _status(ports["API"]) == "200"


def test_vite_refuses_to_hop_ports():
    cfg = (ROOT / "web_app" / "vite.config.ts").read_text(encoding="utf-8")
    assert "strictPort: true" in cfg


def test_stops_a_stuck_vite_that_holds_no_port_but_only_inside_this_repo(sandbox, tmp_path):
    """#789: a Vite hung during startup never binds 5173, so port cleanup alone misses it."""
    repo, env, _ = sandbox
    cmd = ["bash", "-c", "exec -a 'node vite' sleep 300"]
    inside = subprocess.Popen(cmd, cwd=repo / "web_app")  # stuck dev server in this repo
    outside = subprocess.Popen(cmd, cwd=tmp_path)  # a vite belonging to some other project
    try:
        time.sleep(0.5)
        done = _run(repo, env)
        assert done.returncode == 0, done.stdout + done.stderr
        assert "leftover dev processes" in done.stdout
        assert inside.wait(timeout=10) is not None  # stopped
        assert outside.poll() is None  # untouched
    finally:
        inside.kill()
        outside.kill()



def test_a_run_only_ever_names_its_own_tmux_session(sandbox):
    """#1753: the script ended the real `open-navigator` session from inside this test's sandbox."""
    repo, env, _ = sandbox
    assert _run(repo, env).returncode == 0
    calls = _tmux_calls(env)
    assert calls == [f"kill-session -t {TEST_SESSION}"]  # an old session of its own name is ended, nothing else
    assert not any("open-navigator" in call for call in calls)


def test_the_session_name_defaults_to_open_navigator(sandbox):
    repo, env, _ = sandbox
    del env["START_ALL_SESSION"]
    assert _run(repo, env).returncode == 0
    assert _tmux_calls(env) == ["kill-session -t open-navigator"]  # the fake tmux: no real session is touched


class _ReusingSocket:
    """A socket stand-in that, like the OS can, hands out the lowest port no open socket holds."""

    held: ClassVar[set[int]] = set()

    def __init__(self):
        self.port = None

    def bind(self, addr):
        port = 50000
        while port in _ReusingSocket.held:
            port += 1
        self.port = port
        _ReusingSocket.held.add(port)

    def getsockname(self):
        return ("127.0.0.1", self.port)

    def close(self):
        _ReusingSocket.held.discard(self.port)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def test_free_ports_are_different_even_when_the_os_reuses_a_closed_port(monkeypatch):
    """#5255: the fixture's three ports never collide."""
    _ReusingSocket.held = set()
    monkeypatch.setattr(socket, "socket", _ReusingSocket)
    ports = _free_ports(3)
    assert len(set(ports)) == 3
    assert _ReusingSocket.held == set()  # every socket was closed afterwards
