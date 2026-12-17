"""A small page on the docs port with one "Start docs" button (#4382).

    python -m hosting.docs_launcher                 # the button page on http://localhost:3000
    python -m hosting.docs_launcher --start-now     # start the docs straight away

The local Docusaurus site can take several GB of memory, and few people have it open. ``start-all.sh`` runs this page in
its place. Pressing the button frees the port and runs ``npm start`` in ``web_docs`` on the same port; the page waits and
then opens the docs page that was asked for. When the docs stop or fail, the button page comes back.

It listens on this machine only, and takes a press only from its own page, not from another website. Ctrl+C stops the
docs; Ctrl+C on the button page ends the program. Local development only: the public docs are built and served elsewhere.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from loguru import logger

START_PATH = "/__start-docs"
LOCAL_HOSTS = {"localhost", "127.0.0.1"}
STOPPED = "The docs site stopped. If you didn’t stop it, the reason is at the end of logs/docs.log."

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Docs are off</title>
<style>
  body { font: 18px/1.5 system-ui, sans-serif; color: #111827; background: #fafaf9; margin: 0; }
  main { max-width: 34rem; margin: 15vh auto 0; padding: 0 1.25rem; }
  h1 { font-size: 1.9rem; margin: 0 0 .5rem; }
  button { font: inherit; font-weight: 700; min-height: 48px; padding: 0 1.5rem; border: 0; border-radius: 12px;
           background: #0f766e; color: #fff; cursor: pointer; }
  button:hover { background: #115e59; } button:disabled { background: #4b5563; cursor: default; }
  button:focus-visible { outline: 3px solid #111827; outline-offset: 3px; }
</style>
</head>
<body>
<main>
  <h1>The docs site is off</h1>
  <p>It stays off to save memory. Starting it takes a minute or two, or longer when this computer is busy.</p>
  <p id="note" role="status">{note}</p>
  <button type="button" id="start">Start docs</button>
</main>
<script>
  const run = '{run}', button = document.getElementById('start'), note = document.getElementById('note')
  async function wait() {
    try {
      const r = await fetch(location.href, { cache: 'no-store' })
      // This page again with the same number: it hasn't closed yet. Anything else: the docs, or the docs failed.
      if (r.headers.get('X-Docs-Launcher') !== run) return location.reload()
    } catch { /* nothing is on the port while the docs start */ }
    setTimeout(wait, 2000)
  }
  button.addEventListener('click', async () => {
    button.disabled = true
    button.textContent = 'Starting…'
    note.textContent = 'This page opens the docs when they are ready.'
    try {
      const r = await fetch('{start}', { method: 'POST' })
      if (!r.ok) throw new Error()
    } catch {
      button.disabled = false
      button.textContent = 'Start docs'
      note.textContent = 'That didn’t work. Reload this page and try again.'
      return
    }
    setTimeout(wait, 2000)
  })
</script>
</body>
</html>
"""


def is_own_page(host: str | None, origin: str | None) -> bool:
    """Whether a press came from this page on this machine. Another website can send one too; its Origin gives it away."""
    if urlsplit(f"//{host or ''}").hostname not in LOCAL_HOSTS:
        return False
    return origin is None or origin == f"http://{host}"


def wait_for_press(port: int, run: int, note: str = "") -> None:
    """Serve the button page until someone presses it, then free the port."""
    pressed = threading.Event()
    page = PAGE.replace("{note}", note).replace("{run}", str(run)).replace("{start}", START_PATH).encode()

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Docs-Launcher", str(run))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self) -> None:
            self._send(503, page)

        do_HEAD = do_GET

        def do_POST(self) -> None:
            if self.path != START_PATH:
                self._send(404, b"")
            elif not is_own_page(self.headers.get("Host"), self.headers.get("Origin")):
                self._send(403, b"")
            else:
                self._send(202, b"")
                pressed.set()

        def log_message(self, *_args: object) -> None:
            pass

    server = _bind(port, Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        pressed.wait()
    finally:
        server.shutdown()
        server.server_close()


def _bind(port: int, handler: type[BaseHTTPRequestHandler], tries: int = 20) -> ThreadingHTTPServer:
    """The port can stay busy for a moment after the docs stop."""
    for attempt in range(tries):
        try:
            return ThreadingHTTPServer(("127.0.0.1", port), handler)
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(0.5)
    raise AssertionError("unreachable")


def _stop(child: subprocess.Popen[bytes]) -> None:
    """npm starts node as its own child, so the whole group is stopped."""
    if child.poll() is not None:
        return
    if os.name == "posix":
        os.killpg(child.pid, signal.SIGTERM)
    else:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(child.pid)], check=False, capture_output=True)
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        child.kill()


def run_docs(port: int, docs_dir: Path) -> None:
    """Run the docs site on ``port`` until it ends or Ctrl+C is pressed."""
    npm = shutil.which("npm")
    if npm is None:
        logger.error("npm was not found, so the docs can't start")
        return
    commands = [[npm, "start", "--", "--port", str(port), "--no-open"]]
    if not (docs_dir / "node_modules").exists():
        commands.insert(0, [npm, "install"])
    for command in commands:
        logger.info("Running {} in {}", " ".join(["npm", *command[1:]]), docs_dir)
        child = subprocess.Popen(command, cwd=docs_dir, start_new_session=os.name == "posix")
        try:
            code = child.wait()
        except KeyboardInterrupt:
            logger.info("Stopping the docs site")
            return
        finally:
            _stop(child)
        if code != 0:
            logger.error("npm {} ended with code {}", command[1], code)
            return


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m hosting.docs_launcher", description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=3000)
    parser.add_argument("--docs-dir", type=Path, default=Path("web_docs"))
    parser.add_argument("--start-now", action="store_true", help="start the docs without waiting for the button")
    args = parser.parse_args(argv)

    def end(_signum: int, _frame: object) -> None:
        sys.exit(0)  # unwinds through run_docs, which stops npm and node

    signal.signal(signal.SIGTERM, end)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, end)

    run, note, start = 0, "", args.start_now
    while True:
        if not start:
            logger.info("The docs site is off. Press Start docs on http://localhost:{}", args.port)
            try:
                wait_for_press(args.port, run, note)
            except KeyboardInterrupt:
                return 0
        run_docs(args.port, args.docs_dir)
        run, note, start = run + 1, STOPPED, False


if __name__ == "__main__":
    raise SystemExit(main())
