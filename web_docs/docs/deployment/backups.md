---
sidebar_position: 17
title: Backups
description: What each backup command copies, where the file goes, how long it is kept, how to restore it, and which tables the live app writes that no backup covers yet.
---

# Backups

This page says what is backed up today, where each file goes, how long it is kept and how to restore it. It also says
what is **not** backed up yet: the tables the live app writes. The commands are the `backup*` and `restore*` targets
in the [`Makefile`](https://github.com/getcommunityone/open-navigator/blob/main/Makefile); the
[quickstart](../quickstart.md#database-backups) covers the one-time Drive setup. Tracking issue:
[#1775](https://github.com/getcommunityone/open-navigator/issues/1775).

## What each command copies

| Command | Copies | Personal data in the file? | Where it goes |
| --- | --- | --- | --- |
| `make backup VERSION=<label>` | The whole local warehouse (`open_navigator` and `openstates`) | Yes: the **local** copies of the app tables | `open-navigator-backups/` (the Drive folder link) |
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

## How long it is kept

Nothing deletes old dumps, and nothing runs on a schedule. Every dump is made by hand and stays in the Drive folder
until a person removes it.

## How to restore

Each restore goes into a **local** database, never production:

- `make restore-neon VERSION=<label>` restores a Neon dump into a separate local database, `open_navigator_serving`
  (`NEON_RESTORE_DB`), which the API can read through `NEON_DATABASE_URL_DEV`.
- `make restore-public VERSION=<label>` restores the local `public` schema; its views read `gold`, so restore the full
  backup first if `gold` is missing.
- `make restore VERSION=<label>` restores the full warehouse (development only).

A restore of one day's file into an empty database has not been tried and written down yet (#1775).

## Not backed up yet

The tables the live app writes (`PII_EXCLUDE_TABLES`) are in **no** backup of the live database. `backup-neon` leaves
them out on purpose, so a snapshot can be shared without personal data. Before #1775 it dumped them in a file that said
"no PII". Until a separate, private backup exists, losing the live database would lose readers' answers, accounts and
contact messages.

Still open on #1775, each needing the owner's choice or the live database:

- **Where a private backup of those tables may be kept** (the owner's Drive or cloud storage), since the file holds
  names and emails.
- **A daily job** that dumps them to a dated file and keeps 30 days, reusing these targets rather than a new dump
  command.
- **One restore of a day's file into an empty database**, with the steps added to this page.
