"""Warm the API after a rebuild, so the first home page load is fast (#3527).

A dbt rebuild and ``publish_public_serving`` leave the rebuilt tables cold: the first home page load after the overnight
read run (2026-12-14) waited 7 to 15 s on each API call, then ~0.3 s once they were read. This calls, one at a time, the
paths the home page loads (the shared ones, then each Tier 1 topic's national paths) and reports each one's status and
seconds. A 404 or a slow path is reported, never an error; it exits 1 only when the API can't be reached at all.

Run after a rebuild:
  ``python -m hosting.warm_api``                       (the local API, http://localhost:8001)
  ``python -m hosting.warm_api --base-url http://localhost:8001 --timeout 120``

#3532: the API runs several worker processes and each keeps its own response cache, so one call warms one worker. The
paths are called ``--passes`` times (default 8, twice the local API's 4 workers, as requests don't spread evenly); the first pass reads the cold tables, the
later ones are fast and fill the other workers' caches.
"""

from __future__ import annotations

import argparse
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Warm the API after a rebuild (#3527).")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument(
        "--timeout", type=float, default=120.0, help="seconds to wait for one path"
    )
    ap.add_argument(
        "--passes", type=int, default=8, help="times to call every path (twice the API workers, #3532)"
    )
    ns = ap.parse_args(argv)
    rows = warm(ns.base_url, warm_paths(), timeout=ns.timeout)
    answered = [r for r in rows if r["status"] is not None]
    if not answered:
        logger.error("The API at {} didn't answer; nothing warmed", ns.base_url)
        return 1
    for n in range(2, max(1, ns.passes) + 1):
        again = warm(ns.base_url, warm_paths(), timeout=ns.timeout)
        logger.info("Pass {}: {} paths in {:.1f}s", n, len(again), sum(r["seconds"] for r in again))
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
