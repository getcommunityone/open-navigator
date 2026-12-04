---
pr: 1725
branch: fix/1699-site-taps-pick-and-show
title: "fix(stories): a tap on the Over time map picks the site aimed at and shows its record in view"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 49509468db824fc120dddc134699be8387908541
verdict: approve
---

# PR Review: fix(stories): a tap on the Over time map picks the site aimed at and shows its record in view

## Summary

Automated review (#648) for PR #1725 on `fix/1699-site-taps-pick-and-show`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-1725-review.md`
- `web_app/e2e/site-taps.check.mjs`
- `web_app/src/components/stance/SitesTimelinePanel.css`
- `web_app/src/components/stance/SitesTimelinePanel.test.tsx`
- `web_app/src/components/stance/SitesTimelinePanel.tsx`
- `web_app/src/utils/siteTimeline.test.ts`
- `web_app/src/utils/siteTimeline.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `49509468db82`.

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
