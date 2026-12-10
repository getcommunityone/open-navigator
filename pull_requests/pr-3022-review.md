---
pr: 3022
branch: fix/2688-transcript-policy-dry-run
title: "fix(llm): meeting_transcript_policy --dry-run makes no model call in --video-id mode"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 4c4704e26f5dfdd0a962849fb68eb5523b727b4a
verdict: approve
---

# PR Review: fix(llm): meeting_transcript_policy --dry-run makes no model call in --video-id mode

## Summary

Automated review (#648) for PR #3022 on `fix/2688-transcript-policy-dry-run`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/meeting_transcript_policy.py`
- `packages/llm/tests/test_transcript_policy_dry_run_2688.py`
- `web_docs/docs/development/transcript-analysis-cost.md`

## CI Status

See the PR checks on `4c4704e26f5d`.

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
