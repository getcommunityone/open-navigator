---
pr: 3464
branch: feat/3463-lookup-recording-link
title: "feat(meeting-lookup): Google names meetings with a recording, and a YouTube link matches that exact video"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: 124b9fa97b6deb9839b7d77617f294a1d0de8fc1
verdict: approve
---

# PR Review: feat(meeting-lookup): Google names meetings with a recording, and a YouTube link matches that exact video

## Summary

Automated review (#648) for PR #3464 on `feat/3463-lookup-recording-link`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/meeting_lookup/assistant.py`
- `packages/ingestion/src/ingestion/meeting_lookup/matcher.py`
- `packages/ingestion/src/ingestion/meeting_lookup/pairs.py`
- `packages/ingestion/src/ingestion/meeting_lookup/store.py`
- `packages/ingestion/tests/test_meeting_lookup.py`
- `web_docs/docs/development/meeting-lookup-paste.md`

## CI Status

See the PR checks on `124b9fa97b6d`.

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
