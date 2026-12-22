---
pr: 4611
branch: fix/4609-drive-confidential-at-root
title: "fix(drive): keep the confidential Drive folders at the top of My Drive"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve
---

# PR Review: fix(drive): keep the confidential Drive folders at the top of My Drive

## Summary

Points the backup setup and the app-table backup docs back at the owner's confidential folders at the top of My Drive.
Records the exception in `AGENTS.md` and the path test. It undoes the part of #4378 that would have made a second,
empty backup folder under `CommunityOne` and asked the owner to move the real one. Nothing blocks the merge.

## Scope of Change

- Files changed: 9, plus this review. Areas: Makefile, packages (hosting docstring, core-lib test), web_docs, agents.
- Range reviewed: `origin/main...HEAD`, by the session that wrote the change (no separate reviewer).

## CI Status

Read on the pull request before merging.

## Scans (secrets, fabricated data, personal data, destructive data changes)

All clean. No Drive folder is moved, shared or deleted.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The test file keeps its #622 name although it now also carries #4609's exception. Renaming it would break the
  `AGENTS.md` link for no gain.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #4609 |
| Conventional Commits | Yes | |
| Docs | Yes | Backups, quickstart, release history and data requests updated |
| Tests | Yes | New cases: the confidential folders pass, other top-level folders still fail |

## Test Coverage

The path test, backup setup test (#4377), and the backup and Neon sync tests: all passed locally.

## Verdict

**approve**
