"""The local WhisperX requirements stay on NumPy 2 and on the GPU path's WhisperX range (#1742)."""

from __future__ import annotations

import re
from pathlib import Path

from llm.gpu.diarize_common import WHISPERX_PACKAGES

ROOT = Path(__file__).resolve().parents[3]
REQS = ROOT / "requirements-transcript-diarize.txt"


def _requirements() -> dict[str, str]:
    out: dict[str, str] = {}
    for line in REQS.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name = re.split(r"[<>=!~\[ ]", line, maxsplit=1)[0].lower()
        out[name] = line[len(name) :].strip()
    return out


def test_no_numpy_1_cap() -> None:
    # pyarrow 26 refuses to import beside NumPy 1 (#1632), and WhisperX 3.8 needs numpy>=2.1.
    spec = _requirements()["numpy"]
    assert "<2" not in spec.replace(" ", "")
    assert ">=2" in spec


def test_whisperx_range_matches_the_gpu_path() -> None:
    reqs = _requirements()
    for pkg in WHISPERX_PACKAGES:
        name = re.split(r"[<>=!~\[ ]", pkg, maxsplit=1)[0].lower()
        if name == "requests":
            continue
        assert name in reqs, name
        assert reqs[name] == pkg[len(name) :], (name, reqs[name], pkg)


def test_no_torch_pin_that_fights_whisperx() -> None:
    # WhisperX pins torch itself; a separate floor (the old torch>=2.13) made the file unresolvable.
    reqs = _requirements()
    assert "torch" not in reqs and "torchaudio" not in reqs


def test_sentence_transformers_is_left_out() -> None:
    # Every WhisperX 3.8 release needs huggingface-hub<1; sentence-transformers>=6.3 needs >=1.3.
    assert "sentence-transformers" not in _requirements()
