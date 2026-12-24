---
pr: 5226
branch: feat/4366-quoted-name-moment
title: "feat(search): open a quoted name's result where the name is said"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 7d7e8bc54ff3f56e6c944940c9e7ee64f4360c82
verdict: approve
---

# PR Review: feat(search): open a quoted name's result where the name is said

## Summary

Automated review (#648) for PR #5226 on `feat/4366-quoted-name-moment`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search_postgres.py`
- `tests/test_search_quoted_name_moment_4366.py`
- `web_app/src/components/search/NothingFound.test.tsx`
- `web_app/src/components/search/NothingFound.tsx`
- `web_docs/docs/development/businesses-search.md`

## CI Status

See the PR checks on `7d7e8bc54ff3`.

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
