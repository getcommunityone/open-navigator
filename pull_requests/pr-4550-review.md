---
pr: 4550
branch: feat/4366-quoted-name-search
title: "feat(search): a name in double quotes matches as a phrase (#4366)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 27b6ce7793c2685ba14f20bfd861fb0d7069cf11
verdict: approve
---

# PR Review: feat(search): a name in double quotes matches as a phrase (#4366)

## Summary

Automated review (#648) for PR #4550 on `feat/4366-quoted-name-search`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `tests/test_api_search_phrase_4366.py`
- `web_docs/docs/development/businesses-search.md`

## CI Status

See the PR checks on `27b6ce7793c2`.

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
