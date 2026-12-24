---
pr: 5224
branch: fix/4366-quoted-name-never-corrected
title: "fix(search): match a quoted name exactly, quickly, and never correct its spelling"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 22f8739d009093adb73fe0ee2cde00bc3c59941f
verdict: approve
---

# PR Review: fix(search): match a quoted name exactly, quickly, and never correct its spelling

## Summary

Automated review (#648) for PR #5224 on `fix/4366-quoted-name-never-corrected`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `tests/db/test_search_rows_4140.py`
- `tests/test_api_search_meetings_whole_word_4638.py`
- `tests/test_api_search_spelling_4141.py`
- `web_docs/docs/development/businesses-search.md`

## CI Status

See the PR checks on `22f8739d0090`.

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
