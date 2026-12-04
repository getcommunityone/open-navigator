---
pr: 1740
branch: fix/1731-chart-settles-on-phone
title: "fix(stories): a chart is laid out at its real width from the first paint, and squares slide only on regrouping"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 72da05583611ecc307920d2ae88532217ad7fbef
verdict: approve
---

# PR Review: fix(stories): a chart is laid out at its real width from the first paint, and squares slide only on regrouping

## Summary

Automated review (#648) for PR #1740 on `fix/1731-chart-settles-on-phone`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/matrix-squares.check.mjs`
- `web_app/src/components/stance/UnitMatrixChart.tsx`
- `web_app/src/components/stance/chartSettle.test.ts`
- `web_app/src/components/stance/chartSettle.ts`
- `web_app/src/components/stance/storyCharts.css`
- `web_app/src/components/stance/useChartWidth.ts`
- `web_docs/docs/development/story-vote-direction-and-phone-fit.md`

## CI Status

See the PR checks on `72da05583611`.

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
