---
pr: 3707
branch: fix/3409-over-tier-skip-meeting
title: "fix(llm): set aside a meeting certain to be over the Pass 2 tier before transcribing it"
author: claude (cloud worker 7)
reviewed_at: 2026-12-15
reviewer: coordinator
head_sha: d7ac7ed
verdict: approve
---

# PR Review: fix(llm): set aside a meeting certain to be over the Pass 2 tier before transcribing it

## Summary

Closes #3409. The skip-and-continue path for a refused over-tier Pass 2 prompt was already on `main` (#3445). This
PR adds the pre-transcription skip the issue asks for, the three-meeting test, and the doc note. Written by the
coordinator from the diff; the change is small and in one module, so no separate subagent was used.

## Scope of Change

- `packages/llm/src/llm/gemini/audio_extract.py`: `PASS2_PRICE_TIER_TOKENS`, `PASS2_TOKENS_PER_SECOND_LOW`;
  `run_batch` writes `analyze_over_tier` (`over_tier_estimated: true`, `cost_usd` 0) before any spend when
  minutes × 60 × 6 > 100,000; `run_analyze`'s guard uses the constant.
- `packages/llm/src/llm/gemini/tests/test_audio_extract.py`: two tests with fakes.
- `web_docs/docs/development/meeting-reading-tables.md`: batch section.

## CI Status

Locally: `pytest packages/llm/src/llm/gemini/tests/test_audio_extract.py` 36 passed; `ruff check` clean. Required
checks are read on the head commit before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none; no served path changes. The 6 tokens/s rate is sourced in the docstring (Athens, 45k / 124 min).
- Personal data: none.
- Destructive data changes: none.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

### Verified behaviour
- The estimate uses the lowest observed rate and ignores the system-prompt tokens, so it only skips meetings that are
  over the tier at any rate seen; Birmingham (210 min, 86k) and Huntsville (213 min) are still transcribed, as the test
  checks.
- The set-aside row is in `FINISHED_STATUSES`, so a rerun does not re-estimate it; that matches how a counted
  over-tier row behaves and is documented.

## Nits
- None.
