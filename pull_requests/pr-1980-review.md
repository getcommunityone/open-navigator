---
pr: 1980
branch: fix/700-discover-wait-for-vpn
title: "fix(scrapers): Discover waits for VPN and retries instead of exiting"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 68da25232caf8de50739897f5d85a9dbc23db732
verdict: approve
---

# PR Review: fix(scrapers): Discover waits for VPN and retries instead of exiting

## Summary

Automated review (#648) for PR #1980 on `fix/700-discover-wait-for-vpn`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/src/scrapers/youtube/vpn_guard.py`
- `packages/scrapers/tests/test_discover_vpn_wait.py`
- `packages/scrapers/tests/test_youtube_vpn_guard.py`
- `web_docs/docs/development/batch-jobs-discover.md`
- `web_docs/docs/development/dataops-walkthrough.md`

## CI Status

See the PR checks on `68da25232caf`.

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
