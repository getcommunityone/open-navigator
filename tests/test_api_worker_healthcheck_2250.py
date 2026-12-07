"""#2250: `python main.py serve` gives uvicorn a worker health-check timeout from settings, not uvicorn's 5 s default."""
from __future__ import annotations

import sys
import types

from click.testing import CliRunner


def test_serve_passes_healthcheck_timeout(monkeypatch) -> None:
    import main as cli_main
    from config import settings

    seen: dict = {}
    fake = types.ModuleType("uvicorn")
    fake.run = lambda *a, **kw: seen.update(kw)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "uvicorn", fake)
    monkeypatch.setattr(settings, "api_worker_healthcheck_s", 75, raising=False)

    result = CliRunner().invoke(cli_main.cli, ["serve", "--port", "8999"])
    assert result.exit_code == 0, result.output
    assert seen["timeout_worker_healthcheck"] == 75


def test_default_is_generous() -> None:
    from config.settings import Settings

    assert Settings.model_fields["api_worker_healthcheck_s"].default == 60
