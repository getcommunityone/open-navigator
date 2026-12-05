---
pr: 1931
branch: feat/1846-headline-api
title: "feat(api): serve AI meeting headlines on meeting cards (#1846)"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 718d694d8ba572959a5fe9dfeee4d058bd947581
verdict: approve
---

# PR Review: feat(api): serve AI meeting headlines on meeting cards (#1846)

## Summary

Automated review (#648) for PR #1931 on `feat/1846-headline-api`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/headline.py`
- `api/privacy_redaction.py`
- `api/routes/meeting_browse.py`
- `api/routes/meetings.py`
- `api/routes/topics.py`
- `pull_requests/pr-1931-review.md`
- `tests/test_api_meeting_headline.py`
- `web_app/src/lib/api.types.ts`

## CI Status

See the PR checks on `718d694d8ba5`.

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
