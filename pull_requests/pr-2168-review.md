---
pr: 2168
issue: 1246
branch: fix/1246-positions-quotes-real-meetings
title: "fix(api): the home map's speaker quotes come only from real public meetings"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator (Claude Opus 5.5); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(api): the home map's speaker quotes come only from real public meetings

## Summary

The positions endpoint's quotes (counted public comments and the caption-shape fallback) now skip recordings Jev read
as not a public meeting, the same gate the map passages have used since #1230. Unscreened recordings are kept, and a
serving copy without `meeting_video_kind` falls back to the old query. A db test runs both queries on Postgres. Nothing
blocks; the effect on real data was not counted.

## Scope of Change

- Files changed: 4 (+188 / -10), plus this review file
- Areas touched: api, tests, web_docs
- Range reviewed: merge base with `main` (61324da)..the code commit

## CI Status

Queued when this was written. Local: full suite 4611 passed, 93 skipped (main 4604 / 93); ruff finding counts equal
`main`'s on the changed files, new test clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets, fabricated data, destructive changes: clean.
- Personal data: the change removes quotes; it adds none. Speaker names are untouched.

## Strengths

- One rule, stated once (`VIDEO_KIND_JOIN`, `VIDEO_KIND_GATE`), applied to both quote sources the home map reads.
- `IS NOT FALSE` keeps unscreened recordings, so no state loses its card for being unscreened; the db test covers it.
- The fallback only catches errors naming `meeting_video_kind`/`is_public_meeting`; other missing relations still go
  to the existing "unavailable" path.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **Not measured on the warehouse.** How many quotes per state disappear is unknown; a state whose only quotes came
   from briefings will show none (the honest result).

### 🔵 Nits / suggestions (Minor)

1. Totals (`data_center_meeting_position` counts) are not gated; the issue asks only for the quotes. Counts follow the
   dbt rule.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #1246`; branch named for it |
| Conventional Commits | Yes | `fix(api): ...` with the co-author trailer |
| Telemetry | Yes | Inside the existing span; fallback logs a warning |
| Tests | Yes | db test failed before the fix; offline fallback and SQL tests |
| Docs | Yes | `guides/data-stories.md` |

## Verdict

approve-with-nits. Nothing must change first.
