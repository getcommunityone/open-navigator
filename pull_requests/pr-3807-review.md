---
pr: 3807
branch: fix/1717-false-hits-not-read
title: "fix(api): keyword false hits are not meetings read or positions"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions (first pass), coordinator (cloud worker 1)
head_sha: 1714090968a1247d47d41e82b32d2daebf2575d6
verdict: approve-with-nits
---

# PR Review: fix(api): keyword false hits are not meetings read or positions

## Summary

Adds one shared SQL fragment, `LEAN_COUNTED_SQL` (`NOT coalesce(l.excluded_no_item, false)`), and applies it in
caption-facts' `build_lean_sql` and in the public step of `/outcomes`. Keyword false hits (#1136) then stop counting as
meetings read or as positions, which matches the meeting list, topic pages, policy and the `/outcomes` action step.
The two endpoints still read the same fragments (#1705), so their figures still agree. Tests updated and added; the
doc records the rule. The issue's warehouse counts are still open, so the PR says `Refs #1717`.

## Scope of Change

- Files changed: 5 (+33 / -6)
- Areas touched: api, tests, web_docs
- Commits: 1714090 fix(api): keyword false hits are not meetings read or positions
- Range reviewed: `bea129f..1714090`

## CI Status

| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types / PR conventions | running at review time; merge waits for green |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. The test rows are fixtures inside tests; the doc gives no new figures.
- Personal data: clean.
- Destructive data changes: clean (read-only SQL).

## Strengths

- One fragment, imported by `/outcomes` from caption-facts, so the two can't drift apart again.
- Applied at every scope (national, state, city) and for both lean tables.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `build_v4_lean_sql` (proposition readings, #2016) reads `v4_stance`, not the lean mart, so the flag doesn't reach
  it. That's correct today (v4 has its own reading), but if the v4 stance ever reads the lean mart, it should take
  `LEAN_COUNTED_SQL` too.
- The DC `/outcomes` action step also drops `dc_outcome = 'no_data_center_item'`; caption-facts doesn't. The shared rule
  is the flag only. Both describe the same false hit in most rows; the warehouse count on #1717 will show whether any
  rows have one without the other.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/1717-…`, `Refs #1717` (warehouse counts remain) |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | |
| dbt for transformations | ✅ | serving filter only, no transformation |
| Telemetry and logging | ✅ | no new routes |
| Docs | ✅ | `story-captions.md` |
| Tests | ✅ | new `test_lean_sql_leaves_keyword_false_hits_out`; the #1705 test now pins the shared fragment |

## Test Coverage

Run locally on Python 3.11: `pytest tests -k "topic or data_center or caption"` gave 715 passed and 31 skipped.
`ruff check` on the changed files: 3 findings, all also present on `main`. Not run: the warehouse count of flagged
rows (needs the local machine).

## Verdict

**approve-with-nits.** Merge when the required checks are green.
