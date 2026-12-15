"""MLflow tracing for transcript analysis runs (#451).

One trace per analyzed meeting, with a span per step (transcript load, screening, the model call, parse and save).
The trace id goes into the analysis meta file as ``mlflow_trace_id`` so a meta file leads to its trace.

Where traces go: MLflow's own tracking URI (``MLFLOW_TRACKING_URI``, for example ``file:./mlruns``, a local
``sqlite:///mlflow.db`` or ``databricks``). Nothing here sets it.

Turning it off: ``LLM_TRACING=0`` (or ``false``/``off``/``no``). Tracing is also off when MLflow is not installed
(it comes with the workspace through ``communityone-agents``; ``communityone-llm`` does not depend on it). Every
helper is then a no-op, and a tracing error never stops an analysis.

What a trace holds: IDs, sizes, model names, prompt versions, token counts and timings. Transcript and response text
stay out unless the run opts in with ``LLM_TRACE_TEXT=1`` (transcripts are public records, but traces are kept small).
API keys, tokens and other credentials are always dropped (:func:`safe_attributes`).
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from loguru import logger

TRACE_META_KEY = "mlflow_trace_id"

_OFF_VALUES = {"0", "false", "off", "no"}
# Attribute keys holding any of these are dropped, whatever the value.
_SECRET_MARKERS = (
    "api_key",
    "apikey",
    "secret",
    "password",
    "token",
    "authorization",
    "credential",
    "cookie",
)
# ...except token counts, which are usage, not credentials.
_TOKEN_COUNT_KEYS = {
    "prompt_tokens",
    "completion_tokens",
    "total_tokens",
    "input_tokens",
    "output_tokens",
    "cached_tokens",
    "thinking_tokens",
    "prompt_token_count",
    "candidates_token_count",
    "total_token_count",
    "cached_content_token_count",
    "thoughts_token_count",
}
_MAX_TEXT = 200


def tracing_enabled() -> bool:
    """True unless ``LLM_TRACING`` turns tracing off or MLflow is not installed."""
    if os.environ.get("LLM_TRACING", "").strip().lower() in _OFF_VALUES:
        return False
    try:
        import mlflow  # noqa: F401
    except ImportError:
        return False
    return True


def trace_text_enabled() -> bool:
    """True when a run opts in to full transcript and response text in its traces (``LLM_TRACE_TEXT=1``)."""
    return os.environ.get("LLM_TRACE_TEXT", "").strip().lower() in {
        "1",
        "true",
        "on",
        "yes",
    }


def _is_secret_key(key: str) -> bool:
    k = key.lower()
    if k in _TOKEN_COUNT_KEYS or k.endswith(("_tokens", "_token_count")):
        return False
    return any(marker in k for marker in _SECRET_MARKERS)


def safe_attributes(attrs: Mapping[str, Any] | None) -> dict[str, Any]:
    """Attributes fit for a trace: scalars only, credentials dropped, long strings cut short.

    Nested dicts are flattened one level (``usage.prompt_tokens``); lists and other objects are dropped, so no
    transcript, segment list or response body rides along by accident.
    """
    out: dict[str, Any] = {}
    for key, value in (attrs or {}).items():
        key = str(key)
        if _is_secret_key(key):
            continue
        if isinstance(value, Mapping):
            for sub_key, sub_value in safe_attributes(value).items():
                if not isinstance(sub_value, Mapping):
                    out[f"{key}.{sub_key}"] = sub_value
            continue
        if value is None or isinstance(value, bool | int | float):
            out[key] = value
        elif isinstance(value, str):
            out[key] = value if len(value) <= _MAX_TEXT else value[:_MAX_TEXT] + "…"
    return out


class _Span:
    """A handle on one span, real or no-op. ``set`` adds attributes; ``trace_id`` is None when tracing is off."""

    def __init__(self, span: Any = None) -> None:
        self._span = span

    @property
    def trace_id(self) -> str | None:
        if self._span is None:
            return None
        return getattr(self._span, "trace_id", None) or getattr(
            self._span, "request_id", None
        )

    def set(self, **attrs: Any) -> None:
        if self._span is None:
            return
        try:
            self._span.set_attributes(safe_attributes(attrs))
        except Exception as exc:  # noqa: BLE001 - tracing must never stop an analysis
            logger.debug("trace attribute skipped: {}", exc)

    def set_text(self, key: str, text: str | None) -> None:
        """Record a text's size, and the text itself only when the run opted in (``LLM_TRACE_TEXT=1``).

        The opted-in text is recorded whole, not cut to the 200 characters :func:`safe_attributes` allows."""
        if self._span is None:
            return
        size = len(text or "")
        try:
            self._span.set_attribute(f"{key}_chars", size)
            if trace_text_enabled() and text:
                self._span.set_attribute(key, text)
        except Exception as exc:  # noqa: BLE001 - tracing must never stop an analysis
            logger.debug("trace text skipped: {}", exc)


@contextmanager
def span(name: str, *, span_type: str = "UNKNOWN", **attrs: Any) -> Iterator[_Span]:
    """Open a span; the first span with no active parent starts a new trace.

    Use the outer one per meeting (:func:`meeting_trace`) and nest step spans inside it. An exception inside the
    block is recorded on the span and re-raised unchanged.
    """
    if not tracing_enabled():
        yield _Span()
        return
    try:
        import mlflow

        cm = mlflow.start_span(
            name=name, span_type=span_type, attributes=safe_attributes(attrs)
        )
        live = cm.__enter__()
    except Exception as exc:  # noqa: BLE001 - tracing must never stop an analysis
        logger.debug("trace span {} not started: {}", name, exc)
        yield _Span()
        return
    try:
        yield _Span(live)
    except BaseException as exc:
        try:
            cm.__exit__(type(exc), exc, exc.__traceback__)
        except Exception as close_exc:  # noqa: BLE001 - tracing must never stop an analysis
            logger.debug("trace span {} not closed: {}", name, close_exc)
        raise
    else:
        try:
            cm.__exit__(None, None, None)
        except Exception as close_exc:  # noqa: BLE001 - tracing must never stop an analysis
            logger.debug("trace span {} not closed: {}", name, close_exc)


@contextmanager
def meeting_trace(
    video_id: str, *, stage: str = "part1", **attrs: Any
) -> Iterator[_Span]:
    """One trace per analyzed meeting: the root span, named ``transcript_analysis``."""
    with span(
        "transcript_analysis",
        span_type="CHAIN",
        video_id=video_id,
        stage=stage,
        **attrs,
    ) as root:
        yield root


def with_trace_id(
    extra_meta: dict[str, Any] | None, trace_id: str | None
) -> dict[str, Any] | None:
    """``extra_meta`` plus ``mlflow_trace_id`` when there is a trace; unchanged (a copy) otherwise."""
    if not trace_id:
        return extra_meta
    merged = dict(extra_meta or {})
    merged[TRACE_META_KEY] = trace_id
    return merged
