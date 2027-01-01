---
pr: 6066
branch: fix/6064-matcher-open-transaction
title: "fix(llm): the officials' matcher ends its transaction before it computes (#6064)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code
head_sha: f62e9c4cc51217679e1d8b2b23e9acc23d3e07b6
verdict: approve
---

# PR Review: fix(llm): the officials' matcher ends its transaction before it computes (#6064)

## Summary

The officials' matcher commits right after it reads its rows, so its hour of computing no longer holds a read lock on
`topic_question`. Reviewed by the agent that wrote it.

## Scope of Change

- `packages/llm/src/llm/policy_questions/match_official_frames.py`
- `packages/llm/src/llm/policy_questions/tests/test_match_official_frames.py`

## CI Status

See the PR checks on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

Clean. No query, row, option or output changes.

## Strengths

- A test fails if the commit ever moves after the matching.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- The write at the end is one batch: a run that is stopped early keeps nothing. Not changed here.
