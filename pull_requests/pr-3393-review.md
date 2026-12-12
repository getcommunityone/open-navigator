---
pr: 3393
branch: feat/3380-venue-discovery
title: "feat(scrapers): discover Alabama public venues from meetings and city websites (#3380)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 9b5cb33edd860155a1b87b458a8d004e132ebd38
verdict: approve
---

# PR Review: feat(scrapers): discover Alabama public venues from meetings and city websites (#3380)

## Summary

Automated review (#648) for PR #3393 on `feat/3380-venue-discovery`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_public_venue.yml`
- `dbt_project/models/marts/_schema_venue_event.yml`
- `dbt_project/models/marts/public_venue.sql`
- `dbt_project/models/staging/_schema_stg_venue_candidate.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_venue_candidate.sql`
- `dbt_project/seeds/_schema_public_venue_seed.yml`
- `dbt_project/seeds/public_venue_seed.csv`
- `packages/scrapers/src/scrapers/venues/__init__.py`
- `packages/scrapers/src/scrapers/venues/candidates.py`
- `packages/scrapers/src/scrapers/venues/citysite.py`
- `packages/scrapers/src/scrapers/venues/crawl.py`
- `packages/scrapers/src/scrapers/venues/discover.py`
- `packages/scrapers/src/scrapers/venues/names.py`
- `packages/scrapers/src/scrapers/venues/registry.py`
- `packages/scrapers/tests/fixtures/venues/civicplus_calendar.html`
- `packages/scrapers/tests/fixtures/venues/civicplus_facilities.html`
- `packages/scrapers/tests/fixtures/venues/civicplus_home.html`
- `packages/scrapers/tests/test_venue_discovery.py`
- `web_docs/docs/development/venue-event-calendars.md`

## CI Status

See the PR checks on `9b5cb33edd86`.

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
