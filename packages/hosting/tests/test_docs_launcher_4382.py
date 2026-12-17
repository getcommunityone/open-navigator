"""hosting.docs_launcher (#4382): the button page, the press, and the return after the docs stop. A stand-in npm."""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from hosting.docs_launcher import START_PATH, STOPPED, is_own_page

SRC = Path(__file__).resolve().parents[1] / "src"
pytestmark = pytest.mark.skipif(os.name != "posix", reason="the stand-in npm is a shell script")


def _ask(port: int, path: str = "/", method: str = "GET", **headers: str) -> tuple[int, dict, str]:
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status, dict(r.headers), r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode()
    except OSError:
        return 0, {}, ""


def _until(port: int, status: int, text: str = "", seconds: float = 20) -> tuple[int, dict, str]:
    end = time.monotonic() + seconds
    while True:
        got = _ask(port)
        if (got[0] == status and text in got[2]) or time.monotonic() > end:
            return got
        time.sleep(0.2)


@pytest.fixture()
def launcher(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    docs, bin_dir = tmp_path / "web_docs", tmp_path / "bin"
    (docs / "node_modules").mkdir(parents=True)
    (docs / "index.html").write_text("the real docs")
    bin_dir.mkdir()
    npm = bin_dir / "npm"
    npm.write_text(
        f'#!/bin/bash\necho "$*" >> {tmp_path}/calls\n'
        f'{sys.executable} -m http.server "$4" --bind 127.0.0.1 &\necho $! > {tmp_path}/site.pid\nwait\n'
    )
    npm.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "PYTHONPATH": str(SRC)}
    proc = subprocess.Popen(
        [sys.executable, "-m", "hosting.docs_launcher", "--port", str(port), "--docs-dir", str(docs)], env=env
    )
    yield port, tmp_path, proc
    proc.terminate()
    proc.wait(timeout=20)
    assert _ask(port)[0] == 0  # ending the page ends the docs too


def test_button_starts_the_docs_and_comes_back_when_they_stop(launcher) -> None:
    port, tmp, _ = launcher
    status, headers, body = _until(port, 503)
    assert status == 503 and headers["X-Docs-Launcher"] == "0"
    assert ">Start docs</button>" in body and STOPPED not in body
    assert _ask(port, "/docs/development/start-all")[0] == 503  # any docs address shows the button
    assert not (tmp / "calls").exists()  # nothing starts until the press

    assert _ask(port, START_PATH, "POST", Origin=f"http://127.0.0.1:{port}")[0] == 202
    assert _until(port, 200)[2] == "the real docs"
    assert (tmp / "calls").read_text().strip() == f"start -- --port {port} --no-open"

    os.kill(int((tmp / "site.pid").read_text()), signal.SIGTERM)
    status, headers, body = _until(port, 503)
    assert status == 503 and headers["X-Docs-Launcher"] == "1" and STOPPED in body


def test_another_website_cannot_start_the_docs(launcher) -> None:
    port, tmp, _ = launcher
    _until(port, 503)
    assert _ask(port, START_PATH, "POST", Origin="https://example.org")[0] == 403
    assert _ask(port, START_PATH, "POST", Host="example.org")[0] == 403
    assert _ask(port, "/other", "POST")[0] == 404
    assert not (tmp / "calls").exists()


def test_only_this_machines_own_page_counts() -> None:
    assert is_own_page("localhost:3000", "http://localhost:3000") and is_own_page("127.0.0.1:3000", None)
    assert not is_own_page("localhost:3000", "http://localhost:5173")
    assert not is_own_page(None, None) and not is_own_page("evil.test:3000", "http://evil.test:3000")
