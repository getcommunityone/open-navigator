---
sidebar_position: 17
title: Backups
description: What each backup command copies, where the file goes, how long it is kept, how to restore it, and and the private command for the tables the live app writes.
---

# Backups

This page says what is backed up today, where each file goes, how long it is kept and how to restore it. It also says
what is **not** backed up yet: the tables the live app writes. The commands are the `backup*` and `restore*` targets
in the [`Makefile`](https://github.com/getcommunityone/open-navigator/blob/main/Makefile); the
[quickstart](../quickstart.md#database-backups) covers the one-time Drive setup. Tracking issue:
[#1775](https://github.com/getcommunityone/open-navigator/issues/1775).

How big everything is, and where each kind of data should live:
[Data size and storage](../development/data-size-and-storage.md).

## What each command copies

| Command | Copies | Personal data in the file? | Where it goes |
| --- | --- | --- | --- |
| `make backup VERSION=<label>` | The whole local warehouse (`open_navigator` and `openstates`) | Yes: the **local** copies of the app tables | `open-navigator-backups/` (a Drive folder only the owner can open) |
| `make backup-public VERSION=<label>` | The local `public` schema, leaving out `PII_EXCLUDE_TABLES` | No | `open-navigator-backups/` |
| `make backup-neon VERSION=<label>` | The live Neon database, leaving out `PII_EXCLUDE_TABLES` (since 16 December 2026) | No | `open-navigator-backups/` |

A semver label (`v1.5.0`) files the dump under `releases/<label>/`; any other label files it under
`snapshots/<label>/`.

`PII_EXCLUDE_TABLES` (in the `Makefile`) lists the tables the running app owns: accounts and OAuth state, saved
places and feed settings, contact messages, readers' answers (`stance_response`, `stance_choice_response`), person
claims and edits, alert and email records, obituary partners and notices, and the views over them. A test keeps it
equal to `RUNTIME_OWNED` in `packages/hosting/src/hosting/neon/sync_public_to_neon.py`, and another fails if
`backup-neon` or `backup-public` stops leaving the list out
(`packages/hosting/tests/test_neon_sync_data_center_tables.py`).

## Who can open the folder

Only the owner. `open-navigator-backups`, at the top of the owner's My Drive, holds full warehouse copies, which
include accounts and other app tables. It stays there, outside `CommunityOne` (owner, 2026-12-18, #4609). Never turn on
"Anyone with the link" for it: every file inside opens with it. To give someone data,
[share one `make backup-neon` file](../quickstart.md#share-a-snapshot-with-a-collaborator) with their email address.

## How long it is kept

Nothing deletes old `make backup-*` dumps, and nothing runs on a schedule. Every dump is made by hand and stays in the
Drive folder until a person removes it. The app-tables command below keeps 30 days of its own files.

## How to restore

Each restore goes into a **local** database, never production:

- `make restore-neon VERSION=<label>` restores a Neon dump into a separate local database, `open_navigator_serving`
  (`NEON_RESTORE_DB`), which the API can read through `NEON_DATABASE_URL_DEV`.
- `make restore-public VERSION=<label>` restores the local `public` schema; its views read `gold`, so restore the full
  backup first if `gold` is missing.
- `make restore VERSION=<label>` restores the full warehouse (development only).

A restore of one day's file into an empty database has not been tried and written down yet (#1775).

## The app's own tables: a private backup command

The tables the live app writes (`PII_EXCLUDE_TABLES`) are in **no** `make backup-*` file of the live database.
`backup-neon` leaves them out on purpose, so a snapshot can be shared without personal data. Before #1775 it dumped
them in a file that said "no PII".

`python -m hosting.backup.runtime_tables` (16 December 2026, #1775) is the private complement. It dumps **only** those
tables, read from `RUNTIME_OWNED`, so the list can't drift from the one the publish step and the `Makefile` use:

```bash
# See the command and what would be deleted; runs nothing
python -m hosting.backup.runtime_tables --target prod --out /path/to/private/folder --dry-run
# Dump today's file and delete this command's own files older than 30 days
python -m hosting.backup.runtime_tables --target prod --out /path/to/private/folder --keep-days 30
```

- `--target prod` reads `NEON_DATABASE_URL`, `--target dev` reads `NEON_DATABASE_URL_DEV`, and `--database-url`
  overrides both. The pooler host is swapped for the direct one, as `backup-neon` does.
- It writes `runtime_tables_<target>_<YYYY-MM-DD>.dump` (`pg_dump -Fc`, no owners or grants). A failed dump leaves no
  file and deletes nothing.
- It then deletes only its own files (`runtime_tables_*.dump`) in that folder dated more than `--keep-days` ago. It
  never touches any other file.
- It only reads the database, and never prints the password.
- **The file holds names, emails and phone numbers.** The command refuses a folder inside the repository checkout, so
  the file can't be committed by mistake. Keep it in a private place only the owner can open, never in a shared or
  public folder.

### Restoring the app's tables

Into an empty local database, never production:

```bash
createdb -h localhost -p 5433 runtime_restore_check
pg_restore --no-owner --no-privileges -h localhost -p 5433 -d runtime_restore_check \
  /path/to/private/folder/runtime_tables_prod_2026-12-16.dump
psql -h localhost -p 5433 -d runtime_restore_check -c 'SELECT count(*) FROM public.stance_choice_response'
dropdb -h localhost -p 5433 runtime_restore_check   # when done: it holds personal data
```

The views over these tables (`follow_daily_count`, `email_subscription_daily_count`) are restored with them.

### Copying it to Google Drive (owner's choice, 16 December 2026)

The owner chose their own Google Drive for the private files, and said a daily job may read the live database for
this, read-only, as long as each dump fits Google Drive's daily upload limit (750 GB per account).

```bash
# Once, in the .env of the machine that runs the job: a folder Google Drive for Desktop syncs, outside the repository
RUNTIME_BACKUP_DRIVE_DIR="/mnt/i/My Drive/open-navigator-private"

python -m hosting.backup.runtime_tables --target prod --out /path/to/private/folder --upload-drive
```

- `--upload-drive` copies the finished dump into `RUNTIME_BACKUP_DRIVE_DIR` (through a `.partial` file), then deletes
  this command's own files there older than `--keep-days` (30). Drive for Desktop syncs the folder off the machine,
  the same way `make backup` works. The Drive sign-in stays in the Drive app; the command reads only the folder path,
  never a credential.
- It checks the folder before dumping: if the setting is missing, the folder doesn't exist (the drive isn't mounted),
  or it is inside the repository, it stops and nothing is dumped.
- If a dump is over the daily upload limit (`--drive-daily-limit-bytes`, default 750 GB), it is not copied. The
  command logs a warning and still exits 0; the local dump stays and nothing on Drive is deleted.
- Use a folder only the owner can open. The file holds names, emails and phone numbers.

## Still open on #1775

Each needs the owner's machine or the live database:

- **The daily schedule** that runs the command above with `--upload-drive` on the owner's machine, with
  `RUNTIME_BACKUP_DRIVE_DIR` set.
- **One restore of a real day's file** into an empty database, following the steps above, with the date and result
  added to this page. The steps have not been run on a real file yet.
