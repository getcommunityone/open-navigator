---
pr: 4152
branch: fix/4149-youtube-audio-cookies
title: "fix(audio): send YouTube the cookies file only when it asks for a sign-in"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 460de8e352dd66d7b5159e15b35c1ce027d1cb19
verdict: approve
---

# PR Review: fix(audio): send YouTube the cookies file only when it asks for a sign-in

## Summary

Automated review (#648) for PR #4152 on `fix/4149-youtube-audio-cookies`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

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
