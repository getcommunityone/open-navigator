---
pr: 4587
branch: feat/4572-own-site-agenda-reader
title: "feat(scrapers): read the agenda and minutes files on governments' own agendas pages (#4572)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 0b070c660c39809316183b2526b78fdfd02e6575
verdict: approve
---

# PR Review: feat(scrapers): read the agenda and minutes files on governments' own agendas pages (#4572)

## Summary

Automated review (#648) for PR #4587 on `feat/4572-own-site-agenda-reader`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/event_meeting_document.odcs.yaml`
- `dbt_project/models/marts/_schema_event_meeting_document.yml`
- `dbt_project/models/staging/_schema_stg_platform_meetings.yml`
- `packages/scrapers/src/scrapers/discovery/page_links.py`
- `packages/scrapers/src/scrapers/platforms/dates.py`
- `packages/scrapers/src/scrapers/platforms/doctext.py`
- `packages/scrapers/src/scrapers/platforms/own_site.py`
- `packages/scrapers/tests/test_platforms_own_site_4572.py`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `0b070c660c39`.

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
