"""Copy the local warehouse to the private Google Drive folder a little each night, and carry on where it stopped (#5464).

The last full backup that finished was from 2026-12-02. The next one ran as an untracked script, stopped at piece 53 of
76 on 2026-12-18 and told nobody. This command replaces it::

    python -m hosting.backup.full_pieces --dry-run          # the plan and its size; copies nothing
    python -m hosting.backup.full_pieces --alert            # start a round, or carry on with the unfinished one
    python -m hosting.backup.full_pieces --status           # how far the round is

``warehouse-backup.timer`` runs it every night in the quiet hours, 10:00 p.m. to 1:50 a.m. Central, before the nightly
jobs begin at 2:05.

- **What it copies:** every table except the ones dbt makes again whole from the others. A table in ``gold``,
  ``intermediate`` or ``staging`` is left out only when its model says so (``rebuilt_by_dbt``): not when a loader writes it, a
  model adds to it or reads its own old rows, or it is tagged ``protected_after_drop`` (its inputs are gone or partial, so a
  rebuild would lose rows). A table nobody thought of is copied. Scratch schemas are left out. ``--everything`` adds the
  rebuilt tables too. The structure, indexes and keys are always those of the whole database.
- **Pieces and parts.** Small tables travel in bundles, a big table is a piece of its own. Each piece is one ``pg_dump``
  archive cut into parts (``--part-mb``), so a night that runs out of time loses at most one part. The next night uploads
  the parts that are missing.
- **Order.** Structure, then the source tables, then the tables dbt made that can't be made again. In each, bundles and
  then the big tables that changed most: if a round stops early, what it has is what we would miss most. A round lasts
  several nights, so each night adds the tables made since, and the structure is copied once more at the end, with the
  indexes and keys.
- **Checked twice.** The archive is read back with ``pg_restore`` before a byte is uploaded: its rows are counted, and every
  table of the piece has to be in it. After
  each upload the size and SHA-256 that Google's server gives must match ours; only then is the local part removed.
- **It never deletes anything on Drive**, and never writes over a file there that differs. A round goes in its own folder,
  ``source_data_<YYYYMMDD>``. Old rounds stay until a person removes them.
- **A new round** starts when the last finished one is ``--every-days`` old (default 7).
- **It only reads the database.** Each dump holds the dbt build lock (``hosting.dbt_guard``), so no rebuild swaps a table
  while it is copied. Uploads don't hold it. At ``--until`` a running dump is dropped and starts again the next night.
- **Only in the quiet hours.** It does nothing when ``--until`` is more than ``--max-hours`` away, so a late start can't run
  into the nightly jobs. For a run in the day, give the time it must end: ``--until 14:00``.
- **The folder must be private.** Before a round and before each piece it asks Drive who can open the folder and the one
  above it. Anyone but the owner, or an owner outside ``--owner-domain``, stops the run.

``--check <folder>`` proves a downloaded round is whole, and with ``--restored <database>`` that every row came back.

``--alert`` sends one job alert when a run fails or is stopped, when a round finishes, and when a round is still unfinished after
``STALE_NIGHTS`` nights. An alert has the job's name and counts, never an error text.

Restore steps: ``web_docs/docs/deployment/backups.md``.
"""

from __future__ import annotations

import argparse
import fcntl
import functools
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import BinaryIO
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import yaml
from loguru import logger

from hosting.backup.runtime_tables import newest_pg_dump, split_password
from hosting.dbt_guard import acquire, lock_path

DEFAULT_DEST = "gdrive-work:open-navigator-backups/db"
DEFAULT_HOME = Path.home() / "projects" / "open-navigator-private-backup"
#: Never copied: scratch work and dbt's own test results.
SKIPPED_SCHEMAS = ("scratch*", "perf_scratch", "overnight_preview", "dbt_test__audit")
#: Only here can a table be left out because dbt makes it again.
DBT_SCHEMAS = frozenset({"gold", "intermediate", "staging"})
#: A rebuild of these would lose rows: their inputs are gone or partial (``dbt_project.yml``, #1825).
PROTECTED = "protected_after_drop"
FIRST = ("00_structure", "01_sequences")
#: Copied when every other piece is: the structure as it is at the end of the round, and the indexes and keys.
LAST = {"98_structure_at_the_end": ["--section=pre-data"], "99_indexes_and_keys": ["--section=post-data"]}
CENTRAL = ZoneInfo("America/Chicago")
ROUND_RE = re.compile(r"^source_data_(\d{8})$")
#: A table this big is a piece of its own; smaller ones share a bundle of about this size.
BIG_BYTES = 1024**3
#: The first whole copy takes three to five nights.
STALE_NIGHTS = 10
#: Reading who can open a Drive folder needs this version. Ubuntu's own rclone is older, and a systemd job finds it first.
RCLONE_NEEDED = (1, 66)
#: Google's folder check, and one part's upload. A hung command ends instead of holding the night.
RCLONE_TIMEOUT_S = 5 * 60
UPLOAD_TIMEOUT_S = 60 * 60
#: Seconds before each try to upload a part.
UPLOAD_WAITS = (0, 30, 120, 300)
WINDOWS_DISK = Path("/mnt/c")
#: Left free on it (#5866).
WINDOWS_MIN_FREE = 12 * 1024**3
#: Where WSL keeps the file that holds the Linux disk: a store install, and one made by a newer WSL.
WSL_DISK_FILES = ("Users/*/AppData/Local/Packages/*/LocalState/ext4.vhdx", "Users/*/AppData/Local/wsl/*/ext4.vhdx")
#: How often a running dump looks at the room that is left.
ROOM_CHECK_BYTES = 64 * 1024**2
#: Macros a model calls when its table can be the only copy of its rows.
OWN_SOURCE = re.compile(r"bootstrap_loader_bronze|guard_no_shrink")
JOB = "warehouse-backup"


class OutOfTime(Exception):
    """The night's window is over. Nothing is wrong: the next run carries on."""


class ShortPart(Exception):
    """A part on this machine is gone or isn't what was dumped. Its piece has to be dumped again."""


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


def blank(name: str, args: list[str], tables: Sequence[str] = (), raw: int = 0) -> dict:
    """A piece not copied yet. Every key is there from the start: an upload thread may write the record at any time."""
    return {
        "name": name, "args": args, "tables": list(tables), "raw": raw,
        "status": "pending", "parts": [], "rows": {}, "bytes": 0, "sha256": "", "at": "", "failed": 0, "gone": [],
    }  # fmt: skip


def data_pieces(tables: Sequence[Table], taken: Sequence[str] = ()) -> list[dict]:
    """Bundles of small tables, then big tables by how much they changed. ``taken`` are piece names already used."""
    names = set(taken)
    plan: list[dict] = []
    bundle: list[Table] = []

    def add(name: str, held: Sequence[Table]) -> None:
        names.add(name)
        args = ["-a", *(x for t in held for x in ("-t", t.pattern))]
        plan.append(blank(name, args, [t.pattern for t in held], sum(t.bytes for t in held)))

    def free(stem: str, number: int = 1) -> str:
        while f"{stem}_{number:02d}" in names:
            number += 1
        return f"{stem}_{number:02d}"

    def close() -> None:
        if bundle:
            add(free(f"{bundle[0].schema}__bundle"), bundle)
            bundle.clear()

    for made_by_dbt in (False, True):  # the sources first
        ours = [t for t in tables if (t.schema in DBT_SCHEMAS) == made_by_dbt]
        for t in sorted((t for t in ours if t.bytes < BIG_BYTES), key=lambda t: (t.schema, t.name)):
            if bundle and (bundle[0].schema != t.schema or sum(b.bytes for b in bundle) + t.bytes > BIG_BYTES):
                close()
            bundle.append(t)
        close()
        for t in sorted((t for t in ours if t.bytes >= BIG_BYTES), key=lambda t: (-t.changes, -t.bytes, t.name)):
            name = f"{t.schema}__{t.name}"
            add(name if name not in names else free(name, 2), [t])
    return plan


def make_plan(tables: Sequence[Table], sequences: Sequence[tuple[str, str]] = ()) -> list[dict]:
    """The round's pieces in copying order: structure, the data, and the structure once more with the indexes and keys."""
    plan = [blank(FIRST[0], ["--section=pre-data"])]
    if sequences:
        plan.append(blank(FIRST[1], ["-a", *(x for s, n in sequences for x in ("-t", f'"{s}"."{n}"'))]))
    return [*plan, *data_pieces(tables), *(blank(name, args) for name, args in LAST.items())]


def add_missing(rnd: Round, tables: Sequence[Table]) -> int:
    """Give the round a piece for every table it doesn't hold yet. Loaders and dbt make tables while a round goes on.

    Not once the last structure is copied: a table made later isn't in it, so its rows could not be put back. It goes in
    the next round.
    """
    structure = next(iter(LAST))
    if any(p["name"] == structure and p["status"] != "pending" for p in rnd.pieces()):
        return 0
    held = {t for p in rnd.pieces() for t in p["tables"]}
    names = [p["name"] for p in rnd.pieces()]
    new = data_pieces([t for t in tables if t.pattern not in held], names)
    last = [p for p in rnd.pieces() if p["name"] in LAST]
    last += [blank(name, args) for name, args in LAST.items() if name not in names]
    last.sort(key=lambda p: list(LAST).index(p["name"]))
    rnd.state["pieces"] = [*(p for p in rnd.pieces() if p["name"] not in LAST), *new, *last]
    return sum(len(p["tables"]) for p in new)


def before_last(name: str, last: str) -> bool:
    """Whether ``name`` has to be copied before the ending piece ``last``: all the data, and the structure before the indexes."""
    order = list(LAST)
    return name not in LAST or order.index(name) < order.index(last)


def models_folder() -> Path:
    """``dbt_project/models`` of the checkout this runs in."""
    for start in (Path.cwd(), Path(__file__).resolve()):
        for root in (start, *start.parents):
            if (root / "dbt_project" / "models").is_dir():
                return root / "dbt_project" / "models"
    raise SystemExit("dbt_project/models was not found, so we can't tell which tables dbt makes again. Nothing was copied.")


def not_to_rebuild(project: dict) -> set[str]:
    """Models and folders that ``dbt_project.yml`` tags ``PROTECTED`` or switches off."""
    names: set[str] = set()

    def walk(node: object, name: str) -> None:
        if not isinstance(node, dict):
            return
        tags = node.get("+tags", node.get("tags", []))
        if PROTECTED in ([tags] if isinstance(tags, str) else tags) or node.get("+enabled") is False:
            names.add(name)
        for key, value in node.items():
            walk(value, key)

    walk(project.get("models", {}), "")
    return names


def rebuilt_by_dbt(models: Path) -> set[str]:
    """The tables dbt makes again whole and without loss. When a model doesn't say so plainly, its table is copied."""
    said: dict[str, dict] = {}
    for path in [*models.rglob("*.yml"), *models.rglob("*.yaml")]:
        for model in (yaml.safe_load(path.read_text()) or {}).get("models") or []:
            said[model["name"]] = model.get("config") or {}
    project = models.parent / "dbt_project.yml"
    if not project.is_file():
        raise SystemExit(f"{project} was not found, so we can't tell which tables must not be rebuilt. Nothing was copied.")
    kept = not_to_rebuild(yaml.safe_load(project.read_text()))
    names: set[str] = set()
    twice: set[str] = set()
    for path in models.rglob("*.sql"):
        text, config = path.read_text(), said.get(path.stem, {})
        asked = re.search(r"\bmaterialized\s*=\s*['\"](\w+)['\"]", text)
        whole = (asked[1] if asked else config.get("materialized")) == "table"
        off = re.search(r"\benabled\s*=\s*false", text, re.IGNORECASE) or config.get("enabled") is False
        protected = PROTECTED in text or PROTECTED in str(config.get("tags")) or kept & {path.stem, *path.relative_to(models).parts}
        # its own old rows are a source: read in the query, or put back into an empty bronze table by a hook
        reads_itself = re.search(r"\b(from|join)\s+\{\{-?\s*this\b", text, re.IGNORECASE) or OWN_SOURCE.search(f"{text} {config}")
        if not whole or off or protected or reads_itself:
            continue
        alias = re.search(r"\balias\s*=\s*['\"](\w+)['\"]", text)
        name = alias[1] if alias else config.get("alias") or path.stem
        (twice if name in names else names).add(name)
    if not names:
        raise SystemExit(f"No dbt model that makes a whole table was found in {models}. Nothing was copied.")
    return names - twice


def one_of_a_kind(found: Sequence[Table], rebuilt: set[str]) -> set[str]:
    """``rebuilt`` without the names that two dbt schemas hold: one of the two may be a loader's."""
    names = [t.name for t in found if t.schema in DBT_SCHEMAS]
    return {n for n in rebuilt if names.count(n) < 2}


def worth_copying(table: Table, rebuilt: set[str], everything: bool) -> bool:
    return everything or table.schema not in DBT_SCHEMAS or table.name not in rebuilt


def read_tables(url: str, rebuilt: set[str], everything: bool = False) -> tuple[list[Table], list[tuple[str, str]]]:
    """Every table the round should hold, and the sequences. Read-only. An extension's own tables come with the extension."""
    import psycopg2

    skipped = [s.replace("_", r"\_").replace("*", "%") for s in (*SKIPPED_SCHEMAS, "pg_*", "information_schema")]
    ours = """FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
              LEFT JOIN pg_stat_user_tables s ON s.relid = c.oid
              WHERE c.relkind = %s AND c.relpersistence <> 't' AND NOT n.nspname LIKE ANY (%s)
                AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid AND d.deptype = 'e')"""
    with psycopg2.connect(url, options="-c default_transaction_read_only=on -c statement_timeout=60000") as cn:
        cur = cn.cursor()
        cur.execute(
            f"SELECT n.nspname, c.relname, pg_table_size(c.oid), coalesce(s.n_tup_ins + s.n_tup_upd + s.n_tup_del, 0) {ours}",
            ("r", skipped),
        )
        found = [Table(*row) for row in cur.fetchall()]
        tables = [t for t in found if worth_copying(t, one_of_a_kind(found, rebuilt), everything)]
        cur.execute(f"SELECT n.nspname, c.relname {ours} ORDER BY 1, 2", ("S", skipped))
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
        gone = sum(len(p.get("gone", [])) for p in total)
        return f"{len(done)} of {len(total)} pieces, {rows:,} rows, {gb:.1f} GB" + (f", {gone} table(s) removed before their turn" if gone else "")

    def nights(self, now: datetime) -> int:
        return (now - datetime.fromisoformat(self.state["started_at"])).days if self.state else 0

    def left_over(self, piece: dict) -> int:
        """Bytes of this piece still here from a try that broke off. The next try writes over them."""
        return sum(p.stat().st_size for p in self.folder.glob(f"{piece['name']}.dump.*"))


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


def rclone_version(binary: str) -> tuple[int, ...]:
    try:
        said = subprocess.run([binary, "version"], capture_output=True, text=True, check=False, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return (0,)
    found = re.search(r"rclone v(\d+)\.(\d+)", said)
    return (int(found[1]), int(found[2])) if found else (0,)


@functools.cache
def rclone_bin() -> str:
    """The newest rclone here. A systemd job doesn't have ``~/.local/bin`` on its path, where the newer one is."""
    known = {str(Path.home() / ".local" / "bin" / "rclone"), shutil.which("rclone") or "", "/usr/bin/rclone"}
    best = max((b for b in known if b), key=rclone_version)
    if rclone_version(best) < RCLONE_NEEDED:
        raise SystemExit(f"STOP: rclone {RCLONE_NEEDED[0]}.{RCLONE_NEEDED[1]} or newer is needed. Nothing was copied.")
    return best


def rclone(args: Sequence[str], timeout: float = RCLONE_TIMEOUT_S) -> tuple[int, str]:
    """(exit code, stdout). rclone's own message is not kept: it can hold a file name or an address."""
    try:
        done = subprocess.run([rclone_bin(), *args], capture_output=True, text=True, check=False, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, ""
    return done.returncode, done.stdout


Rclone = Callable[..., tuple[int, str]]


def check_private(dest: str, owner_domain: str, run: Rclone = rclone, made_by_us: str = "") -> None:
    """Stop unless every folder on the way to the rounds is owned by ``owner_domain`` and only its owner can open it.

    ``made_by_us`` is the round's own folder, which isn't there before the first upload.
    """
    remote, _, path = dest.partition(":")
    above = f"{remote}:"
    for name in [*path.strip("/").split("/"), *([made_by_us] if made_by_us else [])]:
        code, out = run(
            ["lsjson", above, "--dirs-only", "-M", "--drive-metadata-owner", "read", "--drive-metadata-permissions", "read"]
        )
        if code != 0:
            raise ConnectionError("Google Drive could not be read")
        folder = next((d for d in json.loads(out or "[]") if d.get("Name") == name), None)
        if folder is None and name == made_by_us:
            return
        if folder is None:
            raise SystemExit(f"STOP: there is no folder {name} in {above}. Is it signed in to another account?")
        meta = folder.get("Metadata") or {}
        people = json.loads(meta.get("permissions") or "[]")
        who = {(p.get("type"), p.get("role")) for p in people}
        if not (meta.get("owner") or "").endswith(f"@{owner_domain}") or who != {("user", "owner")} or len(people) != 1:
            raise SystemExit(f"STOP: {name} is not private to its owner at {owner_domain}. Nothing was copied.")
        above = f"{above}{name}/"


def ask_until_private(
    dest: str, owner_domain: str, run: Rclone = rclone, sleep: Callable[[float], None] = time.sleep, made_by_us: str = ""
) -> None:
    """``check_private``, asked again when the line drops. A folder that isn't private stops the run at once."""
    for pause in (30, 120, 300, None):
        try:
            return check_private(dest, owner_domain, run, made_by_us)
        except ConnectionError:
            if pause is None:
                raise RuntimeError("Google Drive could not be reached") from None
            sleep(pause)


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


def is_whole(local: Path, part: dict) -> bool:
    """The file here is the one that was written: a machine that lost power can leave it short."""
    if not local.is_file() or local.stat().st_size != part["bytes"]:
        return False
    with local.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest() == part["sha256"]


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
        if not is_whole(local, part):
            raise ShortPart(local.name)
        code, _ = run(["copyto", str(local), remote_file, "--immutable", "--retries", "3"], timeout=timeout)
        if code != 0 or not same():
            return False
    part["uploaded"] = True
    local.unlink(missing_ok=True)
    return True


# -- one piece ---------------------------------------------------------------------------------------------------------


def to_disk(out: BinaryIO) -> None:
    """Close a part once it is on the disk, not only in memory: the record is about to say it is there."""
    out.flush()
    os.fsync(out.fileno())
    out.close()


def dump_parts(
    command: Sequence[str],
    env: dict[str, str],
    folder: Path,
    name: str,
    part_bytes: int,
    deadline: float,
    room: Callable[[], bool] = lambda: True,
) -> tuple[list[dict], str]:
    """Run ``pg_dump`` and cut what it writes into part files. ``([{name, bytes, sha256}], sha256 of the whole)``.

    When ``room`` says a disk is under its floor, the dump stops and its parts are removed.
    """
    for old in folder.glob(f"{name}.dump.*"):
        old.unlink()
    parts: list[dict] = []
    whole = hashlib.sha256()
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
    # A dump waiting on the server writes nothing, so the reading loop alone would not notice the time.
    timer = threading.Timer(max(0.0, deadline - time.time()), proc.kill)
    timer.start()
    out, sha = None, None
    unchecked, full = 0, False
    try:
        assert proc.stdout is not None
        while block := proc.stdout.read(1 << 20):
            unchecked += len(block)
            if unchecked >= ROOM_CHECK_BYTES:
                unchecked = 0
                if full := not room():
                    proc.kill()
                    break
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
                    to_disk(out)
                    parts[-1]["sha256"] = sha.hexdigest()
                    out = None
        code = proc.wait()
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        if out is not None:
            to_disk(out)
            parts[-1]["sha256"] = sha.hexdigest()
    if full or code != 0:
        for part in parts:
            (folder / part["name"]).unlink(missing_ok=True)
        if full:
            raise RuntimeError("a disk fell under its floor while it was written")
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


def plain(table: str) -> str:
    """``"bronze"."a"`` and ``bronze.a`` are one table."""
    return table.replace('"', "")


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


def room_for(piece: dict) -> int:
    """Disk space for a piece's archive. Our transcripts come out at half their size in the database, everything else at less."""
    return piece["raw"] // 2


@functools.cache
def wsl_disk_file(windows: Path) -> Path | None:
    """The file on C: that holds the Linux disk. None when there isn't exactly one, as we can't tell which is ours."""
    try:
        found = [p for pattern in WSL_DISK_FILES for p in windows.glob(pattern)]
    except OSError:
        return None
    return found[0] if len(found) == 1 else None


def reserved_room(folder: Path, windows: Path) -> int:
    """Room the Linux disk's file already has on C: that Linux doesn't use. Writing there doesn't make C: any fuller (#6016).

    Only half is counted: some of it is the file system's own, and Linux may pick a new place on its disk instead.
    """
    try:
        disk = wsl_disk_file(windows)
        if disk is None:
            return 0
        info = disk.stat()
        return max(0, min(info.st_size, info.st_blocks * 512) - shutil.disk_usage(folder).used) // 2
    except OSError:
        return 0


def enough_room(folder: Path, need: int, min_free: int, windows: Path = WINDOWS_DISK) -> bool:
    """Room for one more piece on the Linux disk, and on the Windows disk its file grows on, each beside its own floor."""
    if shutil.disk_usage(folder).free - need < min_free:
        return False
    if not windows.is_dir():
        return True
    grows = max(0, need - reserved_room(folder, windows))
    return shutil.disk_usage(windows).free - grows >= min(min_free, WINDOWS_MIN_FREE)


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
    stopping = threading.Event()

    def send(part: dict) -> bool:
        for pause in UPLOAD_WAITS:
            if time.time() + pause >= deadline or stopping.wait(pause):
                return False
            left = max(1.0, deadline - time.time())
            try:
                if upload_part(rnd.folder / part["name"], f"{target}/{part['name']}", part, run, min(left, UPLOAD_TIMEOUT_S)):
                    rnd.save()
                    return True
            except ConnectionError:
                pass  # the line dropped: wait and ask again
        raise RuntimeError("an upload failed four times")

    def settle(piece: dict) -> None:
        if all(p["uploaded"] for p in piece["parts"]):
            piece["status"], piece["at"] = "done", datetime.now(CENTRAL).isoformat(timespec="seconds")
            rnd.save()
            logger.success("{} is on Drive ({:,} bytes). Round: {}", piece["name"], piece["bytes"], rnd.line())

    with ThreadPoolExecutor(uploads) as pool:

        def queue(piece: dict) -> None:
            waiting.extend((piece, pool.submit(send, p)) for p in piece["parts"] if not p["uploaded"])

        def give_up(piece: dict) -> None:
            """A part here isn't what was dumped. Dump the piece again, unless Drive already has some of its parts."""
            jobs = [job for p, job in waiting if p is piece]
            waiting[:] = [item for item in waiting if item[0] is not piece]
            wait([job for job in jobs if not job.cancel()])
            failed.append(piece["name"])
            if any(p["uploaded"] for p in piece["parts"]):
                logger.error("{}: a part here is damaged and others are on Drive. A person has to look at it.", piece["name"])
                return
            piece.update(status="pending", parts=[], rows={}, bytes=0, sha256="")
            rnd.save()
            logger.error("{}: a part here is damaged. It is copied again.", piece["name"])

        def collect(block: bool) -> None:
            for item in list(waiting):
                piece, job = item
                if not any(item is x for x in waiting):
                    continue  # its piece was given up
                if block or job.done():
                    try:
                        job.result()  # a file that differs on Drive stops the night here
                    except ShortPart:
                        give_up(piece)
                        continue
                    waiting.remove(item)
                    settle(piece)

        try:
            private()
            for piece in rnd.pieces("dumped"):
                queue(piece)
                settle(piece)
            for piece in sorted(rnd.pieces("pending"), key=lambda p: (p["name"] in LAST, p["failed"])):
                collect(block=False)
                if piece["name"] in LAST and any(before_last(p["name"], piece["name"]) for p in rnd.pieces("pending")):
                    continue  # the round isn't at its end yet
                need = room_for(piece) - rnd.left_over(piece)
                if not enough_room(rnd.folder, need, min_free):
                    collect(block=True)  # an upload that ends gives its room back
                if not enough_room(rnd.folder, need, min_free):
                    failed.append(piece["name"])  # a smaller piece may still fit
                    logger.error("{}: too little free disk space, {:.0f} GB needed beside the floor", piece["name"], need / 1e9)
                    continue
                if time.time() >= deadline:
                    raise OutOfTime
                private()
                held = acquire(lock_path(), [JOB, piece["name"]], max(0.0, deadline - time.time()))
                if held is None:
                    raise OutOfTime
                try:
                    began = time.time()
                    if piece["tables"]:  # asked with the lock held, so no rebuild can take one away before its dump
                        here = exists(url, piece["tables"])
                        if gone := [x for x in piece["tables"] if x not in here]:
                            logger.warning("{}: {} table(s) no longer exist: {}", piece["name"], len(gone), ", ".join(gone))
                            piece["gone"] = [*piece.get("gone", []), *gone]
                            piece["tables"] = [x for x in piece["tables"] if x in here]
                            piece["args"] = ["-a", *(x for t in piece["tables"] for x in ("-t", t))]
                        if not piece["tables"]:
                            settle(piece)
                            continue
                    command = [
                        "nice", "-n", "10", pg_dump, "-Fc", "--compress=zstd:level=6", "--no-owner", "--no-privileges",
                        "--lock-wait-timeout=300s", *(["--strict-names"] if piece["tables"] else []), *piece["args"], clean_url,
                    ]  # fmt: skip
                    parts, sha = dump_parts(command, env, rnd.folder, piece["name"], part_bytes, deadline, lambda: enough_room(rnd.folder, 0, min_free))
                    os.close(held)
                    held = None
                    rows = read_back(pg_restore, [rnd.folder / p["name"] for p in parts])
                    if lost := {plain(x) for x in piece["tables"]} - {plain(x) for x in rows}:
                        raise RuntimeError(f"{len(lost)} table(s) are not in its archive")
                except OutOfTime:
                    raise
                except Exception as exc:  # noqa: BLE001 - a full disk or a lost connection is this piece's failure, not the night's
                    piece["failed"] += 1
                    failed.append(piece["name"])
                    rnd.save()
                    logger.error("{} failed: {}", piece["name"], exc if isinstance(exc, RuntimeError) else type(exc).__name__)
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
            stopping.set()  # systemd allows 90 seconds from here to the alert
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
    # The time is saved first, so a try after a stop sends the same record and never one that differs.
    rnd.state.setdefault("finishing_at", datetime.now(CENTRAL).isoformat(timespec="seconds"))
    rnd.save()
    rnd.state["finished_at"] = rnd.state["finishing_at"]
    (rnd.folder / "README.txt").write_text(README)
    copy = rnd.folder / "state-final.json"
    copy.write_text(json.dumps(rnd.state, indent=1))
    for local, name in ((rnd.folder / "README.txt", "README.txt"), (copy, "state.json")):
        remote = f"{dest}/{rnd.name}/{name}"
        code, _ = run(["copyto", str(local), remote, "--immutable"])
        there = on_server(remote, run) if code == 0 else None
        if not there or there["sha256"] != hashlib.sha256(local.read_bytes()).hexdigest():
            rnd.state.pop("finished_at")  # so the next night tries again
            raise RuntimeError("the round's record could not be copied to Drive")
    rnd.save()


# -- proof that a copy is whole ----------------------------------------------------------------------------------------


def check_copy(folder: Path) -> list[str]:
    """What is wrong with a round downloaded to ``folder``: unfinished, a part missing, or one that differs. Empty when whole."""
    record = folder / "state.json"
    if not record.exists():
        return ["state.json is missing: this round was never finished, or the download wasn't"]
    state = json.loads(record.read_text())
    wrong = [] if state.get("finished_at") else ["the round was not finished"]
    for piece in state["pieces"]:
        if piece["status"] != "done":
            wrong.append(f"{piece['name']} was not copied")
        for part in piece["parts"]:
            path = folder / part["name"]
            if not path.exists():
                wrong.append(f"{part['name']} is missing")
                continue
            with path.open("rb") as fh:
                if hashlib.file_digest(fh, "sha256").hexdigest() != part["sha256"]:
                    wrong.append(f"{part['name']} differs from what was copied")
    return wrong


def check_restored(folder: Path, url: str) -> list[str]:
    """Tables whose number of rows in the restored database is not the number that was copied."""
    import psycopg2

    state = json.loads((folder / "state.json").read_text())
    wrong = []
    with psycopg2.connect(url, options="-c default_transaction_read_only=on") as cn:
        cur = cn.cursor()
        for table, copied in ((t, n) for p in state["pieces"] for t, n in p["rows"].items()):
            cur.execute("SELECT to_regclass(%s) IS NOT NULL", (table,))
            if not cur.fetchone()[0]:
                wrong.append(f"{table} is missing")
                continue
            cur.execute(f"SELECT count(*) FROM {table}")  # the name is pg_dump's own, quoted as it needs to be
            restored = cur.fetchone()[0]
            if restored != copied:
                wrong.append(f"{table}: {restored:,} rows restored, {copied:,} copied")
    return wrong


def prove(folder: Path, restored: str | None) -> int:
    wrong = check_copy(folder)
    if not wrong and restored:
        wrong = check_restored(folder, restored)
    for line in wrong:
        logger.error(line)
    if wrong:
        return 1
    for piece in json.loads((folder / "state.json").read_text())["pieces"]:
        for table in piece.get("gone", []):
            logger.warning("{} was removed from the warehouse before its turn, so it is not in this copy", table)
    logger.success("Every part is there and unchanged{}.", ", and every table has the rows that were copied" if restored else "")
    return 0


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
    ap.add_argument("--everything", action="store_true", help="copy the tables dbt makes again as well")
    ap.add_argument("--until", default="01:50", help="Central time the run ends, HH:MM (default 01:50)")
    ap.add_argument("--max-hours", type=float, default=4, help="do nothing when --until is further away than this")
    ap.add_argument("--every-days", type=int, default=7, help="days from a finished round to the next")
    ap.add_argument("--part-mb", type=int, default=128)
    ap.add_argument("--uploads", type=int, default=3, help="parts uploaded at once")
    ap.add_argument("--min-free-gb", type=int, default=20, help="space always left on the Linux disk (C: has its own floor, WINDOWS_MIN_FREE)")
    ap.add_argument("--owner-domain", default="communityone.com")
    ap.add_argument("--alert", action="store_true", help="send a job alert on failure, on finish and when a round is late")
    ap.add_argument("--dry-run", action="store_true", help="show the plan; copy nothing")
    ap.add_argument("--status", action="store_true", help="show how far the round is")
    ap.add_argument("--check", type=Path, metavar="FOLDER", help="prove a downloaded round is whole; copies nothing")
    ap.add_argument("--restored", metavar="DATABASE", help="with --check: compare every table's rows in this database")
    args = ap.parse_args(argv)
    now = datetime.now(CENTRAL)

    if args.check:
        return prove(args.check, args.restored)
    if args.status:
        past = rounds(args.home)
        for rnd in past:
            logger.info("{}: {}, {}", rnd.name, rnd.line(), f"finished {rnd.state['finished_at']}" if rnd.finished else "not finished")
        if not past:
            logger.info("No round yet in {}", args.home)
        return 0
    if args.dry_run:
        tables, sequences = read_tables(local_url(dict(os.environ)), rebuilt_by_dbt(models_folder()), args.everything)
        plan = make_plan(tables, sequences)
        for piece in plan:
            logger.info("{:<55} {:>8.2f} GB in the database", piece["name"], piece["raw"] / 1e9)
        logger.info("{} pieces, {} tables, {:.0f} GB in the database", len(plan), len(tables), sum(p["raw"] for p in plan) / 1e9)
        home = next(p for p in (args.home, *args.home.parents) if p.is_dir())
        for piece in plan:
            if not enough_room(home, room_for(piece), args.min_free_gb * 1024**3):
                logger.warning("{} needs {:.0f} GB of room and {} GB left free: it can't be copied today", piece["name"], room_for(piece) / 1e9, args.min_free_gb)
        return 0

    # A stop from systemd becomes an exception, so the alert goes out.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("Stopped before the night was over."))
    try:
        return one_night(args, now)
    except BaseException as exc:
        if args.alert:
            text = f"It stopped at {datetime.now(CENTRAL):%-I:%M %p}. It tries again tomorrow night. Look at: journalctl --user -u {JOB}.service"
            alert("Warehouse backup failed", text, True)
        if isinstance(exc, (SystemExit, KeyboardInterrupt)):
            raise
        logger.error("The backup stopped: {}", exc if isinstance(exc, RuntimeError) else type(exc).__name__)
        return 1


def one_night(args: argparse.Namespace, now: datetime) -> int:
    url = local_url(dict(os.environ))
    os.umask(0o077)
    args.home.mkdir(parents=True, exist_ok=True, mode=0o700)
    guard = (args.home / ".full_pieces.lock").open("w")
    try:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        logger.warning("Another backup run is going. Nothing to do.")
        return 0
    rnd = pick_round(args.home, now, args.every_days)
    if rnd is None:
        logger.info("The last round is less than {} days old. Nothing to do.", args.every_days)
        return 0

    def say_if_late() -> None:
        if args.alert and rnd.nights(now) >= STALE_NIGHTS:
            text = f"Started {rnd.nights(now)} days ago: {rnd.line()}. It carries on tomorrow night."
            alert("Warehouse backup is late", text, True)

    end = end_of_window(args.until, now)
    if end - now > timedelta(hours=args.max_hours):
        logger.info("Outside the quiet hours: {} is more than {:g} hours away. Nothing to do.", args.until, args.max_hours)
        say_if_late()
        return 0
    everything = args.everything or rnd.state.get("everything", False)
    tables, sequences = read_tables(url, rebuilt_by_dbt(models_folder()), everything)
    if not tables:
        raise RuntimeError("no table was found to copy")
    if rnd.state:
        if added := add_missing(rnd, tables):
            logger.info("{} table(s) were not in the round yet and are now", added)
    else:
        rnd.folder.mkdir(mode=0o700, exist_ok=True)
        rnd.state = {"started_at": now.isoformat(timespec="seconds"), "pieces": make_plan(tables, sequences)}
    rnd.state["everything"] = everything
    rnd.save()
    logger.info("{}: {}", rnd.name, rnd.line())
    whole = run_night(
        rnd,
        url,
        args.dest.rstrip("/"),
        deadline=end.timestamp(),
        part_bytes=args.part_mb * 1024**2,
        uploads=args.uploads,
        min_free=args.min_free_gb * 1024**3,
        private=lambda: ask_until_private(args.dest, args.owner_domain, made_by_us=rnd.name),
    )
    if whole:
        finish(rnd, args.dest.rstrip("/"))
        logger.success("Round finished: {}", rnd.line())
        if args.alert:
            alert("Warehouse backup finished", f"{rnd.line()}, checked on Google Drive. You need to: nothing.", False)
        return 0
    logger.info("Time is up. {}: {}. The next night carries on.", rnd.name, rnd.line())
    say_if_late()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
