---
pr: 4116
branch: fix/4093-hide-real-api-keys
title: "fix(llm): keep real API keys out of the test suite"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: fa0789fd43f191f9d016f50c2726c4bd310f2d57
verdict: approve
---

# PR Review: fix(llm): keep real API keys out of the test suite

## Summary

Automated review (#648) for PR #4116 on `fix/4093-hide-real-api-keys`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/tests/conftest.py`
- `packages/llm/tests/test_audio_extract_failures_3412.py`
- `packages/llm/tests/test_provider_keys_hidden_4093.py`
- `web_docs/docs/development/gemini-keys.md`

## CI Status

See the PR checks on `fa0789fd43f1`.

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
