"""Rewrite LocalView transcripts that still hold caption stamps (#4305).

The strip rule already lives in dbt staging (``strip_inline_timestamps``); incremental marts keep
old stamped rows until they are read again. This CLI only:

1. Counts how many ``gold.events_text_search`` / ``gold.event_documents`` rows still open with stamps.
2. Times one bounded ``dbt run`` with ``strip_timestamps_batch`` (off by default).
3. Prints the big-jobs arithmetic (rows left × seconds per batch → days) and refuses a run that
   would take more than three days unless ``--force``.
4. Optionally re-reads speaker introductions for the same video ids in the same sitting.

Bronze is never rewritten. Transformations stay in dbt; this module only measures, invokes dbt,
and coordinates the speaker-intro pass.

Usage (local warehouse; ``OPEN_NAVIGATOR_DATABASE_URL``)::

    python -m ingestion.youtube.strip_caption_stamps
    python -m ingestion.youtube.strip_caption_stamps --apply --batch 200
    python -m ingestion.youtube.strip_caption_stamps --apply --batch 200 --speaker-intros
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass

from core_lib.paths import repo_root
from core_lib.text import has_inline_timestamps
from loguru import logger

# Same probe as dbt_project/macros/strip_inline_timestamps.sql (first 256 chars).
_STAMP_SQL = r"substr({col}, 1, 256) ~ '\[\d{{1,2}}:\d{{2}}(:\d{{2}})?\]'"
_MAX_SAFE_DAYS = 3.0
_DBT_SELECT = ("events_text_search", "event_documents")


@dataclass(frozen=True)
class StampCounts:
    """How many served LocalView transcripts still open with caption stamps."""

    events_text_search: int
    event_documents: int
    intros_on_stamped: int

    @property
    def remaining(self) -> int:
        """The bottleneck for a full clean: search rows still stamped (documents follow after)."""
        return max(self.events_text_search, self.event_documents)


@dataclass(frozen=True)
class BackfillProjection:
    """Big-jobs arithmetic for rewriting ``remaining`` rows in batches of ``batch``."""

    remaining: int
    batch: int
    seconds_per_batch: float
    batches: int
    total_seconds: float

    @property
    def days(self) -> float:
        return self.total_seconds / 86_400.0

    @property
    def exceeds_safe_limit(self) -> bool:
        return self.days > _MAX_SAFE_DAYS


def project_backfill(
    *, remaining: int, batch: int, seconds_per_batch: float
) -> BackfillProjection:
    """Rows left ÷ batch size × measured seconds → total seconds and days."""
    if batch <= 0:
        raise ValueError("batch must be a positive integer")
    if seconds_per_batch < 0:
        raise ValueError("seconds_per_batch must be >= 0")
    batches = 0 if remaining <= 0 else (remaining + batch - 1) // batch
    total = batches * float(seconds_per_batch)
    return BackfillProjection(
        remaining=remaining,
        batch=batch,
        seconds_per_batch=float(seconds_per_batch),
        batches=batches,
        total_seconds=total,
    )


def format_projection(proj: BackfillProjection) -> str:
    """One plain-language line for the operator (AGENTS.md: lead with the sum)."""
    hours = proj.total_seconds / 3600.0
    return (
        f"{proj.remaining:,} stamped rows left; batch {proj.batch:,} → {proj.batches:,} runs "
        f"× {proj.seconds_per_batch:.1f}s ≈ {hours:.1f} hours ({proj.days:.2f} days)"
        + (" — over the 3-day safe limit" if proj.exceeds_safe_limit else "")
    )


def database_url(explicit: str | None = None) -> str:
    """Local warehouse DSN; refuses the production Neon URL used as ``NEON_DATABASE_URL``."""
    if not explicit:
        try:
            from dotenv import load_dotenv

            load_dotenv()
        except ImportError:  # pragma: no cover
            pass
    url = (explicit or os.getenv("OPEN_NAVIGATOR_DATABASE_URL") or "").strip()
    if not url:
        raise SystemExit("Set OPEN_NAVIGATOR_DATABASE_URL (local warehouse) or pass --database-url")
    if "neon.tech" in url and url == (os.getenv("NEON_DATABASE_URL") or "").strip():
        raise SystemExit("Refusing to use the production Neon database")
    return url


def count_stamped(conn) -> StampCounts:
    """Read-only counts on gold marts (and intros that sit on still-stamped search text)."""
    search_sql = (
        "SELECT count(*) FROM gold.events_text_search "
        f"WHERE transcript_source = 'localview' AND {_STAMP_SQL.format(col='raw_text')}"
    )
    docs_sql = (
        "SELECT count(*) FROM gold.event_documents "
        f"WHERE document_source = 'localview' AND {_STAMP_SQL.format(col='content')}"
    )
    intros_sql = (
        "SELECT count(*) FROM bronze.bronze_meeting_speaker_intro i "
        "JOIN gold.events_text_search s ON s.video_id = i.video_id "
        f"WHERE s.transcript_source = 'localview' AND {_STAMP_SQL.format(col='s.raw_text')}"
    )
    with conn.cursor() as cur:
        cur.execute(search_sql)
        search_n = int(cur.fetchone()[0])
        cur.execute(docs_sql)
        docs_n = int(cur.fetchone()[0])
        cur.execute(intros_sql)
        intros_n = int(cur.fetchone()[0])
    return StampCounts(
        events_text_search=search_n,
        event_documents=docs_n,
        intros_on_stamped=intros_n,
    )


def staging_still_keeps_stamps(conn) -> bool:
    """True when the live staging view still serves LocalView's caption stamps.

    The warehouse view can lag the model SQL. Re-reading a stamped gold row then
    writes the stamps back, so a batch must not start until the view is rebuilt.
    """
    # The view definition is enough: a stale view selects bronze raw_text with no stamp rewrite.
    # Joining gold to the view to sample one row took minutes on this warehouse.
    with conn.cursor() as cur:
        cur.execute(
            "SELECT pg_get_viewdef('staging.stg_bronze_event_youtube_transcript'::regclass, true)"
        )
        row = cur.fetchone()
    definition = (row[0] or "") if row else ""
    return "regexp_replace" not in definition


def list_stamped_video_ids(conn, *, limit: int) -> list[str]:
    """The next ``limit`` video ids this dbt batch will touch.

    Phase 1: stamped rows in ``events_text_search`` (documents follow once search is clean).
    Phase 2: stamped ``event_documents`` whose search row is already clean.
    """
    if limit <= 0:
        return []
    search_sql = (
        "SELECT video_id FROM gold.events_text_search "
        f"WHERE transcript_source = 'localview' AND {_STAMP_SQL.format(col='raw_text')} "
        "ORDER BY video_id "
        "LIMIT %s"
    )
    docs_sql = (
        "SELECT t.video_id FROM gold.event_documents t "
        "JOIN gold.events_text_search e ON e.video_id = t.video_id "
        "WHERE t.document_source = 'localview' "
        f"AND {_STAMP_SQL.format(col='t.content')} "
        f"AND NOT {_STAMP_SQL.format(col='e.raw_text')} "
        "ORDER BY t.video_id "
        "LIMIT %s"
    )
    with conn.cursor() as cur:
        cur.execute(search_sql, (int(limit),))
        ids = [row[0] for row in cur.fetchall()]
        if ids:
            return ids
        cur.execute(docs_sql, (int(limit),))
        return [row[0] for row in cur.fetchall()]


def resolve_dbt_bin(root) -> str:
    """Prefer ``DBT_BIN``, then ``.venv-dbt`` / ``dbt_project/.venv_dbt``, else PATH."""
    explicit = os.environ.get("DBT_BIN", "").strip()
    if explicit:
        return explicit
    for path in (
        root / ".venv-dbt" / "bin" / "dbt",
        root / "dbt_project" / ".venv_dbt" / "bin" / "dbt",
        root / ".venv_dbt" / "bin" / "dbt",
    ):
        if path.is_file():
            return str(path)
    return "dbt"


def dbt_batch_command(*, batch: int, root=None, wait_minutes: int = 90) -> list[str]:
    """Args for one strip batch, through the one-build-at-a-time guard (#3751)."""
    root = root or repo_root(__file__)
    return [
        sys.executable,
        "-m",
        "hosting.dbt_guard",
        "--wait-minutes",
        str(int(wait_minutes)),
        "--",
        "run",
        "--select",
        *_DBT_SELECT,
        "--vars",
        f"{{strip_timestamps_batch: {int(batch)}}}",
    ]


def run_dbt_batch(*, batch: int, dry_run: bool = False) -> float:
    """Run one timed dbt batch; return elapsed seconds (0.0 on dry-run)."""
    root = repo_root(__file__)
    cmd = dbt_batch_command(batch=batch, root=root)
    env = dict(os.environ)
    env["DBT_PROFILES_DIR"] = str(root / "dbt_project")
    env.setdefault("DBT_BIN", resolve_dbt_bin(root))
    cwd = root / "dbt_project"
    if dry_run:
        logger.info("[dry-run] would run: (cd {}) {}", cwd, " ".join(cmd))
        return 0.0
    logger.info("Rewriting up to {:,} stamped rows: (cd {}) {}", batch, cwd, " ".join(cmd))
    started = time.monotonic()
    result = subprocess.run(cmd, cwd=cwd, env=env, check=False)
    elapsed = time.monotonic() - started
    if result.returncode != 0:
        raise SystemExit(f"dbt exited {result.returncode} after {elapsed:.1f}s")
    logger.success("dbt batch finished in {:.1f}s", elapsed)
    return elapsed


def run_speaker_intros(video_ids: Sequence[str], *, url: str, dry_run: bool) -> None:
    """Re-extract introductions for rewritten videos so character offsets match served text."""
    if not video_ids:
        logger.info("No video ids for speaker introductions")
        return
    from ingestion.youtube.speaker_intros import run as run_intros

    stats = run_intros(url=url, video_ids=list(video_ids), dry_run=dry_run)
    logger.success(
        "Speaker intros: {:,} transcripts, {:,} introductions",
        stats.transcripts,
        stats.intros,
    )


def _connect(url: str):
    import psycopg2

    return psycopg2.connect(url)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--database-url", help="Local warehouse DSN (default: OPEN_NAVIGATOR_DATABASE_URL)")
    p.add_argument(
        "--apply",
        action="store_true",
        help="Run one dbt strip batch (default is count-only)",
    )
    p.add_argument(
        "--batch",
        type=int,
        default=200,
        help="Rows per strip_timestamps_batch run (default 200; start small to time it)",
    )
    p.add_argument(
        "--assume-seconds",
        type=float,
        default=None,
        help="Seconds per batch for a projection without running dbt (status / planning)",
    )
    p.add_argument(
        "--speaker-intros",
        action="store_true",
        help="After --apply, re-read introductions for the video ids in this batch",
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="Allow --apply when the projected remaining work exceeds 3 days",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="With --apply: print the dbt command and skip writes (still counts)",
    )
    args = p.parse_args(list(argv) if argv is not None else None)

    if args.batch <= 0:
        raise SystemExit("--batch must be a positive integer")

    url = database_url(args.database_url)
    conn = _connect(url)
    try:
        before = count_stamped(conn)
    finally:
        conn.close()

    logger.info(
        "Stamped LocalView rows: events_text_search={:,}, event_documents={:,}; "
        "speaker intros on stamped search rows={:,}",
        before.events_text_search,
        before.event_documents,
        before.intros_on_stamped,
    )

    if before.remaining == 0:
        logger.success("No stamped served transcripts left")
        return 0

    if args.assume_seconds is not None:
        proj = project_backfill(
            remaining=before.remaining, batch=args.batch, seconds_per_batch=args.assume_seconds
        )
        logger.info("Projection (assumed timing): {}", format_projection(proj))

    if not args.apply:
        logger.info(
            "Count-only. To rewrite one bounded batch: "
            "python -m ingestion.youtube.strip_caption_stamps --apply --batch {}",
            args.batch,
        )
        return 0

    conn = _connect(url)
    try:
        stale_view = staging_still_keeps_stamps(conn)
    finally:
        conn.close()
    if stale_view:
        logger.error(
            "staging.stg_bronze_event_youtube_transcript still serves caption stamps. "
            "Rebuild that view (and the other strip_inline_timestamps views) before a batch, "
            "or the rewrite puts the stamps back."
        )
        return 2

    # Gate on a prior timing when the operator already measured (or assumed) duration.
    if args.assume_seconds is not None:
        gate = project_backfill(
            remaining=before.remaining, batch=args.batch, seconds_per_batch=args.assume_seconds
        )
        if gate.exceeds_safe_limit and not args.force:
            logger.error(
                "Projected remaining work is over 3 days; not starting. "
                "Cut --batch, find a faster path, or pass --force after the owner sees the sum: {}",
                format_projection(gate),
            )
            return 2

    conn = _connect(url)
    try:
        batch_ids = list_stamped_video_ids(conn, limit=args.batch)
    finally:
        conn.close()

    # Spot-check: the first id really opens with stamps (shared Python rule).
    if batch_ids:
        conn = _connect(url)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT raw_text FROM gold.events_text_search WHERE video_id = %s",
                    (batch_ids[0],),
                )
                row = cur.fetchone()
                if row and not has_inline_timestamps(row[0]):
                    logger.warning(
                        "First batch video_id {} did not match the Python stamp probe; "
                        "SQL and Python rules may have drifted",
                        batch_ids[0],
                    )
        finally:
            conn.close()

    elapsed = run_dbt_batch(batch=args.batch, dry_run=args.dry_run)

    if args.speaker_intros:
        run_speaker_intros(batch_ids, url=url, dry_run=args.dry_run)

    conn = _connect(url)
    try:
        after = count_stamped(conn)
    finally:
        conn.close()

    cleared = max(0, before.remaining - after.remaining)
    logger.info(
        "After this batch: events_text_search={:,}, event_documents={:,} "
        "(cleared about {:,} from the bottleneck count)",
        after.events_text_search,
        after.event_documents,
        cleared,
    )

    if elapsed > 0 and after.remaining > 0:
        proj = project_backfill(
            remaining=after.remaining, batch=args.batch, seconds_per_batch=elapsed
        )
        logger.info("Projection from this timed batch: {}", format_projection(proj))
        if proj.exceeds_safe_limit and not args.force:
            logger.warning(
                "Remaining work projects over 3 days at this rate — do not loop overnight; "
                "report the arithmetic and cut the list or raise the batch only after timing holds"
            )
            return 2
    elif after.remaining == 0:
        logger.success("Backfill finished: no stamped served transcripts left")

    return 0


if __name__ == "__main__":
    sys.exit(main())
