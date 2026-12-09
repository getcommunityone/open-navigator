---
pr: 2724
branch: fix/2721-county-map-no-flash
title: "fix(stories): county map keeps its map when the question or compare changes, no flash"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 8c2e02d0664bdc39e410a5ef95c6d9adbfb932f2
verdict: approve
---

# PR Review: fix(stories): county map keeps its map when the question or compare changes, no flash

## Summary

Automated review (#648) for PR #2724 on `fix/2721-county-map-no-flash`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2721/after.png`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/utils/keepSameMap.test.ts`
- `web_app/src/utils/keepSameMap.ts`

## CI Status

See the PR checks on `8c2e02d0664b`.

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
