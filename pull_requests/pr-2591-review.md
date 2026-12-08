---
pr: 2591
branch: fix/2589-quote-caps
title: "fix(web): show all-caps quotes in sentence case"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: bb151fdc837c2cab85ca8f3d4490aca0db9b031e
verdict: approve
---

# PR Review: fix(web): show all-caps quotes in sentence case

## Summary

Automated review (#648) for PR #2591 on `fix/2589-quote-caps`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/lib/highlight.tsx`
- `web_app/src/lib/readableCase.test.ts`
- `web_app/src/lib/readableCase.ts`
- `web_app/src/pages/DataCenters.tsx`
- `web_app/src/pages/MeetingCompare.tsx`
- `web_app/src/pages/OrganizationPage.tsx`

## CI Status

See the PR checks on `bb151fdc837c`.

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
