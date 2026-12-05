"""The hint shown when WhisperX is missing must not send the reader to break the main venv (#1632)."""

from __future__ import annotations

import sys

import pytest
from llm.gemini.diarize_postprocess import diarize_audio_whisperx


def test_missing_whisperx_hint_says_a_venv_of_its_own(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "whisperx", None)  # makes `import whisperx` raise ImportError

    with pytest.raises(ImportError) as caught:
        diarize_audio_whisperx(tmp_path / "meeting.opus")

    hint = str(caught.value)
    assert "venv of its own" in hint
    assert "Run: pip install" not in hint  # that line installed numpy<2 into whichever venv was active
