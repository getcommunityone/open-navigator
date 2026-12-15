"""Keep a test that calls a CLI ``main()`` from loading the real ``.env`` into the process (#3412)."""

import pytest


@pytest.fixture(autouse=True)
def _no_real_dotenv(monkeypatch):
    monkeypatch.setenv("LLM_SKIP_DOTENV", "1")


@pytest.fixture(autouse=True)
def _no_mlflow_traces(monkeypatch):
    """Tests write no MLflow traces into the working directory (#451); tracing tests turn it back on."""
    monkeypatch.setenv("LLM_TRACING", "0")
