---
pr: 4389
branch: feat/4387-event-rows
title: "feat(events): calendar-style event rows with kind filters and add to calendar"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 7013f1101dd9e74561c1877028b5a74e840b194f
verdict: approve
---

# PR Review: feat(events): calendar-style event rows with kind filters and add to calendar

## Summary

Automated review (#648) for PR #4389 on `feat/4387-event-rows`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/place/EventCalendarMenu.tsx`
- `web_app/src/components/place/LocalEventList.css`
- `web_app/src/components/place/LocalEventList.test.tsx`
- `web_app/src/components/place/LocalEventList.tsx`
- `web_app/src/pages/Events.tsx`
- `web_app/src/pages/town/TownEvents.tsx`
- `web_app/src/styles/noAllCaps.test.ts`
- `web_app/src/utils/eventCalendar.test.ts`
- `web_app/src/utils/eventCalendar.ts`
- `web_docs/docs/development/local-events.md`

## CI Status

See the PR checks on `7013f1101dd9`.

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
