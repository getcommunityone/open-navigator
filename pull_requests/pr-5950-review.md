---
pr: 5950
branch: feat/5949-reel-discussion-end
title: "feat(reels): the clips say when the discussion ends, so they can play on (#5949)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: c3a9af2d7ad91093ad07c148be39b0a82c469b5c
verdict: approve
---

# PR Review: feat(reels): the clips say when the discussion ends, so they can play on (#5949)

## Summary

Automated review (#648) for PR #5950 on `feat/5949-reel-discussion-end`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reels.py`
- `dbt_project/contracts/decision_clip.odcs.yaml`
- `dbt_project/contracts/reel.odcs.yaml`
- `dbt_project/models/marts/_schema_decision_clip.yml`
- `dbt_project/models/marts/_schema_reel.yml`
- `dbt_project/models/marts/decision_clip.sql`
- `dbt_project/models/marts/reel.sql`
- `dbt_project/tests/assert_decision_clip_is_safe_to_play_5432.sql`
- `tests/test_api_reels_5432.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `c3a9af2d7ad9`.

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
