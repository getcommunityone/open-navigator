---
pr: 4795
branch: fix/4790-search-disputed-periods
title: "fix(search): hide Disputed badge on unanimous/no-vote cards and collapse double periods (#4790)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 41ec0821945c3c29256617090a7c113497ae7a13
verdict: approve
---

# PR Review: fix(search): hide Disputed badge on unanimous/no-vote cards and collapse double periods (#4790)

## Summary

Automated review (#648) for PR #4795 on `fix/4790-search-disputed-periods`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-4795-review.md`
- `web_app/src/lib/highlight.test.ts`
- `web_app/src/lib/highlight.tsx`
- `web_app/src/pages/UnifiedSearch.disputed.test.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/utils/disputed.ts`

## CI Status

See the PR checks on `41ec0821945c`.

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
