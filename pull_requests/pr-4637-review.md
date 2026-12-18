---
pr: 4637
branch: fix/4634-meeting-relevance-sort
title: "fix(search): order Meetings by relevance when a query is given (#4634)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: ff4ac9db33c956b73e53629b0a89627152e1ad27
verdict: approve
---

# PR Review: fix(search): order Meetings by relevance when a query is given (#4634)

## Summary

Automated review (#648) for PR #4637 on `fix/4634-meeting-relevance-sort`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search_postgres.py`
- `tests/test_api_search_meeting_relevance_4634.py`
- `web_docs/docs/guides/unified-search.md`

## CI Status

See the PR checks on `ff4ac9db33c9`.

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
