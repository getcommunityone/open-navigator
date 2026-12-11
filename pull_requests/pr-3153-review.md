---
pr: 3153
branch: chore/638-survey-website-reason
title: "chore(scrapers): survey --apply keeps each blocked site's HTTP status and reason (#638)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 7349ae02c27b2d7f8010a135464e8eb4105bb106
verdict: approve
---

# PR Review: chore(scrapers): survey --apply keeps each blocked site's HTTP status and reason (#638)

## Summary

Automated review (#648) for PR #3153 on `chore/638-survey-website-reason`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/data_center_agenda_scoreboard.py`
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/tests/test_data_center_agenda_scoreboard.py`
- `packages/scrapers/tests/test_survey_meeting_sources.py`
- `web_docs/docs/development/data-center-agenda-scoreboard.md`

## CI Status

See the PR checks on `7349ae02c27b`.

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
