---
pr: 2241
branch: fix/2240-place-possessive-caret
title: "fix(stories): the place control's caret follows a possessive title (America\u2019s \u25be meetings)"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 41ea892d9d9a2a4abcad72a549cb838d1a8a0871
verdict: approve
---

# PR Review: fix(stories): the place control's caret follows a possessive title (America’s ▾ meetings)

## Summary

Automated review (#648) for PR #2241 on `fix/2240-place-possessive-caret`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/captionPlace.possessive.test.ts`
- `web_app/src/utils/captionPlace.ts`

## CI Status

See the PR checks on `41ea892d9d9a`.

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
