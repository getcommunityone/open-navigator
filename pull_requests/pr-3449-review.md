---
pr: 3449
issue: 3375
branch: fix/3375-honest-user-agent
title: "fix(scrapers): discovery fetches identify as open-navigator, not as Chrome"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(scrapers): discovery fetches identify as open-navigator, not as Chrome

## Summary

Refs #3375. `scrapers.discovery.http_fetch.BROWSER_USER_AGENT` was a Chrome string, sent by the mayor/council and
county municipalities discovery and by the live Shelby tests. That broke AGENTS.md, "Scraping" (never disguise who we
are). It is replaced by `USER_AGENT = core_lib.http.default_user_agent()`, the shared honest identity from #2701.
Sessions passed in now have the header set instead of `setdefault`. `setdefault` never applied: a fresh
`requests.Session` already carries `python-requests/x`, and a caller's browser string was sent as is.
`fetch_page_html` sends the header on each request. Social media discovery and the URL discovery agent drop
`Mozilla/5.0 (compatible; OralHealthPolicyBot/2.0)`. The two frozen `scripts/` importers change only their import
line. The doc section "Discovery fetches (#3375)" is added to `jurisdiction-website-matching.md`.

## Rubric

| Rule | Result |
|---|---|
| Issue first | Branch `fix/3375-…`. Body says `Refs #3375`, because the issue's first Done-when line covers all of `packages/` and this PR fixes `scrapers.discovery` only. The issue has all four parts |
| Conventional Commits | yes, with trailers |
| No fabricated data | n/a (no served data) |
| New Python in `packages/` | yes. In `scripts/`, only the import line changes, so the legacy runners keep working. No code is added there |
| dbt for transformations | n/a |
| Docs with the change | `web_docs/docs/data-sources/jurisdiction-website-matching.md` |
| Scans (secrets, personal data, privacy, destructive) | clean. The PR removes a disguised scraper identity and adds none |

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

1. The issue's Done when ("No code in `packages/` or `tests/` sends a browser-looking `User-Agent`") is only partly
   met. YouTube (about 10 sites, including yt-dlp and Playwright), Ballotpedia, `homepage_pdf`, `llm.gpu.diarize_common`,
   OpenStates documents, and the FEC, NCCS and Wikimedia downloaders still send `Mozilla/…` strings. The PR body lists
   each one. #3375 stays open for them, which is right: each needs a check that its host answers an honest identity.

### 🔵 Nit

1. The Contract says "no new names". The constant is renamed `USER_AGENT`, which Done when allows ("renamed to an
   `open-navigator` identity"). Keeping the old name for an honest value would mislead readers.
2. `probe_urls`, `crawl_homepage_anchors` and the other helpers now overwrite any User-Agent the caller set, including
   an honest custom one. No caller in the repo sets one other than the removed browser string.
3. The live tests (`RUN_LIVE_TESTS=1`, shelbyal.com) were not run. If a county site refuses the honest identity, the
   rule is to stop, not to bring the browser string back.

## Verification

- `packages/scrapers/tests/test_discovery_user_agent_3375.py` failed 5 of 5 before the fix. The failures showed
  the Chrome string, `python-requests/…` and `OralHealthPolicyBot`. All 5 pass after.
- Full backend `pytest`: 6325 passed, 98 skipped.
- `ruff check` on the changed package and test files adds no new findings (74 against 75 on main).
- Both legacy `jurisdiction_pilot` scripts import cleanly.

## Verdict

approve-with-nits. This fixes `scrapers.discovery` completely, and the remaining sites are listed on #3375.
