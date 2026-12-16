---
pr: 3846
branch: feat/2356-jobs-near-a-place
title: "feat(api): job help near a place from the American Job Centers"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-15
reviewer: cloud worker 3 (self-review against .claude/review-rubric.md)
verdict: approve-with-nits
---

# PR Review: job help near a place (#2356)

## Summary
New `GET /api/jobs` reads `public.job_resource` (American Job Centers) near a place's centroid or in a state. Every row has its source and date, and an empty list says why. It follows the existing job-resource and homeless-resource route patterns (asyncpg pool, OpenTelemetry span, `available: false` for an unpublished relation). Reads only the `public` schema. Approve with nits.

## Scope of Change
- `api/routes/jobs_near.py` (new), registered in `api/main.py` and `api/app.py`.
- `tests/test_api_jobs_near_2356.py` (new, 9 tests).
- Docs: `data-sources/job-resources.md`, `development/help-agent-design.md`.

## CI Status
Checked on the head commit before merge; see the PR's Checks tab.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. Rows come only from `job_resource`; empty results return `[]` with a plain reason. The test fixtures stay in tests.
- Personal data: none. Center-level public fields only (no CareerOneStop representative data), the same fields `/job-resources/points` serves.
- Destructive changes: none (read-only SQL, parameterised).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The place search has no `total` beyond the limit (it counts the rows returned). Fine for "nearest N"; add a window count if a UI ever pages it.
- The bounding box narrows latitude only (as `homeless_resources` does). At 50 miles on about 2,000 rows that is cheap.
- `_address` is imported from `job_resources` as a private helper; promote it if a third route needs it.
