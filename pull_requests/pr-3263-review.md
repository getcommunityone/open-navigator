---
pr: 3263
branch: fix/3258-search-news-place-names
title: "fix(search): load place names for the news leg's name gate (#3258)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 029a59ee48a379f0b3ad36bdcc58fde70ce362e2
verdict: approve
---

# PR Review: fix(search): load place names for the news leg's name gate (#3258)

## Summary

Automated review (#648) for PR #3263 on `fix/3258-search-news-place-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search_postgres.py`
- `tests/test_api_search_news.py`

## CI Status

See the PR checks on `029a59ee48a3`.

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
