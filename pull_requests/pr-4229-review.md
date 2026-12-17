---
pr: 4229
branch: feat/4213-our-town-weekly
title: "feat(web): call the weekly town newsletter Our Town Weekly everywhere"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: dc0ffdd18a23a5a0e9fae8a6f7aa450f13c4a39f
verdict: approve
---

# PR Review: feat(web): call the weekly town newsletter Our Town Weekly everywhere

## Summary

Automated review (#648) for PR #4229 on `feat/4213-our-town-weekly`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/editions.py`
- `api/routes/unsubscribe.py`
- `packages/core-lib/src/core_lib/email/message.py`
- `packages/core-lib/src/core_lib/notify/__init__.py`
- `packages/core-lib/src/core_lib/notify/newsletter.py`
- `packages/core-lib/src/core_lib/notify/weekly_email.py`
- `packages/core-lib/src/core_lib/notify/weekly_render.py`
- `packages/core-lib/tests/test_email.py`
- `packages/core-lib/tests/test_weekly_email.py`
- `tests/db/test_topic_alerts_db.py`
- `tests/db/test_weekly_email_db.py`
- `tests/test_unsubscribe_routes.py`
- `web_app/src/App.tsx`
- `web_app/src/api/editions.ts`
- `web_app/src/components/EmailSwitch.tsx`
- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/LocationPickerDialog.tsx`
- `web_app/src/components/PlacePaper.test.tsx`
- `web_app/src/components/PlacePaper.tsx`
- `web_app/src/components/WeeklyEmailSwitch.test.tsx`
- `web_app/src/components/WeeklyEmailSwitch.tsx`
- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_app/src/pages/Unsubscribe.test.tsx`
- `web_app/src/pages/Unsubscribe.tsx`
- `web_app/src/utils/newsletter.ts`
- `web_docs/docs/development/azure-services.md`
- `web_docs/docs/development/follows-and-subscriptions.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/development/weekly-edition-design.md`
- `web_docs/docs/development/weekly-email-and-alerts-design.md`

## CI Status

See the PR checks on `dc0ffdd18a23`.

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
