"""
CLI: assign NEW/unmapped instances to existing questions (incremental, LLM-free).

The common steady-state path: embed new decisions (``embed_instances``), then
attach each to the nearest stored question centroid *within its coarse theme*. No
re-clustering, no Gemini calls. Below-threshold decisions are left unmapped (they
become questions on the next full re-cluster) rather than forced into a wrong one.

    python -m llm.policy_questions.assign_instances [--threshold 0.55]
    python -m llm.policy_questions.assign_instances --embed --local-warehouse --result-json out.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from loguru import logger

from llm.policy_questions import cluster as cl
from llm.policy_questions import curated, db, sources


class IncompatibleEmbeddingError(RuntimeError):
    """A decision embedding has a different dimension than the stored question centroids."""


def _unassigned_detail(
    decision: Dict[str, Any],
    *,
    theme: str | None,
    reason: str,
    score: float | None = None,
    threshold: float = 0.55,
) -> str:
    place_parts = [
        p
        for p in (decision.get("jurisdiction_name") or decision.get("city"), decision.get("state_code"))
        if p
    ]
    place = ", ".join(str(p) for p in place_parts)
    headline = str(decision.get("headline") or decision.get("decision_statement") or "").strip()
    if len(headline) > 160:
        headline = headline[:157] + "..."
    head = " · ".join(p for p in (place, headline) if p)
    theme_label = theme or "unknown"
    if reason == "new_theme":
        why = f"no stored questions for theme '{theme_label}'"
    else:
        best = "n/a" if score is None else f"{score:.2f}"
        why = f"best similarity {best} < {threshold:.2f} (theme '{theme_label}')"
    return f"{head} — {why}" if head else why


def write_result_json(
    path: Path,
    counts: Dict[str, int],
    items: List[Dict[str, Any]],
    *,
    dry_run: bool = False,
) -> None:
    """Write counts and unassigned/error items for the Load tab's step row (#885)."""
    payload = {
        "schema": 1,
        "kind": "assign-questions",
        "dry_run": dry_run,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "counts": counts,
        "items": items,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    tmp.replace(path)


def _load_public_mapped_decisions(conn) -> set[str]:
    """Decisions already present in ``public.question_instance`` (including curated seed rows)."""
    with conn.cursor() as cur:
        cur.execute("select to_regclass('public.question_instance')")
        row = cur.fetchone() if hasattr(cur, "fetchone") else None
        if not row or not row[0]:
            return set()
        cur.execute(
            "select source_id from public.question_instance where source_type=%s",
            (sources.LOCAL_DECISION,),
        )
        return {r[0] for r in cur.fetchall() if r and r[0]}


def run(
    threshold: float = 0.55,
    database_url: str | None = None,
    *,
    items: List[Dict[str, Any]] | None = None,
    seeds_dir: Path | None = None,
) -> Dict[str, int]:
    conn = db.connect(database_url)
    try:
        db.ensure_tables(conn)
        decisions = {r["source_id"]: r for r in sources.load_decisions(conn)}

        with conn.cursor() as cur:
            cur.execute(
                "select question_id, coarse_theme, centroid from bronze.bronze_question_centroid "
                "where centroid is not null"
            )
            centroids = list(cur.fetchall())
            cur.execute(
                "select source_id from bronze.bronze_question_instance where source_type=%s",
                (sources.LOCAL_DECISION,),
            )
            mapped = {r[0] for r in cur.fetchall()}
            cur.execute(
                "select source_id, coarse_theme, embedding from bronze.bronze_pq_embedding "
                "where source_type=%s and embedding is not null",
                (sources.LOCAL_DECISION,),
            )
            embs = cur.fetchall()

        # Skip decisions already mapped via curated_question_instance or public.question_instance (#2007).
        mapped |= curated.curated_mapped_source_ids(seeds_dir)
        mapped |= _load_public_mapped_decisions(conn)

        # Ensure curated featured questions with embedded exemplars have stored centroids (#2007).
        # Validate embedding dimensions BEFORE upserting so a mixed-model run raises
        # IncompatibleEmbeddingError without writing mismatched vectors into bronze_question_centroid.
        existing_dims = {
            np.asarray(vec, dtype=np.float32).shape[0]
            for _, _, vec in centroids
            if np.asarray(vec, dtype=np.float32).ndim == 1
        }
        if len(existing_dims) > 1:
            raise IncompatibleEmbeddingError(
                f"Stored question centroids have mixed dimensions {sorted(existing_dims)}. "
                "Re-embed with --full-refresh using one encoder and re-cluster."
            )
        expected_dim = next(iter(existing_dims), None)
        emb_by_source_id = {
            source_id: (theme or "__unthemed__", np.asarray(vec, dtype=np.float32))
            for source_id, theme, vec in embs
        }
        existing_centroid_qids = {qid for qid, _, _ in centroids}
        missing_curated = [
            row
            for row in curated.compute_curated_centroid_rows(emb_by_source_id, seeds_dir=seeds_dir)
            if row[0] not in existing_centroid_qids
        ]
        if missing_curated:
            curated_dims = {len(row[2]) for row in missing_curated}
            if len(curated_dims) > 1 or (expected_dim is not None and curated_dims != {expected_dim}):
                raise IncompatibleEmbeddingError(
                    f"Curated centroid dimension mismatch: curated exemplar embeddings have "
                    f"dimension {sorted(curated_dims)}, but stored question centroids have "
                    f"dimension {expected_dim}. Re-embed with --full-refresh using the same encoder "
                    "and re-cluster if switching models."
                )
            db.upsert(
                conn,
                "bronze.bronze_question_centroid",
                ["question_id", "coarse_theme", "centroid", "member_count", "model_name"],
                missing_curated,
                conflict_key="question_id",
            )
            centroids.extend((qid, theme, vec) for qid, theme, vec, _, _ in missing_curated)

        by_theme: Dict[str, List] = defaultdict(list)
        qid_by_theme: Dict[str, List[str]] = defaultdict(list)
        for qid, theme, vec in centroids:
            by_theme[theme].append(np.asarray(vec, dtype=np.float32))
            qid_by_theme[theme].append(qid)
        theme_mat = {t: np.vstack(v) for t, v in by_theme.items()}

        rows = []
        skipped = 0
        for source_id, theme, vec in embs:
            if source_id in mapped or source_id not in decisions:
                continue
            r = decisions[source_id]
            mat = theme_mat.get(theme)
            if mat is None:
                skipped += 1
                if items is not None:
                    items.append(
                        {
                            "file": str(source_id),
                            "video_id": None,
                            "tier": None,
                            "outcome": "skipped",
                            "reason": "new_theme",
                            "detail": _unassigned_detail(
                                r, theme=theme, reason="new_theme", threshold=threshold
                            ),
                        }
                    )
                continue
            vec_arr = np.asarray(vec, dtype=np.float32)
            if vec_arr.ndim != 1 or vec_arr.shape[0] != mat.shape[1]:
                raise IncompatibleEmbeddingError(
                    f"Embedding dimension mismatch for decision {source_id}: embedding has "
                    f"dimension {vec_arr.shape[0] if vec_arr.ndim == 1 else vec_arr.shape}, "
                    f"but stored question centroids for theme '{theme}' have dimension {mat.shape[1]}. "
                    "Re-embed with --full-refresh using the same encoder and re-cluster if switching models."
                )
            idx, score = cl.nearest_centroid(vec_arr, mat)
            if idx < 0 or score < threshold:
                skipped += 1
                if items is not None:
                    items.append(
                        {
                            "file": str(source_id),
                            "video_id": None,
                            "tier": None,
                            "outcome": "skipped",
                            "reason": "below_threshold",
                            "detail": _unassigned_detail(
                                r,
                                theme=theme,
                                reason="below_threshold",
                                score=score if idx >= 0 else None,
                                threshold=threshold,
                            ),
                        }
                    )
                continue
            qid = qid_by_theme[theme][idx]
            instance_id = db.md5(sources.LOCAL_DECISION, source_id, qid)
            rows.append(
                (
                    instance_id,
                    qid,
                    sources.LOCAL_DECISION,
                    source_id,
                    r.get("state_code"),
                    r.get("jurisdiction_name"),
                    r.get("city"),
                    r.get("outcome"),
                    r.get("extracted_at"),
                    None,
                    float(score),
                )
            )

        n = db.upsert(
            conn,
            "bronze.bronze_question_instance",
            [
                "instance_id",
                "question_id",
                "source_type",
                "source_id",
                "state_code",
                "jurisdiction_name",
                "city",
                "outcome_raw",
                "occurred_at",
                "session",
                "assign_score",
            ],
            rows,
            conflict_key="instance_id",
        )
        logger.success(
            "Assigned {} new instances ({} left unassigned, below threshold or new theme)",
            n,
            skipped,
        )
        return {"assigned": n, "unassigned": skipped, "unmapped": skipped}
    finally:
        conn.close()


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Assign new decisions to existing questions.")
    ap.add_argument("--threshold", type=float, default=0.55)
    ap.add_argument("--database-url", default=None)
    ap.add_argument(
        "--local-warehouse",
        action="store_true",
        help="Write to the local warehouse (OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV); "
             "never NEON_DATABASE_URL.",
    )
    ap.add_argument(
        "--embed",
        action="store_true",
        help="Embed new decisions with embed_instances before assigning them.",
    )
    ap.add_argument(
        "--result-json",
        type=Path,
        default=None,
        help="Write counts and unassigned decisions to this JSON file.",
    )
    args = ap.parse_args(argv)
    if args.local_warehouse and args.database_url:
        ap.error("--local-warehouse and --database-url cannot be combined")
    try:
        db_url = db.local_warehouse_url() if args.local_warehouse else args.database_url
    except RuntimeError as exc:
        logger.error("{}", exc)
        return 2

    counts: Dict[str, int] = {}
    items: List[Dict[str, Any]] = []
    rc = 0
    try:
        if args.embed:
            from llm.policy_questions import embed_instances

            counts["embedded"] = embed_instances.run(source="decisions", database_url=db_url)
        stats = run(threshold=args.threshold, database_url=db_url, items=items)
        counts["assigned"] = stats["assigned"]
        counts["unassigned"] = stats["unassigned"]
    except Exception as exc:
        rc = 1
        reason = (
            "incompatible_embedding"
            if type(exc).__name__ == "IncompatibleEmbeddingError"
            else "assign_failed"
        )
        items.append(
            {
                "file": "assign-questions",
                "video_id": None,
                "tier": None,
                "outcome": "error",
                "reason": reason,
                "detail": str(exc)[:1000],
            }
        )
        counts["errors"] = counts.get("errors", 0) + 1
        logger.error("assign_instances failed: {}", exc)
    finally:
        if args.result_json:
            try:
                write_result_json(args.result_json, counts, items)
            except OSError as exc:
                logger.warning("Could not write the result file {}: {}", args.result_json, exc)
    return rc


if __name__ == "__main__":
    sys.exit(main())
