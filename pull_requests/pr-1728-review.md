---
pr: 1728
branch: fix/1727-webkit-squares-overlap
title: "fix(stories): the square charts draw one square per place in Safari's engine on a phone"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: d7048314d6217c1d7a5f6cbb5a548aa7fbf8dfb5
verdict: approve
---

# PR Review: fix(stories): the square charts draw one square per place in Safari's engine on a phone

## Summary

Automated review (#648) for PR #1728 on `fix/1727-webkit-squares-overlap`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/matrix-squares.check.mjs`
- `web_app/src/components/stance/UnitMatrixChart.placement.test.tsx`
- `web_app/src/components/stance/UnitMatrixChart.tsx`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `d7048314d621`.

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
