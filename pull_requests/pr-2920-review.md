---
pr: 2920
branch: fix/2913-caps-speaker-label
title: "fix(web): caption quotes with a speaker label no longer show in all caps"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 132fabcd68e8aea9317cc2f13d8d6760ced92319
verdict: approve
---

# PR Review: fix(web): caption quotes with a speaker label no longer show in all caps

## Summary

Automated review (#648) for PR #2920 on `fix/2913-caps-speaker-label`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/MeetingVideoContext.tsx`
- `web_app/src/lib/readableCase.test.ts`
- `web_app/src/lib/readableCase.ts`

## CI Status

See the PR checks on `132fabcd68e8`.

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
