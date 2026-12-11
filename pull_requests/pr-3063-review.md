---
pr: 3063
branch: fix/625-gemini-send-once
title: "fix(llm): browser Gemini sends each prompt once and never clicks Stop"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 515c2dcd9692b4f490595dd7a6571df6957c7b72
verdict: approve
---

# PR Review: fix(llm): browser Gemini sends each prompt once and never clicks Stop

## Summary

Automated review (#648) for PR #3063 on `fix/625-gemini-send-once`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/browser_policy_analysis.py`
- `packages/llm/tests/test_browser_gemini_send_once_625.py`
- `web_docs/docs/development/browser-gemini-send-once.md`
- `web_docs/sidebars.ts`

## CI Status

See the PR checks on `515c2dcd9692`.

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
