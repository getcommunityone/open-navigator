---
pr: 2203
branch: fix/2174-no-live-fetch-in-tests
title: "fix(tests): no root test fetches a live county website in the default run"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: d7614b764472e84de6bef30966a52ca5695f9ac7
verdict: approve
---

# PR Review: fix(tests): no root test fetches a live county website in the default run

## Summary

Automated review (#648) for PR #2203 on `fix/2174-no-live-fetch-in-tests`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `tests/test_baker_wix_minutes_agendas.py`
- `tests/test_jurisdiction_pilot_county_no_mayor.py`
- `web_docs/docs/development/database-tests.md`

## CI Status

See the PR checks on `d7614b764472`.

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
