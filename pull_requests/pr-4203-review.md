---
pr: 4203
branch: docs/4202-private-backups-folder
title: "docs(backups): the Drive backups folder is private, and how to share one file"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (Claude Code), self-review
verdict: approve-with-nits
---

# PR Review: private backups folder

## Summary

Docs only. Removes every link to the Drive backups folder and explains how to share one file instead. Closes #4202.

## Scans

- Secrets, personal data, fabricated data, destructive changes: clean.

## Checks

- No page under `web_docs/`, the README or the `Makefile` holds either folder link any more (searched by folder ID).
- The sharing steps match the `Makefile`: `backup-neon` leaves out `PII_EXCLUDE_TABLES` and writes
  `neon_serving_<label>_<date>_<sha>.dump`; `restore-neon` reads `snapshots/<label>/` and restores into
  `open_navigator_serving`.

## Findings

### 🔴 Blocking

None.

### 🔵 Nits

- The sharing steps have not been run end to end with a second person.
