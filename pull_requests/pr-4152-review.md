---
pr: 4152
branch: fix/4149-youtube-audio-cookies
title: "fix(audio): send YouTube the cookies file only when it asks for a sign-in"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: claude-code
head_sha: 460de8e352dd66d7b5159e15b35c1ce027d1cb19
verdict: approve
---

# PR Review: fix(audio): send YouTube the cookies file only when it asks for a sign-in

## Summary

YouTube is asked without cookies first; the cookies file goes out once, only after a sign-in answer, and never after a 403 or 429. Read in full by the author agent. One full meeting that YouTube had refused was stored in Azure with this code. This follows the owner's cookies rule in `AGENTS.md` more closely than before.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/download_meeting_audio.py`
- `packages/scrapers/tests/test_download_meeting_audio.py`
- `web_docs/docs/development/meeting-audio-source-decision.md`

## CI Status

See the PR checks on `460de8e352dd`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Tests cover all four answers: works, sign-in then works, sign-in twice, and 403.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
