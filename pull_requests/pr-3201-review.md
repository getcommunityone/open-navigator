---
pr: 3201
branch: fix/1756-headline-with-chart
title: "fix(stories): a screen's headline and chart come from one subscription (#1756)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 4587f733be8a8bd56e1c4bb201927a8946fd7279
verdict: approve
---

# PR Review: fix(stories): a screen's headline and chart come from one subscription (#1756)

## Summary

Automated review (#648) for PR #3201 on `fix/1756-headline-with-chart`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/ChartPanel.tsx`
- `web_app/src/components/stance/ChartPanelPageData.test.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_docs/docs/development/story-vote-direction-and-phone-fit.md`

## CI Status

See the PR checks on `4587f733be8a`.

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

## Coordinator review (2026-12-11 08:4x CST)

Finished the overnight build after the session ended mid-way. The change is 20 lines of app code: `ChartPanel` draws `pageData` when given and disables its own query, so the headline and the chart read one object and change in one commit. Loading, error and empty states map one to one (`loading`, `error`, data null to undefined, which chartSpec treats as empty), so no state shows invented numbers. The new test fails on the old code (it would show the generic "Chart" label). Measured against production builds of main and this branch in Chromium, Firefox and WebKit: the headline changed after the chart in 7 of 12 runs on main and 0 of 18 here. The remaining iPhone-profile width changes in Firefox and WebKit happen on main too and are filed as #3200.

Coordinator verdict: approve.
