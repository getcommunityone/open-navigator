---
pr: 4065
branch: fix/4049-read-meeting-places
title: "fix(dbt): place two read meetings right and keep the placement check readable"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 1)
verdict: approve-with-nits
---

# PR Review: fix(dbt): place two read meetings right and keep the placement check readable

## Summary
Two per-video attribution overrides (Phenix City; Seward, NE un-filed from Alaska) and a fix to the placement check, so
it never returns a null `problem` and doesn't flag deliberately unattributed videos (TVA). The SQL is small and was
read line by line; `dbt parse` couldn't run in the sandbox (dbt hub blocked). Held for the owner's dbt rebuild, which
also verifies the result. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 2 (+16 / -3)
- Areas touched: dbt_project
- Commits: 324b9ec fix(dbt): place two read meetings right and keep the placement check readable
- Range reviewed: `a598a82..324b9ec`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on GitHub; dbt isn't built in CI |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. The seed rows hold public meeting video ids and government ids.

## Strengths
- Uses the existing override mechanism, so a re-crawl can't bring the wrong placement back.
- The null-problem cause is traced to the third leg (null `r.jurisdiction_id` under `||`).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The `unplaced_on_purpose` exclusion also hides `sbXVlgdY628` if step 3 fails to place it; the PR body gives the
  query to look at it directly after the rebuild.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/4049-…`, `Refs #4049` |
| Conventional Commits | Yes | |
| dbt for transformations | Yes | |
| dbt changes held | Yes | `hold: dbt rebuild` |
| Tests | Partly | the data test is the check; it runs on the rebuild |

## Test Coverage
`dbt parse` not run (no dbt hub access). Seed checked for duplicate per-video ids (none).

## Verdict
approve-with-nits; merge only after the owner's dbt rebuild (hold label).
