---
pr: 6070
branch: fix/6067-close-read-conn-before-encode
title: "fix(policy-questions): close read DB connection before embedding in match_official_frames"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 495d4cb027c12ac57bdab5296995c68c54924212
verdict: approve
---

# PR Review: fix(policy-questions): close read DB connection before embedding in match_official_frames

## Summary

Automated review (#648) for PR #6070 on `fix/6067-close-read-conn-before-encode`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/policy_questions/match_official_frames.py`
- `packages/llm/src/llm/policy_questions/tests/test_match_official_frames.py`

## CI Status

See the PR checks on `495d4cb027c1`.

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
