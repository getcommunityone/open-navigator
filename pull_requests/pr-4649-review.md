---
pr: 4649
branch: perf/3479-home-topic-load
title: "perf(home): gate drilled per-state quotes and offload redaction (#3479)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: ac81a5d4c9618feba8919514dcab5e91a5b15da6
verdict: approve
---

# PR Review: perf(home): gate drilled per-state quotes and offload redaction (#3479)

## Summary

Automated review (#648) for PR #4649 on `perf/3479-home-topic-load`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/privacy_redaction.py`
- `api/routes/topic_outcomes.py`
- `pull_requests/pr-4649-review.md`
- `tests/test_privacy_redaction_event_loop_3479.py`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/utils/heroPrefetch.test.ts`
- `web_app/src/utils/heroPrefetch.ts`
- `web_docs/docs/development/home-topic-request-budget.md`

## CI Status

See the PR checks on `ac81a5d4c961`.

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
