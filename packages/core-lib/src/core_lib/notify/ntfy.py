"""Send plain-language owner updates through ntfy, with optional screenshot attachment (#4904).

Modeled on Research Forge (``healthtransformationlab/gemma-developer-agent``, ``analysis/notify.py``).
Topics and tokens come from the environment only; their values are never logged, printed or committed:

- ``NTFY_TOPIC`` (falls back to ``JOB_WATCH_NTFY_TOPIC`` so existing ``job-watch.env`` works as-is)
- ``NTFY_REPLY_TOPIC`` (for Yes/No approval actions)
- ``NTFY_TOKEN`` (optional bearer token for access-controlled topics)
- ``NTFY_HOST`` (falls back to ``JOB_WATCH_NTFY_SERVER``, default ``https://ntfy.sh``)

Plain-language rules for every message:
- Title: what happened, in ordinary words (never a bare ref or variable name).
- Body line 1: what it means for us.
- Last content line before an optional ``[ref]``: ``You need to: nothing`` or ``You need to: <one action>``.
- Times as ``12:46 PM Central``. Refs only at the very end, in brackets.
- Loud priority only when ``You need to`` is not ``nothing``.

    needs_you(title, body, action_id, screenshot=...)  -- action needed (Yes/No buttons only with NTFY_TOKEN)
    result(title, body, screenshot=...)                -- outcome; need is nothing; default priority
    daily(body, screenshot=...)                        -- morning brief; low priority
"""

from __future__ import annotations

import mimetypes
import os
import re
import urllib.request
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from loguru import logger

CENTRAL = ZoneInfo("America/Chicago")
_NEED = re.compile(r"^You need to:\s*(.+)$", re.MULTILINE)
_MAX_HEADER_MESSAGE = 3500
_IMAGE_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def ntfy_host(env: Mapping[str, str] = os.environ) -> str:
    return (
        env.get("NTFY_HOST") or env.get("JOB_WATCH_NTFY_SERVER") or "https://ntfy.sh"
    ).rstrip("/")


def ntfy_topic(env: Mapping[str, str] = os.environ) -> str:
    return (env.get("NTFY_TOPIC") or env.get("JOB_WATCH_NTFY_TOPIC") or "").strip()


def reply_topic(env: Mapping[str, str] = os.environ) -> str:
    return (env.get("NTFY_REPLY_TOPIC") or "").strip()


def ntfy_token(env: Mapping[str, str] = os.environ) -> str:
    """Bearer token for access-controlled topics. Never logged or printed."""
    return (env.get("NTFY_TOKEN") or "").strip()


def auth_headers(env: Mapping[str, str] = os.environ) -> dict[str, str]:
    token = ntfy_token(env)
    return {"Authorization": f"Bearer {token}"} if token else {}


def central_time(when: datetime) -> str:
    """Format a moment for the owner: ``12:46 PM Central``."""
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    local = when.astimezone(CENTRAL)
    return local.strftime("%I:%M %p Central").lstrip("0")


def plain_body(
    meaning: str, *, need: str = "nothing", detail: str = "", ref: str = ""
) -> str:
    """Build a body: meaning, optional detail, ``You need to``, optional ``[ref]`` last."""
    lines = [meaning.strip()]
    if detail.strip():
        lines.append(detail.strip())
    need_text = (need or "nothing").strip() or "nothing"
    lines.append(f"You need to: {need_text}")
    if ref.strip():
        lines.append(f"[{ref.strip()}]")
    return "\n".join(lines)


def need_from_body(body: str) -> str:
    match = _NEED.search(body or "")
    if not match:
        return "nothing"
    return match.group(1).strip() or "nothing"


def _single_line(text: str) -> str:
    return " ".join((text or "").splitlines()).strip()


def _header_message(body: str) -> str:
    """Collapse a multi-line body for an HTTP ``X-Message`` header on attachment PUTs."""
    parts = [line.strip() for line in (body or "").splitlines() if line.strip()]
    joined = " | ".join(parts)
    if len(joined) > _MAX_HEADER_MESSAGE:
        return joined[: _MAX_HEADER_MESSAGE - 3].rstrip() + "..."
    return joined


def _ascii_header(text: str) -> str:
    """Ensure header values are safe for HTTP/1.1 latin-1 encoding."""
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _image_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in _IMAGE_MIME:
        return _IMAGE_MIME[ext]
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


def _post(
    title: str,
    body: str,
    priority: str,
    *,
    actions: str = "",
    tags: str = "memo",
    screenshot: Path | str | None = None,
    env: Mapping[str, str] = os.environ,
) -> bool:
    """Send one ntfy message. Returns False when no topic is set."""
    topic = ntfy_topic(env)
    if not topic:
        return False
    host = ntfy_host(env)
    url = f"{host}/{topic}"
    headers = {
        "Title": _ascii_header(_single_line(title)),
        "Priority": priority,
        "Tags": tags,
    }
    headers.update(auth_headers(env))
    if actions:
        headers["Actions"] = _ascii_header(actions)

    image_path: Path | None = None
    if screenshot is not None:
        if not ntfy_token(env):
            logger.warning(
                "Refusing to attach screenshot to public ntfy topic (NTFY_TOKEN not set); sending text only"
            )
        else:
            candidate = Path(screenshot)
            try:
                if candidate.is_file() and candidate.stat().st_size > 0:
                    image_path = candidate
                else:
                    logger.warning("ntfy screenshot missing or empty: {}", candidate.name)
            except OSError:
                logger.warning("ntfy screenshot unreadable: {}", candidate.name)

    if image_path is not None:
        put_headers = {
            "X-Title": headers["Title"],
            "X-Message": _ascii_header(_header_message(body)),
            "X-Priority": priority,
            "X-Tags": tags,
            "X-Filename": _ascii_header(image_path.name),
            "Content-Type": _image_mime(image_path),
        }
        put_headers.update(auth_headers(env))
        if actions:
            put_headers["X-Actions"] = headers["Actions"]
        request = urllib.request.Request(
            url,
            data=image_path.read_bytes(),
            headers=put_headers,
            method="PUT",
        )
    else:
        request = urllib.request.Request(
            url,
            data=body.encode("utf-8"),
            headers=headers,
            method="POST",
        )

    with urllib.request.urlopen(request, timeout=30) as response:
        response.read()
    return True


def needs_you(
    title: str,
    body: str,
    action_id: str = "",
    *,
    screenshot: Path | str | None = None,
    env: Mapping[str, str] = os.environ,
) -> bool:
    """Ask the owner. Loud because ``You need to`` is not nothing.

    With an ``action_id``: Yes/No buttons only when ``NTFY_TOKEN`` is set (access-controlled topics).
    On public topics, sends only a No button and asks for a PIN reply.
    With an empty ``action_id``: urgent priority, no buttons.
    """
    if need_from_body(body) == "nothing":
        raise ValueError(
            "needs_you requires You need to: <action>, not nothing"
        )
    action_id = (action_id or "").strip()
    if not action_id:
        return _post(
            title,
            body,
            priority="urgent",
            actions="",
            tags="warning",
            screenshot=screenshot,
            env=env,
        )
    reply = reply_topic(env)
    if not reply:
        raise ValueError("NTFY_REPLY_TOPIC is not set for action_id buttons")
    host = ntfy_host(env)
    token = ntfy_token(env)
    if token:
        auth = f", headers.Authorization=Bearer {token}"
        actions = (
            f"http, Yes, {host}/{reply}, method=POST, body='{action_id} yes'{auth}, clear=true; "
            f"http, No, {host}/{reply}, method=POST, body='{action_id} no'{auth}, clear=true"
        )
    else:
        actions = (
            f"http, No, {host}/{reply}, method=POST, body='{action_id} no', clear=true"
        )
        body = (
            body.rstrip()
            + f"\nTo approve, reply on your reply topic: {action_id} yes <your PIN>"
        )
    return _post(
        title,
        body,
        priority="high",
        actions=actions,
        tags="warning",
        screenshot=screenshot,
        env=env,
    )


def result(
    title: str,
    body: str,
    *,
    screenshot: Path | str | None = None,
    env: Mapping[str, str] = os.environ,
) -> bool:
    """Report an outcome. ``You need to`` must be ``nothing``; default priority."""
    if need_from_body(body) != "nothing":
        raise ValueError(
            "result() is for You need to: nothing; use needs_you for an action"
        )
    return _post(
        title,
        body,
        priority="default",
        actions="",
        tags="white_check_mark",
        screenshot=screenshot,
        env=env,
    )


def daily(
    body: str,
    *,
    screenshot: Path | str | None = None,
    env: Mapping[str, str] = os.environ,
) -> bool:
    """Morning brief at low priority. Appends ``You need to: nothing`` when missing."""
    if "You need to:" not in body:
        body = body.rstrip() + "\nYou need to: nothing"
    return _post(
        "Morning update",
        body,
        priority="low",
        actions="",
        tags="memo",
        screenshot=screenshot,
        env=env,
    )
