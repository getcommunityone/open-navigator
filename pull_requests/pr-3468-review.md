---
pr: 3468
branch: feat/3467-lookup-top-10
title: "feat(meeting-lookup): ask Google for the top 10 meetings and re-ask every topic with the recording-link prompt"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: a2e602c60b72f6735a1cb1e4bdb97420adec4937
verdict: approve
---

# PR Review: feat(meeting-lookup): ask Google for the top 10 meetings and re-ask every topic with the recording-link prompt

## Summary

Automated review (#648) for PR #3468 on `feat/3467-lookup-top-10`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/meeting_lookup/pairs.py`
- `packages/ingestion/src/ingestion/meeting_lookup/store.py`
- `packages/ingestion/tests/test_meeting_lookup.py`
- `packages/mcp-server/src/navigator_mcp/meeting_lookup_admin.py`
- `web_docs/docs/development/meeting-lookup-paste.md`

## CI Status

See the PR checks on `a2e602c60b72`.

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
