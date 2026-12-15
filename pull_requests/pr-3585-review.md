---
pr: 3585
branch: feat/3569-follows
title: "feat(follows): follow places, leaders and topics with real counts; fix People Finder"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: ae2489df865c7ec7459b3b90b535f162143fd875
verdict: approve
---

# PR Review: feat(follows): follow places, leaders and topics with real counts; fix People Finder

## Summary

Automated review (#648) for PR #3585 on `feat/3569-follows`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/models.py`
- `api/routes/follows.py`
- `api/routes/social.py`
- `api/topic_registry.py`
- `packages/hosting/scripts/neon/migrations/118_follows_place_leader_topic.sql`
- `pull_requests/pr-3585-review.md`
- `tests/db/test_follows_db.py`
- `tests/test_follows_routes.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/src/components/FollowButton.tsx`
- `web_app/src/components/FollowTargetButton.test.tsx`
- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/settings/SettingsFollowing.tsx`
- `web_app/src/lib/analytics.ts`
- `web_app/src/lib/api.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/follows.ts`
- `web_app/src/lib/needsAuth.test.ts`
- `web_app/src/pages/MeetingDocuments.tsx`
- `web_app/src/pages/PeopleFinder.tsx`
- `web_app/src/pages/PersonDetail.tsx`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/follows-and-subscriptions.md`
- `web_docs/docs/development/social-follows.md`

## CI Status

See the PR checks on `ae2489df865c`.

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
