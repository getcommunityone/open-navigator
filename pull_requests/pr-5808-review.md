---
pr: 5808
issue: 5807
branch: feat/5807-youtube-home-fallback
title: "feat(scrapers): YouTube uses the home line while the VPN is down, and goes back when it returns (#5807)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: Claude Opus 5.6 (author of the change)
head_sha: b40c24e47cef8ac76a6452efa1bd6bdeed507c0a
verdict: approve-with-nits
---

## Summary

The YouTube guard used to stop every job when the VPN was off. It now waits 90 seconds, then allows the home line until the VPN is back. The owner decided this on 2026-12-30.

## Scope of Change

- `vpn_guard.py`: the home line, the 12-hour rest after a refusal, and the command line's exit code.
- Callers report a refusal with `note_youtube_refusal`: channel pages, channel feeds, audio, captions (two loaders) and the shared page reader.
- One clause in `AGENTS.md`, two docs pages, 8 tests.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- A one-off command started with the VPN off waits 90 seconds before its first request.
- The Data API (`googleapis.com`) was never behind this guard, and that hasn't changed.
- A run that reads captions in bulk can get the home address refused by YouTube. The 12-hour rest limits that, and doesn't prevent the first refusal.

## Rules checked

- A 403 or 429 still means back off, then stop. It is never retried on another line.
- One request at a time and the pauses between requests are unchanged.
- The rest is a file on this machine that holds the refusal's text only: no address, cookie or key.
- 476 tests pass in the 31 files that use the guard.
