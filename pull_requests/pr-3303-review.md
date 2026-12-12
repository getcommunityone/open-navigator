---
pr: 3303
branch: fix/3300-coming-up-confirmed-only
title: "fix(api): Coming up counts only meetings whose agenda or notice names the topic (#3300)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 25c3e07f8d4b808ec057c24b99e3629c9f38118e
verdict: approve
---

# PR Review: fix(api): Coming up counts only meetings whose agenda or notice names the topic (#3300)

## Summary

Automated review (#648) for PR #3303 on `fix/3300-coming-up-confirmed-only`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_upcoming.py`
- `tests/test_api_topic_upcoming.py`
- `web_app/src/api/topicUpcoming.ts`
- `web_app/src/components/stance/UpcomingPanel.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/storyScreenOmit.ts`
- `web_app/src/utils/topicUpcoming.test.ts`
- `web_app/src/utils/topicUpcoming.ts`
- `web_docs/docs/development/topic-upcoming.md`

## CI Status

See the PR checks on `25c3e07f8d4b`.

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
