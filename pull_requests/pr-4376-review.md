---
pr: 4376
branch: feat/538-powerdms-reader
title: "feat(scrapers): read public meeting agendas and minutes from PowerDMS (#538)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 737a9bff31d28bbc16755460dccfb2da20358fdd
verdict: approve
---

# PR Review: feat(scrapers): read public meeting agendas and minutes from PowerDMS (#538)

## Summary

Automated review (#648) for PR #4376 on `feat/538-powerdms-reader`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `dbt_project/contracts/event_meeting_document.odcs.yaml`
- `dbt_project/models/marts/_schema_event_meeting_document.yml`
- `dbt_project/models/staging/_schema_stg_platform_meetings.yml`
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/src/scrapers/platforms/discover.py`
- `packages/scrapers/src/scrapers/platforms/doctext.py`
- `packages/scrapers/src/scrapers/platforms/powerdms.py`
- `packages/scrapers/src/scrapers/platforms/run.py`
- `packages/scrapers/tests/test_platforms_powerdms_538.py`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `737a9bff31d2`.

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
