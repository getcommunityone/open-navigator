"""Keep API keys and tokens out of log lines (#878).

Client libraries put credentials in the request URL (the YouTube Data API sends its key as ``?key=…``), and their
error messages quote that URL. Logging the error as it is writes the key into the log file. ``redact_secrets``
blanks credentials in a piece of text; ``install_log_redaction`` applies it to every loguru message in the process.
"""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Mapping

from loguru import logger

MASK = "***"

# Query-string and form parameters that carry a credential, or a looked-up street address (#244: a reader's address
# is used for the lookup, never logged).
_PARAM = re.compile(
    r"(?i)((?:^|[?&\s\"'(])(?:key|api_key|apikey|api-key|access_token|refresh_token|token|client_secret|password"
    r"|address)=)"
    r"[^&\s\"'<>)]+"
)
# Query parameters that carry where a reader is (#2375): a ZIP code, a point or an address. AGENTS.md "Our users' data":
# never log exact locations. Masked in the access log, where request URLs land.
_LOCATION_PARAM = re.compile(
    r"(?i)((?:^|[?&])(?:zip|zip_code|zipcode|postal_code|lat|lon|lng|latitude|longitude|address)=)[^&\s\"'<>)]+"
)
# The geocoder takes a typed address as ``q=`` (#4258). Only under /geocode/: elsewhere ``q`` is an ordinary search.
_GEOCODE_QUERY = re.compile(r"(?i)(/geocode/[a-z]+\?(?:[^\s\"'<>]*?&)?q=)[^&\s\"'<>)]+")
# The ZIP lookup carries the reader's ZIP in its path (#2927).
_LOCATION_PATH = re.compile(r"(?i)(/lookup/zip/)[^/?#\s\"'<>)]+")
# "Authorization: Bearer abc", "x-api-key: abc", "Bearer abc".
_HEADER = re.compile(r"(?i)\b((?:authorization|x-api-key|xi-api-key|api-key)\s*[:=]\s*(?:bearer\s+|token\s+)?)[^\s\"',;]+")
_BEARER = re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]{12,}")
# Key shapes that are recognisable on their own, wherever they appear.
_SHAPES = (
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}"),  # Google API keys
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),  # OpenAI / Anthropic / DeepSeek style
    re.compile(r"\bhf_[A-Za-z0-9]{20,}"),  # Hugging Face tokens
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),  # GitHub tokens
)
# Environment variables whose values are credentials, by name.
_SECRET_ENV_NAME = re.compile(r"(?i)(?:_KEY|_KEY_\d+|_TOKEN|_SECRET|PASSWORD|_PASS)$")
_MIN_ENV_SECRET_LEN = 12


def redact_locations(text: str) -> str:
    """``text`` with reader-location query parameters (``zip=``, ``lat=``, ``lon=``, ``address=`` …) replaced by ``***``.

    The geocoder's ``q=`` is a typed address, so it is masked too; ``q=`` on any other path is kept. The ZIP lookup's ZIP
    is part of its path.
    """
    if not text:
        return text
    out = _LOCATION_PARAM.sub(lambda m: m.group(1) + MASK, text)
    out = _GEOCODE_QUERY.sub(lambda m: m.group(1) + MASK, out)
    return _LOCATION_PATH.sub(lambda m: m.group(1) + MASK, out)


def env_secret_values(env: Mapping[str, str] | None = None) -> list[str]:
    """Values of environment variables that are named like credentials, longest first.

    Short values are left out: a short string can occur in ordinary text, and blanking it would garble logs.
    """
    env = os.environ if env is None else env
    values = {
        v.strip()
        for k, v in env.items()
        if _SECRET_ENV_NAME.search(k) and v and len(v.strip()) >= _MIN_ENV_SECRET_LEN
    }
    return sorted(values, key=len, reverse=True)


# The last process environment seen and its secret values (#4513). Building the list reads every variable through a
# regex; done for every log line it made the batch-jobs status call take 18 to 48 s. A copy of the environment is
# about a hundredth of that, and comparing it says whether anything was added, removed or changed since. The list is
# built from that same copy, so the two always agree, and a plain assignment stores them together (no lock: a lock held
# across a fork would hang the child).
_env_cache: tuple[dict, list[str]] | None = None


def _process_env_secret_values() -> list[str]:
    """``env_secret_values()`` for ``os.environ``, rebuilt only when the environment has changed."""
    global _env_cache
    raw = getattr(os.environ, "_data", None)
    snapshot = dict(raw) if isinstance(raw, dict) else dict(os.environ)
    cached = _env_cache
    if cached is not None and cached[0] == snapshot:
        return cached[1]
    values = env_secret_values({os.fsdecode(k): os.fsdecode(v) for k, v in snapshot.items()})
    _env_cache = (snapshot, values)
    return values


def redact_secrets(text: str, *, known_values: list[str] | None = None) -> str:
    """``text`` with credentials replaced by ``***``.

    Covers credential query parameters (``key=``, ``api_key=``, ``access_token=`` and similar), authorization
    headers, bearer tokens, a few recognisable key shapes, and any value in ``known_values`` (by default the
    values of credential-named environment variables). The parameter name is kept so the line still reads.
    """
    if not text:
        return text
    out = _PARAM.sub(lambda m: m.group(1) + MASK, text)
    out = _HEADER.sub(lambda m: m.group(1) + MASK, out)
    out = _BEARER.sub(lambda m: m.group(1) + MASK, out)
    for shape in _SHAPES:
        out = shape.sub(MASK, out)
    for value in _process_env_secret_values() if known_values is None else known_values:
        if value and value in out:
            out = out.replace(value, MASK)
    return out


def _patch(record: dict) -> None:
    record["message"] = redact_secrets(record["message"])


def install_log_redaction() -> None:
    """Redact every loguru message in this process from now on, whatever sinks are added or removed later.

    Call it once at the start of an entry point. It covers the message text; a traceback rendered by loguru for
    ``logger.exception`` is formatted separately, so log an error's text with ``logger.error`` where its message
    can carry a URL.
    """
    logger.configure(patcher=_patch)


class RedactingLogFilter(logging.Filter):
    """A stdlib ``logging`` filter that blanks credentials in a record's message and arguments (#3576).

    Uvicorn's access log writes each request's path with its query string, so ``/api/unsubscribe?token=…`` would put
    an unsubscribe token in the log. Add it to the ``uvicorn.access`` logger. Arguments stay a tuple of the same length,
    so uvicorn's access formatter still finds the method, path and status in them.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_locations(redact_secrets(record.msg, known_values=[]))
        if isinstance(record.args, tuple):
            record.args = tuple(
                redact_locations(redact_secrets(a, known_values=[])) if isinstance(a, str) else a for a in record.args
            )
        return True


def install_access_log_redaction(logger_names: tuple[str, ...] = ("uvicorn.access", "uvicorn.error")) -> None:
    """Add ``RedactingLogFilter`` to uvicorn's loggers once (safe to call again)."""
    for name in logger_names:
        std_logger = logging.getLogger(name)
        if not any(isinstance(f, RedactingLogFilter) for f in std_logger.filters):
            std_logger.addFilter(RedactingLogFilter())
