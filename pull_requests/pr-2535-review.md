---
pr: 2535
branch: fix/2533-drilled-counties-loading
title: "fix(maps): a drilled state shows its counties while their readings load"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: d856ab689b394de39ecdde5e123c990303e45c63
verdict: approve
---

# PR Review: fix(maps): a drilled state shows its counties while their readings load

## Summary

Automated review (#648) for PR #2535 on `fix/2533-drilled-counties-loading`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2533/before.png`
- `pull_requests/assets/2533/failed.png`
- `pull_requests/assets/2533/loaded.png`
- `pull_requests/assets/2533/loading.png`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/shapeMeasure.test.ts`
- `web_app/src/components/home/shapeMeasure.ts`
- `web_docs/docs/guides/data-stories-changes/2026-12-08-2533-drilled-counties-loading.md`

## CI Status

See the PR checks on `d856ab689b39`.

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
