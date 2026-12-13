---
pr: 3448
branch: fix/3442-queue-real-video-length
title: "fix(ingestion): meeting lookup queue takes a video's length from its captions, never null"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: fa343c3627b5888b657b95560721bf3f54a58a4e
verdict: approve
---

# PR Review: fix(ingestion): meeting lookup queue takes a video's length from its captions, never null

## Summary

Automated review (#648) for PR #3448 on `fix/3442-queue-real-video-length`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/meeting_lookup/assistant.py`
- `packages/ingestion/tests/test_meeting_lookup.py`
- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/tests/test_audio_extract_failures_3412.py`
- `web_docs/docs/development/meeting-lookup-paste.md`

## CI Status

See the PR checks on `fa343c3627b5`.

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
