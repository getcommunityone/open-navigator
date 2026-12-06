"""#885: Load tab embeds new decisions, assigns them to policy questions, and rebuilds question marts."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
import time
import types
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]

pq_db = pytest.importorskip("llm.policy_questions.db")
assign_mod = pytest.importorskip("llm.policy_questions.assign_instances")
promote = pytest.importorskip("ingestion.youtube.promote_to_c1_event")
loader = pytest.importorskip("llm.enrichment.load_analysis_cache_to_bronze")


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def orch():
    return _load_module(
        "run_deployment_885",
        ROOT / "packages" / "hosting" / "src" / "hosting" / "deploy" / "run_deployment.py",
    )


# --------------------------------------------------------------------------- local warehouse rule
def test_local_warehouse_url_never_falls_back_to_production(monkeypatch):
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://prod.example/db")
    monkeypatch.delenv("OPEN_NAVIGATOR_DATABASE_URL", raising=False)
    monkeypatch.delenv("NEON_DATABASE_URL_DEV", raising=False)
    with pytest.raises(RuntimeError, match="OPEN_NAVIGATOR_DATABASE_URL"):
        pq_db.local_warehouse_url()
    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev.example/db")
    assert pq_db.local_warehouse_url() == "postgresql://dev.example/db"
    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://local.example/db")
    assert pq_db.local_warehouse_url() == "postgresql://local.example/db"


def test_policy_questions_promotion_and_loader_resolve_same_local_warehouse(monkeypatch):
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://prod.example/db")
    monkeypatch.delenv("OPEN_NAVIGATOR_DATABASE_URL", raising=False)
    monkeypatch.delenv("NEON_DATABASE_URL_DEV", raising=False)
    for fn in (pq_db.local_warehouse_url, promote.local_warehouse_url, loader._resolve_database_url):
        with pytest.raises(RuntimeError):
            fn()

    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev.example/db")
    assert (
        pq_db.local_warehouse_url()
        == promote.local_warehouse_url()
        == loader._resolve_database_url()
        == "postgresql://dev.example/db"
    )

    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://local.example/db")
    assert (
        pq_db.local_warehouse_url()
        == promote.local_warehouse_url()
        == loader._resolve_database_url()
        == "postgresql://local.example/db"
    )


# --------------------------------------------------------------------------- assign_instances.run & drill-down
class _FakeCursor:
    def __init__(self, batches):
        self._batches = list(batches)

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False

    def execute(self, _sql, _params=None):
        self._current = self._batches.pop(0) if self._batches else []

    def fetchall(self):
        return self._current


class _FakeConn:
    def __init__(self, batches):
        self._batches = list(batches)
        self.closed = False

    def cursor(self):
        return _FakeCursor(self._batches)

    def close(self):
        self.closed = True


def test_assign_instances_maps_close_decisions_and_lists_unassigned(monkeypatch):
    centroids = [
        ("q-dc", "technology", [1.0, 0.0]),
    ]
    mapped = [("dec-already",)]
    embs = [
        ("dec-already", "technology", [1.0, 0.0]),
        ("dec-match", "technology", [0.95, 0.31]),  # dot=0.95 >= 0.55 -> assigned
        ("dec-far", "technology", [0.1, 0.995]),    # dot=0.10 < 0.55 -> below_threshold
        ("dec-newtheme", "parks", [1.0, 0.0]),      # no centroids in parks -> new_theme
        ("dec-orphan", "technology", [1.0, 0.0]),   # not in public.event_decision -> ignored
    ]
    decisions = [
        {
            "source_id": "dec-already",
            "state_code": "AL",
            "jurisdiction_name": "Auburn",
            "city": "Auburn",
            "headline": "Already mapped",
            "outcome": "Approved",
            "extracted_at": "2026-11-20T00:00:00Z",
        },
        {
            "source_id": "dec-match",
            "state_code": "GA",
            "jurisdiction_name": "Camden County",
            "city": None,
            "headline": "Adopt data center zoning rules",
            "outcome": "Approved",
            "extracted_at": "2026-11-24T00:00:00Z",
        },
        {
            "source_id": "dec-far",
            "state_code": "VA",
            "jurisdiction_name": "Loudoun County",
            "city": None,
            "headline": "Unrelated IT software purchase",
            "outcome": "Approved",
            "extracted_at": "2026-11-24T00:00:00Z",
        },
        {
            "source_id": "dec-newtheme",
            "state_code": "TX",
            "jurisdiction_name": "Austin",
            "city": "Austin",
            "headline": "Expand neighborhood trail lighting",
            "outcome": "Approved",
            "extracted_at": "2026-11-24T00:00:00Z",
        },
    ]

    conn = _FakeConn([centroids, mapped, embs])
    upserted: list[tuple] = []

    monkeypatch.setattr(assign_mod.db, "connect", lambda _url=None: conn)
    monkeypatch.setattr(assign_mod.db, "ensure_tables", lambda _c: None)
    monkeypatch.setattr(assign_mod.sources, "load_decisions", lambda _c: decisions)

    def _fake_upsert(_c, table, cols, rows, conflict_key):
        assert table == "bronze.bronze_question_instance"
        assert conflict_key == "instance_id"
        upserted.extend(rows)
        return len(rows)

    monkeypatch.setattr(assign_mod.db, "upsert", _fake_upsert)

    items: list[dict] = []
    stats = assign_mod.run(threshold=0.55, database_url="postgresql://local/db", items=items)

    assert conn.closed is True
    assert stats == {"assigned": 1, "unassigned": 2, "unmapped": 2}
    assert len(upserted) == 1
    assert upserted[0][1] == "q-dc" and upserted[0][3] == "dec-match"

    by_id = {i["file"]: i for i in items}
    assert set(by_id) == {"dec-far", "dec-newtheme"}
    assert by_id["dec-far"]["outcome"] == "skipped"
    assert by_id["dec-far"]["reason"] == "below_threshold"
    assert "Loudoun County, VA" in by_id["dec-far"]["detail"]
    assert "Unrelated IT software purchase" in by_id["dec-far"]["detail"]
    assert "0.10 < 0.55" in by_id["dec-far"]["detail"]
    assert by_id["dec-newtheme"]["outcome"] == "skipped"
    assert by_id["dec-newtheme"]["reason"] == "new_theme"
    assert "Austin, TX" in by_id["dec-newtheme"]["detail"]
    assert "parks" in by_id["dec-newtheme"]["detail"]


# --------------------------------------------------------------------------- assign_instances.main CLI
def test_assign_cli_embeds_then_assigns_on_local_warehouse_and_writes_result(monkeypatch, tmp_path):
    calls: list[tuple[str, str | None]] = []

    fake_embed = types.ModuleType("llm.policy_questions.embed_instances")

    def _fake_embed_run(*, source="decisions", database_url=None, **_kw):
        assert source == "decisions"
        calls.append(("embed", database_url))
        return 7

    fake_embed.run = _fake_embed_run
    monkeypatch.setitem(sys.modules, "llm.policy_questions.embed_instances", fake_embed)

    def _fake_assign_run(*, threshold=0.55, database_url=None, items=None):
        calls.append(("assign", database_url))
        assert threshold == 0.55
        if items is not None:
            items.append(
                {
                    "file": "dec-99",
                    "video_id": None,
                    "tier": None,
                    "outcome": "skipped",
                    "reason": "below_threshold",
                    "detail": "Auburn, AL · Minor amendment — best similarity 0.31 < 0.55",
                }
            )
        return {"assigned": 6, "unassigned": 1, "unmapped": 1}

    monkeypatch.setattr(assign_mod, "run", _fake_assign_run)
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://prod.example/db")
    monkeypatch.delenv("OPEN_NAVIGATOR_DATABASE_URL", raising=False)
    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev@localhost:5433/open_navigator")

    out = tmp_path / "assign.result.json"
    rc = assign_mod.main(["--embed", "--local-warehouse", "--result-json", str(out)])
    assert rc == 0
    assert calls == [
        ("embed", "postgresql://dev@localhost:5433/open_navigator"),
        ("assign", "postgresql://dev@localhost:5433/open_navigator"),
    ]
    data = json.loads(out.read_text())
    assert data["schema"] == 1 and data["kind"] == "assign-questions"
    assert data["counts"] == {"embedded": 7, "assigned": 6, "unassigned": 1}
    assert len(data["items"]) == 1 and data["items"][0]["reason"] == "below_threshold"
    assert not list(tmp_path.glob("*.tmp"))


def test_assign_cli_records_incompatible_embedding_error_in_result_json(monkeypatch, tmp_path):
    class IncompatibleEmbeddingError(RuntimeError):
        pass

    fake_embed = types.ModuleType("llm.policy_questions.embed_instances")

    def _boom(**_kw):
        raise IncompatibleEmbeddingError("Refusing to write tfidf vectors next to 384-dim vectors")

    fake_embed.run = _boom
    monkeypatch.setitem(sys.modules, "llm.policy_questions.embed_instances", fake_embed)
    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://local/db")

    out = tmp_path / "err.result.json"
    rc = assign_mod.main(["--embed", "--local-warehouse", "--result-json", str(out)])
    assert rc == 1
    data = json.loads(out.read_text())
    assert data["counts"] == {"errors": 1}
    assert data["items"][0]["outcome"] == "error"
    assert data["items"][0]["reason"] == "incompatible_embedding"
    assert "384-dim" in data["items"][0]["detail"]


def test_assign_cli_refuses_prod_when_local_warehouse_requested(monkeypatch):
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://prod.example/db")
    monkeypatch.delenv("OPEN_NAVIGATOR_DATABASE_URL", raising=False)
    monkeypatch.delenv("NEON_DATABASE_URL_DEV", raising=False)
    assert assign_mod.main(["--local-warehouse"]) == 2
    with pytest.raises(SystemExit):
        assign_mod.main(["--local-warehouse", "--database-url", "postgresql://x/db"])


def test_embed_cli_local_warehouse_and_result_json(monkeypatch, tmp_path):
    # Stub encoder so importing embed_instances does not load torch/sentence-transformers in CI.
    fake_enc = types.ModuleType("llm.policy_questions.encoder")
    fake_enc.encode = lambda texts: np.zeros((len(texts), 2), dtype=np.float32)
    fake_enc.model_name = lambda: "stub"
    monkeypatch.setitem(sys.modules, "llm.policy_questions.encoder", fake_enc)
    embed_mod = _load_module(
        "embed_instances_885",
        ROOT / "packages" / "llm" / "src" / "llm" / "policy_questions" / "embed_instances.py",
    )

    seen = {}

    def _fake_run(**kw):
        seen.update(kw)
        return 4

    monkeypatch.setattr(embed_mod, "run", _fake_run)
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://prod.example/db")
    monkeypatch.delenv("OPEN_NAVIGATOR_DATABASE_URL", raising=False)
    monkeypatch.delenv("NEON_DATABASE_URL_DEV", raising=False)
    assert embed_mod.main(["--local-warehouse"]) == 2

    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev@localhost:5433/open_navigator")
    out = tmp_path / "embed.result.json"
    assert embed_mod.main(["--local-warehouse", "--result-json", str(out)]) == 0
    assert seen["database_url"] == "postgresql://dev@localhost:5433/open_navigator"
    assert json.loads(out.read_text())["counts"] == {"embedded": 4}
    with pytest.raises(SystemExit):
        embed_mod.main(["--local-warehouse", "--database-url", "postgresql://x/db"])


# --------------------------------------------------------------------------- orchestrator & API
def test_assign_questions_and_dbt_questions_steps_in_orchestrator(orch, monkeypatch, tmp_path):
    monkeypatch.setenv("DBT_BIN", "/opt/dbt/bin/dbt")
    order = orch.DEFAULT_STEPS_BY_GROUP["load"]
    assert order.index("dbt-gold") < order.index("assign-questions") < order.index("dbt-questions")
    assert orch.step_group("assign-questions") == "load"
    assert orch.step_group("dbt-questions") == "load"
    assert orch.STEP_DEFS["assign-questions"]["target"] == "local-warehouse"
    assert orch.STEP_DEFS["dbt-questions"]["target"] == "local-warehouse"

    res_path = orch.result_path_for(tmp_path, "load_1", "assign-questions")
    assign_argv = orch._step_argv("assign-questions", res_path)
    assert assign_argv[1:5] == [
        "-m",
        "llm.policy_questions.assign_instances",
        "--embed",
        "--local-warehouse",
    ]
    assert assign_argv[-2:] == ["--result-json", str(res_path)]
    assert "--result-json" not in orch._step_argv("assign-questions")

    dbt_argv = orch._step_argv("dbt-questions", tmp_path / "ignored.json")
    assert dbt_argv == [
        "/opt/dbt/bin/dbt",
        "run",
        "--project-dir",
        "dbt_project",
        "--select",
        "stg_question_instance+",
    ]


def test_collect_step_result_for_assign_and_dbt_questions(orch, tmp_path):
    assign_res = tmp_path / "load_1_assign-questions.result.json"
    assign_res.write_text(
        json.dumps(
            {
                "schema": 1,
                "kind": "assign-questions",
                "counts": {"embedded": 12, "assigned": 9, "unassigned": 3},
                "items": [],
            }
        )
    )
    assert orch.collect_step_result("assign-questions", assign_res, tmp_path, time.time()) == {
        "embedded": 12,
        "assigned": 9,
        "unassigned": 3,
    }

    rr = tmp_path / "dbt_project" / "target" / "run_results.json"
    rr.parent.mkdir(parents=True, exist_ok=True)
    rr.write_text(
        json.dumps(
            {
                "results": [
                    {"unique_id": "model.p.stg_question_instance", "status": "success"},
                    {"unique_id": "model.p.question_instance", "status": "success"},
                    {"unique_id": "model.p.policy_question", "status": "success"},
                ]
            }
        )
    )
    dbt_res = tmp_path / "load_1_dbt-questions.result.json"
    counts = orch.collect_step_result("dbt-questions", dbt_res, tmp_path, time.time() - 5)
    assert counts == {"models": 3, "success": 3, "error": 0, "skipped": 0}
    assert json.loads(dbt_res.read_text())["kind"] == "dbt"


def test_api_step_defs_stay_in_sync_with_orchestrator_and_serve_unassigned_drilldown(
    orch, monkeypatch, tmp_path
):
    pytest.importorskip("fastapi")
    httpx = pytest.importorskip("httpx")
    from fastapi import FastAPI

    auth = types.ModuleType("api.auth")
    auth.require_admin = lambda: None
    monkeypatch.setitem(sys.modules, "api", types.ModuleType("api"))
    monkeypatch.setitem(sys.modules, "api.auth", auth)
    dep = _load_module("deployments_885", ROOT / "api" / "routes" / "deployments.py")
    monkeypatch.setattr(dep, "_status_dir", lambda: tmp_path)

    # API metadata and defaults must match orchestrator STEP_DEFS and DEFAULT_STEPS_BY_GROUP.
    assert [d["key"] for d in dep._STEP_DEFS] == list(orch.STEP_DEFS.keys())
    assert dep._DEFAULT_STEPS_BY_GROUP == orch.DEFAULT_STEPS_BY_GROUP

    (tmp_path / "load_2_assign-questions.result.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "kind": "assign-questions",
                "dry_run": False,
                "counts": {"embedded": 5, "assigned": 3, "unassigned": 2},
                "items": [
                    {
                        "file": "dec-far",
                        "video_id": None,
                        "tier": None,
                        "outcome": "skipped",
                        "reason": "below_threshold",
                        "detail": "Loudoun County, VA · Software purchase — best similarity 0.22 < 0.55",
                    },
                    {
                        "file": "dec-new",
                        "video_id": None,
                        "tier": None,
                        "outcome": "skipped",
                        "reason": "new_theme",
                        "detail": "Austin, TX · Trail lights — no stored questions for theme 'parks'",
                    },
                ],
            }
        )
    )

    app = FastAPI()
    app.include_router(dep.router, prefix="/api")

    async def _get(path, **params):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    res = asyncio.run(_get("/api/deployments/load_2/result", step="assign-questions"))
    assert res.status_code == 200
    body = res.json()
    assert body["available"] is True
    assert body["kind"] == "assign-questions"
    assert body["counts"] == {"embedded": 5, "assigned": 3, "unassigned": 2}
    assert body["total"] == 2
    by_reason = {r["reason"]: r for r in body["reasons"]}
    assert by_reason["below_threshold"]["label"] == "No close policy question"
    assert by_reason["below_threshold"]["advice"]
    assert by_reason["new_theme"]["label"] == "No stored questions in theme"

    filtered = asyncio.run(
        _get("/api/deployments/load_2/result", step="assign-questions", reason="below_threshold", q="loudoun")
    ).json()
    assert filtered["total"] == 1 and filtered["rows"][0]["file"] == "dec-far"


def test_assign_instances_raises_incompatible_embedding_on_dimension_mismatch(monkeypatch, tmp_path):
    centroids = [("q-dc", "technology", [1.0, 0.0, 0.0])]  # 3-dim
    mapped: list[tuple] = []
    embs = [("dec-bad", "technology", [1.0, 0.0])]  # 2-dim mismatch
    decisions = [
        {
            "source_id": "dec-bad",
            "state_code": "AL",
            "jurisdiction_name": "Auburn",
            "city": "Auburn",
            "headline": "Dimension mismatch test",
            "outcome": "Approved",
            "extracted_at": "2026-11-24T00:00:00Z",
        }
    ]
    conn = _FakeConn([centroids, mapped, embs])
    monkeypatch.setattr(assign_mod.db, "connect", lambda _url=None: conn)
    monkeypatch.setattr(assign_mod.db, "ensure_tables", lambda _c: None)
    monkeypatch.setattr(assign_mod.sources, "load_decisions", lambda _c: decisions)
    monkeypatch.setenv("OPEN_NAVIGATOR_DATABASE_URL", "postgresql://local/db")

    out = tmp_path / "dim_err.result.json"
    rc = assign_mod.main(["--local-warehouse", "--result-json", str(out)])
    assert rc == 1
    assert conn.closed is True
    data = json.loads(out.read_text())
    assert data["counts"] == {"errors": 1}
    assert data["items"][0]["outcome"] == "error"
    assert data["items"][0]["reason"] == "incompatible_embedding"
    assert "dimension 2" in data["items"][0]["detail"] and "dimension 3" in data["items"][0]["detail"]

