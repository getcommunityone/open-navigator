---
pr: 5705
branch: fix/5677-caption-tries
title: "fix(youtube): stop spending caption requests on meetings not held yet, and stop on a 403 (#5677)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: an independent subagent, then the coordinator on the fixes
verdict: approve
---

# PR Review: fix(youtube): stop spending caption requests on meetings not held yet, and stop on a 403 (#5677)

## Summary

The nightly captions pass asked for videos that can't answer: meetings not held yet, streams still live, and videos that said
"no captions" the day before. It now leaves those out, remembers a real "no captions" for 3 or 30 days, and stops on a 403. The
independent review said request-changes with two blocking findings. Both are fixed and were read again.

## Scope of Change

- Files changed: 7 (`packages/scrapers`, one systemd unit, one docs page, this review)
- Range reviewed: `origin/main..HEAD`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Clean. The only write to existing rows fills `duration_minutes` where it is empty or 0.

## Strengths

- A wrong "no captions" would hide a meeting for a month, so any answer the code isn't sure of is not recorded.
- The queries were run read-only on the real tables: 216,384 videos to ask, 382 waiting, 824 not held yet. The list takes 20 s.

## Findings

### 🔴 Blocking (Critical)

Both fixed:

1. A 403 on a caption request came back as "no transcript", so the pass went on asking. It now raises `BlockError`, which pauses
   and then stops the pass, as a 429 does.
2. A recorded meeting whose title has a wrong, later date was never asked for. A video with a length is now always asked for: 39
   such videos.

### 🟡 Should fix (Important, non-blocking)

None left.

### 🔵 Nits / suggestions (Minor)

- With `--max-history-captions`, the pass waits one delay more after its last request.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #5677` |
| Scraping rules | Yes | One request at a time, through the VPN guard, and it stops on a 403 or 429 |
| No fabricated data | Yes | |
| Docs | Yes | `youtube-continuous-crawl.md` |
| Tests | Yes | `test_caption_tries_5677.py`, `test_youtube_continuous_4444.py` |

## Test Coverage

- 66 tests pass locally. The pace itself was measured on the real queue: 180 meetings saved an hour against 43 (#5677).

## Verdict

**approve.** Nothing blocking is left.
