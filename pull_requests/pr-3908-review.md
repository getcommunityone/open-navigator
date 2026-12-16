---
pr: 3908
branch: fix/3905-discover-check-channels
title: "fix(discover): check search hits before saving them, and skip places with no government"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: claude-code (independent read plus author fixes)
head_sha: 05538125a001184de656d42bf6dbf71935dfa6f9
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

An independent reviewer ran the check on about 40 inputs. Fixed on this branch, each with a test:

- State codes that are ordinary words ("in", "or", "me", "ok", "hi") counted as naming the state.
- A county's schools, sheriff or library passed as the county.
- "Rome GA City Government" and similar titles were refused.

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix

None left.

### 🟢 Nits

- "Saint Marys" and "St. Marys" are not treated as the same name, so that channel is refused and listed in `rejected_candidates`.

## Local checks

- `pytest packages/scrapers/tests`: 1,103 passed, 2 skipped before the review fixes; the 425 channel and Discover tests passed after them.
- `ruff check` on the changed files: only the two findings already on main (BLE001, PLW1510).
