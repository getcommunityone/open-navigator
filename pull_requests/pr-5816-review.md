---
pr: 5816
branch: feat/5815-record-totals
title: "feat(web_app): show how many governments, transcripts and officials are on record (#5815)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 9ac6f254cfb79513ab1eedcaf51f4022672816fc
verdict: approve
---

# PR Review: feat(web_app): show how many governments, transcripts and officials are on record (#5815)

## Summary

Automated review (#648) for PR #5816 on `feat/5815-record-totals`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/recorded_coverage.py`
- `tests/test_api_record_totals_5815.py`
- `web_app/src/api/sitesTimeline.ts`
- `web_app/src/components/PlaceClusterMap.tsx`
- `web_app/src/components/home/HomeHero.test.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/JurisdictionsSearch.tsx`
- `web_docs/docs/development/home-decisions-first.md`

## CI Status

See the PR checks on `9ac6f254cfb7`.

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
