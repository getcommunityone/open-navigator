---
pr: 4438
branch: feat/4433-municode-meetings
title: "feat(scrapers): find every Municode Meetings portal and log its meetings from agendas and minutes"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: bcdd4c9cd12f73b18713cc6ab2cfbd3599d56066
verdict: approve
---

# PR Review: feat(scrapers): find every Municode Meetings portal and log its meetings from agendas and minutes

## Summary

Automated review (#648) for PR #4438 on `feat/4433-municode-meetings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/municode_sweep.py`
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/src/scrapers/platforms/http.py`
- `packages/scrapers/src/scrapers/platforms/municode.py`
- `packages/scrapers/src/scrapers/platforms/public_portals.py`
- `packages/scrapers/tests/fixtures/platforms/municode_kingsport_tn.html`
- `packages/scrapers/tests/test_municode_meetings_4433.py`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `bcdd4c9cd12f`.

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
