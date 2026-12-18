---
pr: 4469
branch: cursor/fix-2005-topic-dating-align-c8ad
title: "fix(dbt): align topic_meeting_lean dating with topic_meeting_year (#2005)"
author: cursor-agent
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve
---

# PR Review: fix(dbt): align topic_meeting_lean dating with topic_meeting_year (#2005)

## Summary

Finishes #2005 for `topic_meeting_lean`: undated/future meetings are excluded so lean
counts cannot exceed dated meeting totals. API lean SQL applies the same filter until
rebuild. Two dbt singular tests pin the place and state inequalities. Verdict: **approve**.
Do not merge without human APPROVE (owner hold).

## Scope of Change

- Files: dbt mart + schema/ODCS, two singular tests, API lean SQL, API test, conventions cherry-pick
- Areas: dbt_project / api / tests
- Range: `origin/main..HEAD`

## CI Status

Pending at review time — watch required checks before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean
- Fabricated data in served path: clean
- Personal data: clean
- Destructive data: clean

## Strengths

- Same dating predicate as `topic_meeting` / `topic_meeting_year` / `topic_place_meeting`.
- API defense-in-depth so state-map is correct before the mart rebuild.
- Asserts match the Done when (`lean_meetings <= meetings`).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Warehouse rebuild of `topic_meeting_lean+` is still required for the mart itself; call out with `hold: dbt rebuild` if that is the team’s label for this class of change.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #2005; `cursor/fix-2005-…-c8ad` |
| Conventional Commits | yes | |
| dbt for transforms | yes | |
| Tests | yes | API + dbt singular asserts |

## Test Coverage

- Local: `test_api_topic_state_map.py` (8), lean-related said/readings (4)
- dbt unit/warehouse not run (no profiles)

## Verdict

**approve** — merge only after human APPROVE and green required CI; schedule mart rebuild after merge.
