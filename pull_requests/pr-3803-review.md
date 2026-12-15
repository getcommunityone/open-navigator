---
pr: 3803
branch: fix/3788-transcript-job-channel-gate
title: "fix(scrapers): transcript job skips videos of gated YouTube channels"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: b991270e08eeb957db9194a77996c871fe8f6d8b
verdict: approve
---

# PR Review: fix(scrapers): transcript job skips videos of gated YouTube channels

## Summary

Automated review (#648) for PR #3803 on `fix/3788-transcript-job-channel-gate`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/backfill_jurisdiction_transcripts.py`
- `packages/scrapers/tests/test_backfill_transcripts_channel_gate_3788.py`
- `web_docs/docs/development/youtube-junk-channel-gate.md`

## CI Status

See the PR checks on `b991270e08ee`.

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
