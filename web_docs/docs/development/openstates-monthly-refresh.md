---
title: OpenStates monthly refresh
description: How the local OpenStates copy is refreshed from the monthly dump, side by side, checked before it is used, and how to roll back.
---

# OpenStates monthly refresh

Issue: [#2183](https://github.com/getcommunityone/open-navigator/issues/2183). The local OpenStates copy was refreshed
by hand and went stale (it stopped at 2026-04-30 until the December load, #2137), so state-bill pages, bill sources and
the data-center bill matches fell behind.

## The command

```bash
# 1. Fetch the month's two dumps (about 10 GB) into data/cache/openstates/postgres/
python -m ingestion.openstates.download --postgres --month 2026-12

# 2. See what the restore would do (nothing runs)
python -m ingestion.openstates.restore --month 2026-12 --dry-run

# 3. Restore into openstates_2026_12, check it, and point .env at it
python -m ingestion.openstates.restore --month 2026-12 --data-dir /var/lib/postgresql --repoint-env .env
```

`--download` on the restore runs step 1 first. Without `--repoint-env`, the command prints the line to set by hand.
The server comes from `--server-url`, or else the server in the current `OPENSTATES_DATABASE_URL`.

## What it does

1. **Dumps:** it needs `<month>-schema.pgdump` and `<month>-public.pgdump`. If either is missing or empty, it stops.
2. **Disk:** it stops when the disk that holds the Postgres data (`--data-dir`, default the dump folder) has less than
   `--min-free-gb` free. The default is 40 GB, because the ~10 GB data dump restores to roughly three times its size.
   On the owner's machine the WSL disk lives on C:, so point `--data-dir` at the Postgres data folder.
3. **Target:** it restores into a new database named for the month (`openstates_2026_12`). It stops if that database
   already exists, or if it is the one in use. It never overwrites or drops anything: the owner drops old copies.
4. **Restore:** `CREATE DATABASE`, then `pg_restore --no-owner --no-privileges` of the schema dump, then of the data
   dump with `--data-only --disable-triggers` (the recipe in
   [Open States legislative data](../guides/open-states-legislative-data.md)).
5. **Check:** it counts rows in `opencivicdata_bill`, `opencivicdata_person` and `opencivicdata_voteevent`. Each must
   be above zero and at least `--min-ratio` (default 95%) of the count in the copy in use. Otherwise it does not
   repoint, so a truncated dump never replaces a full one.
6. **Repoint:** it rewrites `OPENSTATES_DATABASE_URL` in the given env file and logs the old value with its password
   masked. Connection URLs are never printed or logged with their password.

## Rolling back

The previous database is still there, untouched. To go back, set `OPENSTATES_DATABASE_URL` to the old database name
(the restore logged it) and restart whatever reads it. Drop the new copy only when you are sure:
`DROP DATABASE openstates_2026_12;` (an owner step, never run by the command).

## Status

- Built (cloud worker 8, 2026-12-16): `packages/ingestion/src/ingestion/openstates/restore.py`, with tests in
  `packages/ingestion/tests/test_openstates_restore_2183.py` that use a fake runner and fake disk (nothing is restored).
- Not built yet: the `openstates_monthly` source on the batch-jobs page (`api/routes/batch_job_sources.py`, with
  last-run date, dump month and bill count), the optional schedule on the 1st of the month (off by default), and the
  first real run on the owner's machine.
