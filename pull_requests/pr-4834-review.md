---
pr: 4834
branch: fix/4822-expired-cert-pw-stall
title: "fix(discover): skip browser fallback on TLS errors and cap Playwright timeout"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: fix(discover): skip browser fallback on TLS errors and cap Playwright timeout

## Summary
Adds cycle-safe `_is_tls_error` in `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py` (+41/-3) to fail fast with `fetch_failed:tls` without invoking Playwright (no TLS bypass), caps `_fetch_search_html_via_playwright` at `60.0s` via `asyncio.wait_for`, bounds `fetch_html_via_playwright` (`packages/scrapers/src/scrapers/discovery/meetings_playwright_fetch.py`, +47/-26) end-to-end with `asyncio.wait_for` and `_close_browser(timeout_s=5.0)`, and adds `packages/scrapers/tests/test_expired_cert_pw_stall_4822.py` (+127). Closes #4822.

## Scans
- **Secrets / Security:** Clean. Never bypasses TLS verification (`verify=False` / `ignore_https_errors=True` not used).
- **Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Fail-fast error classification and timeout guards only.
- **Conventions & sync:** Clean. Branch `fix/4822-expired-cert-pw-stall` (slug 21 chars), `Closes #4822`, Jira Attributes table (`SCRUM-2858` / `2026-Q4/TRIAGE`), `jcbowyer`, no overlap with open PRs `#4761`/`#4763`/`#4832`/`#4833`.

## Verification
- Full diff, issue #4822, and open PR list inspected directly.
- Author reported: `pytest` (`46` + `31` passed) and `ruff check --select F,E9,W6` clean on touched lines.
- Wait for CI checks to pass green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `packages/scrapers/src/scrapers/discovery/meetings_playwright_fetch.py:368`: `except TimeoutError:` assumes Python 3.11+ (already standard here; `asyncio.TimeoutError` if 3.10 is ever targeted).
- `packages/scrapers/src/scrapers/discovery/meetings_playwright_fetch.py:300`: Consider logging teardown errors at `debug` level inside `_close_browser` instead of silent `pass`.
