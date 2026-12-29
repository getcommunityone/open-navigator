---
pr: 5415
branch: fix/5408-story-county-map
title: "fix(web_app): draw the story's state county map large, whole and with a readable key"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 4d26e1f82b1c04604822ae7487e209eab05ccec6
verdict: approve
---

# PR Review: fix(web_app): draw the story's state county map large, whole and with a readable key

## Summary

Automated review (#648) for PR #5415 on `fix/5408-story-county-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/5408/after-1440.png`
- `pull_requests/assets/5408/after-390-full.png`
- `pull_requests/assets/5408/after-390.png`
- `pull_requests/assets/5408/after-768.png`
- `pull_requests/assets/5408/before-1440.png`
- `pull_requests/assets/5408/before-390.png`
- `pull_requests/assets/5408/before-768.png`
- `web_app/src/components/chart/ChartFrame.tsx`
- `web_app/src/components/home/shapeMeasure.ts`
- `web_app/src/components/stance/StoryCountyMap.legend.test.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/styles/stance.css`
- `web_app/src/utils/coverageCase.ts`

## CI Status

See the PR checks on `4d26e1f82b1c`.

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
