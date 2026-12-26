"""Offline tests for Problem 16: async sleep, driver cleanup, and UTC timestamps in agents."""
from __future__ import annotations

import ast
import sys
import types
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


def test_scraper_undetected_has_no_blocking_sleep_and_has_finally_quit():
    src = (_AGENTS_DIR / "scraper_undetected.py").read_text(encoding="utf-8")
    assert "time.sleep" not in src
    tree = ast.parse(src, filename="scraper_undetected.py")
    assert any(
        isinstance(node, ast.Try)
        and any(
            isinstance(sub, ast.Call)
            and isinstance(sub.func, ast.Attribute)
            and sub.func.attr == "quit"
            for stmt in node.finalbody
            for sub in ast.walk(stmt)
        )
        for node in ast.walk(tree)
    )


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


@pytest.mark.asyncio
async def test_undetected_scraper_quits_driver_on_exception(monkeypatch: pytest.MonkeyPatch):
    from agents import scraper_undetected as mod

    state = {"quit_called": False, "sleep_calls": 0}

    class _FakeOptions:
        def add_argument(self, _arg: str) -> None:
            pass

    class _FakeDriver:
        title = "Example"

        def get(self, _url: str) -> None:
            raise RuntimeError("navigation boom")

        def quit(self) -> None:
            state["quit_called"] = True

    fake_uc = types.ModuleType("undetected_chromedriver")
    fake_uc.ChromeOptions = _FakeOptions  # type: ignore[attr-defined]
    fake_uc.Chrome = lambda **_kw: _FakeDriver()  # type: ignore[attr-defined]

    fake_selenium = types.ModuleType("selenium")
    fake_webdriver = types.ModuleType("selenium.webdriver")
    fake_common = types.ModuleType("selenium.webdriver.common")
    fake_by = types.ModuleType("selenium.webdriver.common.by")
    fake_by.By = object  # type: ignore[attr-defined]
    fake_support = types.ModuleType("selenium.webdriver.support")
    fake_ui = types.ModuleType("selenium.webdriver.support.ui")
    fake_ui.WebDriverWait = object  # type: ignore[attr-defined]
    fake_ec = types.ModuleType("selenium.webdriver.support.expected_conditions")

    for name, module in (
        ("undetected_chromedriver", fake_uc),
        ("selenium", fake_selenium),
        ("selenium.webdriver", fake_webdriver),
        ("selenium.webdriver.common", fake_common),
        ("selenium.webdriver.common.by", fake_by),
        ("selenium.webdriver.support", fake_support),
        ("selenium.webdriver.support.ui", fake_ui),
        ("selenium.webdriver.support.expected_conditions", fake_ec),
    ):
        monkeypatch.setitem(sys.modules, name, module)

    async def _fake_sleep(_s: float) -> None:
        state["sleep_calls"] += 1

    monkeypatch.setattr(mod.asyncio, "sleep", _fake_sleep)

    scraper = mod.UndetectedEboardScraper()
    docs = await scraper.scrape_eboard(
        url="https://simbli.eboardsolutions.com/index.aspx?s=2088",
        municipality="Example Schools",
        state="AL",
    )
    assert docs == []
    assert state["quit_called"] is True


@pytest.mark.asyncio
async def test_undetected_scraper_uses_asyncio_sleep_and_quits_on_incapsula(
    monkeypatch: pytest.MonkeyPatch,
):
    from agents import scraper_undetected as mod

    state = {"quit_called": False, "sleep_calls": 0}

    class _FakeOptions:
        def add_argument(self, _arg: str) -> None:
            pass

    class _FakeDriver:
        title = "Blocked"
        page_source = "<html>Incapsula incident</html>"

        def get(self, _url: str) -> None:
            pass

        def quit(self) -> None:
            state["quit_called"] = True

    fake_uc = types.ModuleType("undetected_chromedriver")
    fake_uc.ChromeOptions = _FakeOptions  # type: ignore[attr-defined]
    fake_uc.Chrome = lambda **_kw: _FakeDriver()  # type: ignore[attr-defined]

    fake_selenium = types.ModuleType("selenium")
    fake_webdriver = types.ModuleType("selenium.webdriver")
    fake_common = types.ModuleType("selenium.webdriver.common")
    fake_by = types.ModuleType("selenium.webdriver.common.by")
    fake_by.By = object  # type: ignore[attr-defined]
    fake_support = types.ModuleType("selenium.webdriver.support")
    fake_ui = types.ModuleType("selenium.webdriver.support.ui")
    fake_ui.WebDriverWait = object  # type: ignore[attr-defined]
    fake_ec = types.ModuleType("selenium.webdriver.support.expected_conditions")

    for name, module in (
        ("undetected_chromedriver", fake_uc),
        ("selenium", fake_selenium),
        ("selenium.webdriver", fake_webdriver),
        ("selenium.webdriver.common", fake_common),
        ("selenium.webdriver.common.by", fake_by),
        ("selenium.webdriver.support", fake_support),
        ("selenium.webdriver.support.ui", fake_ui),
        ("selenium.webdriver.support.expected_conditions", fake_ec),
    ):
        monkeypatch.setitem(sys.modules, name, module)

    async def _fake_sleep(_s: float) -> None:
        state["sleep_calls"] += 1

    monkeypatch.setattr(mod.asyncio, "sleep", _fake_sleep)

    scraper = mod.UndetectedEboardScraper()
    docs = await scraper.scrape_eboard(
        url="https://simbli.eboardsolutions.com/index.aspx?s=2088",
        municipality="Example Schools",
        state="AL",
    )
    assert docs == []
    assert state["sleep_calls"] == 1
    assert state["quit_called"] is True
