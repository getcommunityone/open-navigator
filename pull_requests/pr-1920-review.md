---
pr: 1920
branch: feat/1916-coverage-governments
title: "feat(api): coverage lists the governments it counts, and the next-steps screen links each to its meetings"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 9725db9f356303dbe1df4659562ab4dda5a4c2d9
verdict: approve
---

# PR Review: feat(api): coverage lists the governments it counts, and the next-steps screen links each to its meetings

## Summary

Automated review (#648) for PR #1920 on `feat/1916-coverage-governments`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/recorded_coverage.py`
- `tests/test_api_data_center_sites_timeline.py`
- `web_app/src/api/sitesTimeline.ts`
- `web_app/src/components/stance/NextStepsPanel.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/nextSteps.test.ts`
- `web_app/src/utils/nextSteps.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `9725db9f3563`.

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
