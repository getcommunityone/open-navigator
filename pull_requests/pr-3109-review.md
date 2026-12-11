---
pr: 3109
branch: perf/3097-pass2-cost
title: "perf(llm): cut Pass 2 cost with a transport retry, cached prefix and Message Batches"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 6476c40e9e61ff11d289354a23fe85886bf5d2ed
verdict: approve
---

# PR Review: perf(llm): cut Pass 2 cost with a transport retry, cached prefix and Message Batches

## Summary

Automated review (#648) for PR #3109 on `perf/3097-pass2-cost`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/claude/meeting_pass2.py`
- `packages/llm/src/llm/claude/tests/test_analyze_cli.py`
- `packages/llm/src/llm/claude/tests/test_meeting_pass2.py`
- `packages/llm/src/llm/claude/text_client.py`
- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/src/llm/usage/prices.yaml`
- `web_docs/docs/development/topic-sentiment-diarization-plan.md`

## CI Status

See the PR checks on `6476c40e9e61`.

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
