"""The weekly town newsletter's name (#4213), in one place: "Our Town Weekly", with the town's name at the end.

Owner, 2026-12-16. The web app holds the same words in ``web_app/src/utils/newsletter.ts``.
"""

from __future__ import annotations

NEWSLETTER_NAME = "Our Town Weekly"


def newsletter_title(place: str) -> str:
    """As a title: "Our Town Weekly · Tuscaloosa, Alabama"."""
    return f"{NEWSLETTER_NAME} · {place}"


def newsletter_for(place: str) -> str:
    """Inside a sentence: "Stop Our Town Weekly for Tuscaloosa, Alabama"."""
    return f"{NEWSLETTER_NAME} for {place}"
