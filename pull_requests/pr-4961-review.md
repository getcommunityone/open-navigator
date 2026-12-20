---
pr: 4961
branch: fix/4960-publish-meeting-participation
title: "fix(dbt): publish public.meeting_participation view and include in Neon sync (#4960)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 0a5451c8acbf7098d76be6a920a7bbe455cdf582
verdict: approve
---

# PR Review: fix(dbt): publish public.meeting_participation view and include in Neon sync (#4960)

## Summary

Automated review (#648) for PR #4961 on `fix/4960-publish-meeting-participation`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_participation.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `pull_requests/pr-4961-review.md`

## CI Status

See the PR checks on `0a5451c8acbf`.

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
