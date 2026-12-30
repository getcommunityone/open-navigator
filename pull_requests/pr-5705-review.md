---
pr: 5705
branch: fix/5677-caption-tries
title: "fix(youtube): stop spending caption requests on meetings not held yet, and stop on a 403 (#5677)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 289736dad9f24340e2079f194f71743fe6b53c60
verdict: approve
---

# PR Review: fix(youtube): stop spending caption requests on meetings not held yet, and stop on a 403 (#5677)

## Summary

Automated review (#648) for PR #5705 on `fix/5677-caption-tries`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/continuous.py`
- `packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py`
- `packages/scrapers/systemd/youtube-new-videos.service`
- `packages/scrapers/tests/test_caption_tries_5677.py`
- `packages/scrapers/tests/test_youtube_continuous_4444.py`
- `web_docs/docs/development/youtube-continuous-crawl.md`

## CI Status

See the PR checks on `289736dad9f2`.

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
