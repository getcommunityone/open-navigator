"""GET /api/batch-jobs/llm-budget (#3031): spend against the budget, read from usage logs in a temp folder."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime

import httpx
import pytest
from fastapi import FastAPI

from api.auth import User, require_admin
from api.routes import batch_jobs


def _get(app, url, **kw):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(url, **kw)

    return asyncio.run(go())


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(batch_jobs.router, prefix="/api")
    application.dependency_overrides[require_admin] = lambda: User(user_id=1, email="a@t.com", is_admin=True)
    return application


@pytest.fixture
def log_dir(tmp_path, monkeypatch):
    import os

    for name in list(os.environ):
        if name.startswith(("LLM_DAILY_BUDGET_USD", "LLM_BUDGET_USD_", "LLM_MONTHLY_BUDGET_USD")):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LLM_USAGE_LOG_DIR", str(tmp_path))
    return tmp_path


def _write_today(log_dir, rows):
    now = datetime.now(UTC)
    path = log_dir / f"llm_calls_{now:%Y%m%d}.jsonl"
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps({"called_at": now.isoformat(), "is_ok": True, **row}) + "\n")


def test_no_logs_and_no_budget_blocks_paid_jobs(app, log_dir):
    r = _get(app, "/api/batch-jobs/llm-budget")
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["daily_limit_usd"] == 0
    assert b["daily_spent_usd"] == 0
    assert b["paid_jobs_blocked"] is True
    assert isinstance(b["month"], str) and len(b["month"]) == 7
    assert isinstance(b["day"], str) and len(b["day"]) == 10
    assert b["total"]["model"] == "total" and b["total"]["limit_usd"] == 200
    haiku = next(line for line in b["lines"] if line["model"] == "claude-haiku-5-5")
    assert haiku == {
        "model": "claude-haiku-5-5",
        "call_count": 0,
        "unpriced_call_count": 0,
        "spent_usd": 0,
        "limit_usd": 45,
    }


def test_logged_spend_counts_against_the_limits(app, log_dir, monkeypatch):
    monkeypatch.setenv("LLM_DAILY_BUDGET_USD", "10")
    _write_today(
        log_dir,
        [
            {"model": "claude-haiku-5-5", "billed_usd": 2.5, "stage": "part1"},
            {"model": "jev-1.14.0", "billed_usd": None, "stage": "triage", "provider": "jev"},
        ],
    )
    b = _get(app, "/api/batch-jobs/llm-budget").json()
    assert b["daily_limit_usd"] == 10
    assert b["daily_spent_usd"] == 2.5
    assert b["paid_jobs_blocked"] is False
    haiku = next(line for line in b["lines"] if line["model"] == "claude-haiku-5-5")
    assert haiku["spent_usd"] == 2.5 and haiku["call_count"] == 1
    jev = next(line for line in b["lines"] if line["model"] == "jev-")
    assert jev["unpriced_call_count"] == 1


def test_llm_budget_requires_admin():
    application = FastAPI()
    application.include_router(batch_jobs.router, prefix="/api")
    r = _get(application, "/api/batch-jobs/llm-budget")
    assert r.status_code in (401, 403)
