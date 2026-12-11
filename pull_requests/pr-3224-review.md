---
pr: 3224
branch: fix/3222-genai-client-kept
title: "fix(llm): keep the Gemini client alive for the OpenPublica audio upload (#3222)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: f29bd7a1797383684c45627914234e942dd9554b
verdict: approve
---

# PR Review: fix(llm): keep the Gemini client alive for the OpenPublica audio upload (#3222)

## Summary

Automated review (#648) for PR #3224 on `fix/3222-genai-client-kept`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/openpublica_audio.py`
- `packages/llm/src/llm/gemini/tests/test_openpublica_audio.py`

## CI Status

See the PR checks on `f29bd7a17973`.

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
