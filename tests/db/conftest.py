"""A throwaway Postgres for tests marked ``db`` (#1662).

The API tests give a route a fake connection and compare SQL text, so a fix that depends on how values are stored
(#1650, #1651) was never run. ``seeded_db`` starts a private cluster in a temp folder, loads ``seed.sql``, hands out
its DSN and removes it. It never connects to a database it did not create: ``DATABASE_URL`` and ``TEST_DATABASE_URL``
are not read. With no Postgres on the machine the tests skip, or fail when ``REQUIRE_DB_TESTS=1`` (CI sets it).
"""

from __future__ import annotations

import glob
import os
import pwd
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

import pytest

SEED = Path(__file__).with_name("seed.sql")


def _bindir() -> Path | None:
    """The folder holding ``initdb`` and ``pg_ctl``: on PATH, or Debian's ``/usr/lib/postgresql/<version>/bin``."""
    on_path = shutil.which("initdb")
    if on_path:
        return Path(on_path).parent
    found = sorted(glob.glob("/usr/lib/postgresql/*/bin/initdb"), key=lambda p: int(p.split("/")[4]))
    return Path(found[-1]).parent if found else None


def _unavailable(reason: str):
    """Skip, or fail when REQUIRE_DB_TESTS=1 so CI can't pass by not running."""
    if os.environ.get("REQUIRE_DB_TESTS") == "1":
        pytest.fail(f"REQUIRE_DB_TESTS=1 but {reason}", pytrace=False)
    pytest.skip(f"db: {reason}")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def seeded_db():
    """DSN of a fresh Postgres loaded with ``tests/db/seed.sql``; the cluster is deleted afterwards."""
    bindir = _bindir()
    if bindir is None:
        _unavailable("no Postgres server binaries (initdb) on this machine")

    # Postgres refuses to run as root (cloud containers do): run the server as the `postgres` user there.
    run_as: dict = {}
    if os.geteuid() == 0:
        try:
            pw = pwd.getpwnam("postgres")
        except KeyError:
            _unavailable("running as root and there is no `postgres` user to run the server as")
        run_as = {"user": pw.pw_uid, "group": pw.pw_gid}

    root = Path(tempfile.mkdtemp(prefix="onav-db-test-"))
    try:
        os.chmod(root, 0o755)
        data, sock = root / "data", root / "sock"
        for d in (data, sock):
            d.mkdir()
            if run_as:
                os.chown(d, run_as["user"], run_as["group"])
        port = _free_port()
        env = {"PATH": os.environ.get("PATH", ""), "LC_ALL": "C", "TZ": "UTC"}

        def run(*args: str) -> None:
            done = subprocess.run(args, env=env, cwd=root, capture_output=True, text=True, timeout=120, **run_as)
            if done.returncode != 0:
                raise RuntimeError(f"{Path(args[0]).name} exited {done.returncode}: {done.stderr.strip()[-600:]}")

        run(str(bindir / "initdb"), "-D", str(data), "-U", "postgres", "-A", "trust", "-E", "UTF8", "--no-sync")
        # Unix socket only: nothing listens on the network. fsync off: the cluster is thrown away.
        options = f"-c listen_addresses='' -c unix_socket_directories={sock} -c port={port} -c fsync=off"
        run(str(bindir / "pg_ctl"), "-D", str(data), "-o", options, "-l", str(data / "server.log"), "-w", "start")
        try:
            run(str(bindir / "psql"), "-h", str(sock), "-p", str(port), "-U", "postgres", "-d", "postgres",
                "-v", "ON_ERROR_STOP=1", "-q", "-f", str(SEED))
            yield f"postgresql://postgres@/postgres?host={sock}&port={port}"
        finally:
            subprocess.run(
                [str(bindir / "pg_ctl"), "-D", str(data), "-m", "immediate", "-w", "stop"],
                env=env, cwd=root, capture_output=True, timeout=60, **run_as,
            )
    finally:
        shutil.rmtree(root, ignore_errors=True)
