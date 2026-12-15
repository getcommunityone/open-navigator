---
pr: 3667
branch: feat/3578-topic-alerts
title: "feat(alerts): topic alerts on the follow model, daily alerts and email settings"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: d87a9da8d179ec28b55607612231ad533d6c4085
verdict: approve
---

# PR Review: feat(alerts): topic alerts on the follow model, daily alerts and email settings

## Summary

Automated review (#648) for PR #3667 on `feat/3578-topic-alerts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/topic-alerts.yml`
- `.github/workflows/weekly-edition.yml`
- `api/main.py`
- `api/routes/alerts.py`
- `api/routes/email_prefs.py`
- `api/routes/follows.py`
- `packages/core-lib/src/core_lib/notify/__init__.py`
- `packages/core-lib/src/core_lib/notify/alert_render.py`
- `packages/core-lib/src/core_lib/notify/alerts.py`
- `packages/core-lib/src/core_lib/notify/render_common.py`
- `packages/core-lib/src/core_lib/notify/topic_alerts.py`
- `packages/core-lib/src/core_lib/notify/weekly_email.py`
- `packages/core-lib/src/core_lib/notify/weekly_render.py`
- `packages/core-lib/tests/test_topic_alerts.py`
- `tests/db/test_follows_db.py`
- `tests/db/test_topic_alerts_db.py`
- `tests/test_email_prefs_routes.py`
- `tests/test_follows_routes.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/src/components/EmailSwitch.tsx`
- `web_app/src/components/FollowTargetButton.test.tsx`
- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/TopicAlertSwitch.test.tsx`
- `web_app/src/components/TopicAlertSwitch.tsx`
- `web_app/src/components/WeeklyEmailSwitch.test.tsx`
- `web_app/src/components/WeeklyEmailSwitch.tsx`
- `web_app/src/components/settings/EmailPrefsPanel.tsx`
- `web_app/src/components/settings/SettingsFollowing.tsx`
- `web_app/src/lib/api.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/emailPrefs.ts`
- `web_app/src/lib/follows.ts`
- `web_app/src/lib/needsAuth.test.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.test.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/follows-and-subscriptions.md`
- `web_docs/docs/development/weekly-email-and-alerts-design.md`

## CI Status

See the PR checks on `d87a9da8d179`.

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
