---
pr: 4709
branch: feat/4366-zero-mentions-count
title: "feat(search): report meetings_searched on quoted zero-result queries (#4366)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: a117f32a2e3bdb8d52d11406e1e320cd12167bcc
verdict: approve
---

# PR Review: feat(search): report meetings_searched on quoted zero-result queries (#4366)

## Summary

Automated review (#648) for PR #4709 on `feat/4366-zero-mentions-count`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `tests/test_api_search_meetings_searched_4366.py`
- `web_app/src/components/search/NothingFound.test.tsx`
- `web_app/src/components/search/NothingFound.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_docs/docs/development/businesses-search.md`

## CI Status

See the PR checks on `a117f32a2e3b`.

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
