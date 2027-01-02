"""Warm the API after a rebuild, so the first home page load is fast (#3527).

A dbt rebuild and ``publish_public_serving`` leave the rebuilt tables cold: the first home page load after the overnight
read run (2026-12-14) waited 7 to 15 s on each API call, then ~0.3 s once they were read. This calls, one at a time, the
paths the home page loads (the shared ones, then each Tier 1 topic's national paths) and reports each one's status and
seconds. A 404 or a slow path is reported, never an error; it exits 1 only when the API can't be reached at all.

Run after a rebuild:
  ``python -m hosting.warm_api``                       (the local API, http://localhost:8001)
  ``python -m hosting.warm_api --base-url http://localhost:8001 --timeout 120``

#3537: all API worker processes share an on-disk second-level response cache, so one pass warms every worker
(the default ``--passes`` is 1).

#4183: before warming it moves the API's data version, so answers cached before the rebuild are not warmed again. With
``API_CACHE_ADMIN_SECRET`` set it calls ``POST /api/admin/cache-version``. Without it, against a local API (localhost,
127.0.0.1, ::1, 0.0.0.0) it writes a new version to the stamp file the API checks on every request (``API_DATA_VERSION_FILE``, or
``data_version.txt`` in the response cache's shared folder), and against any other API it logs a WARNING naming the
setting, because that API keeps its old answers until ``API_RESPONSE_CACHE_VERSIONED_TTL_S`` runs out.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from loguru import logger

DEFAULT_BASE_URL = "http://localhost:8001"
USER_AGENT = "open-navigator-warm-api"

#: The Tier 1 topics on the home page (slug, civicsearch topic id), as in ``llm.claude.side_vote_score.PRIMARY_TOPIC_ID``.
TOPICS: tuple[tuple[str, int], ...] = (
    ("data-centers", 100001),
    ("license-plate-readers", 100004),
    ("short-term-rentals", 100003),
    ("homelessness-and-shelters", 100018),
    ("traffic-safety", 100010),
    ("access-to-health-care", 100144),
    ("jobs-and-workforce", 100145),
    ("entertainment", 100146),
)

#: Paths every home page load reads, whatever the topic (from ``logs/api.log``, 2026-12-14).
SHARED_PATHS: tuple[str, ...] = (
    "/api/topics",
    "/api/topics?include_inactive=true",
    "/api/topics/yoy",
    "/api/coverage/recorded-meetings",
    "/api/browse/summary",
    "/api/browse/top-items?entity_type=topic&limit=5",
    "/api/browse/top-items?entity_type=question&limit=5",
    "/api/browse/top-items?entity_type=place&limit=5",
    "/api/browse/top-items?entity_type=cause&limit=5",
    "/api/meetings?sort=recent&limit=6",
    "/api/meetings/next?limit=3",
    "/api/meetings/topics",
    "/api/meeting-quotes/home",
    "/api/decisions?limit=12",
    "/api/reels?kinds=decision,topic,viral,side&limit=12&offset=0",
    "/api/reels/overview?kinds=decision,topic,viral,side",
    "/api/lenses?window=auto",
    "/api/money-flow",
    "/api/money-flow?window=month",
    "/api/money-flow?window=quarter",
    "/api/money-flow?window=year",
    "/api/data-centers/positions?limit=10&per_state=3",
    "/api/data-centers/meeting-mentions?quotes_per_state=3",
    "/api/data-centers/site-points",
    "/api/data-centers/sites?limit=1",
)

#: One topic's national paths; ``{slug}`` and ``{id}`` are filled in per topic.
TOPIC_PATHS: tuple[str, ...] = (
    "/api/topics/{slug}/question-readings",
    "/api/topics/{slug}/outcomes",
    "/api/topics/{slug}/timeline",
    "/api/topics/{slug}/upcoming?limit=24",
    "/api/topics/{slug}/caption-facts?side=public",
    "/api/topics/{slug}/heat-by-year",
    "/api/topics/{slug}/top-concern",
    "/api/topics/{slug}/survey-map",
    "/api/news?topic={slug}&limit=5",
    "/api/topics/{id}/states?quotes_per_state=3",
)


def warm_paths() -> list[str]:
    """The shared paths, then each Tier 1 topic's national paths, in the order the home page shows the topics."""
    out = list(SHARED_PATHS)
    for slug, tid in TOPICS:
        out += [p.format(slug=slug, id=tid) for p in TOPIC_PATHS]
    return out


def _open(url: str, timeout: float) -> int:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
            return int(resp.status)
    except urllib.error.HTTPError as err:
        return int(err.code)


def warm(
    base_url: str,
    paths: list[str],
    *,
    opener: Callable[[str, float], int] = _open,
    timeout: float = 120.0,
) -> list[dict[str, Any]]:
    """Call each path once, in turn. A row per path: ``path``, ``status`` (None when it didn't answer) and ``seconds``."""
    rows: list[dict[str, Any]] = []
    base = base_url.rstrip("/")
    for path in paths:
        t0 = time.monotonic()
        try:
            status: int | None = opener(base + path, timeout)
            note = None
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            status, note = None, str(err)
        secs = round(time.monotonic() - t0, 2)
        rows.append(
            {
                "path": path,
                "status": status,
                "seconds": secs,
                **({"error": note} if note else {}),
            }
        )
        logger.info("{} {} {:.2f}s", status if status is not None else "—", path, secs)
    return rows


def push_cache_version(
    base_url: str,
    version: str | None = None,
    *,
    secret: str | None = None,
    timeout: float = 15.0,
) -> dict[str, Any] | None:
    """Tell the API the served data changed (`POST /api/admin/cache-version`, #3551).

    Returns the parsed JSON response (`{"dropped": int, "version": str}`) on 200,
    or None when `API_CACHE_ADMIN_SECRET` is unset or the request fails (logged, never raises).
    """
    token = (
        secret if secret is not None else os.getenv("API_CACHE_ADMIN_SECRET", "")
    ).strip()
    if not token:
        logger.debug("API_CACHE_ADMIN_SECRET not set; skipping cache-version push")
        return None
    ver = _new_version(version)
    url = base_url.rstrip("/") + "/api/admin/cache-version"
    body = json.dumps({"version": ver}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "User-Agent": USER_AGENT,
            "Content-Type": "application/json",
            "X-Cache-Admin": token,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            out = json.loads(raw.decode("utf-8"))
            logger.info(
                "Cache version pushed to {}: version={!r}, dropped={}",
                url,
                out.get("version"),
                out.get("dropped"),
            )
            return out
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as err:
        logger.warning("Cache-version push to {} failed ({}); continuing", url, err)
        return None


LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "0.0.0.0"})


def local_stamp_file() -> Path:
    """The stamp file a local API reads, as ``api.data_version.version_stamp_file`` finds it (#3551, #4183)."""
    env_path = os.getenv("API_DATA_VERSION_FILE", "").strip()
    if env_path:
        return Path(env_path)
    shared = os.getenv("API_RESPONSE_CACHE_SHARED_DIR")
    if shared is not None and shared.strip():
        return Path(shared.strip()) / "data_version.txt"
    return (
        Path(tempfile.gettempdir())
        / "open-navigator-response-cache-api"
        / "data_version.txt"
    )


def _new_version(version: str | None) -> str:
    return (version or "").strip() or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def move_cache_version(
    base_url: str, version: str | None, *, timeout: float = 15.0
) -> bool:
    """Move the API's data version before warming (#4183); True when it moved.

    With ``API_CACHE_ADMIN_SECRET``: the admin push. Without it, a local API gets the new version in its stamp file (it
    checks the file on every request and drops its old answers); any other API gets a WARNING, never a silent skip.
    """
    if os.getenv("API_CACHE_ADMIN_SECRET", "").strip():
        return push_cache_version(base_url, version, timeout=timeout) is not None
    host = (urlsplit(base_url).hostname or "").lower()
    if host in LOCAL_HOSTS:
        stamp, ver = local_stamp_file(), _new_version(version)
        try:
            stamp.parent.mkdir(parents=True, exist_ok=True)
            tmp = stamp.with_name(f".version-{os.getpid()}")
            tmp.write_text(ver, encoding="utf-8")
            os.replace(tmp, stamp)
        except OSError as err:
            logger.warning(
                "API_CACHE_ADMIN_SECRET not set and the local stamp file {} could not be written ({}); "
                "the API keeps serving answers from before the rebuild",
                stamp,
                err,
            )
            return False
        logger.info(
            "API_CACHE_ADMIN_SECRET not set; wrote version {!r} to the local stamp file {}",
            ver,
            stamp,
        )
        return True
    logger.warning(
        "API_CACHE_ADMIN_SECRET not set; the API at {} keeps serving answers from before the rebuild until "
        "API_RESPONSE_CACHE_VERSIONED_TTL_S runs out. Set API_CACHE_ADMIN_SECRET to the API's value and run again",
        base_url,
    )
    return False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Warm the API after a rebuild (#3527).")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument(
        "--timeout", type=float, default=120.0, help="seconds to wait for one path"
    )
    ap.add_argument(
        "--passes",
        type=int,
        default=1,
        help="times to call every path (1 suffices with the shared worker cache, #3537)",
    )
    ap.add_argument(
        "--version",
        default=None,
        help="data version string to push via POST /api/admin/cache-version before warming (#3551)",
    )
    ap.add_argument(
        "--skip-invalidate",
        action="store_true",
        help="do not move the data version (admin push or local stamp file) before warming",
    )
    ns = ap.parse_args(argv)
    if not ns.skip_invalidate:
        move_cache_version(ns.base_url, ns.version, timeout=min(ns.timeout, 30.0))
    rows = warm(ns.base_url, warm_paths(), timeout=ns.timeout)
    answered = [r for r in rows if r["status"] is not None]
    if not answered:
        logger.error("The API at {} didn't answer; nothing warmed", ns.base_url)
        return 1
    for n in range(2, max(1, ns.passes) + 1):
        again = warm(ns.base_url, warm_paths(), timeout=ns.timeout)
        logger.info(
            "Pass {}: {} paths in {:.1f}s",
            n,
            len(again),
            sum(r["seconds"] for r in again),
        )
    slow = sorted(rows, key=lambda r: -r["seconds"])[:5]
    logger.success(
        "Warmed {} paths in {:.1f}s ({} ok, {} not ok); slowest: {}",
        len(rows),
        sum(r["seconds"] for r in rows),
        sum(1 for r in answered if 200 <= r["status"] < 300),
        len(rows) - sum(1 for r in answered if 200 <= r["status"] < 300),
        ", ".join(f"{r['path']} {r['seconds']}s" for r in slow),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
