---
pr: 5808
branch: feat/5807-youtube-home-fallback
title: "feat(scrapers): YouTube uses the home line while the VPN is down, and goes back when it returns (#5807)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 3c4cbc55a1b45701aa9d6a3ceef2d48676fbbf83
verdict: approve
---

# PR Review: feat(scrapers): YouTube uses the home line while the VPN is down, and goes back when it returns (#5807)

## Summary

Automated review (#648) for PR #5808 on `feat/5807-youtube-home-fallback`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `packages/scrapers/src/scrapers/discovery/scrape_http.py`
- `packages/scrapers/src/scrapers/youtube/backfill_jurisdiction_transcripts.py`
- `packages/scrapers/src/scrapers/youtube/channel_page_proof.py`
- `packages/scrapers/src/scrapers/youtube/continuous.py`
- `packages/scrapers/src/scrapers/youtube/download_meeting_audio.py`
- `packages/scrapers/src/scrapers/youtube/vpn_guard.py`
- `packages/scrapers/src/scrapers/youtube/youtube_channel_page.py`
- `packages/scrapers/tests/test_youtube_vpn_guard.py`
- `web_docs/docs/development/batch-jobs-discover.md`
- `web_docs/docs/development/youtube-continuous-crawl.md`

## CI Status

See the PR checks on `3c4cbc55a1b4`.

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
