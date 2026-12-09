---
pr: 2791
branch: fix/2784-locations-drill-cache
title: "fix(home): data center locations survive a drill into a state and back"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 8ce10466ffae09b525d4ff6db5c7fd014d5d5810
verdict: approve
---

# PR Review: fix(home): data center locations survive a drill into a state and back

## Summary

Automated review (#648) for PR #2791 on `fix/2784-locations-drill-cache`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2784/after-click-texas.png`
- `pull_requests/assets/2784/after-national.png`
- `pull_requests/assets/2784/before-click-texas.png`
- `web_app/e2e/locations-drill.check.mjs`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/sitePointsQuery.test.ts`
- `web_app/src/components/stance/sitePointsQuery.ts`
- `web_docs/docs/guides/data-stories-changes/2026-12-09-2784-locations-drill-cache.md`

## CI Status

See the PR checks on `8ce10466ffae`.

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
