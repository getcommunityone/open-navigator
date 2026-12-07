---
pr: 2340
branch: fix/2339-loader-no-lock-on-start
title: "fix(openpublica): loader start takes no table lock when its columns already exist"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-opus-5-5
head_sha: bd6aef7014a13ccd3a41f6904edfc44a1ea77dd8
verdict: approve
---

# PR Review: loader start takes no table lock when its columns already exist

## Summary

`bootstrap` skips existing columns and runs needed DDL with a 5 s `lock_timeout`, retrying every 30 s for up to
30 minutes, so a loader start never queues behind (or blocks) a long reader of the bronze tables.

## Scans

- Secrets, fabricated data, personal data, destructive changes: none.

## Checks

- Only `OperationalError` mentioning a lock timeout is retried; anything else still raises.
- Non-column DDL (`CREATE TABLE/INDEX IF NOT EXISTS`, the FK `DO` block) also gets the short lock timeout.
- 26 tests pass; ruff clean. Seen live: "Table busy ... retrying in 30 s" during another session's dbt build.

No findings.
