---
pr: 4701
branch: feat/4575-boardbook-eboard
title: "feat(scrapers): add BoardBook and eBoard school board readers (#4575)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 9af9c3fd6a20fe422f18edd43866868841d59bec
verdict: approve
---

# PR Review: feat(scrapers): add BoardBook and eBoard school board readers (#4575)

## Summary

Automated review (#648) for PR #4701 on `feat/4575-boardbook-eboard`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_event_meeting_document.yml`
- `dbt_project/models/marts/place_platform_meeting.sql`
- `dbt_project/models/staging/_schema_stg_platform_meetings.yml`
- `packages/scrapers/src/scrapers/platforms/boardbook.py`
- `packages/scrapers/src/scrapers/platforms/discover.py`
- `packages/scrapers/src/scrapers/platforms/doctext.py`
- `packages/scrapers/src/scrapers/platforms/eboard.py`
- `packages/scrapers/src/scrapers/platforms/run.py`
- `packages/scrapers/tests/test_boardbook_eboard_4575.py`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `9af9c3fd6a20`.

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
