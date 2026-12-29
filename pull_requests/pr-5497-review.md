---
pr: 5497
branch: fix/5496-back-returns-to-place
title: "fix(web_app): Back returns the reader to where they were on a page (#5496)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 5989b8b37d16e4929402a277701b18dc35d2a28e
verdict: approve
---

# PR Review: fix(web_app): Back returns the reader to where they were on a page (#5496)

## Summary

Automated review (#648) for PR #5497 on `fix/5496-back-returns-to-place`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/App.tsx`
- `web_app/src/components/ScrollToTop.tsx`
- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/components/search/SearchSection.test.tsx`
- `web_app/src/components/search/SearchSection.tsx`
- `web_app/src/hooks/useEntryState.test.tsx`
- `web_app/src/hooks/useEntryState.ts`
- `web_app/src/utils/scrollMemory.test.ts`
- `web_app/src/utils/scrollMemory.ts`
- `web_app/src/utils/searchSection.ts`
- `web_docs/docs/guides/data-stories.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `5989b8b37d16`.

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
