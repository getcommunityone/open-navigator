---
pr: 3694
branch: fix/1177-map-keys-skip
title: "fix(a11y): keep a keyboard map place when the pointer leaves"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 124ccc47415d6a2a9eeaeca9b824a1fb371dea9a
verdict: approve
---

# PR Review: fix(a11y): keep a keyboard map place when the pointer leaves

## Summary

Automated review (#648) for PR #3694 on `fix/1177-map-keys-skip`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/hooks/useMapKeyboard.test.tsx`
- `web_app/src/hooks/useMapKeyboard.tsx`
- `web_app/src/pages/Home.tsx`
- `web_app/src/pages/NotFound.tsx`
- `web_docs/docs/development/accessibility.md`

## CI Status

See the PR checks on `124ccc47415d`.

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
