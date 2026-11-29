---
pr: 1561
branch: fix/1553-batch-error-drilldown
title: "fix(batch): break analysis and report failures down by reason"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: coordinator
verdict: approve
---

# PR Review: fix(batch): break analysis and report failures down by reason

## Summary

The failure-reason breakdown, and the rows behind each reason, now work for every Batch Job Status stage. Each stage reads its own error column from the existing allow-list (`STAGE_ERROR_COLUMN`), so no request text reaches SQL. Analysis and report stages come back as one non-retryable group per stage. The retry endpoint stays caption-only and returns 422 for analysis stages, so the page can't start a billed re-run. The tests cover every new path. Approve.

## Scope of Change

- Files changed: 7 (+191 / −22): api, tests, web_app, web_docs.

## CI Status

| Check | Status |
|---|---|
| Required checks | pending at review time (local pytest and tsc pass) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** clean. Every count comes from `bronze.bronze_event_youtube` error columns, and an empty scope returns `groups: []`.
- **Personal data:** clean. Video ids, titles and jurisdictions are public records.
- **Destructive changes:** clean. Read-only queries. Retry is unchanged and still caption-only.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. `failure_reasons.py` keeps its `_WHERE` and `_NORM_SQL` constants for the retry path. They now duplicate `_where_for("transcript_file_error")` and `_norm_sql_for(...)`. The retry path could call the helpers directly in a later cleanup.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1553 has all four parts |
| Conventional Commits | ✅ | Squash title is conventional (one interim "wip" commit is squashed away) |
| No fabricated data | ✅ | |
| Docs | ✅ | `batch-failure-reasons.md` |
| Tests | ✅ | `tests/test_failure_reasons_1553.py` (9 tests) |
| Paid compute | ✅ | Analysis retry refused at the API |

## Verdict

**approve.** Merge when the required checks are green.
