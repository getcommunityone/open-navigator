---
pr: 3213
branch: feat/3203-side-vote-score
title: "feat(llm): free side-or-vote scorer picks meetings before the paid read"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 11b53996760dcd046a1b788aee694ebfc5668e58
verdict: approve
---

# PR Review: feat(llm): free side-or-vote scorer picks meetings before the paid read

## Summary

Automated review (#648) for PR #3213 on `feat/3203-side-vote-score`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/claude/side_vote_score.py`
- `packages/llm/src/llm/claude/tests/test_side_vote_score.py`
- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/src/llm/gemini/tests/test_audio_extract.py`
- `web_docs/docs/development/side-vote-scorer.md`

## CI Status

See the PR checks on `11b53996760d`.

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
