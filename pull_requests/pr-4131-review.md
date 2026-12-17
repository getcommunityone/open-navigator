---
pr: 4131
branch: fix/4127-archive-audio
title: "fix(audio): download Open Publica meetings from archive.org, not a made-up YouTube link"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: claude-code
head_sha: 054e6f1f086f868d6dd061a799ce9b84edca5462
verdict: approve-with-nits
---

# PR Review: fix(audio): download Open Publica meetings from archive.org, not a made-up YouTube link

## Summary

Open Publica meetings are downloaded from their own archive.org link instead of an invented YouTube one. Read in full by the author agent: the scope SQL, the host filter, the size limit, the direct Opus encode and the closed read transaction. Requests stay one at a time as open-navigator, and a 403 or second 429 stops the run. Run for real on the data center scope on 2026-12-16: files are in Azure and no open transaction is left behind.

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

- Each behaviour change has a test, and the docs page changes in the same pull request.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- A stopped run (SIGTERM) leaves its one temp folder in `/tmp`.
- Opus complexity 3 at 16 kHz was chosen for speed. Its effect on diarization accuracy hasn't been measured.

## Verdict

**approve-with-nits**
