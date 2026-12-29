"""Offline tests: the agents stamp times in UTC, with the zone written down (#5421)."""
from __future__ import annotations

import ast
import warnings
from datetime import UTC
from pathlib import Path

import pytest

_AGENTS_DIR = Path(__file__).resolve().parents[1] / "agents"
_UTC_MODULES = (
    "orchestrator.py",
    "mlflow_base.py",
    "advocacy.py",
    "classifier.py",
    "debate_grader.py",
    "parser.py",
    "sentiment.py",
)


def test_agent_modules_use_timezone_aware_utc_not_utcnow():
    for filename in _UTC_MODULES:
        src = (_AGENTS_DIR / filename).read_text(encoding="utf-8")
        assert "utcnow" not in src, f"utcnow remained in {filename}"
        assert "datetime.now(UTC)" in src, f"expected datetime.now(UTC) in {filename}"
        ast.parse(src, filename=filename)


@pytest.mark.asyncio
async def test_orchestrator_start_workflow_uses_aware_utc():
    from agents.orchestrator import OrchestratorAgent

    orch = OrchestratorAgent()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        await orch._start_workflow({"config": {}})

    assert len(orch.active_workflows) == 1
    wf = next(iter(orch.active_workflows.values()))
    assert wf["started_at"].tzinfo is UTC
    assert not [w for w in caught if "utcnow" in str(w.message)]
