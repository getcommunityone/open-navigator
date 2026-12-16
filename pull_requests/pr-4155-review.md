---
pr: 4155
branch: feat/4135-venue-meeting-count
title: "feat(entertainment): show how many meetings name a venue or park on its map card"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 2831f5ec8acf1fa564964fb79b4b814ca4b09d67
verdict: approve
---

# PR Review: feat(entertainment): show how many meetings name a venue or park on its map card

## Summary

Automated review (#648) for PR #4155 on `feat/4135-venue-meeting-count`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/entertainment_locations.py`
- `dbt_project/contracts/entertainment_location.odcs.yaml`
- `dbt_project/models/marts/_schema_entertainment_location.yml`
- `dbt_project/models/marts/entertainment_location.sql`
- `tests/test_api_entertainment_locations_3978.py`
- `tests/test_api_entertainment_venue_match_4135.py`
- `web_app/src/api/entertainmentLocations.ts`
- `web_app/src/components/stance/venueLayer.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/venuePopup.ts`
- `web_docs/docs/development/entertainment-locations-layer.md`

## CI Status

See the PR checks on `2831f5ec8acf`.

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
