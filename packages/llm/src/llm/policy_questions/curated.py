"""Curated featured policy questions & exemplar centroids (#2007).

Hand-authored featured questions live in ``dbt_project/seeds/curated_policy_questions.csv``
and their hand-verified exemplar decisions live in ``dbt_project/seeds/curated_question_instance.csv``.
Both ``cluster_questions`` (full re-cluster) and ``assign_instances`` (incremental Load step)
use these helpers so curated featured questions always have unit centroids in
``bronze.bronze_question_centroid`` and already-curated decisions are never re-assigned or
reported as unassigned.
"""

from __future__ import annotations

import csv
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Set, Tuple

import numpy as np
from loguru import logger

from llm.policy_questions import db
from llm.policy_questions.coarse_theme import UNTHEMED, coarse_theme


def default_seeds_dir() -> Optional[Path]:
    """Locate ``dbt_project/seeds`` in the repository checkout, or None when absent."""
    # packages/llm/src/llm/policy_questions/curated.py -> parents[5] is repo root
    for parent in Path(__file__).resolve().parents:
        cand = parent / "dbt_project" / "seeds"
        if (cand / "curated_policy_questions.csv").is_file():
            return cand
    return None


def load_curated_questions(seeds_dir: Optional[Path] = None) -> Dict[str, str]:
    """Return ``{question_id: primary_theme}`` from ``curated_policy_questions.csv``.

    ``question_id`` mirrors ``dbt_project/models/marts/policy_question.sql``:
    ``md5(primary_theme || '|' || canonical_text)``.
    """
    root = seeds_dir if seeds_dir is not None else default_seeds_dir()
    if root is None:
        return {}
    path = root / "curated_policy_questions.csv"
    if not path.is_file():
        return {}
    out: Dict[str, str] = {}
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            theme = (row.get("primary_theme") or "").strip()
            text = (row.get("canonical_text") or "").strip()
            if not theme or not text:
                continue
            out[db.md5(theme, text)] = theme
    return out


def load_curated_instances(seeds_dir: Optional[Path] = None) -> Dict[str, List[str]]:
    """Return ``{question_id: [source_id, ...]}`` from ``curated_question_instance.csv``."""
    root = seeds_dir if seeds_dir is not None else default_seeds_dir()
    if root is None:
        return {}
    path = root / "curated_question_instance.csv"
    if not path.is_file():
        return {}
    by_q: Dict[str, List[str]] = defaultdict(list)
    seen: Dict[str, Set[str]] = defaultdict(set)
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            qid = (row.get("question_id") or "").strip()
            sid = (row.get("source_id") or "").strip()
            if not qid or not sid or sid in seen[qid]:
                continue
            seen[qid].add(sid)
            by_q[qid].append(sid)
    return dict(by_q)


def curated_mapped_source_ids(seeds_dir: Optional[Path] = None) -> Set[str]:
    """Every decision ``source_id`` already attached to a curated featured question."""
    return {sid for sids in load_curated_instances(seeds_dir).values() for sid in sids}


def _pick_coarse_theme(exemplar_themes: Sequence[str], primary_theme: str) -> str:
    """Choose the coarse_theme bucket matching the curated question's embedded exemplars.

    Uses the majority non-``__unthemed__`` coarse theme among embedded exemplars so new
    decisions on the same subject land in the same bucket (e.g. data-center decisions are
    predominantly ``Zoning and Land Use``). Ties prefer the canonicalized ``primary_theme``,
    then alphabetical order for determinism.
    """
    preferred = coarse_theme(primary_theme.replace("_", " "))
    counts = Counter(t for t in exemplar_themes if t and t != UNTHEMED)
    if not counts:
        return preferred
    top_count = max(counts.values())
    winners = [t for t, c in counts.items() if c == top_count]
    if preferred in winners:
        return preferred
    return sorted(winners)[0]


def compute_curated_centroid_rows(
    emb_by_source_id: Mapping[str, Tuple[str, np.ndarray]],
    *,
    seeds_dir: Optional[Path] = None,
    model_name: str = "curated",
) -> List[Tuple[str, str, List[float], int, str]]:
    """Build ``bronze_question_centroid`` rows for curated questions with embedded exemplars.

    Each centroid is the L2-normalized mean of its embedded exemplar vectors. Curated
    questions with no embedded exemplars (or a zero mean vector) are skipped honestly.
    """
    questions = load_curated_questions(seeds_dir)
    instances = load_curated_instances(seeds_dir)
    rows: List[Tuple[str, str, List[float], int, str]] = []
    for qid, primary_theme in questions.items():
        sids = instances.get(qid) or []
        vecs: List[np.ndarray] = []
        themes: List[str] = []
        expected_dim: Optional[int] = None
        for sid in sids:
            hit = emb_by_source_id.get(sid)
            if hit is None:
                continue
            theme, vec = hit
            arr = np.asarray(vec, dtype=np.float32)
            if arr.ndim != 1 or arr.shape[0] == 0 or not np.all(np.isfinite(arr)):
                continue
            if expected_dim is None:
                expected_dim = arr.shape[0]
            elif arr.shape[0] != expected_dim:
                logger.warning(
                    "curated centroid {}: skipping exemplar {} with dim {} (expected {})",
                    qid,
                    sid,
                    arr.shape[0],
                    expected_dim,
                )
                continue
            vecs.append(arr)
            themes.append(theme)
        if not vecs:
            continue
        centroid = np.vstack(vecs).mean(axis=0)
        norm = float(np.linalg.norm(centroid))
        if not math.isfinite(norm) or norm <= 0.0:
            continue
        centroid = centroid / norm
        bucket = _pick_coarse_theme(themes, primary_theme)
        rows.append((qid, bucket, centroid.astype(float).tolist(), len(vecs), model_name))
    return rows
