"""Offload Discover's free website reads to Azure Blob JSONL batches with local fallback (#4687).

No database runs in Azure. This module splits candidate places by a deterministic hash of each website's host so
one host is never read from both machines at once, writes ``todo/<batch>.jsonl`` batches with a lease expiry, and
imports ``done/<batch>.jsonl`` results back into the existing ``site_checked_at`` / found-channel path.

Only website reads are offloaded: guessed YouTube handles, YouTube URLs, and YouTube API searches always stay on
this machine. With Azure off, Discover runs exactly as today.

CLI (local files; ``run`` can upload a todo batch when the owner has the Azure resources)::

    python -m scrapers.youtube.discover_offload export --input places.json --out todo/batch-001.jsonl
    python -m scrapers.youtube.discover_offload import --input done/batch-001.jsonl [--apply]
    python -m scrapers.youtube.discover_offload run --input places.json --workdir /tmp/offload
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from loguru import logger

from scrapers.youtube.discover_speed import (
    is_malformed_website_url,
    is_youtube_url,
    site_host,
)

BLOB_CONTAINER = "discover-sites"
DEFAULT_LEASE_SECONDS = 7200
DEFAULT_AZURE_SHARE = 0.5
ALLOWED_OUTCOMES = frozenset(
    {"ok", "no_links", "blocked_403", "rate_limited_429", "bot_check", "timeout", "error"}
)
_STOP_OUTCOMES = frozenset({"blocked_403", "rate_limited_429", "bot_check"})


def _utc_now(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(UTC)
    return now.astimezone(UTC) if now.tzinfo is not None else now.replace(tzinfo=UTC)


def _parse_iso_utc(raw: Any) -> datetime | None:
    text = str(raw or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    return dt.astimezone(UTC) if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _host_bucket(host: str) -> float:
    """Deterministic unit-interval bucket in ``[0, 1)`` from BLAKE2b of the normalized host."""
    digest = hashlib.blake2b(host.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") / float(1 << 64)


def assign_worker(website_url: str | None, *, azure_share: float = DEFAULT_AZURE_SHARE) -> str:
    """Assign a place to ``'azure'`` or ``'local'`` without ever splitting one host across both."""
    share = max(0.0, min(1.0, float(azure_share)))
    text = str(website_url or "").strip()
    if not text or share <= 0.0:
        return "local"
    if is_malformed_website_url(text) or is_youtube_url(text):
        return "local"
    host = site_host(text)
    if not host or "." not in host:
        return "local"
    return "azure" if _host_bucket(host) < share else "local"


def _valid_youtube_links(raw_links: Any) -> list[str]:
    if not isinstance(raw_links, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in raw_links:
        link = str(item or "").strip()
        if not link.startswith("https://"):
            continue
        if not is_youtube_url(link):
            continue
        if link not in seen:
            seen.add(link)
            out.append(link)
    return out


@dataclass
class ExportStats:
    exported: int = 0
    kept_local: int = 0
    skipped_invalid: int = 0


def export_todo_jsonl(
    rows: Iterable[Mapping[str, Any]],
    out_path: Path,
    *,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
    azure_share: float = DEFAULT_AZURE_SHARE,
    now: datetime | None = None,
) -> ExportStats:
    """Write ``todo/<batch>.jsonl`` rows assigned to Azure with a UTC ``lease_until``."""
    stats = ExportStats()
    base_time = _utc_now(now)
    lease_until = (base_time + timedelta(seconds=max(60, int(lease_seconds)))).isoformat()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            jid = str(row.get("jurisdiction_id") or "").strip()
            entity = str(row.get("entity") or row.get("jurisdiction_type") or "").strip()
            website = str(row.get("website_url") or "").strip()
            if not jid or not entity or not website:
                stats.skipped_invalid += 1
                continue
            if assign_worker(website, azure_share=azure_share) != "azure":
                stats.kept_local += 1
                continue
            record = {
                "jurisdiction_id": jid,
                "entity": entity,
                "state_code": str(row.get("state_code") or "").strip(),
                "geoid": str(row.get("geoid") or "").strip(),
                "website_url": website,
                "host": site_host(website),
                "lease_until": lease_until,
            }
            fh.write(json.dumps(record, sort_keys=True) + "\n")
            stats.exported += 1
    return stats


@dataclass
class ImportStats:
    imported: int = 0
    with_links: int = 0
    stopped: int = 0
    skipped_invalid: int = 0
    rows: list[dict[str, Any]] = field(default_factory=list)


def import_done_jsonl(
    done_path: Path,
    *,
    on_site_checked: Callable[[dict[str, Any]], Any] | None = None,
    on_links: Callable[[dict[str, Any], list[str]], Any] | None = None,
) -> ImportStats:
    """Validate and load a ``done/<batch>.jsonl`` file back into the existing local callbacks."""
    stats = ImportStats()
    with done_path.open("r", encoding="utf-8") as fh:
        for lineno, raw_line in enumerate(fh, 1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                logger.warning("Skipping invalid JSON at {}:{}", done_path, lineno)
                stats.skipped_invalid += 1
                continue
            if not isinstance(rec, dict):
                stats.skipped_invalid += 1
                continue
            jid = str(rec.get("jurisdiction_id") or "").strip()
            outcome = str(rec.get("outcome") or "").strip()
            read_at = _parse_iso_utc(rec.get("read_at"))
            if not jid or outcome not in ALLOWED_OUTCOMES or read_at is None:
                stats.skipped_invalid += 1
                continue
            links = _valid_youtube_links(rec.get("youtube_links"))
            cleaned = {
                "jurisdiction_id": jid,
                "entity": str(rec.get("entity") or "").strip(),
                "state_code": str(rec.get("state_code") or "").strip(),
                "geoid": str(rec.get("geoid") or "").strip(),
                "youtube_links": links,
                "outcome": outcome,
                "read_at": read_at.isoformat(),
            }
            stats.imported += 1
            if outcome in _STOP_OUTCOMES:
                stats.stopped += 1
            if links:
                stats.with_links += 1
                if on_links is not None:
                    on_links(cleaned, links)
            # Only stamp site_checked_at when the read finished cleanly (never on 403/429/bot_check/timeout/error).
            if outcome in ("ok", "no_links") and on_site_checked is not None:
                on_site_checked(cleaned)
            stats.rows.append(cleaned)
    return stats


def expired_leases(
    todo_rows: Iterable[Mapping[str, Any]],
    done_rows: Iterable[Mapping[str, Any]],
    *,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Return ``todo`` rows with no matching ``done`` result whose ``lease_until`` has passed."""
    current = _utc_now(now)
    finished = {str(r.get("jurisdiction_id") or "").strip() for r in done_rows if r.get("jurisdiction_id")}
    out: list[dict[str, Any]] = []
    for row in todo_rows:
        jid = str(row.get("jurisdiction_id") or "").strip()
        if not jid or jid in finished:
            continue
        lease = _parse_iso_utc(row.get("lease_until"))
        if lease is not None and lease <= current:
            out.append(dict(row))
    return out


def _cmd_export(args: argparse.Namespace) -> int:
    raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise SystemExit("Input JSON must be a list of place objects")
    stats = export_todo_jsonl(
        raw,
        Path(args.out),
        lease_seconds=args.lease_seconds,
        azure_share=args.azure_share,
    )
    print(
        f"exported={stats.exported} kept_local={stats.kept_local} "
        f"skipped_invalid={stats.skipped_invalid} out={args.out}"
    )
    return 0


def _azure_env(name: str, default: str) -> str:
    import os

    return (os.getenv(name) or default).strip()


def run_offload_batch(
    *,
    places_json: Path,
    workdir: Path,
    azure_share: float = DEFAULT_AZURE_SHARE,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
    upload: bool = False,
    start_job: bool = False,
    run_local: bool = False,
    batch: str | None = None,
    az_runner: Callable[[list[str]], int] | None = None,
) -> dict[str, Any]:
    """Export a todo batch; optionally upload, start the Azure job, or run local Discover.

    Creates nothing in Azure. Upload and job start need resources the owner already applied.
    Local Discover is off by default so a unit test never starts a crawl.
    """
    raw = json.loads(places_json.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise SystemExit("Input JSON must be a list of place objects")
    stamp = batch or datetime.now(UTC).strftime("batch-%Y%m%d-%H%M%S")
    workdir.mkdir(parents=True, exist_ok=True)
    todo_path = workdir / f"{stamp}_todo.jsonl"
    done_path = workdir / f"{stamp}_done.jsonl"
    stats = export_todo_jsonl(
        raw,
        todo_path,
        lease_seconds=lease_seconds,
        azure_share=azure_share,
    )
    storage = _azure_env("AZURE_STORAGE_ACCOUNT", "stopennavprodeus001")
    container = _azure_env("AZURE_STORAGE_CONTAINER", BLOB_CONTAINER)
    job = _azure_env("AZURE_DISCOVER_JOB_NAME", "caj-opennav-discover-sites-001")
    rg = _azure_env("AZURE_RESOURCE_GROUP", "rg-opennav-services-prod-eastus-001")
    runner = az_runner or (lambda argv: subprocess.run(argv, check=False).returncode)

    uploaded = False
    if upload:
        rc = runner(
            [
                "az",
                "storage",
                "blob",
                "upload",
                "--account-name",
                storage,
                "--container-name",
                container,
                "--name",
                f"todo/{stamp}.jsonl",
                "--file",
                str(todo_path),
                "--auth-mode",
                "login",
                "--overwrite",
            ]
        )
        if rc != 0:
            raise SystemExit(f"az storage blob upload failed with exit {rc}")
        uploaded = True

    started = False
    if start_job:
        rc = runner(
            [
                "az",
                "containerapp",
                "job",
                "start",
                "--name",
                job,
                "--resource-group",
                rg,
            ]
        )
        if rc != 0:
            raise SystemExit(f"az containerapp job start failed with exit {rc}")
        started = True

    local_rc: int | None = None
    if run_local:
        local_rc = subprocess.run(
            [
                sys.executable,
                "-m",
                "scrapers.youtube.load_missing_county_channels",
                "--load",
                "--offload-todo",
                str(todo_path),
            ],
            check=False,
        ).returncode

    return {
        "batch": stamp,
        "todo": str(todo_path),
        "done": str(done_path),
        "exported": stats.exported,
        "kept_local": stats.kept_local,
        "skipped_invalid": stats.skipped_invalid,
        "uploaded": uploaded,
        "started": started,
        "local_rc": local_rc,
        "import_hint": (
            f"az storage blob download --account-name {storage} --container-name {container} "
            f"--name done/{stamp}.jsonl --file {done_path} --auth-mode login && "
            f"python -m scrapers.youtube.discover_offload import --input {done_path} --apply"
        ),
    }


def _cmd_run(args: argparse.Namespace) -> int:
    result = run_offload_batch(
        places_json=Path(args.input),
        workdir=Path(args.workdir),
        azure_share=args.azure_share,
        lease_seconds=args.lease_seconds,
        upload=args.upload,
        start_job=args.start_job,
        run_local=args.run_local,
        batch=args.batch,
    )
    print(
        f"batch={result['batch']} exported={result['exported']} kept_local={result['kept_local']} "
        f"uploaded={result['uploaded']} started={result['started']} todo={result['todo']}"
    )
    print("When Azure finishes:")
    print(result["import_hint"])
    return 0 if result["local_rc"] in (None, 0) else int(result["local_rc"])


def load_active_leased_hosts(
    todo_paths: Iterable[Path | str],
    *,
    now: datetime | None = None,
) -> frozenset[str]:
    """Return normalized hosts from ``todo/*.jsonl`` whose ``lease_until`` has not expired yet."""
    current = _utc_now(now)
    hosts: set[str] = set()
    for raw_path in todo_paths:
        path = Path(raw_path)
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(row, Mapping):
                continue
            lease = _parse_iso_utc(row.get("lease_until"))
            if lease is None or lease <= current:
                continue
            # From the website, as the local lookup does, so "www." can't make the two disagree.
            host = site_host(str(row.get("website_url") or ""))
            if host and "." in host and not is_youtube_url(str(row.get("website_url") or "")):
                hosts.add(host)
    return frozenset(hosts)


def _cmd_import(args: argparse.Namespace) -> int:
    on_checked: Callable[[dict[str, Any]], Any] | None = None
    conn = None
    if args.apply:
        import os

        import psycopg2

        from scrapers.youtube.discover_progress import stamp_site_checked

        dsn = (args.database_url or os.getenv("OPEN_NAVIGATOR_DATABASE_URL") or "").strip()
        if not dsn:
            raise SystemExit("Set OPEN_NAVIGATOR_DATABASE_URL or pass --database-url with --apply")
        conn = psycopg2.connect(dsn)

        def _stamp(row: dict[str, Any]) -> None:
            if row["state_code"] and row["geoid"] and row["entity"]:
                stamp_site_checked(
                    conn,
                    state_code=row["state_code"],
                    geoid=row["geoid"],
                    entity=row["entity"],
                )

        on_checked = _stamp
    try:
        stats = import_done_jsonl(Path(args.input), on_site_checked=on_checked)
    finally:
        if conn is not None:
            conn.close()
    print(
        f"imported={stats.imported} with_links={stats.with_links} "
        f"stopped={stats.stopped} skipped_invalid={stats.skipped_invalid} apply={args.apply}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export/import Discover website-read batches for Azure offload (#4687).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_exp = sub.add_parser("export", help="Write Azure-assigned places to todo/<batch>.jsonl")
    p_exp.add_argument("--input", required=True, help="JSON list of candidate place objects")
    p_exp.add_argument("--out", required=True, help="Output JSONL path (e.g. todo/batch-001.jsonl)")
    p_exp.add_argument("--lease-seconds", type=int, default=DEFAULT_LEASE_SECONDS)
    p_exp.add_argument("--azure-share", type=float, default=DEFAULT_AZURE_SHARE)
    p_exp.set_defaults(func=_cmd_export)

    p_imp = sub.add_parser("import", help="Validate and import done/<batch>.jsonl")
    p_imp.add_argument("--input", required=True, help="Input JSONL path (e.g. done/batch-001.jsonl)")
    p_imp.add_argument("--apply", action="store_true", help="Stamp site_checked_at in the local warehouse")
    p_imp.add_argument("--database-url", help="Local warehouse DSN (default: OPEN_NAVIGATOR_DATABASE_URL)")
    p_imp.set_defaults(func=_cmd_import)

    p_run = sub.add_parser(
        "run",
        help="Export a todo batch; upload/start Azure only when asked (#5062)",
    )
    p_run.add_argument("--input", required=True, help="JSON list of candidate place objects")
    p_run.add_argument("--workdir", default="/tmp/discover-offload", help="Where to write todo/done JSONL")
    p_run.add_argument("--azure-share", type=float, default=DEFAULT_AZURE_SHARE)
    p_run.add_argument("--lease-seconds", type=int, default=DEFAULT_LEASE_SECONDS)
    p_run.add_argument("--batch", help="Batch id (default: batch-YYYYMMDD-HHMMSS UTC)")
    p_run.add_argument("--upload", action="store_true", help="Upload todo/<batch>.jsonl with az (owner resources)")
    p_run.add_argument("--start-job", action="store_true", help="Start the Azure Container Apps job")
    p_run.add_argument(
        "--run-local",
        action="store_true",
        help="Also run local Discover, skipping hosts leased in the todo file",
    )
    p_run.set_defaults(func=_cmd_run)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
