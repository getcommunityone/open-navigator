---
pr: 4285
branch: fix/4283-chat-site-counts
title: "fix(chat): answer how-many questions from our own totals, not from five meetings"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 60ee8f95d3c67320a0a41acc0aa35ea6b5550ed7
verdict: approve
---

# PR Review: fix(chat): answer how-many questions from our own totals, not from five meetings

## Summary

Automated review (#648) for PR #4285 on `fix/4283-chat-site-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/chat_site_counts.py`
- `api/routes/chat_meetings.py`
- `pull_requests/pr-4285-review.md`
- `tests/test_chat_meetings.py`
- `web_docs/docs/development/meeting-chat-model.md`

## CI Status

See the PR checks on `60ee8f95d3c6`.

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
