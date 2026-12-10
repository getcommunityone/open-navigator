---
pr: 3023
branch: fix/2615-parcel-stop-on-403-429
title: "fix(parcels): attribute harvester stops on 403/429 instead of retrying"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: c22cade541aa1c69a81ee747c62ca18dc673fd22
verdict: approve
---

# PR Review: fix(parcels): attribute harvester stops on 403/429 instead of retrying

## Summary

Automated review (#648) for PR #3023 on `fix/2615-parcel-stop-on-403-429`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/parcels/README.md`
- `packages/scrapers/src/scrapers/parcels/extract_parcel_attributes.py`
- `packages/scrapers/tests/test_parcel_attributes_stop_2615.py`
- `web_docs/docs/development/parcel-boundaries-and-tiles.md`

## CI Status

See the PR checks on `c22cade541aa`.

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
