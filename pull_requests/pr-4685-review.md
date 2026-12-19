---
pr: 4685
branch: perf/4684-discover-auto-site-pool
title: "perf(discover): size the website-read pool from the machine's free resources"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 5c9bf302d803a8b892ef0eee3f8c7635ce378df4
verdict: approve
---

# PR Review: perf(discover): size the website-read pool from the machine's free resources

## Summary

Automated review (#648) for PR #4685 on `perf/4684-discover-auto-site-pool`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/discover_speed.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/tests/test_discover_site_pool_auto_4684.py`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `5c9bf302d803`.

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
