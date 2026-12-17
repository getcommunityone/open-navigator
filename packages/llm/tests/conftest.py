"""Keep a test that calls a CLI ``main()`` from loading the real ``.env`` into the process (#3412).

Each test also runs with provider API keys removed, then put back (#4093). A failure report
never prints a key value that was in the environment or in ``.env``.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

# Model-provider keys the llm package reads. Numbered Gemini keys have no upper bound (#3592).
_PROVIDER_KEY = re.compile(
    r"^(?:"
    r"GEMINI_API_KEY(?:_\d+)?"
    r"|GEMINI_KEY_TIER(?:_\d+)?"
    r"|GOOGLE_API_KEY"
    r"|ANTHROPIC_API_KEY"
    r"|OPENAI_API_KEY"
    r"|GROQ_API_KEY"
    r"|TYPESAFE_API_KEY"
    r"|JEV_API_KEY"
    r"|DEEPSEEK_API_KEY"
    r"|HF_TOKEN"
    r"|HUGGINGFACE_HUB_TOKEN"
    r"|HUGGING_FACE_HUB_TOKEN"
    r")$"
)

#: Values to strip from a failure report. Never logged.
_SECRETS: set[str] = set()
_MIN_SECRET = 12


def is_provider_key(name: str) -> bool:
    return _PROVIDER_KEY.match(name) is not None


def note_provider_secret(value: str) -> None:
    secret = (value or "").strip().strip('"').strip("'")
    if len(secret) >= _MIN_SECRET:
        _SECRETS.add(secret)


def note_dotenv_file(path: Path) -> None:
    """Remember provider-key values in a ``.env`` file so a report can hide them. The file is not loaded."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        name, value = stripped.split("=", 1)
        name = name.strip().removeprefix("export ").strip()
        if is_provider_key(name):
            note_provider_secret(value)


def redact_provider_keys(text: str) -> str:
    """Replace remembered key values with ``[redacted]``, longest first so a short value cannot hide a longer one."""
    cleaned = text
    for secret in sorted(_SECRETS, key=len, reverse=True):
        cleaned = cleaned.replace(secret, "[redacted]")
    return cleaned


def _note_checkout_dotenv() -> None:
    roots = [Path(__file__).resolve().parents[3]]
    try:
        from llm.usage.calls import _REPO_ROOT, _main_checkout_root

        roots.append(Path(_main_checkout_root(_REPO_ROOT)))
    except (ImportError, OSError):
        # A missing checkout helper must not stop the suite, and must not print a path's contents.
        pass
    seen: set[Path] = set()
    for root in roots:
        path = (root / ".env").resolve()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        note_dotenv_file(path)


def pytest_configure(config: pytest.Config) -> None:
    for name, value in list(os.environ.items()):
        if is_provider_key(name):
            note_provider_secret(value)
    _note_checkout_dotenv()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    outcome = yield
    rep = outcome.get_result()
    if not _SECRETS or rep.longrepr is None:
        return
    text = str(rep.longrepr)
    cleaned = redact_provider_keys(text)
    if cleaned != text:
        rep.longrepr = cleaned
    sections = getattr(rep, "sections", None)
    if not sections:
        return
    for index, (title, content) in enumerate(sections):
        hidden = redact_provider_keys(content)
        if hidden != content:
            sections[index] = (title, hidden)


@pytest.fixture(autouse=True)
def _no_real_dotenv(monkeypatch):
    monkeypatch.setenv("LLM_SKIP_DOTENV", "1")


@pytest.fixture(autouse=True)
def _no_provider_keys(monkeypatch):
    """Hide provider keys for this test and restore them afterwards (#4093)."""
    for name, value in list(os.environ.items()):
        if not is_provider_key(name):
            continue
        note_provider_secret(value)
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _no_warehouse_dropout_reference(monkeypatch):
    """Pass 1's dropout check (#3257) reads its reference transcript from the warehouse; a test gives its own."""
    from llm.gemini import audio_extract

    monkeypatch.setattr(audio_extract, "dropout_reference", lambda video_id: None)


@pytest.fixture(autouse=True)
def _no_mlflow_traces(monkeypatch):
    """Tests write no MLflow traces into the working directory (#451); tracing tests turn it back on."""
    monkeypatch.setenv("LLM_TRACING", "0")
