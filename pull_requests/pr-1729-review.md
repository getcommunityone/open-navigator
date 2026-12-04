---
pr: 1729
branch: fix/1700-site-square-opens-record
title: "fix(stories): a site's square opens its record in the page, and a link out says where it goes"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 260056d804f4728167c19ef64d48a051f34a907e
verdict: approve
---

# PR Review: fix(stories): a site's square opens its record in the page, and a link out says where it goes

## Summary

Automated review (#648) for PR #1729 on `fix/1700-site-square-opens-record`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/site-squares.check.mjs`
- `web_app/src/components/stance/ChartPanel.tsx`
- `web_app/src/components/stance/FitDisplay.test.tsx`
- `web_app/src/components/stance/FitDisplay.tsx`
- `web_app/src/components/stance/RecordOverlay.css`
- `web_app/src/components/stance/RecordOverlay.test.tsx`
- `web_app/src/components/stance/RecordOverlay.tsx`
- `web_app/src/components/stance/SitesTimelinePanel.css`
- `web_app/src/components/stance/SitesTimelinePanel.tsx`
- `web_app/src/components/stance/SourceLine.test.tsx`
- `web_app/src/components/stance/SourceLine.tsx`
- `web_app/src/components/stance/UnitMatrixChart.test.tsx`
- `web_app/src/components/stance/UnitMatrixChart.tsx`
- `web_app/src/utils/siteTimeline.test.ts`
- `web_app/src/utils/siteTimeline.ts`
- `web_app/src/utils/stanceGame.test.ts`
- `web_app/src/utils/stanceGame.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `260056d804f4`.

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
