---
pr: 1661
branch: feat/1660-localview-no-paid-analysis
title: "feat(llm): keep LocalView videos out of paid analysis by default"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: github-actions
head_sha: 1500fac3c7a887f2a0537c90e10d661d56393e3d
verdict: approve
---

# PR Review: feat(llm): keep LocalView videos out of paid analysis by default

## Summary

Automated review (#648) for PR #1661 on `feat/1660-localview-no-paid-analysis`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/analyze_backlog.py`
- `packages/llm/src/llm/gemini/browser_policy_analysis.py`
- `packages/llm/src/llm/gemini/meeting_transcript_policy.py`
- `packages/llm/tests/test_localview_excluded_from_paid_analysis.py`

## CI Status

See the PR checks on `1500fac3c7a8`.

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
