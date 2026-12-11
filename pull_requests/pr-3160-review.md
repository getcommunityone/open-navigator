---
pr: 3160
branch: fix/3071-escape-keeps-story
title: "fix(web): Escape with the \u24d8 open closes only the \u24d8, not the story (#3071)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 9442fe710fc2616690b70ef7c08d86cb94ddaca0
verdict: approve
---

# PR Review: fix(web): Escape with the ⓘ open closes only the ⓘ, not the story (#3071)

## Summary

Automated review (#648) for PR #3160 on `fix/3071-escape-keeps-story`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/HowCalculated.tsx`
- `web_app/src/components/stance/StoryClose.test.tsx`
- `web_app/src/components/stance/StoryClose.tsx`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `9442fe710fc2`.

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
