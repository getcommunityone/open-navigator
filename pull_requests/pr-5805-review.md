---
pr: 5805
issue: 5804
branch: fix/5804-archive-home-line
title: "fix(ingestion): archive.org readers try the home line when the VPN connection fails (#5804)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: Claude Opus 5.6 (author of the change)
head_sha: 90be0c5081e1c0e8c7ebd47dad7c844fae147d6b
verdict: approve-with-nits
---

## Summary

A connection web.archive.org drops over the VPN gets one try over the home line, with the helper civic sites already use. Nothing changes with no VPN or on GitHub.

## Scope of Change

- `local_news.py`: one call in `Wayback.get`; the government documents reader inherits it.
- Both `ia-*` workflows: `packages/scrapers/src` on the path, since the module now imports the helper.
- Tests: the retry, a home line that fails too, and no retry after a 403. Tests never send a real request over the home line.
- Docs: where to run it, and the signed-in comparison.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- A dropped connection can also mean the archive is busy. The run still stops after three in a row, and the home line is tried once per request, still at least 2.5 seconds apart.
- The signed-in comparison is 8 towns, one try each way. It shows no gain, not that signing in is worse.

## Rules checked

- Identifies as `open-navigator`; one request at a time; 403 and 429 are never retried on another line.
- Google and YouTube stay excluded in the helper.
- No key, token or home address is in the code, the docs or the logs quoted.
- 72 tests pass, `ruff check` is clean, and the import was tried with the workflows' own path.
