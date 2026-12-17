---
pr: 4261
branch: feat/4251-email-only-newsletter
title: "feat(newsletter): get Our Town Weekly with only an email address"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 46e896dd97c5a8a7cb80a2f12477e1c1ab076fb5
verdict: approve
---

# PR Review: feat(newsletter): get Our Town Weekly with only an email address

## Summary

Automated review (#648) for PR #4261 on `feat/4251-email-only-newsletter`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/data_version.py`
- `api/main.py`
- `api/models.py`
- `api/routes/auth.py`
- `api/routes/data_deletion.py`
- `api/routes/newsletter.py`
- `packages/core-lib/src/core_lib/email/__init__.py`
- `packages/core-lib/src/core_lib/email/confirmation.py`
- `packages/core-lib/tests/test_email_confirmation_4251.py`
- `packages/hosting/scripts/neon/migrations/130_newsletter_signup.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_oauth_and_contact.py`
- `tests/test_favorite_places_routes.py`
- `tests/test_newsletter_routes_4251.py`
- `tests/test_oauth_account_link.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/index.html`
- `web_app/src/App.tsx`
- `web_app/src/api/newsletter.ts`
- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/NewsletterSignup.test.tsx`
- `web_app/src/components/NewsletterSignup.tsx`
- `web_app/src/components/place/TownFollow.tsx`
- `web_app/src/components/place/townWeekly.ts`
- `web_app/src/components/stance/NextStepsPanel.tsx`
- `web_app/src/lib/analytics.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/NewsletterConfirm.tsx`
- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/rate-limits.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/weekly-email-and-alerts-design.md`

## CI Status

See the PR checks on `46e896dd97c5`.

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
