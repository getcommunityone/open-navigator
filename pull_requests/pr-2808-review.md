---
pr: 2808
branch: fix/2806-lookup-summary-timeout
title: "fix(api): website lookup summary no longer waits for a batch repack"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 0fd9ad8f6e07f6ee12e10dcf5a719fee0f21b626
verdict: approve
---

# PR Review: fix(api): website lookup summary no longer waits for a batch repack

## Summary

Automated review (#648) for PR #2808 on `fix/2806-lookup-summary-timeout`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/website_lookup.py`
- `packages/ingestion/src/ingestion/website_lookup/store.py`
- `packages/ingestion/tests/test_website_lookup.py`
- `tests/test_api_website_lookup.py`

## CI Status

See the PR checks on `0fd9ad8f6e07`.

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
