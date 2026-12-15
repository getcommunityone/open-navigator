---
pr: 3437
branch: fix/3436-lookup-non-meeting-titles
title: "fix(ingestion): meeting lookup no longer matches promos, press briefings and recaps"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: be1b354d1fd413f8498e8ebca8719041f39a7920
verdict: approve
---

# PR Review: fix(ingestion): meeting lookup no longer matches promos, press briefings and recaps

## Summary

Automated review (#648) for PR #3437 on `fix/3436-lookup-non-meeting-titles`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/meeting_lookup/matcher.py`
- `packages/ingestion/tests/test_meeting_lookup.py`
- `web_docs/docs/development/meeting-lookup-paste.md`

## CI Status

See the PR checks on `be1b354d1fd4`.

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
