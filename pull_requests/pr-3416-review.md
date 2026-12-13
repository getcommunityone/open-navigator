---
pr: 3416
branch: fix/3412-free-cap-cost
title: "fix(llm): meeting reads classify free-quota and server failures, switch or stop on the free cap, and log billed vs list cost (#3412)"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: a48243f0e87ba3a9a519c09daa288145e3068357
verdict: approve
---

# PR Review: fix(llm): meeting reads classify free-quota and server failures, switch or stop on the free cap, and log billed vs list cost (#3412)

## Summary

Automated review (#648) for PR #3416 on `fix/3412-free-cap-cost`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/src/llm/gemini/failures.py`
- `packages/llm/src/llm/gemini/tests/conftest.py`
- `packages/llm/src/llm/gemini/tests/test_audio_extract.py`
- `packages/llm/src/llm/gemini/tests/test_openpublica_audio.py`
- `packages/llm/src/llm/usage/calls.py`
- `packages/llm/src/llm/usage/load_bronze.py`
- `packages/llm/src/llm/usage/report.py`
- `packages/llm/tests/conftest.py`
- `packages/llm/tests/test_audio_extract_failures_3412.py`
- `web_docs/docs/development/gpu-compute-decisions.md`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `a48243f0e87b`.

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
