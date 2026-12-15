---
pr: 3384
branch: feat/3380-venue-calendars
title: "feat(scrapers): crawl public venue event calendars, Mercedes-Benz Amphitheater first (#3380)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: bfe2e019dd799de79fe07369f102c7f5edd7a195
verdict: approve
---

# PR Review: feat(scrapers): crawl public venue event calendars, Mercedes-Benz Amphitheater first (#3380)

## Summary

Automated review (#648) for PR #3384 on `feat/3380-venue-calendars`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_venue_event.yml`
- `dbt_project/models/marts/venue_event.sql`
- `dbt_project/models/staging/_schema_stg_venue_event.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_venue_event.sql`
- `dbt_project/seeds/_schema_public_venue.yml`
- `dbt_project/seeds/public_venue.csv`
- `packages/scrapers/src/scrapers/venues/__init__.py`
- `packages/scrapers/src/scrapers/venues/bronze.py`
- `packages/scrapers/src/scrapers/venues/crawl.py`
- `packages/scrapers/src/scrapers/venues/dates.py`
- `packages/scrapers/src/scrapers/venues/fetch.py`
- `packages/scrapers/src/scrapers/venues/parse.py`
- `packages/scrapers/src/scrapers/venues/registry.py`
- `packages/scrapers/tests/fixtures/venues/mercedes_benz_shows.html`
- `packages/scrapers/tests/test_venues_3380.py`
- `web_docs/docs/development/venue-event-calendars.md`

## CI Status

See the PR checks on `bfe2e019dd79`.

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
