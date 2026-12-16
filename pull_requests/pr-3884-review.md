---
pr: 3884
branch: fix/3237-vimeo-clip-and-novus
title: "fix(scrapers): treat a missing Vimeo clip as empty and skip NovusAGENDA"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(scrapers): treat a missing Vimeo clip as empty and skip NovusAGENDA

## Summary

A Vimeo clip id whose public JSON answers HTTP 404 is recorded as empty, and NovusAGENDA is left out of the crawl because those hosts still do not connect. IQM2 and Municode Meetings stay as fixed in #3253. The two new tests cover the failing video URL and the dropped platform. Verdict is approve-with-nits: one small silence in the history path, nothing blocking.

## Scope of Change

- Files changed: 5 (+77 / -7, no generated files)
- Areas touched: packages, web_docs
- Commits:
  - `7053789a2` fix(scrapers): treat a missing Vimeo clip as empty and skip NovusAGENDA
  - `f56941b99` chore(scrapers): merge origin/main into fix/3237-vimeo-clip-and-novus
- Range reviewed: `0bec2d3a573cedbe491a23768294807adf3bd460..7053789a2`

## CI Status

Checked once on `f56941b99` before this review commit. Required checks were still queued. This commit starts a new run.

| Check | Status |
|---|---|
| Frontend Build | QUEUED |
| Documentation Build | QUEUED |
| Backend Tests | QUEUED |
| API Types | QUEUED |
| PR conventions | QUEUED (`Write pull_requests/pr-N-review.md`) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens, or credentialed URLs in the diff.
- Fabricated data: clean. No served API or web figures. The docs name the crawl's real failure mode, not a new count.
- Personal data: clean. No private person, no student, no contact.
- Destructive data: clean. Nothing is deleted. The crawl stops opening hosts that do not connect. Bronze rows already stored stay.

## Strengths

- The 404 is accepted only for a numeric clip id, via `allow_status=(404,)`, so it returns before `challenge_reason` and does not stop `vimeo.com` for later portals. A user, showcase, or channel 404 still raises.
- `https://vimeo.com/user` is skipped as a path segment. `https://vimeo.com/user143987586` still parses, because that segment is not `user`.
- NovusAGENDA's listing parser stays for a saved page. Only the live crawl and the history probe skip it.
- The regression tests use the failing URL form from the 11 Dec report (`/api/v2/video/1197430098.json`) and a Cape Coral portal row.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `packages/scrapers/src/scrapers/platforms/run.py`: a NovusAGENDA row in meeting-source history is skipped with no log line, so a later `--jurisdiction-id` run is silent about it. Verified by reading `history_targets`. A one-line `logger.info` would say the platform was dropped. Not filed as an issue (#3360).

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `fix/3237-vimeo-clip-and-novus`, `Closes #3237`. The issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | Pass | `fix(scrapers): ...` |
| No fabricated data | Pass | See scans |
| New Python in `packages/` | Pass | No new `scripts/` file |
| dbt for transformations | Pass | No SQL change |
| Naming | Pass | No new columns |
| Keys | Pass | No new public model |
| Calendar years | Pass | No year column |
| Docs | Pass | Existing page under `web_docs/docs/development/` |
| Telemetry and logging | Pass | Existing `loguru` logger in the reader |
| Tests | Pass | Both new behaviours fail if the old code is restored |
| Shared libraries | Pass | `pytest` on `packages/scrapers` platform tests: 115 passed, then the two new tests again |

## Test Coverage

`packages/scrapers/tests/test_platforms.py`, `test_platforms_parallel_dates_3562.py`, and `test_platforms_doctext.py`: 115 passed. The two #3237 tests passed on their own after the last test edit. Live checks, one request each, user-agent `OpenNavigatorMeetingReader/1.0 (open-navigator)`: the cityofjeff user list and clip `1253928972` both returned 200; Cape Coral robots.txt failed the TLS handshake. The full portal crawl was not re-run. The docs site was not built locally (no `web_docs/node_modules` in the worktree).

## Verdict

approve-with-nits. Nothing must change before merge. Required CI was still queued when this review was written, so this pass does not merge.
