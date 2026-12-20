"""Capture a public local frontend screenshot for ntfy task updates (#4904).

Uses Playwright lazily so importing this module never requires a browser. Returns ``None`` on any failure
(site down, browser missing, timeout) so alerts always go out even without a screenshot.
Admin routes (``/admin``, ``/api/admin``) are refused by default so private records never leave the machine.

    python -m core_lib.notify.screenshot --route /
    python -m core_lib.notify.screenshot --route /town/tuscaloosa-al --name tuscaloosa
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path

from loguru import logger

from core_lib.paths import repo_root

DEFAULT_BASE_URL = "http://localhost:5173"
DEFAULT_VIEWPORT = (1280, 800)
DEFAULT_DRIVE_REMOTE = "gdrive:"
DEFAULT_DRIVE_FOLDER = "open-navigator-screenshots/ntfy"
_UNSAFE_ROUTE_PREFIXES = ("/admin", "/api/admin")
_SAFE_NAME = re.compile(r"[^a-z0-9_-]+")


def default_screenshot_dir() -> Path:
    return repo_root(__file__) / "data" / "cache" / "ntfy_screenshots"


def is_safe_route(route: str) -> bool:
    normalized = "/" + (route or "/").strip().lstrip("/")
    lower = normalized.lower()
    return not any(
        lower == prefix or lower.startswith((prefix + "/", prefix + "?"))
        for prefix in _UNSAFE_ROUTE_PREFIXES
    )


def _safe_filename(name: str) -> str:
    cleaned = _SAFE_NAME.sub("-", (name or "frontend").lower()).strip("-_")
    return (cleaned or "frontend")[:48]


def prune_old_screenshots(out_dir: Path, *, keep: int = 50) -> int:
    """Keep only the newest ``keep`` PNG files in ``out_dir``."""
    if not out_dir.is_dir():
        return 0
    files = sorted(
        out_dir.glob("*.png"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    removed = 0
    for path in files[keep:]:
        try:
            path.unlink()
            removed += 1
        except OSError:
            continue
    return removed


def capture_frontend_screenshot(
    route: str = "/",
    *,
    base_url: str = DEFAULT_BASE_URL,
    out_dir: Path | None = None,
    name: str = "frontend",
    timeout_ms: int = 20000,
    wait_ms: int = 1500,
    full_page: bool = False,
    viewport: tuple[int, int] = DEFAULT_VIEWPORT,
) -> Path | None:
    """Capture a screenshot of ``base_url + route``. Returns ``None`` if anything fails."""
    if not is_safe_route(route):
        logger.warning("Refusing screenshot of private/admin route: {}", route)
        return None

    target_dir = Path(out_dir) if out_dir is not None else default_screenshot_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = target_dir / f"{_safe_filename(name)}_{stamp}.png"
    normalized_route = "/" + (route or "/").strip().lstrip("/")
    url = base_url.rstrip("/") + normalized_route

    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(
                    viewport={"width": viewport[0], "height": viewport[1]}
                )
                page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                try:
                    page.wait_for_load_state("networkidle", timeout=min(timeout_ms, 8000))
                except Exception as exc:  # noqa: BLE001 - streaming/polling shouldn't block a screenshot
                    logger.debug("networkidle skipped for {}: {}", url, type(exc).__name__)
                if wait_ms > 0:
                    page.wait_for_timeout(wait_ms)
                page.screenshot(path=str(out_path), full_page=full_page)
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001 - screenshot failure must never block ntfy alerts
        logger.warning("Screenshot failed for {}: {}", url, type(exc).__name__)
        if out_path.exists():
            try:
                out_path.unlink()
            except OSError:
                pass
        return None

    if not out_path.is_file() or out_path.stat().st_size == 0:
        return None
    prune_old_screenshots(target_dir)
    return out_path


def upload_screenshot_to_drive(
    path: Path | str,
    *,
    remote: str | None = None,
    folder: str | None = None,
    env: Mapping[str, str] = os.environ,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    timeout: int = 60,
) -> str | None:
    """Upload a screenshot privately to Google Drive via ``rclone`` (#4917).

    Never calls ``rclone link`` and never changes sharing permissions. Returns the
    owner-only Drive file URL (``https://drive.google.com/file/d/<ID>/view``), or
    ``None`` if upload or lookup fails.
    """
    local = Path(path)
    if not local.is_file() or local.stat().st_size == 0:
        return None
    drive_remote = (
        remote if remote is not None else env.get("NTFY_DRIVE_REMOTE") or DEFAULT_DRIVE_REMOTE
    ).strip()
    if drive_remote and not drive_remote.endswith(":"):
        drive_remote += ":"
    drive_folder = (
        folder
        if folder is not None
        else env.get("NTFY_DRIVE_SCREENSHOT_FOLDER") or DEFAULT_DRIVE_FOLDER
    ).strip("/")
    dest = f"{drive_remote}{drive_folder}/{local.name}"
    try:
        copy = runner(
            ["rclone", "copyto", str(local), dest],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if copy.returncode != 0:
            logger.warning("rclone screenshot upload failed (rc={})", copy.returncode)
            return None
        stat = runner(
            ["rclone", "lsjson", "--stat", dest],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if stat.returncode != 0:
            logger.warning("rclone stat failed for uploaded screenshot (rc={})", stat.returncode)
            return None
        info = json.loads(stat.stdout or "{}")
        file_id = str(info.get("ID") or "").strip()
        if not file_id:
            logger.warning("rclone stat returned no Drive file ID")
            return None
        return f"https://drive.google.com/file/d/{file_id}/view"
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        logger.warning("Drive screenshot upload failed: {}", type(exc).__name__)
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--route", default="/", help="Public frontend route to capture")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--name", default="frontend", help="Filename prefix")
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--full-page", action="store_true")
    parser.add_argument("--timeout-ms", type=int, default=20000)
    args = parser.parse_args(argv)

    path = capture_frontend_screenshot(
        args.route,
        base_url=args.base_url,
        out_dir=args.out_dir,
        name=args.name,
        timeout_ms=args.timeout_ms,
        full_page=args.full_page,
    )
    if path is None:
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
