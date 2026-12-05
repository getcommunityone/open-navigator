---
pr: 1862
branch: fix/1854-channel-description-host-check
title: "fix(youtube): compare channel description and website host in mismatch checker"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 1a1acfc4daa3d22f2501f8124023cb8568d77cd8
verdict: request-changes
---

# PR Review: fix(youtube): compare channel description and website host in mismatch checker

## Summary

Automated review (#648) for PR #1862 on `fix/1854-channel-description-host-check`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/channel_government_mismatch.py`
- `packages/scrapers/src/scrapers/youtube/backfill_channel_metadata_from_api.py`
- `packages/scrapers/tests/test_backfill_channel_metadata_from_api.py`
- `packages/scrapers/tests/test_channel_government_mismatch.py`

## CI Status

See the PR checks on `1a1acfc4daa3`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
