---
pr: 4378
branch: chore/622-drive-under-communityone
title: "chore(drive): keep every Google Drive folder under CommunityOne"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: chore(drive): keep every Google Drive folder under CommunityOne

## Summary

Moves every Google Drive path the repository names from the top of My Drive into `CommunityOne/`, adds the rule to
`AGENTS.md`, and adds a test that checks tracked files. The one change in running code is `colab_io.DRIVE_ROOT`. The
existing Colab results are already at the new path, and the old folder holds no files. Nothing blocks the merge.

## Scope of Change

- Files changed: 16, plus this review
- Areas touched: packages (core-lib tests, llm, hosting, scrapers), web_docs, Makefile, agents
- Range reviewed: `origin/main...HEAD`, by the session that wrote the change (no separate reviewer)

## CI Status

Read on the pull request before merging. All required checks must pass on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. Fabricated data: clean. Personal data: clean.
- Destructive: clean. No file or Drive folder is moved or deleted by this change.

## Strengths

- `make setup-backup-drive` stops when the backups are still in the old folder, so it can't start a second, empty one.
- The path test failed before the change and passes after it.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- `Makefile`, `setup-backup-drive`: the link lands inside the tracked `open-navigator-backups/` directory, so backups
  stay on the local disk. Reproduced with `ln -sfn`. It was there before this change; filed as #4377.

### 🔵 Nits / suggestions (Minor)

- `data-requests.md` says the folder is inside `CommunityOne`. That is true once the owner's folder is moved. The link
  uses the folder's id, so it works either way.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #622, with a dated addition for the wider scope |
| Conventional Commits | Yes | |
| New Python in `packages/` | Yes | Only a test was added |
| Docs | Yes | Backups, quickstart, Colab guides and data requests updated |
| Tests | Yes | New path test |

## Test Coverage

- Run locally: core-lib tests and the Colab, backup and Neon sync tests, 395 passed, 1 skipped.
- `make setup-backup-drive` run against a fake Drive folder, before and after the move.
- Not run: a real Colab session.

## Verdict

**approve-with-nits**
