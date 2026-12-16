"""Which publisher hosts a government's codified code (#3054). URL only; no page is read.

Under AGENTS.md "Public laws" the link is kept as the official code URL. No chapter text is fetched here.
"""

from __future__ import annotations

from urllib.parse import urlsplit

# host suffix -> publisher label stored in bronze_jurisdiction_code_link.publisher
PUBLISHERS: tuple[tuple[str, str], ...] = (
    ("library.municode.com", "municode"),
    ("municode.com", "municode"),
    ("codelibrary.amlegal.com", "american_legal"),
    ("amlegal.com", "american_legal"),
    ("ecode360.com", "ecode360"),
    ("generalcode.com", "ecode360"),
    ("codepublishing.com", "code_publishing"),
    ("openlawlib.org", "open_law_library"),
    ("library.qcode.us", "quality_code"),
    ("qcode.us", "quality_code"),
    ("sterlingcodifiers.com", "sterling"),
    ("elaws.us", "elaws"),
)


def code_publisher(url: str) -> str | None:
    """The publisher label for a code URL, ``"self"`` for a government's own ``.gov``/``.us`` host, else None."""
    host = (urlsplit(url or "").hostname or "").lower()
    if not host:
        return None
    for suffix, label in PUBLISHERS:
        if host == suffix or host.endswith("." + suffix):
            return label
    if host.endswith((".gov", ".us")):
        return "self"
    return None
