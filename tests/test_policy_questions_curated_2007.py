"""#2007: curated featured policy questions get unit centroids and already-curated decisions are skipped."""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest

curated_mod = pytest.importorskip("llm.policy_questions.curated")
pq_db = pytest.importorskip("llm.policy_questions.db")
assign_mod = pytest.importorskip("llm.policy_questions.assign_instances")
cluster_mod = pytest.importorskip("llm.policy_questions.cluster_questions")


def _write_seeds(tmp_path: Path, questions: list[dict[str, str]], instances: list[dict[str, str]]) -> Path:
    with (tmp_path / "curated_policy_questions.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(
            fh, fieldnames=["canonical_text", "primary_theme", "topic_code", "cofog_code", "display_order", "aliases"]
        )
        w.writeheader()
        w.writerows(questions)
    with (tmp_path / "curated_question_instance.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(
            fh, fieldnames=["question_id", "source_id", "state_code", "jurisdiction_name", "city", "outcome_raw", "occurred_at"]
        )
        w.writeheader()
        w.writerows(instances)
    return tmp_path


class _FakeCursor:
    def __init__(self, batches: list[Any], fetchone_vals: list[Any] | None = None) -> None:
        self._batches = batches
        self._fetchone = fetchone_vals if fetchone_vals is not None else []
        self._current: list[Any] = []

    def __enter__(self) -> _FakeCursor:
        return self

    def __exit__(self, *_a: Any) -> bool:
        return False

    def execute(self, _sql: str, _params: Any = None) -> None:
        if "to_regclass" in _sql:
            self._one = self._fetchone.pop(0) if self._fetchone else (None,)
            self._current = []
        else:
            self._one = None
            self._current = self._batches.pop(0) if self._batches else []

    def fetchall(self) -> list[Any]:
        return self._current

    def fetchone(self) -> Any:
        return self._one


class _FakeConn:
    def __init__(self, batches: list[Any], fetchone_vals: list[Any] | None = None) -> None:
        self._batches = list(batches)
        self._fetchone = list(fetchone_vals or [])
        self.closed = False
        self.committed = False

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self._batches, self._fetchone)

    def commit(self) -> None:
        self.committed = True

    def close(self) -> None:
        self.closed = True


def test_compute_curated_centroid_rows_normalizes_and_picks_majority_theme(tmp_path: Path) -> None:
    q_dc = pq_db.md5("economic_development", "Should we allow new data centers?")
    q_str = pq_db.md5("housing", "Should we allow short-term rentals?")
    q_imm = pq_db.md5("public_safety", "Should we cooperate with federal immigration enforcement?")
    seeds = _write_seeds(
        tmp_path,
        [
            {"canonical_text": "Should we allow new data centers?", "primary_theme": "economic_development", "topic_code": "", "cofog_code": "", "display_order": "1", "aliases": "data center"},
            {"canonical_text": "Should we allow short-term rentals?", "primary_theme": "housing", "topic_code": "", "cofog_code": "", "display_order": "2", "aliases": "airbnb"},
            {"canonical_text": "Should we cooperate with federal immigration enforcement?", "primary_theme": "public_safety", "topic_code": "", "cofog_code": "", "display_order": "3", "aliases": ""},
        ],
        [
            {"question_id": q_dc, "source_id": "dc-1", "state_code": "GA", "jurisdiction_name": "Camden", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-01"},
            {"question_id": q_dc, "source_id": "dc-2", "state_code": "GA", "jurisdiction_name": "Bulloch", "city": "", "outcome_raw": "Denied", "occurred_at": "2026-05-02"},
            {"question_id": q_dc, "source_id": "dc-3", "state_code": "AL", "jurisdiction_name": "Auburn", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-03"},
            {"question_id": q_imm, "source_id": "imm-1", "state_code": "MA", "jurisdiction_name": "Medford", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-01"},
            {"question_id": q_imm, "source_id": "imm-2", "state_code": "AZ", "jurisdiction_name": "Phoenix", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-02"},
        ],
    )
    emb_by_source = {
        "dc-1": ("Zoning and Land Use", np.array([1.0, 0.0], dtype=np.float32)),
        "dc-2": ("Zoning and Land Use", np.array([0.0, 1.0], dtype=np.float32)),
        "dc-3": ("Economic Development and Business", np.array([1.0, 0.0], dtype=np.float32)),
        # Tie between Civil Rights and Public Safety -> prefers canonicalized primary_theme ("Public Safety and Emergency Services").
        "imm-1": ("Civil Rights and Equity", np.array([0.0, 1.0], dtype=np.float32)),
        "imm-2": ("Public Safety and Emergency Services", np.array([0.0, 1.0], dtype=np.float32)),
    }
    rows = curated_mod.compute_curated_centroid_rows(emb_by_source, seeds_dir=seeds)
    by_q = {r[0]: r for r in rows}

    # q_str has 0 embedded exemplars -> omitted (no fabricated centroid).
    assert q_str not in by_q
    assert set(by_q) == {q_dc, q_imm}

    _, dc_theme, dc_vec, dc_n, dc_model = by_q[q_dc]
    assert dc_theme == "Zoning and Land Use"
    assert dc_n == 3 and dc_model == "curated"
    assert math.isclose(float(np.linalg.norm(dc_vec)), 1.0, abs_tol=1e-5)

    _, imm_theme, imm_vec, imm_n, _ = by_q[q_imm]
    assert imm_theme == "Public Safety and Emergency Services"
    assert imm_n == 2
    assert math.isclose(float(np.linalg.norm(imm_vec)), 1.0, abs_tol=1e-5)


def test_assign_instances_seeds_curated_centroids_and_skips_curated_and_public_decisions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    q_dc = pq_db.md5("economic_development", "Should we allow new data centers?")
    seeds = _write_seeds(
        tmp_path,
        [{"canonical_text": "Should we allow new data centers?", "primary_theme": "economic_development", "topic_code": "", "cofog_code": "", "display_order": "1", "aliases": "data center"}],
        [{"question_id": q_dc, "source_id": "dec-curated", "state_code": "GA", "jurisdiction_name": "Camden", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-01"}],
    )
    # No stored centroids yet; curated exemplar is embedded, plus one already in public.question_instance, plus one new decision.
    centroids: list[Any] = []
    mapped_bronze: list[Any] = []
    embs = [
        ("dec-curated", "Zoning and Land Use", [1.0, 0.0]),
        ("dec-public", "Zoning and Land Use", [0.99, 0.14]),
        ("dec-new-dc", "Zoning and Land Use", [0.96, 0.28]),
    ]
    mapped_public = [("dec-public",)]
    decisions = [
        {"source_id": "dec-curated", "state_code": "GA", "jurisdiction_name": "Camden", "city": None, "headline": "Curated DC", "outcome": "Approved", "extracted_at": "2026-05-01"},
        {"source_id": "dec-public", "state_code": "VA", "jurisdiction_name": "Loudoun", "city": None, "headline": "Already served DC", "outcome": "Approved", "extracted_at": "2026-05-02"},
        {"source_id": "dec-new-dc", "state_code": "AL", "jurisdiction_name": "Bessemer", "city": "Bessemer", "headline": "Approve data center rezoning", "outcome": "Approved", "extracted_at": "2026-12-01"},
    ]

    conn = _FakeConn([centroids, mapped_bronze, embs, mapped_public], fetchone_vals=[("question_instance",)])
    upserts: dict[str, list[Any]] = {}
    monkeypatch.setattr(pq_db, "connect", lambda _url=None: conn)
    monkeypatch.setattr(pq_db, "ensure_tables", lambda _c: None)
    monkeypatch.setattr(assign_mod.sources, "load_decisions", lambda _c: decisions)
    monkeypatch.setattr(
        pq_db,
        "upsert",
        lambda _c, table, cols, rows, conflict_key: (upserts.setdefault(table, list(rows)), len(rows))[1],
    )

    items: list[dict[str, Any]] = []
    stats = assign_mod.run(threshold=0.55, items=items, seeds_dir=seeds)

    # Curated centroid was seeded into bronze_question_centroid, ONLY dec-new-dc was assigned, and neither
    # dec-curated nor dec-public was re-assigned or reported as unassigned.
    assert stats == {"assigned": 1, "unassigned": 0, "unmapped": 0}
    assert items == []
    assert len(upserts["bronze.bronze_question_centroid"]) == 1
    assert upserts["bronze.bronze_question_centroid"][0][0] == q_dc
    assert upserts["bronze.bronze_question_centroid"][0][1] == "Zoning and Land Use"
    assert len(upserts["bronze.bronze_question_instance"]) == 1
    assert upserts["bronze.bronze_question_instance"][0][1] == q_dc
    assert upserts["bronze.bronze_question_instance"][0][3] == "dec-new-dc"


def test_cluster_questions_writes_curated_centroids_alongside_clusters(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    q_dc = pq_db.md5("economic_development", "Should we allow new data centers?")
    seeds = _write_seeds(
        tmp_path,
        [{"canonical_text": "Should we allow new data centers?", "primary_theme": "economic_development", "topic_code": "", "cofog_code": "", "display_order": "1", "aliases": "data center"}],
        [{"question_id": q_dc, "source_id": "dc-1", "state_code": "GA", "jurisdiction_name": "Camden", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-01"}],
    )
    conn = _FakeConn([])
    upserts: dict[str, list[Any]] = {}
    monkeypatch.setattr(pq_db, "connect", lambda _url=None: conn)
    monkeypatch.setattr(pq_db, "ensure_tables", lambda _c: None)
    monkeypatch.setattr(pq_db, "truncate", lambda *_a: None)
    monkeypatch.setattr(
        pq_db,
        "upsert",
        lambda _c, table, cols, rows, conflict_key: (upserts.setdefault(table, list(rows)), len(rows))[1],
    )
    monkeypatch.setattr(cluster_mod.sources, "load_decisions", lambda _c: [{"source_id": "dc-1", "headline": "DC"}])
    monkeypatch.setattr(
        cluster_mod,
        "_load_embeddings",
        lambda _c, _st: [("dc-1", "Zoning and Land Use", [1.0, 0.0])],
    )
    res = cluster_mod.run(use_llm=False, min_cluster_size=5, seeds_dir=seeds)
    assert res["curated_centroids"] == 1
    assert len(upserts["bronze.bronze_question_centroid"]) == 1
    assert upserts["bronze.bronze_question_centroid"][0][0] == q_dc
    assert upserts["bronze.bronze_question_centroid"][0][1] == "Zoning and Land Use"


def test_assign_instances_raises_incompatible_embedding_before_writing_mismatched_curated_centroid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    q_dc = pq_db.md5("economic_development", "Should we allow new data centers?")
    seeds = _write_seeds(
        tmp_path,
        [{"canonical_text": "Should we allow new data centers?", "primary_theme": "economic_development", "topic_code": "", "cofog_code": "", "display_order": "1", "aliases": ""}],
        [{"question_id": q_dc, "source_id": "dc-1", "state_code": "GA", "jurisdiction_name": "Camden", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-01"}],
    )
    # Existing stored centroid is 3-dim; new curated exemplar embedding is 2-dim.
    centroids = [("q-other", "Zoning and Land Use", [1.0, 0.0, 0.0])]
    embs = [("dc-1", "Zoning and Land Use", [1.0, 0.0])]
    conn = _FakeConn([centroids, [], embs], fetchone_vals=[(None,)])
    upserted: list[str] = []
    monkeypatch.setattr(pq_db, "connect", lambda _url=None: conn)
    monkeypatch.setattr(pq_db, "ensure_tables", lambda _c: None)
    monkeypatch.setattr(assign_mod.sources, "load_decisions", lambda _c: [])
    monkeypatch.setattr(
        pq_db,
        "upsert",
        lambda _c, table, cols, rows, conflict_key: (upserted.append(table), len(rows))[1],
    )

    with pytest.raises(assign_mod.IncompatibleEmbeddingError, match="Curated centroid dimension mismatch"):
        assign_mod.run(seeds_dir=seeds)
    assert upserted == []


def test_curated_centroids_skip_nan_inf_zero_norm_missing_dir_and_dedupe_csv(tmp_path: Path) -> None:
    q_zero = pq_db.md5("economic_development", "Zero norm question?")
    q_nan = pq_db.md5("housing", "Non-finite question?")
    seeds = _write_seeds(
        tmp_path,
        [
            {"canonical_text": "Zero norm question?", "primary_theme": "economic_development", "topic_code": "", "cofog_code": "", "display_order": "1", "aliases": ""},
            {"canonical_text": "Non-finite question?", "primary_theme": "housing", "topic_code": "", "cofog_code": "", "display_order": "2", "aliases": ""},
        ],
        [
            {"question_id": q_zero, "source_id": "z-1", "state_code": "AL", "jurisdiction_name": "A", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-01"},
            {"question_id": q_zero, "source_id": "z-1", "state_code": "AL", "jurisdiction_name": "A", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-01"},
            {"question_id": q_zero, "source_id": "z-2", "state_code": "AL", "jurisdiction_name": "B", "city": "", "outcome_raw": "Denied", "occurred_at": "2026-05-02"},
            {"question_id": q_nan, "source_id": "n-1", "state_code": "AL", "jurisdiction_name": "C", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-03"},
            {"question_id": q_nan, "source_id": "n-2", "state_code": "AL", "jurisdiction_name": "D", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-04"},
        ],
    )
    # Duplicate z-1 in CSV is deduplicated so z-1 + z-2 cancel to zero norm -> skipped cleanly.
    emb = {
        "z-1": ("Zoning and Land Use", np.array([1.0, 0.0], dtype=np.float32)),
        "z-2": ("Zoning and Land Use", np.array([-1.0, 0.0], dtype=np.float32)),
        "n-1": ("Housing and Community Development", np.array([float("nan"), 1.0], dtype=np.float32)),
        "n-2": ("Housing and Community Development", np.array([float("inf"), 0.0], dtype=np.float32)),
    }
    assert curated_mod.compute_curated_centroid_rows(emb, seeds_dir=seeds) == []
    assert curated_mod.compute_curated_centroid_rows(emb, seeds_dir=tmp_path / "does_not_exist") == []


def test_cluster_questions_curated_centroid_wins_on_question_id_collision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    theme = "Zoning and Land Use"
    title = "Allow data center?"
    colliding_qid = pq_db.md5(theme, title)
    seeds = _write_seeds(
        tmp_path,
        [{"canonical_text": title, "primary_theme": theme, "topic_code": "", "cofog_code": "", "display_order": "1", "aliases": ""}],
        [{"question_id": colliding_qid, "source_id": "d-1", "state_code": "AL", "jurisdiction_name": "A", "city": "", "outcome_raw": "Approved", "occurred_at": "2026-05-01"}],
    )
    conn = _FakeConn([])
    upserts: dict[str, list[Any]] = {}
    monkeypatch.setattr(pq_db, "connect", lambda _url=None: conn)
    monkeypatch.setattr(pq_db, "ensure_tables", lambda _c: None)
    monkeypatch.setattr(pq_db, "truncate", lambda *_a: None)
    monkeypatch.setattr(
        pq_db,
        "upsert",
        lambda _c, table, cols, rows, conflict_key: (upserts.setdefault(table, list(rows)), len(rows))[1],
    )
    decisions = [
        {"source_id": "d-1", "headline": title, "state_code": "AL", "jurisdiction_name": "A", "city": None, "outcome": "Approved", "extracted_at": "2026-05-01"},
        {"source_id": "d-2", "headline": title, "state_code": "AL", "jurisdiction_name": "B", "city": None, "outcome": "Approved", "extracted_at": "2026-05-02"},
    ]
    monkeypatch.setattr(cluster_mod.sources, "load_decisions", lambda _c: decisions)
    monkeypatch.setattr(
        cluster_mod,
        "_load_embeddings",
        lambda _c, _st: [("d-1", theme, [1.0, 0.0]), ("d-2", theme, [0.0, 1.0])],
    )
    monkeypatch.setattr(cluster_mod.cl, "hdbscan_labels", lambda vectors, min_cluster_size: np.array([0, 0]))

    cluster_mod.run(use_llm=False, min_cluster_size=2, seeds_dir=seeds)
    c_rows = upserts["bronze.bronze_question_centroid"]
    matching = [r for r in c_rows if r[0] == colliding_qid]
    assert len(matching) == 1
    assert matching[0][4] == "curated"
    assert matching[0][3] == 1
