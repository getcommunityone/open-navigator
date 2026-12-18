---
pr: 4443
branch: fix/4440-closer-look-neutral
title: "fix(lenses): stop calling routine contracts suspicious, and say what the minutes check shows (#4440)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: d14562db3b0d3f0ca278198244f73341e042fabc
verdict: approve
---

# PR Review: fix(lenses): stop calling routine contracts suspicious, and say what the minutes check shows (#4440)

## Summary

Automated review (#648) for PR #4443 on `fix/4440-closer-look-neutral`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/lenses.py`
- `tests/test_api_lenses_neutral_4440.py`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/components/place/MeetingHighlights.tsx`
- `web_app/src/pages/MeetingCompare.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/utils/lensRule.test.ts`
- `web_app/src/utils/lensRule.ts`
- `web_app/src/utils/plainNames.ts`

## CI Status

See the PR checks on `d14562db3b0d`.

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
