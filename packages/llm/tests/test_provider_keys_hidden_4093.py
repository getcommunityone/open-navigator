"""Provider keys from the environment stay out of the suite and out of a failure report (#4093)."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

PLANTED_NAME = "GEMINI_API_KEY_91"
PLANTED_VALUE = "AIzaSyPLANTED91VALUE0123456789ab"
_OTHER_PROVIDERS = {
    "GOOGLE_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "GROQ_API_KEY",
    "TYPESAFE_API_KEY",
    "JEV_API_KEY",
    "DEEPSEEK_API_KEY",
    "HF_TOKEN",
    "HUGGINGFACE_HUB_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
}


def _guard():
    """Load the guard helpers from the suite conftest without depending on pytest's module name."""
    path = Path(__file__).resolve().with_name("conftest.py")
    spec = importlib.util.spec_from_file_location("llm_provider_key_guard", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load {path.name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_provider_keys_from_the_environment_are_hidden():
    for name in os.environ:
        assert not name.startswith(("GEMINI_API_KEY", "GEMINI_KEY_TIER"))
        assert name not in _OTHER_PROVIDERS


def test_clearing_a_provider_key_removes_it_and_a_report_hides_the_value(monkeypatch):
    guard = _guard()
    monkeypatch.setenv(PLANTED_NAME, PLANTED_VALUE)
    guard.note_provider_secret(PLANTED_VALUE)
    for name, value in list(os.environ.items()):
        if guard.is_provider_key(name):
            monkeypatch.delenv(name, raising=False)
    assert os.environ.get(PLANTED_NAME) in (None, "")
    shown = guard.redact_provider_keys(
        f"AssertionError: assert [('GEMINI_API_KEY_1', '{PLANTED_VALUE}', 'paid')] == []"
    )
    assert PLANTED_VALUE not in shown
    assert "[redacted]" in shown
    assert "GEMINI_API_KEY_1" in shown
