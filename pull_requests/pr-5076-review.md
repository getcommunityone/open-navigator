---
pr: 5076
branch: fix/526-misfiled-large-cities
title: "fix(youtube): file Lewisville TX, Murfreesboro TN and Dearborn MI channels under the city (#526)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: 18597aff85d3d994eafdd9d4e0c59b7bc5abc589
verdict: approve
---

# PR Review: fix(youtube): file Lewisville TX, Murfreesboro TN and Dearborn MI channels under the city (#526)

## Summary

Automated review (#648) for PR #5076 on `fix/526-misfiled-large-cities`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/youtube_channel_attribution_override.csv`
- `packages/scrapers/tests/test_misfiled_large_cities_526.py`
- `web_docs/docs/development/youtube-channel-rules.md`

## CI Status

See the PR checks on `18597aff85d3`.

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
