"""HTTP fetch helpers for jurisdiction pilot (bot walls, optional Playwright)."""

from __future__ import annotations

import asyncio
from typing import Optional

import requests
from core_lib.http import USER_AGENT

from scrapers.discovery.browser_block import BLOCKED_PREFIX, blocked_reason

# AGENTS.md, "Scraping": discovery identifies as open-navigator, never as a browser (#3375). The shared short form
# (#3561): a web address in the User-Agent gets it refused by some government firewalls.


def bot_wall_reason(html: str, status_code: int) -> Optional[str]:
    """Return a short token when the body is a captcha interstitial, not real site HTML."""
    if not html:
        if status_code == 202:
            return "http_202_empty"
        return None
    low = html.lower()
    if len(html) < 8000:
        if "sgcaptcha" in low or "/.well-known/captcha/" in low:
            return "siteground_sgcaptcha"
        if "robot challenge" in low:
            return "siteground_robot_challenge"
    if status_code == 202 and ("sgcaptcha" in low or "refresh" in low[:500]):
        return "siteground_sgcaptcha_202"
    try:
        from scripts.discovery.comprehensive_discovery_pipeline_jurisdiction import (
            _captcha_or_bot_wall_reason,
        )

        return _captcha_or_bot_wall_reason(html, None)
    except Exception:
        return None


def fetch_page_html(
    url: str,
    session: requests.Session,
    *,
    timeout_s: int = 12,
    try_playwright: bool = True,
) -> tuple[int, str, Optional[str]]:
    """
    GET ``url``. Returns ``(status_code, html, block_reason)``.

    ``block_reason`` is set when the response is a bot wall (HTML discarded). A ``403`` / ``429``
    or a challenge page comes back as ``blocked:<reason>`` and is **not** retried through a
    browser (issue #443). Playwright is tried only for a ``202`` shell that needs JavaScript.
    """
    block: Optional[str] = None
    status = 0
    html = ""
    try:
        resp = session.get(
            url, timeout=timeout_s, allow_redirects=True, headers={"User-Agent": USER_AGENT}
        )
        status = resp.status_code
        html = resp.text or ""
    except requests.RequestException:
        return 0, "", "request_error"

    hard_block = blocked_reason(status, html, dict(resp.headers or {}))
    if hard_block:
        return status, "", f"{BLOCKED_PREFIX}{hard_block}"
    block = bot_wall_reason(html, status)
    if block:
        return status, "", f"{BLOCKED_PREFIX}challenge:{block}"
    if status == 200 and html:
        return status, html, None

    if try_playwright:
        from scrapers.discovery.meetings_playwright_fetch import (
            fetch_html_via_playwright,
            httpx_status_should_try_playwright,
            playwright_fallback_enabled,
        )

        if playwright_fallback_enabled() and httpx_status_should_try_playwright(status):
            phtml, perr, _final = asyncio.run(
                fetch_html_via_playwright(
                    url,
                    timeout_ms=max(30_000, timeout_s * 1000),
                    user_agent=USER_AGENT,
                )
            )
            if phtml:
                pblock = bot_wall_reason(phtml, 200)
                if not pblock:
                    return 200, phtml, None
                block = f"{BLOCKED_PREFIX}challenge:{pblock}"
            elif perr:
                block = perr

    if block:
        return status, "", block
    if status != 200:
        return status, "", f"http_{status}"
    return status, html, None
