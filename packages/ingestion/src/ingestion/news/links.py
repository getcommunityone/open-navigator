"""Classify a URL found in or beside a news item into a ``link_kind`` (#1672).

Pure functions, no network. Matching a government host to a jurisdiction's own website is a
later dbt step; here a government host is any host ending in ``.gov``.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

LINK_KINDS = (
    "youtube_video",
    "youtube_channel",
    "government_page",
    "government_document",
    "court_record",
    "other",
)

_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YOUTUBE_HOSTS = {"youtube.com", "youtu.be", "youtube-nocookie.com"}
_DOCUMENT_SUFFIXES = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx")


def host_of(url: str) -> str:
    """Lower-case host of ``url`` without ``www.`` or a port; '' when there is none."""
    try:
        host = (urlsplit((url or "").strip()).hostname or "").lower()
    except ValueError:
        return ""
    return host.removeprefix("www.")


def _is_youtube(host: str) -> bool:
    return host in _YOUTUBE_HOSTS or any(host.endswith("." + h) for h in _YOUTUBE_HOSTS)


def youtube_video_id(url: str) -> str | None:
    """The 11-character video id of any YouTube URL form, or None.

    Forms: ``watch?v=``, ``youtu.be/<id>``, ``/embed/<id>``, ``/live/<id>``, ``/shorts/<id>``
    and ``/v/<id>``, with or without extra query parameters.
    """
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return None
    host = host_of(url)
    if not _is_youtube(host):
        return None
    segments = [s for s in parts.path.split("/") if s]
    candidate: str | None = None
    if host == "youtu.be":
        candidate = segments[0] if segments else None
    elif segments and segments[0] in ("embed", "live", "shorts", "v") and len(segments) > 1:
        candidate = segments[1]
    elif segments and segments[0] == "watch":
        values = parse_qs(parts.query).get("v")
        candidate = values[0] if values else None
    return candidate if candidate and _VIDEO_ID.match(candidate) else None


def classify_link(url: str) -> tuple[str, str | None]:
    """``(link_kind, video_id)`` for a URL; ``video_id`` is set only for ``youtube_video``."""
    host = host_of(url)
    if not host:
        return "other", None
    if _is_youtube(host):
        video_id = youtube_video_id(url)
        if video_id:
            return "youtube_video", video_id
        segments = [s for s in urlsplit(url.strip()).path.split("/") if s]
        if segments and (segments[0] in ("channel", "user", "c") or segments[0].startswith("@")):
            return "youtube_channel", None
        return "other", None
    if host == "courtlistener.com" or host.endswith(".courtlistener.com") or "uscourts.gov" in host:
        return "court_record", None
    if host == "gov" or host.endswith(".gov"):
        path = urlsplit(url.strip()).path.lower()
        if path.endswith(_DOCUMENT_SUFFIXES):
            return "government_document", None
        return "government_page", None
    return "other", None
