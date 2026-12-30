---
pr: 5665
branch: fix/5664-discover-wasted-searches
title: "fix(discover): stop asking YouTube after the daily limit, and search shared-host places by name"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: bd36b235a2b1d11faeecf3e7afcb566201584019
verdict: approve
---

# PR 5665 review

## Summary
Discover asks YouTube once per key after the day's searches are spent, and searches places on shared website hosts by name.

## Scope of Change
- `load_missing_county_channels.py` (one key pool per run), `youtube_channel_discovery.py` (the shared-host list), a new test file and one doc page. No table, route or screen changes.

## Checks
- A key set aside for a minute (YouTube's per-minute limit) comes back by itself, because the pool checks the time on every call.
- The pool has a lock, so sharing it between passes is safe.
- Hosts match whole names: `cityofx.com` is not `x.com`. A town's own subdomain on a government site other than the listed ones is unchanged.
- Fewer calls after a 429, which is what our scraping rule asks for.

## Findings
- Blocking: none.
- Places already searched by a shared host keep their 60-day stamp and get the name search after that.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.
