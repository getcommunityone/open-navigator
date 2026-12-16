---
pr: 3995
branch: feat/2482-body-member-seen-mart
title: "feat(dbt): body_member_seen mart from meeting attendance"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: cloud worker 3 (coordinator)
verdict: approve-with-nits
---

# PR Review: feat(dbt): body_member_seen mart from meeting attendance

## Summary
Adds the `bronze_meeting_attendance` source, its staging view and the mart `body_member_seen` (one row per place ×
body × member, first and last seen, meeting count). The review moved the mart out of `public` (the publish list and the
contract) because the issue asks for a hand check on real minutes before anything is served. `dbt parse` and
`dbt compile` pass; the compiled SQL parses in Postgres. Held for the owner's dbt rebuild.

## Scope of Change
- Files changed: 7 (staging source, staging model and schema, mart and schema, design page, this review)
- Areas touched: dbt_project, web_docs
- Range reviewed: `origin/main..feat/2482-body-member-seen-mart`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit; merge held (`hold: dbt rebuild`) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. Names come only from the attendance extractor, which keeps a name only with an official title; the mart stays
in gold until the hand check. No deletes.

## Strengths
- Surrogate PK plus a unique test on the three-column grain, as `body_recent_speaker` does.
- Unmatched or undated meetings are dropped, never guessed.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The `meeting_id` match accepts four id forms. If one attendance meeting is loaded under two forms, `meeting_count`
  counts it twice; the batch loader should pick one form (noted on the issue).
- Two bodies with the same name in one place merge into one row (the grain is by name).

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| dbt for transforms, no dim_/fact_ | ✅ |
| PK and FK constraints | ✅ |
| Privacy (officials only, hand check before serving) | ✅ gold only |
| Docs with the change | ✅ officials-seen-in-meetings.md |

## Test Coverage
Schema tests on staging (not_null, accepted_values, unique key) and the mart (PK, unique grain, relationships).

## Verdict
approve-with-nits (held: `hold: dbt rebuild`)
