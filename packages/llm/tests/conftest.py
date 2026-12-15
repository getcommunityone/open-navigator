"""Keep a test that calls a CLI ``main()`` from loading the real ``.env`` into the process (#3412)."""

import pytest


@pytest.fixture(autouse=True)
def _no_real_dotenv(monkeypatch):
    monkeypatch.setenv("LLM_SKIP_DOTENV", "1")


@pytest.fixture(autouse=True)
def _no_warehouse_dropout_reference(monkeypatch):
    """Pass 1's dropout check (#3257) reads its reference transcript from the warehouse; a test gives its own."""
    from llm.gemini import audio_extract

    monkeypatch.setattr(audio_extract, "dropout_reference", lambda video_id: None)


@pytest.fixture(autouse=True)
def _no_mlflow_traces(monkeypatch):
    """Tests write no MLflow traces into the working directory (#451); tracing tests turn it back on."""
    monkeypatch.setenv("LLM_TRACING", "0")
