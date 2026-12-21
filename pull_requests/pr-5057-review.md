---
pr: 5057
branch: fix/4687-site-search-stalls
title: "fix(discover): stop site search on dead hosts and skip hosts leased to another reader"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: 5e606873b4884abdb0e38719811357635c17097e
verdict: approve
---

# PR Review: fix(discover): stop site search on dead hosts and skip hosts leased to another reader

## Summary

Automated review (#648) for PR #5057 on `fix/4687-site-search-stalls`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/discover_offload.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py`
- `packages/scrapers/tests/test_discover_offload_4687.py`
- `web_docs/docs/development/discover-site-offload.md`

## CI Status

See the PR checks on `5e606873b488`.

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
