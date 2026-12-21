---
pr: 5058
branch: feat/4931-side-vote-score-nightly
title: "feat(llm): score new meetings each night so the free Gemini list keeps refilling (#4931)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: d0d80bbe6ff1c6ddabc6f663ce614abd1221b7e2
verdict: approve
---

# PR Review: feat(llm): score new meetings each night so the free Gemini list keeps refilling (#4931)

## Summary

Automated review (#648) for PR #5058 on `feat/4931-side-vote-score-nightly`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/claude/side_vote_score_nightly.py`
- `packages/llm/systemd/side-vote-score-nightly.service`
- `packages/llm/systemd/side-vote-score-nightly.timer`
- `packages/llm/tests/test_side_vote_score_nightly_4931.py`
- `web_docs/docs/development/batch-jobs-stage-counts.md`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `d0d80bbe6ff1`.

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
