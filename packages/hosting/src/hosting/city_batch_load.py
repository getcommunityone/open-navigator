"""Coordinate small-batch city data loads so incremental progress appears on the local site fast (#4904).

Runs one small rotating batch of cities end-to-end on the local warehouse only (never names a dbt target):

1. Selects the next ``--batch-size`` cities from ``data/cache/city_batch_load/queue.json`` (or explicit ``--cities``).
2. Optionally runs a guarded dbt step (``--selector`` or ``--models``) via ``hosting.dbt_guard``.
3. Moves the local API data version (``hosting.warm_api.move_cache_version``) and warms the home page paths so
   updated data shows up on ``http://localhost:5173/`` right away.
4. Captures a screenshot of the local frontend (``core_lib.notify.screenshot``).
5. Appends one JSON line to ``data/cache/city_batch_load/runs.jsonl`` (read by ``core_lib.notify.daily_brief``).
6. Sends a plain-language ntfy update with the screenshot (``core_lib.notify.ntfy``).

    python -m hosting.city_batch_load --dry-run
    python -m hosting.city_batch_load --batch-size 5 --selector nightly_meetings_topic_nightly
    python -m hosting.city_batch_load --cities tuscaloosa-al,atlanta-ga --no-dbt
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from core_lib.notify import ntfy
from core_lib.notify.screenshot import (
    DEFAULT_BASE_URL,
    capture_frontend_screenshot,
    upload_screenshot_to_drive,
)
from core_lib.paths import repo_root
from loguru import logger

from hosting import warm_api

DEFAULT_BATCH_SIZE = 5
DEFAULT_API_URL = warm_api.DEFAULT_BASE_URL
DEFAULT_QUEUE: tuple[str, ...] = (
    "tuscaloosa-al",
    "atlanta-ga",
    "birmingham-al",
    "austin-tx",
    "denver-co",
    "portland-or",
    "columbus-oh",
    "phoenix-az",
    "raleigh-nc",
    "madison-wi",
)


@dataclass
class BatchRun:
    started_at: str
    finished_at: str
    duration_seconds: float
    cities: list[str]
    batch_size: int
    dbt_ok: bool | None
    warm_ok: bool | None
    screenshot_path: str | None
    status: str
    summary: str


def _load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")


def load_queue(cache_root: Path) -> list[str]:
    queue_path = cache_root / "city_batch_load" / "queue.json"
    raw = _load_json(queue_path, None)
    if isinstance(raw, list):
        cleaned = [str(item).strip() for item in raw if str(item).strip()]
        if cleaned:
            return cleaned
    return list(DEFAULT_QUEUE)


def select_city_batch(
    queue: Sequence[str],
    *,
    batch_size: int = DEFAULT_BATCH_SIZE,
    cursor: int = 0,
    explicit_cities: Sequence[str] | None = None,
) -> tuple[list[str], int]:
    """Select the next small batch of cities and return ``(batch, next_cursor)``."""
    if explicit_cities:
        cleaned = [c.strip() for c in explicit_cities if c.strip()]
        return cleaned, cursor
    items = [c.strip() for c in queue if c.strip()]
    if not items:
        return [], 0
    size = max(1, min(batch_size, len(items)))
    start = cursor % len(items)
    batch = [items[(start + i) % len(items)] for i in range(size)]
    next_cursor = (start + size) % len(items)
    return batch, next_cursor


def _run_guarded_dbt(
    *,
    cities: Sequence[str],
    selector: str | None,
    models: Sequence[str],
    wait_minutes: float,
    root: Path,
) -> bool:
    """Run a guarded dbt build without naming a target (local warehouse only)."""
    cmd = [
        sys.executable,
        "-m",
        "hosting.dbt_guard",
        "--wait-minutes",
        str(wait_minutes),
        "--",
        "dbt",
        "build",
    ]
    if selector:
        cmd.extend(["--selector", selector])
    elif models:
        cmd.extend(["--select", *models])
    else:
        return True
    cmd.extend(["--vars", json.dumps({"city_batch": list(cities)})])
    logger.info("Running guarded dbt for {} cities: {}", len(cities), ", ".join(cities))
    proc = subprocess.run(cmd, cwd=str(root), check=False)
    return proc.returncode == 0


def _push_local_frontend(api_url: str, *, warm_paths: Sequence[str] | None = None) -> bool:
    moved = warm_api.move_cache_version(api_url, None, timeout=15.0)
    paths = list(warm_paths) if warm_paths is not None else list(warm_api.SHARED_PATHS[:8])
    rows = warm_api.warm(api_url, paths, timeout=30.0)
    answered = [r for r in rows if r["status"] is not None]
    if not answered:
        logger.warning("Local API at {} did not answer during warm", api_url)
        return False
    return moved or True


def run_batch(
    *,
    cache_root: Path,
    repo_dir: Path | None = None,
    explicit_cities: Sequence[str] | None = None,
    batch_size: int = DEFAULT_BATCH_SIZE,
    selector: str | None = None,
    models: Sequence[str] = (),
    wait_minutes: float = 10.0,
    api_url: str = DEFAULT_API_URL,
    frontend_url: str = DEFAULT_BASE_URL,
    screenshot_route: str = "/",
    run_dbt: bool = True,
    warm_frontend: bool = True,
    take_screenshot: bool = True,
    send_notify: bool = True,
    dry_run: bool = False,
    dbt_runner: Callable[..., bool] = _run_guarded_dbt,
    warm_runner: Callable[..., bool] = _push_local_frontend,
    screenshot_runner: Callable[..., Path | None] = capture_frontend_screenshot,
) -> BatchRun:
    started = datetime.now(UTC)
    t0 = time.monotonic()
    state_path = cache_root / "city_batch_load" / "state.json"
    runs_path = cache_root / "city_batch_load" / "runs.jsonl"
    state = _load_json(state_path, {"cursor": 0})
    queue = load_queue(cache_root)
    cities, next_cursor = select_city_batch(
        queue,
        batch_size=batch_size,
        cursor=int(state.get("cursor") or 0),
        explicit_cities=explicit_cities,
    )

    dbt_ok: bool | None = None
    warm_ok: bool | None = None
    screenshot: Path | None = None

    if dry_run:
        summary = (
            f"Dry run for {len(cities)} cities: {', '.join(cities) or 'none'}."
        )
        finished = datetime.now(UTC)
        return BatchRun(
            started_at=started.isoformat(),
            finished_at=finished.isoformat(),
            duration_seconds=round(time.monotonic() - t0, 2),
            cities=cities,
            batch_size=batch_size,
            dbt_ok=None,
            warm_ok=None,
            screenshot_path=None,
            status="dry-run",
            summary=summary,
        )

    if run_dbt and (selector or models):
        dbt_ok = dbt_runner(
            cities=cities,
            selector=selector,
            models=models,
            wait_minutes=wait_minutes,
            root=repo_dir or repo_root(__file__),
        )
    if warm_frontend and dbt_ok is not False:
        warm_ok = warm_runner(api_url)
    if take_screenshot:
        screenshot = screenshot_runner(
            screenshot_route,
            base_url=frontend_url,
            out_dir=cache_root / "ntfy_screenshots",
            name="city-batch",
        )

    ok = (dbt_ok is not False) and (warm_ok is not False)
    status = "ok" if ok else "failed"
    finished = datetime.now(UTC)
    duration = round(time.monotonic() - t0, 2)
    city_label = ", ".join(cities) if cities else "none"
    summary = (
        f"Updated {len(cities)} cities ({city_label}) in {duration:.1f}s."
        if ok
        else f"City batch failed for {len(cities)} cities ({city_label})."
    )
    record = BatchRun(
        started_at=started.isoformat(),
        finished_at=finished.isoformat(),
        duration_seconds=duration,
        cities=cities,
        batch_size=batch_size,
        dbt_ok=dbt_ok,
        warm_ok=warm_ok,
        screenshot_path=str(screenshot) if screenshot else None,
        status=status,
        summary=summary,
    )

    _append_jsonl(runs_path, asdict(record))
    if not explicit_cities and ok:
        state["cursor"] = next_cursor
        state["last_run_at"] = finished.isoformat()
        _save_json(state_path, state)

    if send_notify:
        when = ntfy.central_time(finished)
        drive_url = upload_screenshot_to_drive(screenshot, env=os.environ) if screenshot else None
        shot_note = f" Screenshot (private Drive): {drive_url}" if drive_url else ""
        attach = screenshot if ntfy.ntfy_token(os.environ) else None
        try:
            if ok:
                body = ntfy.plain_body(
                    f"A small batch of {len(cities)} cities is pushed to the local site.",
                    detail=f"Cities: {city_label}. Finished at {when}.{shot_note}",
                    need="nothing",
                )
                ntfy.result(
                    f"City batch updated ({len(cities)} cities)",
                    body,
                    screenshot=attach,
                    env=os.environ,
                )
            else:
                failed_step = "dbt build" if dbt_ok is False else "local API warm"
                body = ntfy.plain_body(
                    f"The {failed_step} step failed for this city batch.",
                    detail=f"Cities: {city_label}. Finished at {when}.{shot_note}",
                    need="check the city batch log and re-run it",
                )
                ntfy.needs_you(
                    "City batch needs a look",
                    body,
                    action_id="",
                    screenshot=attach,
                    env=os.environ,
                )
        except OSError as exc:
            logger.warning("ntfy send failed: {}", type(exc).__name__)

    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cities", default="", help="Comma-separated city slugs")
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument("--selector", default=None, help="dbt selector for guarded build")
    parser.add_argument("--models", nargs="*", default=(), help="dbt models for guarded build")
    parser.add_argument("--wait-minutes", type=float, default=10.0)
    parser.add_argument("--api-url", default=DEFAULT_API_URL)
    parser.add_argument("--frontend-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--route", default="/", help="Frontend route to screenshot")
    parser.add_argument("--no-dbt", action="store_true")
    parser.add_argument("--no-warm", action="store_true")
    parser.add_argument("--no-screenshot", action="store_true")
    parser.add_argument("--no-notify", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--root", type=Path, default=repo_root(__file__) / "data" / "cache")
    args = parser.parse_args(argv)

    explicit = [c.strip() for c in args.cities.split(",") if c.strip()] or None
    result = run_batch(
        cache_root=args.root,
        explicit_cities=explicit,
        batch_size=args.batch_size,
        selector=args.selector,
        models=args.models,
        wait_minutes=args.wait_minutes,
        api_url=args.api_url,
        frontend_url=args.frontend_url,
        screenshot_route=args.route,
        run_dbt=not args.no_dbt,
        warm_frontend=not args.no_warm,
        take_screenshot=not args.no_screenshot,
        send_notify=not args.no_notify,
        dry_run=args.dry_run,
    )
    print(json.dumps(asdict(result), indent=2))
    return 0 if result.status in ("ok", "dry-run") else 1


if __name__ == "__main__":
    raise SystemExit(main())
