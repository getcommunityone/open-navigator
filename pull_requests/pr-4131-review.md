---
pr: 4131
branch: fix/4127-archive-audio
title: "fix(audio): download Open Publica meetings from archive.org, not a made-up YouTube link"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: a4b32bb92a61d81274405dddc4379daf40956929
verdict: approve
---

# PR Review: fix(audio): download Open Publica meetings from archive.org, not a made-up YouTube link

## Summary

Automated review (#648) for PR #4131 on `fix/4127-archive-audio`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/openpublica_audio.py`
- `packages/llm/src/llm/gemini/tests/test_openpublica_audio.py`
- `packages/scrapers/src/scrapers/youtube/download_meeting_audio.py`
- `packages/scrapers/tests/test_download_meeting_audio.py`
- `web_docs/docs/development/meeting-audio-source-decision.md`

## CI Status

See the PR checks on `a4b32bb92a61`.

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
