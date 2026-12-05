---
pr: 1833
branch: feat/1832-meeting-headline
title: "feat(llm): headline tier, a title, summary and decisions from a trimmed transcript (#1832)"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: fff327165c98dbff75c4c965b95166d5f5319501
verdict: request-changes
---

# PR Review: feat(llm): headline tier, a title, summary and decisions from a trimmed transcript (#1832)

## Summary

Automated review (#648) for PR #1833 on `feat/1832-meeting-headline`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/meeting_headline.py`
- `packages/llm/tests/test_meeting_headline.py`
- `prompts/meeting_headline.md`

## CI Status

See the PR checks on `fff327165c98`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)(api[_-]?key|secret|password|token)\s*[=:]\s…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
