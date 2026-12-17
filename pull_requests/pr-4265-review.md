---
pr: 4265
branch: feat/4253-action-counts
title: "feat(analytics): count actions shown and pressed, and say who a donation went to"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 57344ef538efff2dc3dabebdf1b39df7c786fc94
verdict: approve
---

# PR Review: feat(analytics): count actions shown and pressed, and say who a donation went to

## Summary

Automated review (#648) for PR #4265 on `feat/4253-action-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/donations.py`
- `packages/hosting/src/hosting/analytics/key_events.py`
- `packages/hosting/tests/test_ga_key_events_4101.py`
- `pull_requests/pr-4263-review.md`
- `tests/test_api_donations.py`
- `web_app/src/components/NewsletterSignup.tsx`
- `web_app/src/components/PinnedMeetingsButton.tsx`
- `web_app/src/components/actions/MeetingActions.css`
- `web_app/src/components/actions/MeetingActions.tsx`
- `web_app/src/components/actions/OfficialActions.tsx`
- `web_app/src/components/actions/RecordActions.test.tsx`
- `web_app/src/components/actions/RecordActions.tsx`
- `web_app/src/components/actions/recordActionPlan.ts`
- `web_app/src/components/rankings/PlacePanel.tsx`
- `web_app/src/lib/actionReach.ts`
- `web_app/src/lib/analytics.test.ts`
- `web_app/src/lib/analytics.ts`
- `web_app/src/pages/BillDetail.tsx`
- `web_app/src/pages/BrowseCauses.tsx`
- `web_app/src/pages/EventBillDetail.tsx`
- `web_app/src/pages/GrantDetail.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/OpenPublicaMeeting.tsx`
- `web_app/src/pages/OrdinanceDetail.tsx`
- `web_app/src/pages/PersonDetail.tsx`
- `web_app/src/pages/WhereTownsStand.tsx`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/site-goal-conversion-funnel.md`
- `web_docs/docs/development/site-map.md`

## CI Status

See the PR checks on `57344ef538ef`.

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
