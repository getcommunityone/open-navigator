---
pr: 3450
branch: fix/3271-search-meeting-once-per-key
title: "fix(api): search lists a meeting once, not once per copy (meeting_key)"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: 56ca46e04e972d037722d395aa4ab5619f5503f5
verdict: approve
---

# PR Review: fix(api): search lists a meeting once, not once per copy (meeting_key)

## Summary

Automated review (#648) for PR #3450 on `fix/3271-search-meeting-once-per-key`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `tests/db/test_search_meeting_once_per_key_3271.py`
- `web_docs/docs/development/trend-measures.md`
- `web_docs/docs/guides/unified-search.md`

## CI Status

See the PR checks on `56ca46e04e97`.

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
