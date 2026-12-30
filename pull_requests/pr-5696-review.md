---
pr: 5696
branch: feat/5464-scheduled-warehouse-backup
title: "feat(backup): the warehouse copies itself to Google Drive every night in the quiet hours (#5464)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: three independent subagent reviews, and the coordinator
verdict: approve
---

# PR Review: feat(backup): the warehouse copies itself to Google Drive every night in the quiet hours (#5464)

## Summary

A systemd timer copies the local warehouse to the owner's private Google Drive folder every night from 10:00 p.m. to
1:50 a.m. Central, a part at a time, and picks up the next night where it stopped. The first review said request-changes: two
findings meant the timer would have copied nothing, or left out tables that can't be made again. Both are fixed, with the
eight others, each with a test where a test can show it. Two more independent reviews of the rewritten module
each found one more kind of table that would have been left out. Both are fixed too.

## Scope of Change

- Files changed: 8 (`packages/hosting`, `web_docs`, this review)
- Areas touched: packages (a new module, its tests, two systemd units), web_docs
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| Backend Tests | failed on the first push (a made-up Drive path in the new tests broke the folder rule of #622); fixed, see the PR's checks |
| Others | see the PR's checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: the automatic scan matched a database address in the new test file. It is a stand-in (`user:secret@localhost`) that
  one test uses to prove the password never reaches a command line or an alert. Not a credential.
- Fabricated data, personal data: clean. The copy holds personal data, so it goes only to a folder that nobody but the owner
  can open, and the run stops if that changes.
- Destructive data changes: none. The job only reads the database, deletes nothing on Drive, and removes a local part only after
  Google's server reports the same size and SHA-256.

## Strengths

- It was run for real for ten minutes, and what it sent was restored from Drive and compared, row counts included.
- The model files decide what dbt can make again, so a table nobody listed is copied rather than skipped.

## Findings

### 🔴 Blocking (Critical)

First review, both fixed:

1. `warehouse-backup.service`: the timer's `PATH` finds rclone 1.60.1, which refuses the folder check, so nothing would ever have
   been copied. `rclone_bin()` now takes the newest one and stops with an alert below 1.66. Checked with the timer's own `PATH`.
2. `full_pieces.py`: tables outside `bronze` that loaders write, or that models only add to, were left out as if dbt could make
   them. The copy now takes every table except those dbt rebuilds whole and without loss: 872 tables, 220 GB, instead of 439.

### 🟡 Should fix (Important, non-blocking)

First review, all fixed:

1. An upload refused four times ended the night as "Time is up", with no alert. It is now a failure.
2. A table missing when a bundle was copied was skipped and the piece called done. `pg_dump` now runs with `--strict-names`, and
   every table has to be in the archive.
3. The plan was fixed on the first night. New tables are now added each night, and the structure is copied again at the end.
4. A stop from systemd sent no alert. It does now.
5. A start after 1:50 a.m. would have run towards the next night. It now does nothing outside the window.
6. `--schemas` was ignored in a round under way. It is gone; `--everything` starts a full copy.
7. A full disk or a database error ended the night on the same piece every time. It now counts as that piece's failure.
8. The restore steps never checked the copy was whole. `--check` does, before and after the restore.

Second review, all fixed (its one blocking finding was that 203 tables tagged `protected_after_drop`, 121 GB, were left out as if a rebuild
could bring them back; they are copied now):

1. A stop while an upload waited to try again took up to five minutes. It now ends at once, so the alert goes out.
2. A table added after the last structure was copied could not be put back. It now waits for the next round.
3. Marts that only add rows by default were taken for rebuilt ones. Only a model that plainly says `table` is left out.

Third review, all fixed (its one blocking finding was that `civic_jurisdiction` and `meeting_document` were left out although a macro puts
their own old rows back; any model that calls such a macro is copied now, and so is a name that two dbt schemas hold):

1. A table too big for the free disk space stopped the night. The others now go on, `--dry-run` says which don't fit, and the alert names it.
2. `--check` failed on a round recorded before removed tables were noted.
3. The indexes could be copied before the last structure. They wait for it now.
4. A part cut short by a power loss was tried for ever. It is dumped again, or left for a person when other parts are already on Drive.

### 🔵 Nits / suggestions (Minor)

- Parts of a failed dump stay on the local disk until the piece is tried again, which writes over them. `--status` counts them.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #5464`, story OPS-5.1 |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | `python -m hosting.backup.full_pieces` |
| Docs | Yes | `backups.md`, `start-all.md`, `data-size-and-storage.md` |
| Telemetry and logging | Yes | `loguru`; alerts carry no log text |
| Tests | Yes | 45 tests in `test_full_pieces_backup_5464.py` |
| Shared libraries | Yes | A new module; nothing else imports it |

## Test Coverage

- 45 tests pass locally, with a stand-in for Drive and for `pg_dump`.
- Restored from Drive into a throwaway Postgres: the structure, the sequences, a bundle of 27 tables (2,120,532 rows) and a bundle in
  two parts, the second time with the exact steps of the backup page.
- Not tested yet: restoring the indexes and keys, and a whole copy. The first whole copy needs a few nights.

## Verdict

**approve.** Nothing blocking is left.
