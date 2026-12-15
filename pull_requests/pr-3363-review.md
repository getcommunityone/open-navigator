---
pr: 3363
branch: fix/1242-china-grove-attribution
title: "fix(youtube): China Grove council recordings filed under Floresville, TX move to China Grove (#1242)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: coordinator (three-row seed change, traced by hand)
verdict: approve
---

# PR Review: fix(youtube): China Grove council recordings filed under Floresville, TX move to China Grove (#1242)

## Summary
The PR adds three per-video rows to `youtube_channel_attribution_override`. They move the 2014 "China Grove City
Council" recordings, posted by a Wilson County channel that films several nearby governments, from Floresville to
China Grove, TX. The issue's other case, Highland Park, NJ, was already fixed by the #779 channel override; that was
checked in the local warehouse. The rows were seeded, applied with the repair macro, tested and checked in the served
view. Verdict: approve.

## Scope of Change
- Files changed: 1 (+3 / -0)
- Areas touched: dbt_project (seed)
- Commits: fix(youtube): China Grove council recordings filed under Floresville, TX move to China Grove (#1242)
- Range reviewed: merge base with `origin/main` to the branch head

## CI Status
| Check | Status |
|---|---|
| Required checks | Read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The evidence column quotes the real video titles.
- Personal data / privacy: clean. The rows name a public body only.
- Destructive data changes: clean. Seed rows only. The repair run-operation only updates geo columns: 34 rows in
  `bronze_event_youtube` and 1 in `event_documents`. The bronze rows are these 3 videos and 16 re-applied #484 rows;
  the other 15 are counted on geo columns besides `jurisdiction_id` (type, city).

## Strengths
- Per-video rows, not a channel-wide change, so the channel's Floresville and La Vernia rows (#777) are untouched.
- `china_grove_4814716` exists in `int_jurisdictions`: the relationships test passes.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The same channel's two "Connally Memorial Medical Center board meeting" parts (`JnlUflH44lc`, `z5ENiszjDjU`) are
  filed under the City of Floresville. That board is a hospital district, a separate government body. This is a
  low-impact nit, left for a later attribution sweep.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/1242-…`, `Closes #1242`, the issue has its four parts |
| Conventional Commits | Yes | Co-author trailer |
| No fabricated data | Yes | |
| New Python in `packages/` | n/a | |
| dbt for transformations | Yes | The fix is a seed applied by the existing models and macro |
| Naming / Keys / Calendar years | n/a | No new columns |
| Docs | n/a | No behaviour or contract change; the seed's own description covers how to apply it |
| Tests | Yes | Seed relationships/not_null tests and `assert_youtube_attribution_override_applied` pass (24/24) |
| Shared libraries | n/a | |

## Test Coverage
`dbt seed`, `dbt run --select int_youtube__attribution_override`, the repair (dry run, then applied) and
`dbt test` on the seed, the model and the singular test all ran locally: 24 of 24 pass.
`gold.event_youtube_with_jurisdiction` returns `china_grove_4814716 | TX` for all three videos.

## Verdict
approve.
