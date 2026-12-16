---
pr: 3908
branch: fix/3905-discover-check-channels
title: "fix(discover): check search hits before saving them, and skip places with no government"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: e84cee48b378c60e7807b911ebbe3e54a2709edf
verdict: approve
---

# PR Review: fix(discover): check search hits before saving them, and skip places with no government

## Summary

Automated review (#648) for PR #3908 on `fix/3905-discover-check-channels`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py`
- `packages/scrapers/tests/test_discover_vpn_wait.py`
- `packages/scrapers/tests/test_load_missing_county_channels_selection.py`
- `packages/scrapers/tests/test_searched_channel_gate_3905.py`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `e84cee48b378`.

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
