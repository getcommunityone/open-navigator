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

## Coordinator review

- The call is the same one `/api/news` makes: `ensure_place_names(conn, [state, *row states])` runs inside the same connection block before the gate. The gate reads the cached names through `place_names_for`, so search can never pass more than the news route does.
- Privacy holds: "Jackson Smith speaks at council" is still withheld in search, and a test checks it.
- The search test fake now answers the jurisdictions query with no rows, the same as the news fake. 52 tests pass.

Verdict: approve.
