"""Did every model the site reads build in the last dbt run? (#2971)

The nightly rebuild ends with ``dbt build --select tag:serving``. This reads that run's
``target/run_results.json`` and ``target/manifest.json`` and lists every model tagged ``serving`` that
didn't build successfully: failed, skipped, or not in the run at all. A served table left behind is how
the Alabama data centers story sat at 89 meetings for a week while its sources moved on.

Usage::

    python -m hosting.serving_build_check [--target-dir dbt_project/target]

Exit 0 when every served model succeeded, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from loguru import logger

OK_STATUSES = {"success"}


def serving_models(manifest: dict) -> dict[str, str]:
    """unique_id -> model name, for every enabled model tagged ``serving``."""
    out: dict[str, str] = {}
    for uid, node in manifest.get("nodes", {}).items():
        if node.get("resource_type") != "model":
            continue
        if not node.get("config", {}).get("enabled", True):
            continue
        if "serving" in (node.get("tags") or []):
            out[uid] = node.get("name", uid)
    return out


def problems(manifest: dict, run_results: dict) -> list[tuple[str, str]]:
    """(model name, status) for each served model that didn't build successfully in this run."""
    status_by_id = {r.get("unique_id"): r.get("status") for r in run_results.get("results", [])}
    out: list[tuple[str, str]] = []
    for uid, name in sorted(serving_models(manifest).items(), key=lambda kv: kv[1]):
        status = status_by_id.get(uid)
        if status is None:
            out.append((name, "not in this run"))
        elif status not in OK_STATUSES:
            out.append((name, str(status)))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target-dir", default="dbt_project/target", type=Path)
    args = parser.parse_args(argv)

    manifest = json.loads((args.target_dir / "manifest.json").read_text(encoding="utf-8"))
    run_results = json.loads((args.target_dir / "run_results.json").read_text(encoding="utf-8"))
    total = len(serving_models(manifest))
    bad = problems(manifest, run_results)
    print(f"served models built: {total - len(bad)} of {total}")
    for name, status in bad:
        print(f"{name}: {status}")
    if bad:
        logger.warning("{} served model(s) did not build", len(bad))
        return 1
    logger.success("every served model built")
    return 0


if __name__ == "__main__":
    sys.exit(main())
