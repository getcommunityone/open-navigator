---
pr: 3554
branch: fix/3552-openpublica-audio-5xx-download
title: "fix(llm): retry archive.org 5xx, download video files before extracting audio, keep the batch going"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 8b16c00453cbafaf496008a8c75c4e9e85c96f28
verdict: approve
---

# PR Review: fix(llm): retry archive.org 5xx, download video files before extracting audio, keep the batch going

## Summary

Automated review (#648) for PR #3554 on `fix/3552-openpublica-audio-5xx-download`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/src/llm/gemini/openpublica_audio.py`
- `packages/llm/tests/test_openpublica_download_3552.py`
- `web_docs/docs/development/topic-sentiment-diarization-plan.md`

## CI Status

See the PR checks on `8b16c00453cb`.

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
