---
pr: 5327
branch: fix/5293-civicclerk-cancelled-meetings
title: "fix(events): carry CivicClerk cancellations and exclude them from marts"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 5107fffbc76448b540baf1dfe50ee1540cf3f6a9
verdict: approve
---

# PR Review: fix(events): carry CivicClerk cancellations and exclude them from marts

## Summary

Automated review (#648) for PR #5327 on `fix/5293-civicclerk-cancelled-meetings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/place_platform_meeting.sql`
- `dbt_project/models/marts/upcoming_meeting.sql`
- `dbt_project/models/staging/stg_bronze_platform_meeting.sql`
- `packages/scrapers/src/scrapers/platforms/public_portals.py`
- `packages/scrapers/tests/test_civicclerk_cancelled_5293.py`
- `web_docs/docs/development/upcoming-meetings.md`

## CI Status

See the PR checks on `5107fffbc764`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
