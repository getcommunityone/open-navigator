---
pr: 2047
branch: fix/627-untyped-meetings-with-meeting-titles
title: "fix(llm): analyze untyped videos whose title names a meeting, on with --newest"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: a98f4f1005db2a20db61bbce525d46d06ff68171
verdict: approve
---

# PR Review: fix(llm): analyze untyped videos whose title names a meeting, on with --newest

## Summary

Automated review (#648) for PR #2047 on `fix/627-untyped-meetings-with-meeting-titles`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/gemini/browser_policy_analysis.py`
- `packages/llm/src/llm/gemini/meeting_transcript_policy.py`
- `packages/llm/tests/test_untyped_meetings_flag_627.py`
- `tests/db/test_fetch_videos_untyped_meetings_627.py`
- `web_docs/docs/development/batch-load-tab.md`

## CI Status

See the PR checks on `a98f4f1005db`.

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
