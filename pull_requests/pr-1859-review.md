---
pr: 1859
branch: fix/1854-channel-says
title: "fix(youtube): the wrong-town check reads the channel's own description and website"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: c8c90d5ca42cf64a9440dbcbef7fe108dd5d628f
verdict: approve
---

# PR Review: fix(youtube): the wrong-town check reads the channel's own description and website

## Summary

Automated review (#648) for PR #1859 on `fix/1854-channel-says`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/channel_government_mismatch.py`
- `packages/scrapers/src/scrapers/discovery/channel_says.py`
- `packages/scrapers/src/scrapers/youtube/channel_about_fetch.py`
- `packages/scrapers/tests/test_channel_says_1854.py`
- `web_docs/docs/data-sources/youtube-discovery.md`

## CI Status

See the PR checks on `c8c90d5ca42c`.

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
