---
pr: 4109
branch: feat/1775-drive-upload
title: "feat(hosting): copy the private runtime-table backup to Google Drive"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: Claude Opus 5.5 (the author session, cloud worker 2)
verdict: approve
---

# PR Review: copy the private runtime-table backup to Google Drive

## Summary
Adds `--upload-drive` to `hosting.backup.runtime_tables`: the dated dump is copied into the Google Drive for Desktop
folder named by `RUNTIME_BACKUP_DRIVE_DIR`, with the same 30-day pruning there, and skipped with a warning when over
Drive's 750 GB daily upload limit. The folder is checked before any dump. This follows the owner's 2026-12-16 decision
on #1775. Refs #1775: the schedule and a real restore need the owner's machine.

## Scope of Change
- Files changed: 3 (+ this review)
- Areas touched: packages (hosting), web_docs
- Range reviewed: `origin/main..feat/1775-drive-upload`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No credential is read or written; the only setting is a folder path. Test URLs use a fake password.
- Fabricated data: clean.
- Personal data: the dump holds names and emails by design (the owner chose a private Drive). The command refuses a
  Drive folder inside the repository, as it already did for `--out`; the doc says to use a folder only the owner opens.
- Destructive: deletes only this command's own `runtime_tables_*.dump` files older than the keep window, in the Drive
  folder; nothing is deleted on Drive when the copy is skipped. The database is only read.

## Findings
- Blocking: none.
- Should fix: none.
- Nits: none.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Owner decision recorded | Yes | Drive and a daily read-only run, #1775 comment 2026-12-16 |
| Agents never handle the Drive credentials | Yes | Drive for Desktop holds the sign-in |
| Our users' data kept private | Yes | refuses in-repo folders; private Drive folder |
| Docs with the change | Yes | `deployment/backups.md` |

## Test Coverage
8 new tests (copy and prune, over-limit skip and warning, missing setting, missing folder, in-repo folder, dry run, no
flag, the limit) plus the 9 existing backup tests: 17 passed locally.

## Verdict
approve
