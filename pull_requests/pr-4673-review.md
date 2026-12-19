---
pr: 4673
branch: fix/3064-home-quote-role-display
title: "fix(home): pass speaker_role through when speaker name is absent"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 8d122e7fe86fda50a58a82273445f19d18040f1b
verdict: approve
---

# PR Review: fix(home): pass speaker_role through when speaker name is absent

## Summary

Automated review (#648) for PR #4673 on `fix/3064-home-quote-role-display`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`

## CI Status

See the PR checks on `8d122e7fe86f`.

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
