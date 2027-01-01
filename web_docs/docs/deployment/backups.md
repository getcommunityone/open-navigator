---
sidebar_position: 17
title: Backups
description: The nightly copy of the warehouse to Google Drive, what each backup command copies, where the file goes, how long it is kept, how to restore it, and the private command for the tables the live app writes.
---

# Backups

This page says what is backed up today, where each file goes, how long it is kept and how to restore it. It also says
what is backed up apart from the rest: the tables the live app writes. The `make` commands are the `backup*` and `restore*` targets
in the [`Makefile`](https://github.com/getcommunityone/open-navigator/blob/main/Makefile); the
[quickstart](../quickstart.md#database-backups) covers the one-time Drive setup. Tracking issue:
[#1775](https://github.com/getcommunityone/open-navigator/issues/1775).

How big everything is, and where each kind of data should live:
[Data size and storage](../development/data-size-and-storage.md).

## The nightly copy of the warehouse

`warehouse-backup.timer` copies the local warehouse to Google Drive **every night from 10:00 p.m. to 1:50 a.m. Central**,
the quiet hours before the nightly jobs start at 2:05 (owner, 30 December 2026,
[#5464](https://github.com/getcommunityone/open-navigator/issues/5464)). The first full copy should take three to five nights. A new one
starts seven days after the last one finished.

It replaces a hand-run script that stopped at piece 53 of 76 on 18 December 2026 and told nobody. **The newest full
backup before it is from 2 December 2026** (31.6 GB on Drive).

- **What it copies:** every table except the ones dbt makes again **whole** from the others. That is all of `bronze`,
  `seeds`, `public`, `snapshots` and any new schema, and in `gold`, `intermediate` and `staging`: tables a loader writes,
  models that add to their own rows, and models tagged `protected_after_drop`. Those last ones hold about 121 GB, and a rebuild would lose rows, because
  what they were made from is gone or partial. The model files decide, and a table is left out only when its model says
  `materialized='table'`, so a table nobody thought of is copied. Scratch schemas are left out. The structure, indexes and
  keys are those of the whole database. On 30 December 2026 that was 872 tables, 220 GB in the database. `--everything` adds
  the rest, about 20 GB.
- **Not copied:** the `openstates` database, which can be downloaded again, and `data/cache`.
- **Where it goes:** `open-navigator-backups/db/source_data_<date>/` on the owner's Drive. The run stops if anyone but
  the owner can open the folder.
- **What proves a copy is good:** each file is read back before it is sent, its rows are counted and every table has to be
  in it. Its size and SHA-256 are compared with Google's after it arrives. Only then is the local file removed.
- **It deletes nothing on Drive** and never writes over a file that differs. A person removes old copies.
- **If a night ends early,** the next one sends only what is missing. The source tables that changed most go first. Each
  night also adds the tables made since the copy began.
- **Disk room:** a piece is copied only when 20 GB stays free on the Linux disk and 12 GB on C:. The rest of the round goes on
  without it, and the night ends with an alert that names the pieces left out.
  - The Linux disk is one big file on C:. Room that file already has, and Linux doesn't use, is not new on C:. Measured on
    January 1, 2027 (#6016): the file was 641 GB with 556 GB in use, and writing a 4 GB file in Linux grew it by 0 MB and took
    0 MB from C:. So half of that spare room is counted as free. If the file can't be found, or there are two, none is.
  - While a piece is written, the room is checked every 64 MB. If either disk falls under its floor, the piece stops, its
    files are removed and the next night tries again.
- **It never blocks a rebuild for long:** it holds the dbt build lock while it reads a piece, and lets go while it uploads.
- **It tells you.** One [job alert](../development/job-alerts.md) when a run fails or is stopped, when a copy finishes, and
  when a copy is still unfinished after ten nights.

```bash
python -m core_lib.systemd_units install warehouse-backup   # install and turn on
python -m hosting.backup.full_pieces --status               # how far the copy is
python -m hosting.backup.full_pieces --dry-run              # the pieces and their size; copies nothing
python -m hosting.backup.full_pieces --until 14:00 --alert   # a run in the day: give the time it must end, at most 4 hours away
journalctl --user -u warehouse-backup.service -n 20         # what happened
systemctl --user disable --now warehouse-backup.timer       # turn off
```

The record of each copy is `~/projects/open-navigator-private-backup/source_data_<date>/state.json`: every piece with its
tables, rows, size and SHA-256. A copy of the record goes to Drive when the round is whole.

### Restoring the nightly copy

Into an empty Postgres of its own, never the warehouse. A whole copy needs about 35 GB for the download (the full backup of
2 December was 31.6 GB) and 250 GB for the restored tables and indexes; on this machine that grows the Linux disk file on `C:`, so check the room there first.

Prove the download is whole before restoring it. Then load the structure, the data and the indexes, and compare every
table's rows with what was copied:

```bash
W=$(mktemp -d); PG=/usr/lib/postgresql/16/bin; R=/usr/lib/postgresql/17/bin/pg_restore
rclone copy gdrive-work:open-navigator-backups/db/source_data_20261230 "$W/drive"
python -m hosting.backup.full_pieces --check "$W/drive" || echo "STOP: this copy is not whole"

$PG/initdb -D "$W/data" -A trust -U check
$PG/pg_ctl -D "$W/data" -o "-k $W -c listen_addresses=''" -l "$W/log" -w start
DB="host=$W user=check dbname=postgres"
load() { cat "$W/drive/$1".dump.* | $R --no-owner --no-privileges "${@:2}" -d "$DB"; }
load 98_structure_at_the_end
for piece in 01_sequences $(ls "$W/drive" | grep '__' | sed 's/[.]dump[.][0-9]*$//' | sort -u); do load "$piece" --data-only; done
load 99_indexes_and_keys

python -m hosting.backup.full_pieces --check "$W/drive" --restored "$DB"
```

- Each load reports one harmless error, `unrecognized configuration parameter "transaction_timeout"`, on a Postgres 16
  server.
- A copy takes several nights, so a table's columns can change in between. If a table fails to load for that reason, load
  `00_structure`, the structure of the first night, into a second empty database and load that piece there.
- The tables dbt makes whole come back empty. Build them with dbt.

**Tried on 30 December 2026** with the first pieces of that day's trial, downloaded from Drive: the structure of every
table, the sequences, and one bundle of 27 tables. All 2,120,532 rows came back, and every table's count matched the
record. The indexes and keys, and a whole copy, haven't been restored yet.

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

Nothing deletes old `make backup-*` dumps, and none of them runs on a schedule. Each is made by hand and stays in the
Drive folder until a person removes it. The nightly copies of the warehouse stay until a person removes them, too. The app's own tables, below, are backed up once a day and kept for 30 days.

## How to restore

Each restore goes into a **local** database, never production:

- `make restore-neon VERSION=<label>` restores a Neon dump into a separate local database, `open_navigator_serving`
  (`NEON_RESTORE_DB`), which the API can read through `NEON_DATABASE_URL_DEV`.
- `make restore-public VERSION=<label>` restores the local `public` schema; its views read `gold`, so restore the full
  backup first if `gold` is missing.
- `make restore VERSION=<label>` restores the full warehouse (development only).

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

- `--target prod` reads `LAKEBASE_DATABASE_URL`, the [live site's database](lakebase-production.md) since 7 December
  2026. Until 23 December 2026 it read `NEON_DATABASE_URL`, the old one, so it would have backed up the wrong database.
  It never falls back to it. `--target dev` reads `NEON_DATABASE_URL_DEV`, and `--database-url` overrides both.
- It uses the newest `pg_dump` installed. The live server is Postgres 17, and an older `pg_dump` refuses it.
- It writes `runtime_tables_<target>_<YYYY-MM-DD>.dump` (`pg_dump -Fc`, no owners or grants). A failed dump leaves no
  file and deletes nothing.
- It then deletes only its own files (`runtime_tables_*.dump`) in that folder dated more than `--keep-days` ago. It
  never touches any other file.
- A live dump is read back before it counts. If a table the live site is known to have is missing (`REQUIRED_TABLES`), the
  run fails and keeps and deletes nothing. A dump of one database never deletes another's files.
- It only reads the database, and never prints the password.
- **The file holds names, emails and phone numbers.** The command refuses a folder inside the repository checkout, so
  the file can't be committed by mistake. Keep it in a private place only the owner can open, never in a shared or
  public folder.

### Restoring the app's tables

Into an empty Postgres of its own, never production and not the warehouse server. This makes one in a temporary folder:

```bash
W=$(mktemp -d); PG=/usr/lib/postgresql/16/bin
$PG/initdb -D $W/data -A trust -U check
$PG/pg_ctl -D $W/data -o "-k $W -c listen_addresses=''" -l $W/log -w start
/usr/lib/postgresql/17/bin/pg_restore --no-owner --no-privileges -d "host=$W user=check dbname=postgres" \
  ~/projects/open-navigator-private-backup/runtime/runtime_tables_prod_2026-12-23.dump
psql "host=$W user=check dbname=postgres" -c 'SELECT count(*) FROM public.stance_choice_response'
$PG/pg_ctl -D $W/data -m fast -w stop
```

Then delete the temporary folder (`echo $W` shows it): it holds personal data.

On a Postgres 16 server, `pg_restore` reports one error, `unrecognized configuration parameter "transaction_timeout"`.
It is harmless: that setting is new in Postgres 17, and the tables are restored.

**Tried on 23 December 2026** with that day's file from the live database (51 KB, 7 seconds to make): 13 tables were
restored, and each had the same number of rows as the live site. The other tables on the list belong to features that
weren't live yet, so they had nothing to back up. The views over these tables (`follow_daily_count`,
`email_subscription_daily_count`) are restored with them once they exist there.

### The daily run

`runtime-backup.timer` runs at 12:20 p.m. Central on the owner's machine, or when the machine is next awake. It writes
to `~/projects/open-navigator-private-backup/runtime`, which only the owner's user can open, and keeps 30 days. A
failed run sends a [job alert](../development/job-alerts.md).

```bash
python -m core_lib.systemd_units install runtime-backup   # install and turn on
systemctl --user start runtime-backup.service             # run now
journalctl --user -u runtime-backup.service -n 20         # what happened
systemctl --user disable --now runtime-backup.timer       # turn off
```

### Copying it to Google Drive (owner's choice, 16 December 2026)

The owner chose their own Google Drive for the private files, and said a daily job may read the live database for
this, read-only, as long as each dump fits Google Drive's daily upload limit (750 GB per account).

```bash
# Once, in the .env of the machine that runs the job: a folder Google Drive for Desktop syncs, outside the repository
RUNTIME_BACKUP_DRIVE_DIR="/mnt/i/My Drive/open-navigator-private"

python -m hosting.backup.runtime_tables --target prod --out /path/to/private/folder --upload-drive
```

- **Where the folder isn't mounted**, set an rclone folder instead: `gdrive-work:open-navigator-private`. The copy's
  size is then checked on Google's server, and old files are deleted only after that. The folder must exist: the job
  never makes it, so a login switched to another account stops the run.
- The timer uses `--upload-drive-if-set`: it copies when the setting is there, and otherwise warns and keeps the local
  file.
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

- **The Google Drive copy.** The owner says which Google account holds `open-navigator-private`; then the folder is made
  and `RUNTIME_BACKUP_DRIVE_DIR` is set. Until then the daily file is on the owner's machine only, which is already
  apart from the live database's host.
