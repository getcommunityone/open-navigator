"""The nightly meeting-places job (#5463): read new meetings, collect, geocode, build. At most $1 a night.

Only transcripts that arrived since ``--since`` are read, so the back catalogue is never bought by this job; that run
waits for the owner's approval. Meetings already read are skipped by ``submit``.

    python -m llm.mentions.referenced.nightly
    python -m llm.mentions.referenced.nightly --dry-run
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from loguru import logger

from llm.mentions.referenced import prompt as ask
from llm.mentions.referenced import run
from llm.openpublica.rewrite import _connect

MAX_USD = 1.0
SINCE = "2026-12-29"  # the day the job was first installed; earlier transcripts belong to the approved backlog run
NOMINATIM_A_NIGHT = 500  # one request a second: about nine minutes
BLOCK_BACKFILL_A_NIGHT = 500  # drains already-cached coordinates missing 2020 Census block_geoid (#5607)
# The homes (#5560) come after home_tracts, so a home looked up tonight has its area tonight.
HOME_MODELS = ("event_place_geocoded", "stg_places__home_address", "int_census__home_area", "event_place_home", "event_decision_home")
MODELS = ("meeting_place_tract", "meeting_entity_mention", *HOME_MODELS)

NEW_SQL = f"""
SELECT d.video_id FROM {run.TRANSCRIPTS} d
WHERE d.document_type = 'transcript' AND d.state_code IS NOT NULL AND d.created_at >= %s
  AND NOT EXISTS (SELECT 1 FROM {run.ANSWERS} a WHERE a.meeting_id = d.video_id AND a.status = 'ok')
ORDER BY d.event_date DESC NULLS LAST, d.video_id
LIMIT 5000
"""


def bought_tonight(cur: Any) -> list[float]:
    cur.execute(f"SELECT estimate_usd FROM {run.BATCHES} WHERE submitted_at > now() - interval '20 hours' "
                "AND prompt_version = %s", [ask.PROMPT_VERSION])  # fmt: skip
    return [float(r[0] or 0) for r in cur.fetchall()]


def submit_new(database_url: str, since: str, max_usd: float, dry_run: bool) -> dict[str, Any]:
    conn = _connect(database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(run.CREATE_SQL)
            conn.commit()
            left = run.left_tonight(max_usd, bought_tonight(cur))
            cur.execute(NEW_SQL, [since])
            keys = [r[0] for r in cur.fetchall()]
    finally:
        conn.close()
    if not keys or left <= 0:
        return {"new_meetings": len(keys), "left_usd": round(left, 2)}
    with tempfile.TemporaryDirectory() as folder:
        listed = Path(folder) / "keys.json"
        listed.write_text(json.dumps(keys))
        return run.submit(argparse.Namespace(
            database_url=database_url, max_usd=left, meeting_id=None, meeting_file=str(listed), dry_run=dry_run,
        ))  # fmt: skip


def geocode_commands() -> list[list[str]]:
    base = [sys.executable, "-m", "ingestion.geocode.backfill_places"]
    mentions = [*base, "--places", "mentions"]
    return [
        [*mentions, "--source", "census"],
        [*mentions, "--source", "nominatim", "--limit", str(NOMINATIM_A_NIGHT)],
        [*base, "--backfill-blocks", "--limit", str(BLOCK_BACKFILL_A_NIGHT)],
        [sys.executable, "-m", "ingestion.geocode.home_tracts"],  # older extractions' homes (#5560)
        [sys.executable, "-m", "ingestion.census.block_streets"],  # the streets around them, for a county not loaded yet (#5636)
    ]


def build_command() -> list[str]:
    return [sys.executable, "-m", "hosting.dbt_guard", "--wait-minutes", "60", "--", "build", "--select", *MODELS]


def project_dir() -> Path:
    here = Path.cwd().resolve()
    return next(p for p in (here, *here.parents) if (p / "dbt_project" / "dbt_project.yml").is_file()) / "dbt_project"


def nightly(args: argparse.Namespace) -> dict[str, Any]:
    """Each step is safe to run again, so a night that stops part way is finished by the next one."""
    out: dict[str, Any] = {"submit": submit_new(args.database_url, args.since, min(args.max_usd, MAX_USD), args.dry_run)}
    if args.dry_run:
        return out
    step = argparse.Namespace(database_url=args.database_url, new=True)
    out["collect"] = run.collect(step)
    out["load"] = run.load(step)
    for command in geocode_commands():
        subprocess.run(command, check=True)
    subprocess.run(build_command(), cwd=project_dir(), check=True)  # public views are republished at the run's end
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--since", default=SINCE, help="read only transcripts that arrived on or after this day")
    ap.add_argument("--max-usd", type=float, default=MAX_USD, help="the most tonight may cost (never above $1)")
    ap.add_argument("--dry-run", action="store_true", help="count and price tonight's new meetings; change nothing")
    ap.add_argument("--database-url", default="")
    logger.info("{}", json.dumps(nightly(ap.parse_args(argv)), default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
