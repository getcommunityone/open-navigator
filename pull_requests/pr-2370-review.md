---
pr: 2370
branch: fix/2337-place-resets-map-drill
title: "fix(home): any place or level change resets the map's own drill (map_state)"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: bda4e5567bfb0489eefe333c43b329a58a90d6b1
verdict: approve
---

# PR Review: fix(home): any place or level change resets the map's own drill (map_state)

## Summary

Automated review (#648) for PR #2370 on `fix/2337-place-resets-map-drill`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/pages/DataStories.tsx`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/utils/headerPlace.ts`
- `web_app/src/utils/placeResetsMapDrill.test.ts`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `bda4e5567bfb`.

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
