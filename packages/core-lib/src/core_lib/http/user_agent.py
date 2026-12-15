"""The User-Agent automated clients send (#2701).

AGENTS.md, "Scraping": we identify as ``open-navigator`` and never disguise who we are (no browser identity, no rotating
User-Agents). Wikimedia's User-Agent policy also asks for a client name and a contact. A configured value is used only
when it names ``open-navigator``; anything else (a browser string) is ignored with a warning.
"""

from __future__ import annotations

import os

from loguru import logger

REPO_URL = "https://github.com/getcommunityone/open-navigator"
CLIENT_TOKEN = "open-navigator"
# Where a site owner reaches us: the About page says how (#3561). No scheme, no "+" and no personal email: vendor
# firewalls refuse a User-Agent holding a web address. Legistar's API answers "(+https://github.com/...)" with 403 and
# this form with 200 (checked 14 Dec 2026), and the survey's old form was blocked by 4,365 sites.
CONTACT_PATH = "communityone.com/about"
# The one User-Agent every fetcher sends unless a named exception applies (#3561; exceptions in
# web_docs/docs/data-sources/jurisdiction-website-matching.md). The robots.txt product token is "open-navigator".
USER_AGENT = f"{CLIENT_TOKEN}/1.0 ({CONTACT_PATH})"


def default_user_agent(product: str = "open-navigator/1.0") -> str:
    """``open-navigator/1.0 (repo URL; contact)``, the contact from ``OPEN_NAVIGATOR_CONTACT_EMAIL`` when it is set."""
    contact = (os.getenv("OPEN_NAVIGATOR_CONTACT_EMAIL") or "").strip()
    return f"{product} ({REPO_URL}; {contact})" if contact else f"{product} ({REPO_URL})"


def honest_user_agent(env_var: str | None = None, product: str = "open-navigator/1.0") -> str:
    """The configured ``env_var`` value if it names open-navigator, else :func:`default_user_agent`."""
    configured = (os.getenv(env_var) or "").strip() if env_var else ""
    if configured and CLIENT_TOKEN in configured.lower():
        return configured
    if configured:
        logger.warning("{} does not identify as open-navigator; ignoring it (AGENTS.md, Scraping)", env_var)
    return default_user_agent(product)
