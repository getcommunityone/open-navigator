---
pr: 1892
branch: chore/1586-clear-baseline-ruff
title: "chore(lint): clear baseline Ruff findings in auth and policy analysis"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: c33b12608b4a78c6b77953c3c1bbde21e95f6490
verdict: approve
---

# PR Review: chore(lint): clear baseline Ruff findings in auth and policy analysis

## Summary

Automated review (#648) for PR #1892 on `chore/1586-clear-baseline-ruff`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/auth.py`
- `packages/llm/src/llm/gemini/meeting_transcript_policy.py`
- `packages/llm/src/llm/gemini/persist_policy_analysis_bronze.py`
- `tests/test_oauth_account_link.py`

## CI Status

See the PR checks on `c33b12608b4a`.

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
