---
pr: 3645
branch: feat/3577-weekly-email
title: "feat(email): weekly place paper email for followed places"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 861b29000af697ccebc30daaeb97ba05f7cb4fde
verdict: request-changes
---

# PR Review: feat(email): weekly place paper email for followed places

## Summary

Automated review (#648) for PR #3645 on `feat/3577-weekly-email`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.env.example`
- `.github/workflows/weekly-edition.yml`
- `api/models.py`
- `api/routes/follows.py`
- `packages/core-lib/src/core_lib/notify/__init__.py`
- `packages/core-lib/src/core_lib/notify/editions.py`
- `packages/core-lib/src/core_lib/notify/weekly_email.py`
- `packages/core-lib/src/core_lib/notify/weekly_render.py`
- `packages/core-lib/tests/test_weekly_email.py`
- `packages/hosting/scripts/neon/migrations/121_email_send_attempts.sql`
- `tests/db/test_email_and_alerts_db.py`
- `tests/db/test_follows_db.py`
- `tests/db/test_weekly_email_db.py`
- `tests/test_follows_routes.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/src/components/FollowTargetButton.test.tsx`
- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/WeeklyEmailSwitch.test.tsx`
- `web_app/src/components/WeeklyEmailSwitch.tsx`
- `web_app/src/components/settings/SettingsFollowing.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/follows.ts`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/follows-and-subscriptions.md`
- `web_docs/docs/development/weekly-email-and-alerts-design.md`

## CI Status

See the PR checks on `861b29000af6`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
