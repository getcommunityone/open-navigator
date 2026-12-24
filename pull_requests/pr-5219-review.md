---
pr: 5219
branch: fix/5216-discover-bar-searched
title: "fix(batch-jobs): Discover bar counts places searched, so a finished filter reads 100% (#5216)"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: fix(batch-jobs): Discover bar counts places searched, so a finished filter reads 100% (#5216)

## Summary

On the admin batch jobs page, the Discover bar counted only places with a video or channel. So the 318 cities of 100,000+
read 290 / 318 all night after every one of them was searched, and the owner read the job as stuck.
- The bar and headline now count places searched, which reads 318 / 318.
- The row says when every place in the Filter is searched.
- The header's "last activity" follows the running Discover log, as the stage row already did.
- The per-state table uses the same count.

The reviewer found three should-fix items, all fixed in a652bfb5d. Nothing blocks merging. Verdict: approve.

## Scope of Change

- Files changed: 4, plus this review: `discoverSplit.ts` and its test, `BatchJobStatusPage.tsx`, `batch-jobs-discover.md`.
- Areas touched: web_app (admin page), web_docs.
- Commits:
  - 02109a0a2 fix(batch-jobs): Discover bar counts places searched, so a finished filter reads 100% (#5216)
  - 4e54ff948 docs(pr-5219): auto-write rubric review [skip review]
  - a652bfb5d fix(batch-jobs): label the found-only counts and drop the unproven "other places" line (#5216)
- Range reviewed: `2b47d8720..a652bfb5d`

## CI Status

| Check | Status |
|---|---|
| Required checks | Pending at the time of writing. The merge waits for them. |

## Scans (secrets, fabricated data, personal data, destructive data changes)

Clean. The page shows only API counts, and no figure is made up. It touches no personal data and deletes nothing.

## Strengths

- `discoverSearched` falls back to `done` for a report saved before the #4228 split.
- `discoverAllSearched` is never true for an empty row or a saved report.
- `_discover_row` clamps the split so it adds up to `failed`, so the bar can't pass 100%.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

All three fixed in a652bfb5d:
- The Discover subtitle still said the row counts a place once we hold a video or channel. It now says the bar counts places searched.
- The per-type counts under the bar, and in the per-state table, still count places with a video or channel. Under the new bar they read as if they disagreed (#5103). They now say "With a video or channel".
- "The run is working on other places" isn't always true: a run launched with this Filter passes `--cohort` and stays on it. The line now says only "Every place in this filter is searched." The issue has a dated note recording the change.

### 🔵 Nits / suggestions (Minor)

- The page has no Filter for the running job's own scope, which is cities, counties and towns of 10,000+ (`--min-population 10000`). "All states" counts school districts, special districts and places under 10,000 that this run never searches.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #5216, branch `fix/5216-...`, `Closes #5216`, Jira SCRUM-3038 under OPS-2.1 |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| Docs | Yes | `batch-jobs-discover.md` |
| Tests | Yes | New `discoverSearched` and `discoverAllSearched` cases. They fail without the change, because the functions didn't exist. |
| Our numbers always match (#5103) | Yes | The stage row and the per-state table use the same searched count, and the found-only counts are labelled |
| Admin pages here | Yes | A pipeline page on the `open_navigator` warehouse, which AGENTS.md lets stay in this repo |

## Test Coverage

- `src/lib/discoverSplit.test.ts`: 7 passed.
- `src/components/loading/loadingKit.guard.test.ts`: 2 passed.
- `npx tsc --noEmit`: clean after each commit.

## Verdict

**approve.** Merge once the required checks pass.
