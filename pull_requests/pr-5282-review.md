---
pr: 5282
branch: fix/5280-meeting-breakdown
title: "fix(meetings): show the discussion breakdown per meeting, not per town"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: a6f0dc0425056d8c968d51dbb2730513fa1993a4
verdict: approve
---

# PR Review: fix(meetings): show the discussion breakdown per meeting, not per town

## Summary

Automated review (#648) for PR #5282 on `fix/5280-meeting-breakdown`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-5282-review.md`
- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/components/meeting/DiscussionBreakdown.test.tsx`
- `web_app/src/components/meeting/DiscussionBreakdown.tsx`
- `web_app/src/components/place/DiscussionBreakdown.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/utils/neutralLine.test.ts`
- `web_docs/docs/development/design-system-decisions.md`

## CI Status

See the PR checks on `a6f0dc042505`.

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
