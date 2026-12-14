---
pr: 3488
branch: fix/3485-ytdlp-fallback-formats
title: "fix(youtube): the loader's yt-dlp fallback keeps videos whose formats need YouTube's JS challenge"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 0227acd05cd129b5e75e1860ff9d4d3781f05c5c
verdict: approve
---

# PR Review: fix(youtube): the loader's yt-dlp fallback keeps videos whose formats need YouTube's JS challenge

## Summary

Automated review (#648) for PR #3488 on `fix/3485-ytdlp-fallback-formats`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/scrape_youtube_channels.py`
- `packages/scrapers/tests/test_youtube_ytdlp_opts.py`

## CI Status

See the PR checks on `0227acd05cd1`.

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
