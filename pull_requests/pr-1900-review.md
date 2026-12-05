---
pr: 1900
branch: fix/863-matrix-share-denominator
title: "fix(web_app): the Matrix map's Pivot Share column uses the Share section's U.S. total"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 5abef5fe924043b179f400f6f5d10689141a26d6
verdict: approve
---

# PR Review: fix(web_app): the Matrix map's Pivot Share column uses the Share section's U.S. total

## Summary

Automated review (#648) for PR #1900 on `fix/863-matrix-share-denominator`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/matrix/PivotSection.tsx`
- `web_app/src/components/matrix/ShareSection.tsx`
- `web_app/src/components/matrix/data.test.ts`
- `web_app/src/components/matrix/data.ts`
- `web_docs/docs/guides/data-explorer-matrix-map.md`

## CI Status

See the PR checks on `5abef5fe9240`.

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
