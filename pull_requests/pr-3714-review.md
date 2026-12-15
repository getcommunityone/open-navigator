---
pr: 3714
branch: perf/3183-conditional-get-agendas
title: "perf(scrapers): send the stored ETag and Last-Modified when re-reading upcoming agendas"
author: claude (cloud worker 3)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: perf(scrapers): send the stored ETag and Last-Modified when re-reading upcoming agendas

## Summary
`scrapers.platforms.doctext` now sends the stored `ETag` / `Last-Modified` back as `If-None-Match` /
`If-Modified-Since` when it re-reads a portal document, on every redirect hop. A `304` keeps the stored text, method
and stamp and moves only `extracted_at`, counted as unchanged in the run log. `PoliteFetcher.get` gains the optional
`headers` argument the issue's contract names. All three Done-when checks are covered by tests. Verdict: approve.

## Scope of Change
- Files changed: 3 (+~215 / -12)
- Areas touched: packages, web_docs
- Commits: 7300a0d perf(scrapers): send the stored ETag and Last-Modified when re-reading upcoming agendas
- Range reviewed: `origin/main..7300a0d`

## CI Status
| Check | Status |
|---|---|
| Backend Tests, Frontend Build, Documentation Build, API Types | see the PR's checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean. Personal data: clean.
- Destructive data changes: clean. The new `UPDATE` touches only `extracted_at` of the row just re-read.
- Scraping ethics: politeness unchanged (one request at a time per host, `open-navigator` identity, stop on 403/429);
  the change sends fewer bytes, not more requests.

## Strengths
- Headers are passed only when there is a stamp, so a new document's request is unchanged.
- The stamp columns are selected only in the real run, after `_SOURCE_DDL` has added them; a dry run on an old table
  doesn't name them.
- The VPN direct retry (`get_with_direct_fallback`) forwards the headers via `**kw`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- A 304 isn't counted in `processed`; the unchanged count is logged on its own line.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `perf/3183-...`, `Closes #3183` |
| Conventional Commits | Yes | |
| New Python in `packages/` | Yes | |
| dbt for transformations | Yes | no transformation logic added |
| Docs | Yes | `meeting-documents.md` |
| Telemetry and logging | Yes | loguru |
| Tests | Yes | headers sent, 304 path, redirect hop, query, run loop |
| Shared libraries | Yes | doctext, meetings-doctext, user-agent and suiteone tests pass (65 passed, 2 skipped) |

## Test Coverage
Six new tests in `packages/scrapers/tests/test_platforms_doctext.py`. `ruff check` reports only the `date.today()`
(DTZ011) already on `main`.

## Verdict
approve.
