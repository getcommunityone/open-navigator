---
pr: 1923
branch: fix/1914-channel-says-gaps
title: "fix(youtube): channel_says checks channels titles miss, and stops misreading mentions and own-name hosts"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 45728625b9065c73e29910174a6d025316885b76
verdict: approve
---

# PR Review: fix(youtube): channel_says checks channels titles miss, and stops misreading mentions and own-name hosts

## Summary

Automated review (#648) for PR #1923 on `fix/1914-channel-says-gaps`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/channel_government_mismatch.py`
- `packages/scrapers/tests/test_channel_says_gaps_1914.py`
- `web_docs/docs/data-sources/youtube-discovery.md`

## CI Status

See the PR checks on `45728625b906`.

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
