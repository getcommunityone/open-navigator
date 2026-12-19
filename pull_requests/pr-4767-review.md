---
pr: 4767
branch: fix/4765-editions-missing-cols
title: "fix(editions): avoid 404 when weekly_edition_item lacks start_time/location (#4765)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: b403b723000260dc2aaa8ed1e5df686b893e9909
verdict: approve
---

# PR Review: fix(editions): avoid 404 when weekly_edition_item lacks start_time/location (#4765)

## Summary

Automated review (#648) for PR #4767 on `fix/4765-editions-missing-cols`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/editions.py`
- `tests/test_api_editions_legacy_cols_4765.py`

## CI Status

See the PR checks on `b403b7230002`.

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
