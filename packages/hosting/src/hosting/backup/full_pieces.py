"""Copy the local warehouse to the private Google Drive folder a little each night, and carry on where it stopped (#5464).

The last full backup that finished was from 2026-12-02. The next one ran as an untracked script, stopped at piece 53 of
76 on 2026-12-18 and told nobody. This command replaces it::

    python -m hosting.backup.full_pieces --dry-run          # the plan and its size; copies nothing
    python -m hosting.backup.full_pieces --alert            # start a round, or carry on with the unfinished one
    python -m hosting.backup.full_pieces --status           # how far the round is

``warehouse-backup.timer`` runs it every night in the quiet hours, 10:00 p.m. to 1:50 a.m. Central, before the nightly
jobs begin at 2:05.

- **What it copies:** the source data (``--schemas``, default ``bronze``, ``seeds``, ``public`` and ``recovery_*``), which
  can't be made again, and the structure, indexes and keys of the whole database. ``gold``, ``intermediate`` and
  ``staging`` are built from it by dbt; add them with ``--schemas`` for a copy of everything.
- **Pieces and parts.** Small tables travel in bundles, a big table is a piece of its own. Each piece is one ``pg_dump``
  archive cut into parts (``--part-mb``), so a night that runs out of time loses at most one part. The next night uploads
  the parts that are missing.
- **Order.** Structure, then bundles, then the big tables that changed most: if a round stops early, what it has is
  what we would miss most.
- **Checked twice.** The archive is read back with ``pg_restore`` and its rows counted before a byte is uploaded. After
  each upload the size and SHA-256 that Google's server gives must match ours; only then is the local part removed.
- **It never deletes anything on Drive**, and never writes over a file there that differs. A round goes in its own folder,
  ``source_data_<YYYYMMDD>``. Old rounds stay until a person removes them.
- **A new round** starts when the last finished one is ``--every-days`` old (default 7).
- **It only reads the database.** Each dump holds the dbt build lock (``hosting.dbt_guard``), so no rebuild swaps a table
  while it is copied. Uploads don't hold it. At ``--until`` a running dump is dropped and starts again the next night.
- **The folder must be private.** Before a round and before each piece it asks Drive who can open the folder. Anyone but
  the owner, or an owner outside ``--owner-domain``, stops the run.

``--alert`` sends one job alert when a run fails, when a round finishes, and when a round is still unfinished after
``STALE_NIGHTS`` nights. An alert has the job's name and counts, never an error text.

Restore steps: ``web_docs/docs/deployment/backups.md``.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from loguru import logger

from hosting.backup.runtime_tables import newest_pg_dump, split_password
from hosting.dbt_guard import acquire, lock_path

DEFAULT_DEST = "gdrive-work:open-navigator-backups/db"
DEFAULT_HOME = Path.home() / "projects" / "open-navigator-private-backup"
DEFAULT_SCHEMAS = ("bronze", "seeds", "public", "recovery_*")
CENTRAL = ZoneInfo("America/Chicago")
ROUND_RE = re.compile(r"^source_data_(\d{8})$")
#: A table this big is a piece of its own; smaller ones share a bundle of about this size.
BIG_BYTES = 1024**3
STALE_NIGHTS = 5
#: Google's folder check, and one part's upload. A hung command ends instead of holding the night.
RCLONE_TIMEOUT_S = 5 * 60
UPLOAD_TIMEOUT_S = 60 * 60
WINDOWS_DISK = Path("/mnt/c")
JOB = "warehouse-backup"


class OutOfTime(Exception):
    """The night's window is over. Nothing is wrong: the next run carries on."""


@dataclass(frozen=True)
class Table:
    schema: str
    name: str
    bytes: int
    changes: int

    @property
    def pattern(self) -> str:
        return f'"{self.schema}"."{self.name}"'


# -- the plan ----------------------------------------------------------------------------------------------------------


def make_plan(tables: Sequence[Table], sequences: Sequence[tuple[str, str]] = ()) -> list[dict]:
    """The round's pieces in copying order: structure, bundles of small tables, big tables by how much they changed, keys."""
    plan: list[dict] = [{"name": "00_structure", "args": ["--section=pre-data"], "raw": 0}]
    if sequences:
        plan.append(
            {"name": "01_sequences", "args": ["-a", *(x for s, n in sequences for x in ("-t", f'"{s}"."{n}"'))], "raw": 0}
        )
    small = sorted((t for t in tables if t.bytes < BIG_BYTES), key=lambda t: (t.schema, t.name))
    bundle: list[Table] = []
    count: dict[str, int] = {}

    def close() -> None:
        if bundle:
            schema = bundle[0].schema
            count[schema] = count.get(schema, 0) + 1
            plan.append(
                {
                    "name": f"{schema}__bundle_{count[schema]:02d}",
                    "args": ["-a", *(x for t in bundle for x in ("-t", t.pattern))],
                    "tables": [t.pattern for t in bundle],
                    "raw": sum(t.bytes for t in bundle),
                }
            )
            bundle.clear()

    for t in small:
        if bundle and (bundle[0].schema != t.schema or sum(b.bytes for b in bundle) + t.bytes > BIG_BYTES):
            close()
        bundle.append(t)
    close()
    for t in sorted((t for t in tables if t.bytes >= BIG_BYTES), key=lambda t: (-t.changes, -t.bytes, t.name)):
        plan.append({"name": f"{t.schema}__{t.name}", "args": ["-a", "-t", t.pattern], "tables": [t.pattern], "raw": t.bytes})
    plan.append({"name": "99_indexes_and_keys", "args": ["--section=post-data"], "raw": 0})
    return plan


def read_tables(url: str, schemas: Sequence[str]) -> tuple[list[Table], list[tuple[str, str]]]:
    """Every table that holds rows in ``schemas`` (``*`` matches any ending), and the sequences. Read-only."""
    import psycopg2

    likes = [s.replace("_", r"\_").replace("*", "%") for s in schemas]
    with psycopg2.connect(url, options="-c default_transaction_read_only=on -c statement_timeout=60000") as cn:
        cur = cn.cursor()
        cur.execute(
            """SELECT n.nspname, c.relname, pg_table_size(c.oid),
                      coalesce(s.n_tup_ins + s.n_tup_upd + s.n_tup_del, 0)
               FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
               LEFT JOIN pg_stat_user_tables s ON s.relid = c.oid
               WHERE c.relkind = 'r' AND c.relpersistence <> 't' AND n.nspname LIKE ANY (%s)""",
            (likes,),
        )
        tables = [Table(*row) for row in cur.fetchall()]
        cur.execute(
            """SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
               WHERE c.relkind = 'S' AND n.nspname LIKE ANY (%s) ORDER BY 1, 2""",
            (likes,),
        )
        return tables, [(a, b) for a, b in cur.fetchall()]


def still_there(url: str, patterns: Sequence[str]) -> set[str]:
    """Which of these tables exist now. A rebuild can drop one between the plan and its dump."""
    import psycopg2

    with psycopg2.connect(url, options="-c default_transaction_read_only=on -c statement_timeout=60000") as cn:
        cur = cn.cursor()
        cur.execute("SELECT x FROM unnest(%s::text[]) AS x WHERE to_regclass(x) IS NOT NULL", (list(patterns),))
        return {r[0] for r in cur.fetchall()}


# -- the round's record ------------------------------------------------------------------------------------------------


class Round:
    """One round's folder on this machine: ``state.json`` and the parts not on Drive yet."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.path = folder / "state.json"
        self.state: dict = json.loads(self.path.read_text()) if self.path.exists() else {}
        self._lock = threading.Lock()

    @property
    def name(self) -> str:
        return self.folder.name

    @property
    def finished(self) -> bool:
        return bool(self.state.get("finished_at"))

    def save(self) -> None:
        """Whole or not at all: a machine that stops halfway leaves the old record."""
        with self._lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.state, indent=1))
            os.replace(tmp, self.path)

    def pieces(self, *statuses: str) -> list[dict]:
        return [p for p in self.state.get("pieces", []) if not statuses or p["status"] in statuses]

    def line(self) -> str:
        done = self.pieces("done")
        total = self.pieces()
        gb = sum(p.get("bytes", 0) for p in done) / 1e9
        rows = sum(sum(p.get("rows", {}).values()) for p in done)
        return f"{len(done)} of {len(total)} pieces, {rows:,} rows, {gb:.1f} GB"


def rounds(home: Path) -> list[Round]:
    if not home.is_dir():
        return []
    return [Round(p) for p in sorted(home.iterdir()) if ROUND_RE.match(p.name) and (p / "state.json").exists()]


def pick_round(home: Path, now: datetime, every_days: int) -> Round | None:
    """The unfinished round, or a new one when the last finished one is old enough; ``None`` when nothing is due."""
    past = rounds(home)
    if past and not past[-1].finished:
        return past[-1]
    if past:
        last = datetime.fromisoformat(past[-1].state["finished_at"])
        if now - last < timedelta(days=every_days):
            return None
    rnd = Round(home / f"source_data_{now:%Y%m%d}")
    return None if rnd.finished else rnd


# -- Drive -------------------------------------------------------------------------------------------------------------


def rclone(args: Sequence[str], timeout: float = RCLONE_TIMEOUT_S) -> tuple[int, str]:
    """(exit code, stdout). rclone's own message is not kept: it can hold a file name or an address."""
    try:
        done = subprocess.run(["rclone", *args], capture_output=True, text=True, check=False, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, ""
    return done.returncode, done.stdout


Rclone = Callable[..., tuple[int, str]]


def check_private(dest: str, owner_domain: str, run: Rclone = rclone) -> None:
    """Stop unless the top backup folder is owned by ``owner_domain`` and only its owner can open it."""
    remote, _, path = dest.partition(":")
    top = path.strip("/").split("/")[0]
    code, out = run(
        ["lsjson", f"{remote}:", "--dirs-only", "-M", "--drive-metadata-owner", "read", "--drive-metadata-permissions", "read"]
    )
    if code != 0:
        raise ConnectionError("Google Drive could not be read")
    folder = next((d for d in json.loads(out or "[]") if d.get("Name") == top), None)
    if folder is None:
        raise SystemExit(f"STOP: there is no folder {top} on {remote}. Is it signed in to another account?")
    meta = folder.get("Metadata") or {}
    people = json.loads(meta.get("permissions") or "[]")
    who = {(p.get("type"), p.get("role")) for p in people}
    if not (meta.get("owner") or "").endswith(f"@{owner_domain}") or who != {("user", "owner")} or len(people) != 1:
        raise SystemExit(f"STOP: {top} is not private to its owner at {owner_domain}. Nothing was copied.")


def ask_until_private(dest: str, owner_domain: str, run: Rclone = rclone, sleep: Callable[[float], None] = time.sleep) -> None:
    """``check_private``, asked again when the line drops. A folder that isn't private stops the run at once."""
    for wait in (30, 120, 300, None):
        try:
            return check_private(dest, owner_domain, run)
        except ConnectionError:
            if wait is None:
                raise RuntimeError("Google Drive could not be reached") from None
            sleep(wait)


def on_server(remote_file: str, run: Rclone = rclone) -> dict | None:
    """``{"Size", "sha256"}`` as Google's server has it, ``None`` when it isn't there. Raises when Drive can't say."""
    folder, _, name = remote_file.rpartition("/")
    code, out = run(["lsjson", "--hash", "--files-only", folder, "--include", f"/{name}"])
    if code == 3:  # rclone: directory not found
        return None
    if code != 0:
        raise ConnectionError("Google Drive could not be read")
    found = next((f for f in json.loads(out or "[]") if f.get("Name") == name), None)
    return {"Size": found.get("Size"), "sha256": (found.get("Hashes") or {}).get("sha256")} if found else None


def upload_part(local: Path, remote_file: str, part: dict, run: Rclone = rclone, timeout: float = UPLOAD_TIMEOUT_S) -> bool:
    """Copy one part and compare it with the server. True when it is there and the same; the local part is then removed."""

    def same() -> bool:
        there = on_server(remote_file, run)
        if there is None:
            return False
        if there["Size"] != part["bytes"] or there["sha256"] != part["sha256"]:
            raise SystemExit(f"STOP: {Path(remote_file).name} on Drive differs from ours. Neither was changed.")
        return True

    if not same():  # it may be there already: the machine can stop between an upload and its record
        code, _ = run(["copyto", str(local), remote_file, "--immutable", "--retries", "3"], timeout=timeout)
        if code != 0 or not same():
            return False
    part["uploaded"] = True
    local.unlink(missing_ok=True)
    return True


# -- one piece ---------------------------------------------------------------------------------------------------------


def dump_parts(
    command: Sequence[str], env: dict[str, str], folder: Path, name: str, part_bytes: int, deadline: float
) -> tuple[list[dict], str]:
    """Run ``pg_dump`` and cut what it writes into part files. ``([{name, bytes, sha256}], sha256 of the whole)``."""
    for old in folder.glob(f"{name}.dump.*"):
        old.unlink()
    parts: list[dict] = []
    whole = hashlib.sha256()
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
    # A dump waiting on the server writes nothing, so the reading loop alone would not notice the time.
    timer = threading.Timer(max(0.0, deadline - time.time()), proc.kill)
    timer.start()
    out, sha = None, None
    try:
        assert proc.stdout is not None
        while block := proc.stdout.read(1 << 20):
            whole.update(block)
            while block:
                if out is None:
                    parts.append({"name": f"{name}.dump.{len(parts):04d}", "bytes": 0, "uploaded": False})
                    out, sha = (folder / parts[-1]["name"]).open("wb"), hashlib.sha256()
                take, block = block[: part_bytes - parts[-1]["bytes"]], block[part_bytes - parts[-1]["bytes"] :]
                out.write(take)
                sha.update(take)
                parts[-1]["bytes"] += len(take)
                if parts[-1]["bytes"] >= part_bytes:
                    out.close()
                    parts[-1]["sha256"] = sha.hexdigest()
                    out = None
        code = proc.wait()
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        if out is not None:
            out.close()
            parts[-1]["sha256"] = sha.hexdigest()
    if code != 0:
        for part in parts:
            (folder / part["name"]).unlink(missing_ok=True)
        if time.time() >= deadline:
            raise OutOfTime
        raise RuntimeError(f"pg_dump of {name} ended with exit code {code}")
    return parts, whole.hexdigest()


def count_rows(lines: Iterator[bytes]) -> dict[str, int]:
    """Rows per table in the SQL that ``pg_restore -a -f -`` writes."""
    rows: dict[str, int] = {}
    table = None
    for line in lines:
        if table is None:
            if line.startswith(b"COPY "):
                table = line.split(b" ", 2)[1].decode()
                rows.setdefault(table, 0)
        elif line == b"\\.\n":
            table = None
        else:
            rows[table] += 1
    return rows


def read_back(pg_restore: str, files: Sequence[Path]) -> dict[str, int]:
    """Read a whole archive from its parts, as a restore would, and count its rows. Raises when it can't be read."""
    cat = subprocess.Popen(["cat", *map(str, files)], stdout=subprocess.PIPE)
    restore = subprocess.Popen([pg_restore, "-f", "-"], stdin=cat.stdout, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert cat.stdout is not None and restore.stdout is not None
    cat.stdout.close()
    rows = count_rows(iter(restore.stdout))
    if restore.wait() != 0 or cat.wait() != 0:
        raise RuntimeError("an archive could not be read back")
    return rows


# -- the night ---------------------------------------------------------------------------------------------------------


def local_url(env: dict[str, str]) -> str:
    """The local warehouse and nothing else."""
    url = (env.get("NEON_DATABASE_URL_DEV") or "").strip().strip("\"'").replace("+asyncpg", "")
    host = urlparse(url).hostname if url else None
    if host not in ("localhost", "127.0.0.1"):
        raise SystemExit("NEON_DATABASE_URL_DEV must be the local warehouse. Nothing was copied.")
    return url


def end_of_window(until: str, now: datetime) -> datetime:
    """The next time the clock says ``until`` (``HH:MM``, Central)."""
    hour, minute = (int(x) for x in until.split(":"))
    end = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return end if end > now else end + timedelta(days=1)


def enough_room(folder: Path, need: int, min_free: int, windows: Path = WINDOWS_DISK) -> bool:
    """Room for one more piece on the Linux disk, and on the Windows disk its file grows on."""
    disks = [folder, *([windows] if windows.is_dir() else [])]
    return all(shutil.disk_usage(d).free - need >= min_free for d in disks)


def run_night(
    rnd: Round,
    url: str,
    dest: str,
    *,
    deadline: float,
    part_bytes: int,
    uploads: int,
    min_free: int,
    private: Callable[[], None],
    run: Rclone = rclone,
    pg_bin: Path | None = None,
    exists: Callable[[str, Sequence[str]], set[str]] = still_there,
) -> bool:
    """Dump and upload until the round is whole (True) or the window ends (False).

    A piece that fails doesn't hold up the others: it is tried again last, on the next night, and the run ends with an
    error so an alert goes out.
    """
    pg_dump = str(pg_bin / "pg_dump") if pg_bin else newest_pg_dump()
    pg_restore = str(Path(pg_dump).with_name("pg_restore")) if "/" in pg_dump else "pg_restore"
    clean_url, secret = split_password(url)
    env = {**os.environ, **secret}
    target = f"{dest}/{rnd.name}"
    waiting: list[tuple[dict, Future]] = []
    failed: list[str] = []

    def send(part: dict) -> bool:
        for wait in (0, 30, 120, 300):
            if time.time() + wait >= deadline:
                return False
            time.sleep(wait)
            left = max(1.0, deadline - time.time())
            try:
                if upload_part(rnd.folder / part["name"], f"{target}/{part['name']}", part, run, min(left, UPLOAD_TIMEOUT_S)):
                    rnd.save()
                    return True
            except ConnectionError:
                pass  # the line dropped: wait and ask again
        return False

    def settle(piece: dict) -> None:
        if all(p["uploaded"] for p in piece["parts"]):
            piece["status"], piece["at"] = "done", datetime.now(CENTRAL).isoformat(timespec="seconds")
            rnd.save()
            logger.success("{} is on Drive ({:,} bytes). Round: {}", piece["name"], piece["bytes"], rnd.line())

    with ThreadPoolExecutor(uploads) as pool:

        def queue(piece: dict) -> None:
            waiting.extend((piece, pool.submit(send, p)) for p in piece["parts"] if not p["uploaded"])

        def collect(block: bool) -> None:
            for item in list(waiting):
                piece, job = item
                if block or job.done():
                    job.result()  # a file that differs on Drive stops the night here
                    waiting.remove(item)
                    settle(piece)

        try:
            private()
            for piece in rnd.pieces("dumped"):
                queue(piece)
                settle(piece)
            for piece in sorted(rnd.pieces("pending"), key=lambda p: p["failed"]):
                collect(block=False)
                # Our transcripts come out at half their size in the database, everything else at less.
                while not enough_room(rnd.folder, piece["raw"] // 2, min_free):
                    if not waiting:
                        raise RuntimeError("too little free disk space for the next piece")
                    collect(block=True)
                if time.time() >= deadline:
                    raise OutOfTime
                if piece["tables"]:
                    here = exists(url, piece["tables"])
                    if gone := [x for x in piece["tables"] if x not in here]:
                        logger.warning("{}: {} table(s) no longer exist: {}", piece["name"], len(gone), ", ".join(gone))
                        piece["tables"] = [x for x in piece["tables"] if x in here]
                        piece["args"] = ["-a", *(x for t in piece["tables"] for x in ("-t", t))]
                    if not piece["tables"]:
                        settle(piece)
                        continue
                private()
                held = acquire(lock_path(), [JOB, piece["name"]], max(0.0, deadline - time.time()))
                if held is None:
                    raise OutOfTime
                try:
                    began = time.time()
                    command = [
                        "nice", "-n", "10", pg_dump, "-Fc", "--compress=zstd:level=6", "--no-owner", "--no-privileges",
                        "--lock-wait-timeout=300s", *piece["args"], clean_url,
                    ]  # fmt: skip
                    parts, sha = dump_parts(command, env, rnd.folder, piece["name"], part_bytes, deadline)
                    os.close(held)
                    held = None
                    rows = read_back(pg_restore, [rnd.folder / p["name"] for p in parts])
                except RuntimeError as exc:
                    piece["failed"] += 1
                    failed.append(piece["name"])
                    rnd.save()
                    logger.error("{}; going on with the next piece", exc)
                    continue
                finally:
                    if held is not None:
                        os.close(held)
                size = sum(p["bytes"] for p in parts)
                piece.update(status="dumped", parts=parts, sha256=sha, rows=rows, bytes=size)
                rnd.save()
                logger.info("{}: {:,} rows, {:,} bytes, {:.0f} s", piece["name"], sum(rows.values()), size, time.time() - began)
                queue(piece)
            collect(block=True)
        except OutOfTime:
            collect(block=True)
        except BaseException:
            for _, job in waiting:
                job.cancel()
            raise
    if failed:
        raise RuntimeError(f"{len(failed)} piece(s) could not be copied: {', '.join(failed)}")
    return not rnd.pieces("pending", "dumped")


README = """Copy of the open_navigator warehouse's source data, in pieces, made by hosting.backup.full_pieces (#5464).
The pieces were made one after another over one or more nights, so tables can be from different moments.
Rows, sizes and SHA-256 per piece: state.json. Keep private: it holds account tables and people's names.
Restore into an EMPTY LOCAL database, never production. Steps: web_docs/docs/deployment/backups.md
"""


def finish(rnd: Round, dest: str, run: Rclone = rclone) -> None:
    """Put the record beside the pieces, and only then call the round finished."""
    rnd.state["finished_at"] = datetime.now(CENTRAL).isoformat(timespec="seconds")
    (rnd.folder / "README.txt").write_text(README)
    copy = rnd.folder / "state-final.json"
    copy.write_text(json.dumps(rnd.state, indent=1))
    for local, name in ((rnd.folder / "README.txt", "README.txt"), (copy, "state.json")):
        code, _ = run(["copyto", str(local), f"{dest}/{rnd.name}/{name}"])
        if code != 0:
            raise RuntimeError("the round's record could not be copied to Drive")
    rnd.save()


def alert(title: str, text: str, urgent: bool) -> None:
    """One phone alert. A failed send is logged, not raised."""
    try:
        from core_lib.job_watch import send_ntfy

        if not send_ntfy(title, text, urgent):
            logger.info("No JOB_WATCH_NTFY_TOPIC set: alert not sent")
    except Exception as exc:  # noqa: BLE001 - an alert problem never hides the run's own result
        logger.warning("Job alert not sent ({})", type(exc).__name__)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--dest", default=DEFAULT_DEST, help="rclone folder that holds the rounds")
    ap.add_argument("--home", type=Path, default=DEFAULT_HOME, help="private folder on this machine for records and parts")
    ap.add_argument("--schemas", default=",".join(DEFAULT_SCHEMAS), help="comma-separated; * matches any ending")
    ap.add_argument("--until", default="01:50", help="Central time the night ends, HH:MM (default 01:50)")
    ap.add_argument("--every-days", type=int, default=7, help="days from a finished round to the next")
    ap.add_argument("--part-mb", type=int, default=128)
    ap.add_argument("--uploads", type=int, default=3, help="parts uploaded at once")
    ap.add_argument("--min-free-gb", type=int, default=25, help="free disk space always left")
    ap.add_argument("--owner-domain", default="communityone.com")
    ap.add_argument("--alert", action="store_true", help="send a job alert on failure, on finish and when a round is late")
    ap.add_argument("--dry-run", action="store_true", help="show the plan; copy nothing")
    ap.add_argument("--status", action="store_true", help="show how far the round is")
    args = ap.parse_args(argv)
    now = datetime.now(CENTRAL)

    if args.status:
        past = rounds(args.home)
        for rnd in past:
            logger.info("{}: {}, {}", rnd.name, rnd.line(), f"finished {rnd.state['finished_at']}" if rnd.finished else "not finished")
        if not past:
            logger.info("No round yet in {}", args.home)
        return 0

    url = local_url(dict(os.environ))
    if args.dry_run:
        tables, sequences = read_tables(url, args.schemas.split(","))
        plan = make_plan(tables, sequences)
        for piece in plan:
            logger.info("{:<55} {:>8.2f} GB in the database", piece["name"], piece["raw"] / 1e9)
        logger.info("{} pieces, {} tables, {:.0f} GB in the database", len(plan), len(tables), sum(p["raw"] for p in plan) / 1e9)
        return 0

    os.umask(0o077)
    args.home.mkdir(parents=True, exist_ok=True, mode=0o700)
    guard = (args.home / ".full_pieces.lock").open("w")
    try:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        logger.warning("Another backup run is going. Nothing to do.")
        return 0
    try:
        rnd = pick_round(args.home, now, args.every_days)
        if rnd is None:
            logger.info("The last round is less than {} days old. Nothing to do.", args.every_days)
            return 0
        if not rnd.state:
            tables, sequences = read_tables(url, args.schemas.split(","))
            if not tables:
                raise SystemExit("No table found in the schemas asked for. Nothing was copied.")
            rnd.folder.mkdir(mode=0o700, exist_ok=True)
            # Every key is there from the start: an upload thread may be writing the record while a piece is updated.
            blank = {"status": "pending", "parts": [], "rows": {}, "bytes": 0, "sha256": "", "at": "", "failed": 0}
            pieces = [{"tables": [], **p, **blank} for p in make_plan(tables, sequences)]
            rnd.state = {"started_at": now.isoformat(timespec="seconds"), "schemas": args.schemas, "pieces": pieces}
            rnd.save()
        logger.info("{}: {}", rnd.name, rnd.line())
        whole = run_night(
            rnd,
            url,
            args.dest.rstrip("/"),
            deadline=end_of_window(args.until, now).timestamp(),
            part_bytes=args.part_mb * 1024**2,
            uploads=args.uploads,
            min_free=args.min_free_gb * 1024**3,
            private=lambda: ask_until_private(args.dest, args.owner_domain),
        )
        if whole:
            finish(rnd, args.dest.rstrip("/"))
            logger.success("Round finished: {}", rnd.line())
            if args.alert:
                alert("Warehouse backup finished", f"{rnd.line()}, checked on Google Drive. You need to: nothing.", False)
            return 0
        logger.info("Time is up. {}: {}. The next night carries on.", rnd.name, rnd.line())
        nights = (now - datetime.fromisoformat(rnd.state["started_at"])).days
        if args.alert and nights >= STALE_NIGHTS:
            alert("Warehouse backup is late", f"Started {nights} days ago: {rnd.line()}. It carries on tonight.", True)
        return 0
    except BaseException as exc:
        if args.alert:
            text = f"It stopped at {datetime.now(CENTRAL):%-I:%M %p}. It tries again tomorrow night. Look at: journalctl --user -u {JOB}.service"
            alert("Warehouse backup failed", text, True)
        if isinstance(exc, (SystemExit, KeyboardInterrupt)):
            raise
        logger.error("The backup stopped: {}", exc if isinstance(exc, RuntimeError) else type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
