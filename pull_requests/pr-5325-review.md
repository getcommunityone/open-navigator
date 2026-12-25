---
pr: 5325
branch: fix/5317-bound-priority-catalog-lock
title: "fix(scrapers): bound catalog runtime and yield youtube.lock overnight"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 8066767a212cf1132a631e69f02105a1fb6dbb88
verdict: approve
---

# PR Review: fix(scrapers): bound catalog runtime and yield youtube.lock overnight

## Summary

Automated review (#648) for PR #5325 on `fix/5317-bound-priority-catalog-lock`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/scripts/youtube_run_priority_states_last_n.sh`
- `packages/scrapers/src/scrapers/youtube/lock_window.py`
- `packages/scrapers/tests/test_youtube_lock_window_5317.py`
- `web_docs/docs/development/youtube-continuous-crawl.md`

## CI Status

See the PR checks on `8066767a212c`.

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
