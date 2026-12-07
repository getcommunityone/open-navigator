---
pr: 2365
branch: feat/2348-give-option
title: "feat(donations): support CommunityOne after an action, through Every.org"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: c1959c7f5974431205ad7bcd49e25f47421cc828
verdict: approve
---

# PR Review: feat(donations): support CommunityOne after an action, through Every.org

## Summary

Automated review (#648) for PR #2365 on `feat/2348-give-option`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/donations.py`
- `pull_requests/pr-2365-review.md`
- `tests/test_api_donations.py`
- `web_app/src/api/donations.ts`
- `web_app/src/components/actions/GiveLine.tsx`
- `web_app/src/components/actions/MeetingActions.css`
- `web_app/src/components/actions/MeetingActions.tsx`
- `web_app/src/components/actions/OfficialActions.tsx`
- `web_app/src/lib/analytics.ts`
- `web_app/src/utils/donateLink.test.ts`
- `web_app/src/utils/donateLink.ts`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/donations.md`
- `web_docs/docs/legal/privacy-policy.md`

## CI Status

See the PR checks on `c1959c7f5974`.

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
