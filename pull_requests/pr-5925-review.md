---
pr: 5925
branch: feat/5924-most-replayed
title: "feat(youtube): find the most replayed moments of a video (#5924)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: fcb533a18df5ac79b3c40f251d6e6cf957d82360
verdict: approve
---

# PR Review: feat(youtube): find the most replayed moments of a video (#5924)

## Summary

Automated review (#648) for PR #5925 on `feat/5924-most-replayed`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/staging/_sources_youtube_viral.yml`
- `packages/scrapers/src/scrapers/youtube/viral_signals.py`
- `packages/scrapers/tests/test_viral_signals.py`
- `web_docs/docs/development/viral-topic-signals.md`

## CI Status

See the PR checks on `fcb533a18df5`.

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
