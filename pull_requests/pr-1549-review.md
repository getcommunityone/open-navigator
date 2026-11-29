---
pr: 1549
branch: fix/1548-county-comment-colors
title: "fix(data-centers): show county comment cues and official readings"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: github-actions
head_sha: 3ef0f4cf6f35266cf8cdfef2c1c9bcf27acbfbc7
verdict: approve
---

# PR Review: fix(data-centers): show county comment cues and official readings

## Summary

Automated review (#648) for PR #1549 on `fix/1548-county-comment-colors`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/tests/test_positions_caption_shape.py`
- `pull_requests/pr-1549-review.md`
- `tests/test_api_data_center_meeting_mentions.py`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/data-center-comment-level.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `3ef0f4cf6f35`.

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
