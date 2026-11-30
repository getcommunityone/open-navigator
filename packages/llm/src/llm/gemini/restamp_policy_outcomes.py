"""Re-read saved Part 1 analyses for videos stamped as failed, and fix what the old pipeline got wrong (#1574).

No model calls. Dry run unless ``--apply``.

Until #1574 the light analysis treated any ``_error`` in a reply as a failure, including a model note
next to real decisions ("Video not directly accessible; analysis based on transcript captions
only.") and a valid meeting with nothing to extract. Each such failure also marked the bronze
transcript excluded as a non-meeting, wiping its text. This tool, per errored video:

* ``model_note`` / ``no_items``: re-reads the saved analysis file. When it holds a meeting (with items,
  or with none and no "not a meeting" verdict) the file is rewritten with the note under
  ``analysis_note``, the video is stamped analyzed, and a transcript the bug wiped is restored from the
  local transcript cache (``01_transcripts/``). A file that turns out to be a real "not a meeting"
  verdict is left alone.
* ``persist_failed`` (``int(None)``): the analysis was saved and stamped; only the bronze write
  crashed. The error is cleared.
* ``--requeue <groups>``: for groups a re-run can fix (``truncated``, ``parse_failed``, ``note_only``),
  moves the failed analysis file to ``04_runs/<stem>.json.failed`` so the next analyze run does the
  video again, and restores a transcript the bug wiped. The re-run itself is billed and is not
  started here. ``over_tier``, ``network`` and ``rate_limit`` never wrote a file, so they need no
  requeue.

Example (counts only)::

    python -m llm.gemini.restamp_policy_outcomes --state AL
    python -m llm.gemini.restamp_policy_outcomes --apply
    python -m llm.gemini.restamp_policy_outcomes --requeue truncated,parse_failed --apply
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from loguru import logger

from llm.gemini.part1_outcome import (
    ANALYSIS_GROUP_META,
    apply_note,
    classify_analysis_error,
    classify_part1,
)

REPO_ROOT = Path(__file__).resolve().parents[5]
DEFAULT_CACHE = REPO_ROOT / "data" / "cache" / "gemini_transcript_policy"
RESTAMP_GROUPS = frozenset({"model_note", "no_items", "persist_failed"})
REQUEUE_GROUPS = frozenset({"truncated", "parse_failed", "note_only"})
BUG_EXCLUSION = "excluded:non_meeting"


def _error_column(tier: str) -> str:
    return "policy_analysis_error" if tier == "light" else "policy_analysis_full_error"


def fetch_errored_rows(
    conn: Any, *, tier: str, state: str | None, jurisdiction_id: str | None
) -> list[dict]:
    col = _error_column(tier)
    at_col = "policy_analysis_at" if tier == "light" else "policy_analysis_full_at"
    sql = f"""
        SELECT y.video_id, y.jurisdiction_id, y.state_code, y.channel_id, y.title,
               y.event_date::text, btrim(y.{col}), y.{at_col} IS NOT NULL, t.transcript_source,
               COALESCE(t.has_transcript, false)
        FROM bronze.bronze_event_youtube y
        LEFT JOIN bronze.bronze_event_youtube_transcript t ON t.video_id = y.video_id
        WHERE y.{col} IS NOT NULL
          AND (%(state)s::text IS NULL OR y.state_code = %(state)s)
          AND (%(jid)s::text IS NULL OR y.jurisdiction_id = %(jid)s)
        ORDER BY y.video_id
    """
    keys = ("video_id", "jurisdiction_id", "state_code", "channel_id", "title", "event_date", "error",
            "analyzed_at_set", "transcript_source", "has_transcript")  # fmt: skip
    with conn.cursor() as cur:
        cur.execute(sql, {"state": state, "jid": jurisdiction_id})
        return [dict(zip(keys, r)) for r in cur.fetchall()]


def _read_json_object(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _matches_analysis(path: Path, video_id: str) -> bool:
    from llm.gemini.transcript_cache_paths import (
        meta_path_for_analysis,
        video_id_from_analysis,
    )

    payload = _read_json_object(path)
    if payload is None or path.is_symlink():
        return False
    payload_id = video_id_from_analysis(payload)
    meta_id = str(
        (_read_json_object(meta_path_for_analysis(path)) or {}).get("video_id") or ""
    )
    claims = {value for value in (payload_id, meta_id) if value}
    if claims:
        return claims == {video_id}
    return path.stem in {
        video_id,
        f"{video_id}_analysis",
        f"{video_id}_full",
        f"{video_id}_analysis_full",
    }


def find_analysis_file(cache_dir: Path, row: dict, tier: str) -> Path | None:
    from llm.gemini.transcript_cache_paths import resolve_analysis_path

    vid = row["video_id"]
    if not vid:
        return None
    kwargs = {
        "video_id": vid,
        "state_code": row.get("state_code"),
        "channel_id": row.get("channel_id"),
    }
    try:
        # The normal resolver prefers a title/date match. Verify its identity, and
        # retry without the title shortcut if another meeting shares those values.
        for title in (row.get("title") or "", ""):
            path = resolve_analysis_path(
                cache_dir,
                row["jurisdiction_id"] or "",
                title=title,
                event_date=row.get("event_date"),
                **kwargs,
            )
            if path is None:
                continue
            if tier == "full" and not path.stem.endswith("_full"):
                path = path.with_name(f"{path.stem}_full{path.suffix}")
            if tier == "light" and path.stem.endswith("_full"):
                continue
            if _matches_analysis(path, vid):
                return path
    except (OSError, ValueError, AttributeError) as exc:
        logger.debug("No analysis path for {}: {}", vid, exc)
    return None


def reassess_saved_analysis(data: Any) -> tuple[str, dict | None]:
    """What a saved analysis file is under the #1574 rules: ``(kind, payload to write or None)``.

    A file written for a failure that has no meeting object (a parse failure) is ``unparsed``."""
    if not isinstance(data, dict) or not isinstance(data.get("meeting"), dict):
        return "unparsed", None
    root = {
        k: v
        for k, v in data.items()
        if k not in ("document1_excerpt", "parsed_fragment")
    }
    outcome = classify_part1(root, response_text="", truncated=False)
    if not outcome.analyzed:
        return outcome.kind, None
    payload = apply_note(dict(root), outcome.note)
    if outcome.kind == "no_items":
        payload["_no_items"] = True
    return outcome.kind, payload


def _restore_transcript(conn: Any, cache_dir: Path, row: dict, *, apply: bool) -> str:
    """Put back a bronze transcript the old pipeline wiped. Returns what happened."""
    if (row.get("transcript_source") or "") != BUG_EXCLUSION:
        return "not_wiped"
    from llm.gemini.transcript_cache_paths import load_local_transcript_payload

    vid = row["video_id"]
    yt = {}
    try:
        for title in (row.get("title") or "", ""):
            loaded = load_local_transcript_payload(
                cache_dir,
                row["jurisdiction_id"] or "",
                video_id=vid,
                title=title,
                event_date=row.get("event_date"),
                state_code=row.get("state_code"),
                channel_id=row.get("channel_id"),
            )
            if not loaded or not isinstance(loaded[1], dict):
                continue
            path, payload = loaded
            candidate = payload.get("youtube")
            if not isinstance(candidate, dict):
                continue
            claims = {
                str(value).strip()
                for value in (payload.get("video_id"), candidate.get("video_id"))
                if value
            }
            if claims == {vid} or (
                not claims and path.name == f"{vid}_transcript.json"
            ):
                yt = candidate
                break
    except (OSError, ValueError, AttributeError) as exc:
        logger.debug("No local transcript for {}: {}", vid, exc)
    if not (yt.get("raw_text") or "").strip() and not yt.get("segments"):
        return "no_local_copy"
    if not apply:
        return "restored"
    # A caption worker may have restored this video after the initial scan.
    # Update only if the row is still in the exact state left by the old bug.
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE bronze.bronze_event_youtube_transcript
            SET raw_text = %(raw_text)s, segments = %(segments)s::jsonb, language = %(language)s,
                is_auto_generated = %(auto)s, transcript_source = %(source)s, has_transcript = true,
                transcript_quality = %(quality)s, last_updated = CURRENT_TIMESTAMP
            WHERE video_id = %(video_id)s AND transcript_source = %(excluded)s
              AND has_transcript IS FALSE AND raw_text IS NULL AND segments IS NULL
            """,
            {
                "video_id": vid,
                "excluded": BUG_EXCLUSION,
                "raw_text": yt.get("raw_text"),
                "segments": json.dumps(yt["segments"]) if yt.get("segments") else None,
                "language": yt.get("language"),
                "auto": yt.get("is_auto_generated"),
                "source": yt.get("transcript_source") or "local_cache",
                "quality": "medium" if yt.get("is_auto_generated") else "high",
            },
        )
        return "restored" if cur.rowcount else "not_wiped"


def _claim_error(conn: Any, row: dict, tier: str) -> bool:
    """Lock the error row before touching cache or transcript data."""
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT 1 FROM bronze.bronze_event_youtube WHERE video_id = %s "
            f"AND btrim({_error_column(tier)}) = %s FOR UPDATE",
            (row["video_id"], row["error"]),
        )
        return cur.fetchone() is not None


def _write_analysis(path: Path, payload: dict) -> None:
    """Keep the previous file intact if writing the replacement fails."""
    temp_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False
        ) as temp:
            temp_path = Path(temp.name)
            json.dump(payload, temp, indent=2, ensure_ascii=False)
            temp.write("\n")
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def _stamp_ok(conn: Any, row: dict, path: Path, tier: str) -> None:
    col = "policy_analysis" if tier == "light" else "policy_analysis_full"
    try:
        rel = str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        rel = str(path)
    with conn.cursor() as cur:
        cur.execute(
            f"UPDATE bronze.bronze_event_youtube SET {col}_at = COALESCE({col}_at, %s), {col}_path = %s, "
            f"{col}_error = NULL, last_updated = CURRENT_TIMESTAMP WHERE video_id = %s",
            (datetime.now(UTC), rel, row["video_id"]),
        )


def _clear_error(conn: Any, row: dict, tier: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            f"UPDATE bronze.bronze_event_youtube SET {_error_column(tier)} = NULL, "
            "last_updated = CURRENT_TIMESTAMP WHERE video_id = %s",
            (row["video_id"],),
        )


def failed_file_destination(path: Path) -> Path:
    """``02_analysis/<stem>.json`` -> ``04_runs/<stem>.json.failed`` (outside every ``*.json`` glob)."""
    return path.parent.parent / "04_runs" / (path.name + ".failed")


def _process_row(
    conn: Any,
    row: dict,
    group: str,
    *,
    cache_dir: Path,
    tier: str,
    requeue: frozenset[str],
    apply: bool,
    actions: Counter,
) -> None:
    if group == "persist_failed":
        if row["analyzed_at_set"]:
            actions["persist_failed:clear_error"] += 1
            if apply:
                _clear_error(conn, row, tier)
        else:
            actions["persist_failed:not_analyzed"] += 1
        return
    if group not in RESTAMP_GROUPS and not (
        group in requeue and group in REQUEUE_GROUPS
    ):
        return
    path = find_analysis_file(cache_dir, row, tier)
    if group in ("model_note", "no_items"):
        if path is None:
            actions[f"{group}:no_file"] += 1
            return
        data = _read_json_object(path)
        if data is None:
            actions[f"{group}:unreadable_file"] += 1
            return
        kind, payload = reassess_saved_analysis(data)
        if payload is None:
            actions[f"{group}:file_says_{kind}"] += 1
            return
        actions[f"{group}:restamp_{kind}"] += 1
        actions[
            f"transcript:{_restore_transcript(conn, cache_dir, row, apply=apply)}"
        ] += 1
        if apply:
            _stamp_ok(conn, row, path, tier)
            _write_analysis(path, payload)
        return

    if path is not None:
        data = _read_json_object(path)
        if data and data.get("_error") and "meeting" not in data:
            dest = failed_file_destination(path)
            if dest.exists():
                actions[f"{group}:archive_exists"] += 1
                return
            actions[f"{group}:requeue_move_failed_file"] += 1
            if apply:
                dest.parent.mkdir(parents=True, exist_ok=True)
                try:
                    dest.hardlink_to(path)
                except FileExistsError:
                    actions[f"{group}:requeue_move_failed_file"] -= 1
                    actions[f"{group}:archive_exists"] += 1
                    return
                path.unlink()
        else:
            actions[f"{group}:file_not_a_failure_file"] += 1
            return
    else:
        actions[f"{group}:requeue_no_file"] += 1
    actions[f"transcript:{_restore_transcript(conn, cache_dir, row, apply=apply)}"] += 1


def process_rows(
    conn: Any,
    rows: list[dict],
    *,
    cache_dir: Path,
    tier: str = "light",
    requeue: frozenset[str] = frozenset(),
    apply: bool = False,
) -> dict[str, Any]:
    """Classify, restamp and (optionally) requeue. Returns counts; writes only when ``apply``."""
    by_group: Counter = Counter()
    actions: Counter = Counter()
    for row in rows:
        group = classify_analysis_error(row["error"])
        by_group[group] += 1
        if group not in RESTAMP_GROUPS and group not in requeue:
            continue

        # One transaction per video. Transcript changes roll back together with
        # the analysis stamp if a cache operation fails.
        with conn if apply else nullcontext():
            if apply and not _claim_error(conn, row, tier):
                actions[f"{group}:error_changed"] += 1
                continue
            _process_row(
                conn,
                row,
                group,
                cache_dir=cache_dir,
                tier=tier,
                requeue=requeue,
                apply=apply,
                actions=actions,
            )
    return {
        "apply": apply,
        "tier": tier,
        "rows": len(rows),
        "groups": dict(by_group.most_common()),
        "fix_by_group": {g: ANALYSIS_GROUP_META[g][2] for g in by_group},
        "actions": dict(sorted(actions.items())),
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "--apply",
        action="store_true",
        help="Write files and stamps (default: counts only)",
    )
    p.add_argument("--tier", choices=("light", "full"), default="light")
    p.add_argument("--state", default=None, help="2-letter state code")
    p.add_argument("--jurisdiction-id", default=None)
    p.add_argument(
        "--requeue",
        default="",
        help=f"Comma-separated groups to make due for the next (billed) analyze run: {', '.join(sorted(REQUEUE_GROUPS))}",
    )
    p.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--database-url", default=None)
    return p


def main(argv: list[str] | None = None) -> int:
    import psycopg2

    from llm.gemini.browser_policy_analysis import _database_url

    args = build_parser().parse_args(argv)
    requeue = frozenset(g.strip() for g in (args.requeue or "").split(",") if g.strip())
    unknown = requeue - REQUEUE_GROUPS
    if unknown:
        raise SystemExit(
            f"--requeue takes {sorted(REQUEUE_GROUPS)}, not {sorted(unknown)}"
        )
    conn = psycopg2.connect(_database_url(args.database_url))
    try:
        rows = fetch_errored_rows(
            conn,
            tier=args.tier,
            state=(args.state or "").strip().upper() or None,
            jurisdiction_id=(args.jurisdiction_id or "").strip() or None,
        )
        result = process_rows(
            conn,
            rows,
            cache_dir=args.cache_dir.resolve(),
            tier=args.tier,
            requeue=requeue,
            apply=args.apply,
        )
    finally:
        conn.close()
    print(json.dumps(result, indent=2))
    if not args.apply:
        logger.info("Dry run: nothing written. Add --apply to write.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
