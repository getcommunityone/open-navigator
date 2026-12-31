"""
Optional audio diarization post-processing (WhisperX).

The optional deps are in ``requirements-transcript-diarize.txt``. They go in a venv of their own, never the main
``.venv``: that file pins ``numpy<2``, and pyarrow 26 refuses to import beside NumPy 1 (#1632). A tested local
recipe is #1742. The pyannote diarization models need a Hugging Face token::

    export HF_TOKEN=...

Heavy GPU recommended; CPU works but is slow.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import Any


def _format_ts(seconds: float) -> str:
    s = max(0.0, float(seconds))
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = int(s % 60)
    if h:
        return f"{h:02d}:{m:02d}:{sec:02d}"
    return f"{m:02d}:{sec:02d}"


def make_diarization_pipeline(whisperx_module: Any, token: str, device: str) -> Any:
    """WhisperX's diarization pipeline, for old and current versions (#318).

    Current WhisperX takes ``token=`` and uses the gated ``pyannote/speaker-diarization-community-1`` model; versions
    before that switch took ``use_auth_token=``. Newer releases may only expose the class under ``whisperx.diarize``.
    """
    cls = getattr(whisperx_module, "DiarizationPipeline", None)
    if cls is None:
        # A submodule isn't there until something imports it (whisperx 3.8, #5890).
        diarize = getattr(whisperx_module, "diarize", None) or importlib.import_module("whisperx.diarize")
        cls = diarize.DiarizationPipeline
    try:
        return cls(token=token, device=device)
    except TypeError:
        return cls(use_auth_token=token, device=device)


def align_language(requested: str | None, detected: str | None) -> str:
    """The language to align in: the one asked for, else WhisperX's guess, else English."""
    return requested or detected or "en"


def diarize_audio_whisperx(
    audio_path: Path,
    *,
    model_size: str = "small",
    device: str = "cpu",
    hf_token: str | None = None,
    known_names: list[str] | None = None,
    language: str | None = None,
    allow_no_speakers: bool = False,
) -> dict[str, Any]:
    """
    Run WhisperX ASR + alignment + diarization on ``audio_path``.

    ``language`` fixes the spoken language; without it WhisperX guesses from the first 30 seconds, which a silent or
    music-only opening can send to a language with no alignment model (a US meeting came back as Welsh, #340).
    ``allow_no_speakers`` keeps the transcript when speaker separation fails (a gated model refused, say): segments
    get ``speaker`` None and the result names the error in ``diarization_error``.

    Returns ``{segments: [{start, end, text, speaker}], raw_text, engine}``.
    """
    try:
        import whisperx
    except ImportError as exc:
        raise ImportError(
            "WhisperX not installed. It needs a venv of its own, .venv-diarize (it can't share the main .venv's "
            "huggingface-hub): see 'WhisperX venv' in web_docs/docs/development/python-packaging.md (#1742). "
            "GPU diarization runs on Colab: web_docs/docs/deployment/colab-gpu-diarize.md"
        ) from exc

    audio_path = Path(audio_path).expanduser().resolve()
    if not audio_path.is_file():
        raise FileNotFoundError(audio_path)

    token = (hf_token or os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip()
    if not token:
        raise OSError(
            "HF_TOKEN (or HUGGINGFACE_TOKEN) required for pyannote diarization inside WhisperX"
        )

    compute_type = "float16" if device == "cuda" else "int8"
    model = whisperx.load_model(model_size, device=device, compute_type=compute_type,
                                **({"language": language} if language else {}))
    audio = whisperx.load_audio(str(audio_path))
    result = model.transcribe(audio, batch_size=8)

    lang = align_language(language, result.get("language"))
    align_model, metadata = whisperx.load_align_model(language_code=lang, device=device)
    aligned = whisperx.align(
        result["segments"],
        align_model,
        metadata,
        audio,
        device,
        return_char_alignments=False,
    )

    diarization_error = None
    try:
        diarize_model = make_diarization_pipeline(whisperx, token, device)
        annotated = whisperx.assign_word_speakers(diarize_model(audio), aligned)
    except Exception as exc:
        if not allow_no_speakers:
            raise
        diarization_error, annotated = f"{type(exc).__name__}: {str(exc)[:200]}", aligned

    segments: list[dict[str, Any]] = []
    for seg in annotated.get("segments") or []:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        start = float(seg.get("start") or 0)
        end = float(seg.get("end") or start)
        speaker = None if diarization_error else str(seg.get("speaker") or "SPEAKER_00")
        segments.append(
            {
                "start": start,
                "end": end,
                "duration": max(0.0, end - start),
                "text": text,
                "speaker": speaker,
            }
        )

    apply_name_hints_to_segments(segments, known_names or [])

    return {
        "engine": "whisperx",
        "model_size": model_size,
        "device": device,
        "language": lang,
        "raw_text": " ".join(s["text"] for s in segments),
        "segments": segments,
        "diarization_error": diarization_error,
    }


def apply_name_hints_to_segments(
    segments: list[dict[str, Any]],
    known_speakers: list[dict[str, str]],
) -> None:
    """
    Heuristic: if segment text mentions a known ``person_name``, set ``speaker_guess``.
    """
    if not known_speakers:
        return
    for seg in segments:
        blob = (seg.get("text") or "").lower()
        for sp in known_speakers:
            name = (sp.get("person_name") or "").strip()
            if not name:
                continue
            last = name.split(",")[0].split()[-1].lower()
            full = name.lower()
            if last and len(last) >= 3 and last in blob:
                seg["speaker_guess"] = name
                break
            if full in blob:
                seg["speaker_guess"] = name
                break


def merge_caption_speakers(
    caption_segments: list[dict[str, Any]],
    diarize_segments: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Attach ``speaker`` / ``speaker_guess`` to YouTube caption segments by time overlap.
    """
    if not diarize_segments:
        return [{**s, "speaker": None} for s in caption_segments]

    out: list[dict[str, Any]] = []
    for cap in caption_segments:
        c0 = float(cap.get("start") or 0)
        c1 = c0 + float(cap.get("duration") or 0)
        best_sp: str | None = None
        best_guess: str | None = None
        best_overlap = 0.0
        for d in diarize_segments:
            d0 = float(d.get("start") or 0)
            d1 = float(d.get("end") or d0)
            overlap = max(0.0, min(c1, d1) - max(c0, d0))
            if overlap > best_overlap:
                best_overlap = overlap
                best_sp = d.get("speaker")
                best_guess = d.get("speaker_guess")
        row = dict(cap)
        row["speaker"] = best_sp
        row["speaker_guess"] = best_guess
        out.append(row)
    return out


def format_diarized_transcript(
    segments: list[dict[str, Any]],
    *,
    include_timestamps: bool = True,
) -> str:
    """Render lines for the policy prompt."""
    lines: list[str] = []
    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        sp = seg.get("speaker_guess") or seg.get("speaker") or "UNKNOWN"
        if include_timestamps:
            ts = _format_ts(float(seg.get("start") or 0))
            lines.append(f"[{ts}] {sp}: {text}")
        else:
            lines.append(f"{sp}: {text}")
    return "\n".join(lines)
