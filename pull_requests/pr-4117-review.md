---
pr: 4117
branch: feat/3973-one-key-at-a-time
title: "feat(llm): the free Gemini run uses one key at a time"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 888d3e0665f14d63d270d59c9bb20957250123a3
verdict: approve
---

# PR Review: feat(llm): the free Gemini run uses one key at a time

## Summary

Automated review (#648) for PR #4117 on `feat/3973-one-key-at-a-time`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/free_daily.py`
- `packages/llm/tests/test_free_daily_3973.py`
- `web_docs/docs/development/batch-jobs-stage-counts.md`
- `web_docs/docs/development/gemini-keys.md`

## CI Status

See the PR checks on `888d3e0665f1`.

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

## Second pass (author's agent, 2026-12-16)

- Read the whole diff. Keys run in number order, one meeting at a time, and no thread is started any more.
- `run_transcribe` hands over to the next free key by itself. Checked its exit codes: 0 only for a whole meeting, 5 only
  when no free key is left. A meeting finished after a handover now counts as done, once.
- A paid key still raises `ValueError`, and `allow_paid_keys=False` is unchanged.
- Tests: 60 pass (`packages/llm/tests -k "3973 or keys or failures or batch_jobs or stage"`). Fakes only, no model called.
- Not tested: a live run. Nothing schedules this job yet.
- Nit: one meeting at a time is slower than one worker per key, so a day may end with free quota unused. The owner chose
  this order.

No blocking findings.
