---
pr: 3267
branch: fix/3266-keep-better-short-recall
title: "fix(llm): keep a sides re-read short only on recall when it gives more residents a side"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 34a0302e876b7b62510e97a8acf69e37d42b88dd
verdict: approve
---

# PR Review: fix(llm): keep a sides re-read short only on recall when it gives more residents a side

## Summary

Automated review (#648) for PR #3267 on `fix/3266-keep-better-short-recall`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/claude/meeting_pass2.py`
- `packages/llm/src/llm/claude/tests/test_meeting_pass2_keep_short.py`
- `packages/llm/src/llm/claude/tests/test_meeting_pass2_sides.py`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `34a0302e876b`.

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
