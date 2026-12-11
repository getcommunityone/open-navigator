---
pr: 3056
branch: fix/3048-survey-robots-host-pacing
title: "fix(scrapers): meeting-source survey honours robots.txt, paces each host and says who it is"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 37ba128d81756bef0750e5c2fc47ff68d8426ea7
verdict: approve
---

# PR Review: fix(scrapers): meeting-source survey honours robots.txt, paces each host and says who it is

## Summary

Automated review (#648) for PR #3056 on `fix/3048-survey-robots-host-pacing`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/data_center_agenda_scoreboard.py`
- `packages/scrapers/src/scrapers/discovery/scrape_http.py`
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/src/scrapers/platforms/http.py`
- `packages/scrapers/tests/test_survey_meeting_sources.py`
- `web_docs/docs/development/data-center-meeting-sources.md`

## CI Status

See the PR checks on `37ba128d8175`.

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
