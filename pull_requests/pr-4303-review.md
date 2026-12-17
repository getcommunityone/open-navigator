---
pr: 4303
branch: feat/4295-site-alerts
title: "feat(alerts): see topic alerts on the website"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: e0fd2c2cff5167797c988b365f171723d92e8bd1
verdict: approve
---

# PR Review: feat(alerts): see topic alerts on the website

## Summary

Automated review (#648) for PR #4303 on `feat/4295-site-alerts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/models.py`
- `api/routes/email_prefs.py`
- `api/routes/site_alerts.py`
- `packages/core-lib/src/core_lib/notify/site_alerts.py`
- `packages/hosting/scripts/neon/migrations/132_site_alerts.sql`
- `tests/db/test_email_and_alerts_db.py`
- `tests/db/test_site_alerts_db.py`
- `tests/test_email_prefs_routes.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/src/App.tsx`
- `web_app/src/components/AlertBell.css`
- `web_app/src/components/AlertBell.tsx`
- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/TopicAlertSwitch.test.tsx`
- `web_app/src/components/TopicAlertSwitch.tsx`
- `web_app/src/components/settings/EmailPrefsPanel.tsx`
- `web_app/src/data/seo/routes.json`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/emailPrefs.ts`
- `web_app/src/lib/follows.ts`
- `web_app/src/lib/siteAlerts.ts`
- `web_app/src/pages/AlertsPage.test.tsx`
- `web_app/src/pages/AlertsPage.tsx`
- `web_docs/docs/development/follows-and-subscriptions.md`
- `web_docs/docs/development/weekly-email-and-alerts-design.md`

## CI Status

See the PR checks on `e0fd2c2cff51`.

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
