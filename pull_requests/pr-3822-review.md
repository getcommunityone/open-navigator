---
pr: 3822
branch: fix/2672-topic-upcoming-all-topics
title: "fix(topics): a built curated topic with nothing upcoming reads as 0, not untracked"
author: claude (cloud worker 9)
reviewed_at: 2026-12-15
reviewer: api-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(topics): a built curated topic with nothing upcoming reads as 0, not untracked

## Summary
"Not tracked for this topic yet" showed for curated topics that `topic_upcoming` builds but that have nothing upcoming
today, because three places took coverage to mean "has a row". This PR changes `/upcoming`'s `available`, the live
`_COVER_UPCOMING_SQL` and the mart's `covered` row, so a curated topic counts as covered once the table is built. It
also adds a dbt test that every curated topic has a usable keyword. The reviewer's two should-fix items are fixed in
the third commit. The `topic_outcome_count` change puts the PR on hold for a dbt rebuild.

## Scope of Change
- Areas touched: api, tests, dbt_project (one mart, one singular test), web_docs
- Commits:
- dd97da2 fix(topics): read built_at from one row and cover nothing when the build is empty (#2672)
- 97f37b3 fix(topics): a built curated topic with nothing upcoming reads as 0, not untracked (#2672)
- Range reviewed: `a40d677..dd97da2`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. The only number the change produces is a true 0 of a built table. `available` still needs a real `built_at`, and an unknown topic stays `available:false`.

## Strengths
- The mart path, the live path and the cached path agree. The web app treats only `available === false` as "not tracked" (`HomeOutcomesScroller.tsx`).
- The `UNION` dedups, so the `topic_outcome_count_id` PK and unique test hold. The new ids come from `civicsearch_topic`, so the relationships test holds too.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking): fixed
1. `max(built_at)` scanned `topic_upcoming` on every request, because `built_at` has no index. Now `SELECT built_at … LIMIT 1`: one build's rows all carry the same `now()`.
2. The mart claimed coverage for every curated topic even when the build had no rows, unlike the live SQL. Now it does so only when `upcoming_base` has rows.
### 🔵 Nits / suggestions (Minor)
- The new API tests check the SQL text against a mock connection. The SQL itself was run by hand on a scratch Postgres 16 with toy tables, and the PR body has the results.
- The dbt test checks that keywords are usable, not that each topic has rows (having rows isn't required).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `fix/2672-…`, `Closes #2672` |
| Conventional Commits | Pass | |
| No fabricated data | Pass | |
| Keys | Pass | mart PK and FK unchanged and still unique |
| Telemetry | Pass | existing spans unchanged |
| Docs | Pass | topic-outcome-count.md |
| Tests | Pass | new API tests and dbt singular test |

## Test Coverage
`pytest` on the topic upcoming, topic outcomes, privacy redaction and response cache tests: all pass (live DB tests skip). `dbt parse`
passes. Not run: `dbt build` on the warehouse.

## Verdict
approve-with-nits. Held for the owner's dbt rebuild (`hold: dbt rebuild`).
