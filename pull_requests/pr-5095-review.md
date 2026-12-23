---
pr: 5095
branch: feat/5094-clarify-local-events
title: "feat(events): clarify local events vs meetings, hide 0 badge, and record coverage gaps"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 9651beb1fede4bc18c61700a6dda4b179263fdca
verdict: approve
---

# PR Review: feat(events): clarify local events vs meetings, hide 0 badge, and record coverage gaps

## Summary

Automated review (#648) for PR #5095 on `feat/5094-clarify-local-events`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/local_events.py`
- `tests/test_api_local_events_4223.py`
- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/pages/town/TownEvents.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/development/local-events.md`

## CI Status

See the PR checks on `9651beb1fede`.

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
