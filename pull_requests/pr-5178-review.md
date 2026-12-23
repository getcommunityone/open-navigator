---
pr: 5178
branch: perf/2345-lock-safe-loaders-5
title: "perf(db): move four loaders' start-up CREATE INDEX onto lock-safe ensure_index (#2345)"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-overnight (coordinator)
head_sha: 2a98d87d050b911a3ae53e1df0a631f9c4e2b878
verdict: approve
---

# PR Review: lock-safe index creation for four loaders

## Summary
Four loaders (meeting_digest, official_mentions, news paste_store, meeting_source_history) drop their inline
`CREATE INDEX IF NOT EXISTS` and call `core_lib.db.lock_safe.ensure_index` after the table DDL. Index names and
definitions are unchanged; the helper reads the catalog first and creates CONCURRENTLY with lock_timeout and retry.

## Scans
Secrets: none. Fabricated data: none. Personal data: none. Destructive changes: none (no drops, no data touched).

## Findings
- 🔴 Blocking: none.
- 🟡 Should fix: none.
- Checked: the official_mentions connection is autocommit, which `ensure_index` handles; the other three commit the table DDL first.

## Nits
- Ruff reports existing findings (UP045, FURB167) in official_mentions.py and meeting_source_history.py, none on changed lines.

## Checks
Local: new tests plus 60 existing tests pass. CI is read before merge.
