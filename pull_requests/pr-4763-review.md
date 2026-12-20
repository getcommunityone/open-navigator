---
pr: 4763
branch: feat/4448-granicus-primegov-sweep
title: "feat(scrapers): add Granicus and PrimeGov to vendor portal sweep (#4448)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: feat(scrapers): add Granicus and PrimeGov to vendor portal sweep (#4448)

## Summary

Adds `--vendor primegov` and `--vendor granicus` to `packages/scrapers/src/scrapers/discovery/vendor_sweep.py` per the
owner's 2026-12-19 decision (#4448, recorded in #4761). Adds `Vendor.respect_robots_disallow` (default `True`, set
`False` only on `PRIMEGOV` and `GRANICUS` with inline citations), plus `check_robots()` and `_effective_crawl_delay()`
so `Crawl-delay` (including Granicus's 10 s for named search engines) is honoured and 403/429/bot checks stop the sweep
even on `robots.txt`. Verdict is `approve-with-nits`.

## Scope of Change

- Files changed: 2 (`packages/scrapers/src/scrapers/discovery/vendor_sweep.py`, `packages/scrapers/tests/test_vendor_sweep_4448.py`), plus this review file
- Areas touched: packages
- Commits: `feat/4448-granicus-primegov-sweep` head `f9900fc89f3f`
- Range reviewed: `origin/main...feat/4448-granicus-primegov-sweep`

## CI Status

All checks green on `f9900fc89f3f` (10 pass, 3 skip) prior to this review-file commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean
- Fabricated data: clean
- Personal data: clean
- Privacy and data ethics: clean (public government meeting vendor sweep identified as `open-navigator`; never logs in; stops on 403/429/bot check; skips redirects and login pages)
- Nonprofit and neutral: clean
- Destructive or bulky data changes: clean

## Strengths

- Existing vendors keep `respect_robots_disallow=True`.
- `robots.txt` 403/429/bot check stops before any probe runs, with explicit tests.
- `granicus_read` rejects `/account/login`, `NotFound.aspx`, redirects, and login forms while accepting real `ViewPublisher` pages.
- Honouring named search-engine `Crawl-delay` (10 s on Granicus) is tested end-to-end.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `vendor_sweep.py:111` imports the private constant `_SEARCH_ENGINES` from `scrapers.platforms.http`. Consider exporting it publicly (or exposing a helper) in a follow-up cleanup.
- `primegov_guesses` and `granicus_guesses` duplicate the standard county/municipality tenant pattern; a small shared helper could reduce repetition later.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Refs #4448`, `Story: SRC-13.1`, Attributes table present |
| Conventional Commits | Yes | `feat(scrapers): ...` |
| New Python in `packages/` | Yes | In `packages/scrapers/` |
| Tests | Yes | Unit tests added for both vendors, `Crawl-delay`, login filtering, and 403/429 stops |
| Docs | Yes | Rules doc updated in companion PR #4761 |

## Test Coverage

PR reports 35 passed in `test_vendor_sweep_4448.py` and `test_vendor_sweep_civicplus_4448.py`, plus clean `ruff check`. Backend Tests pass in CI.

## Verdict

approve-with-nits
