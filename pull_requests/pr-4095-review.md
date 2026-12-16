---
pr: 4095
branch: fix/4084-story-width-freeze
title: "fix(web_app): stop a story resize from retriggering the More below check"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 33d4c5390c9116be6501def5841f7935ea4888e5
verdict: approve
---

# PR Review: fix(web_app): stop a story resize from retriggering the More below check

## Summary

Automated review (#648) for PR #4095 on `fix/4084-story-width-freeze`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/columnMoreBelow.test.ts`
- `web_app/src/components/stance/useColumnFit.ts`
- `web_docs/docs/development/topic-story-screens.md`

## CI Status

See the PR checks on `33d4c5390c91`.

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
