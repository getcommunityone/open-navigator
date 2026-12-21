---
pr: 5023
branch: feat/4687-discover-parallel-azure
title: "feat(discover): stop site-search stalls, add offload lease skipping and Azure job TF (#4687)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: 4bc850923b168deed408c37c7edb496261af5157
verdict: approve
---

# PR Review: feat(discover): stop site-search stalls, add offload lease skipping and Azure job TF (#4687)

## Summary

Automated review (#648) for PR #5023 on `feat/4687-discover-parallel-azure`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `Dockerfile.discover-worker`
- `infra/azure/services/discover_offload.tf`
- `infra/azure/services/outputs.tf`
- `infra/azure/services/variables.tf`
- `packages/scrapers/src/scrapers/youtube/discover_offload.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py`
- `packages/scrapers/tests/test_discover_offload_4687.py`
- `pull_requests/pr-5023-review.md`
- `scripts/run_discover_offload_azure.sh`

## CI Status

See the PR checks on `4bc850923b16`.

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
