---
pr: 4408
branch: feat/4400-town-coming-up
title: "feat(town): show a town's next meetings on its Meetings tab, with add to calendar"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: ee1dc9bd73c28449bdecd2a0a2899a777b63cc67
verdict: approve
---

# PR Review: feat(town): show a town's next meetings on its Meetings tab, with add to calendar

## Summary

Automated review (#648) for PR #4408 on `feat/4400-town-coming-up`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/town_upcoming_meetings.py`
- `tests/test_api_town_upcoming_meetings_4400.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/src/api/townUpcomingMeetings.ts`
- `web_app/src/components/place/TownComingUp.test.tsx`
- `web_app/src/components/place/TownComingUp.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownSections.tsx`
- `web_docs/docs/development/meeting-actions-and-conversions.md`
- `web_docs/docs/development/site-map.md`

## CI Status

See the PR checks on `ee1dc9bd73c2`.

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
