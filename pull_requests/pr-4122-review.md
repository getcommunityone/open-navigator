---
pr: 4122
branch: feat/4121-group-key-events
title: "feat(analytics): group the key events into 7, with the action as a parameter"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 9065a216885b6304512553bf89418d1e3828d477
verdict: approve
---

# PR Review: feat(analytics): group the key events into 7, with the action as a parameter

## Summary

Automated review (#648) for PR #4122 on `feat/4121-group-key-events`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/analytics/key_events.py`
- `packages/hosting/tests/test_ga_key_events_4101.py`
- `web_app/src/components/FollowTargetButton.test.tsx`
- `web_app/src/components/TopicAlertSwitch.test.tsx`
- `web_app/src/components/WeeklyEmailSwitch.test.tsx`
- `web_app/src/lib/analytics.test.ts`
- `web_app/src/lib/analytics.ts`
- `web_app/src/lib/follows.ts`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/ask-the-city.md`
- `web_docs/docs/development/donations.md`
- `web_docs/docs/development/follows-and-subscriptions.md`
- `web_docs/docs/development/site-goal-conversion-funnel.md`
- `web_docs/docs/development/take-action.md`
- `web_docs/docs/development/weekly-email-and-alerts-design.md`

## CI Status

See the PR checks on `9065a216885b`.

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
