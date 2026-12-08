---
pr: 2203
issue: 2174
branch: fix/2174-no-live-fetch-in-tests
title: "fix(tests): no root test fetches a live county website in the default run"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator (Claude Opus 5.5); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(tests): no root test fetches a live county website in the default run

## Summary

The Baker County page test is marked `live`, and the Bartow county discovery test now stubs the two helpers that were
still fetching the county site. A `no_network` fixture makes any future unstubbed fetch fail the test. Test-only change
plus a doc paragraph; no product code changes. Nothing blocks.

## Scope of Change

- Files changed: 3 (+40 / -3), plus this review file
- Areas touched: tests, web_docs
- Range reviewed: merge base with `main` (34cddd6)..the code commit

## CI Status

Running when this was written. Local: full suite 4690 passed, 93 skipped, equal to `main`; no proxy refusals logged.

## Scans (secrets, fabricated data, personal data, destructive data changes)

Clean. The change reduces scraping of a county site from the test suite (AGENTS.md "Scraping").

## Strengths

- The fixture found the real cause rather than guessing: two county-only code paths the test didn't stub.
- No assertion was weakened; the stubs return "nothing found", which the test's assertions already cover.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. The guard is per-module. A suite-wide guard (fail any non-`live` test that opens a non-local connection) would
   catch the next case; it could break tests that talk to local services, so it needs its own issue and a careful run.

### 🔵 Nits / suggestions (Minor)

1. The doc paragraph went into `database-tests.md`, the only testing page; a general testing page would fit better.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #2174` |
| Conventional Commits | Yes | `fix(tests): ...` with the co-author trailer |
| Tests | Yes | The fixture failed the old test before the stubs |
| Docs | Yes | `development/database-tests.md` |

## Verdict

approve-with-nits. Nothing must change first.
