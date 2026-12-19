---
title: Production database on Databricks Lakebase
sidebar_label: Production database (Lakebase)
description: Where the production database lives, how it was moved from Neon to Databricks Lakebase, how the site connects, how to refresh it and how to roll back.
---

# Production database on Databricks Lakebase

Since 2026-12-07 the production site (the Hugging Face Space `CommunityOne/open-navigator`, behind
www.communityone.com) reads its database from **Databricks Lakebase** instead of Neon. Issue:
[#2390](https://github.com/getcommunityone/open-navigator/issues/2390).

## Why

On 2026-12-07 Neon refused every connection because the account was over its quota, so every data route on the
site returned 500 ([#2377](https://github.com/getcommunityone/open-navigator/issues/2377)). The owner chose
Lakebase on the paid Azure Databricks workspace. Price at the time: compute $0.111 per CU-hour, storage $0.39 per
GB-month (Neon Launch: $0.106 and $0.35).

## What runs where

| Item | Value |
|---|---|
| Azure workspace | `dbw-opennav-prod-eastus-001` (resource group `rg-opennav-prod-eastus-001`, East US), pricing tier **Premium** (not the trial, not Free Edition) |
| CLI profile | `opennav-prod` |
| Lakebase project | `opennav-prod` ("CommunityOne Navigator production"), branch `production`, endpoint `primary` |
| Postgres | 17, database `open_navigator`, schemas `public` (served data and the API's account tables) and `bronze` |
| Compute | 0.5 to 2 CU, scales to zero after 5 minutes idle. The first request after idle takes a few seconds. |
| API login | `opennav_api`, a native Postgres password role. It can read and write `public`, read `bronze`, and create tables (the API's `create_all` at startup). |
| Admin login | your Databricks identity, with a one-hour token: `databricks psql --project opennav-prod --profile opennav-prod` |

The connection string for `opennav_api` is in the local `.env` as `LAKEBASE_DATABASE_URL`, and in the Space's
secret `NEON_DATABASE_URL`. The API still reads that secret name: generalizing the env names is a follow-up.

## How it was moved

1. Created the project with `databricks postgres create-project opennav-prod`, with native login and 0.5 to 2 CU.
2. Dumped production Neon with `pg_dump` 17 (`/usr/lib/postgresql/17/bin/pg_dump -Fc --no-owner --no-acl`). The
   dump is kept in `data/cache/lakebase_migration/`.
3. Restored it into `open_navigator` with `pg_restore -j 4`, in 32 seconds with no errors.
4. Checked: all 128 tables have the same row counts as Neon (1,686,914 rows), with the same 66 indexes, 32 keys and
   11 sequences. The 3 user accounts came across.
5. Created `opennav_api`, ran the API locally against it, then set the Space secret and restarted the Space. The
   bodies, search, stats, topics and meetings routes return 200 on www.communityone.com.

## Connecting from this machine

The machine's VPN drops TLS handshakes to Lakebase: the VPN interface's packets are capped at 1380 bytes, and the
server's handshake packets go missing. Neon has a split-tunnel exception in the VPN, and Lakebase needs one too:
exclude `*.database.eastus.azuredatabricks.net` (the endpoint is `ep-orange-bonus-e9psexcj...`). Until then, pause
the VPN to connect. The Space isn't affected.

## Refreshing the data

Today the data in Lakebase is the copy of Neon production from 2026-12-07. The publish tool copies the local
warehouse's `public` relations into Lakebase (#2412). As with Neon, a publish waits for the owner's yes.

```bash
# Daily: publish only the served tables the last dbt run rebuilt
python -m hosting.neon.sync_public_to_neon --target lakebase \
  --from-dbt-run dbt_project/target/run_results.json --dry-run   # list first
python -m hosting.neon.sync_public_to_neon --target lakebase \
  --from-dbt-run dbt_project/target/run_results.json

# After a large change: publish every served table
python -m hosting.neon.sync_public_to_neon --target lakebase
```

- **Login.** `--target lakebase` uses `LAKEBASE_PUBLISH_DATABASE_URL` when it is set, otherwise
  `LAKEBASE_DATABASE_URL`. The login must own the served tables, because each one is replaced.
- **One table at a time.** Each table is loaded into a staging copy and swapped in one transaction. The site
  keeps reading the old rows until the swap, and a table that fails leaves the old one in place.
- **Shrink guard.** A table that would lose more than 20% of its rows (and had at least 100) is not swapped,
  and the run exits with code 5. That catches a rebuild on thin bronze. Pass `--allow-shrink` when the drop is
  right, or change the limit with `--max-shrink`.
- **Keys kept.** Primary keys, unique keys, indexes and foreign keys (its own and those pointing at it) are read
  before the swap and re-created after it. Foreign keys come back `NOT VALID`: enforced for new rows, without a
  scan of the old ones.
- **New tables get keys and indexes (#4337).** After the swap, a Lakebase publish builds the primary key and indexes the
  warehouse's `gold` table has and the target lacks. One that can't be built there (the served copy leaves out the
  column, or the database doesn't have the extension) is a warning, and the publish goes on. Neon targets skip this
  step to stay in their size budget.
- **Comments kept (#4205).** The swap drops the old table's comments, so after each swap the tool writes the table
  and column descriptions again from `dbt_project/target/manifest.json` (a `public` model's own docs, otherwise the
  `gold` model of the same name, which the served copy is made from). Columns the table doesn't have are skipped.
  A missing or unreadable manifest only warns; it never fails the publish. `--no-comments` skips the step. See
  [Descriptions as database comments](#descriptions-as-database-comments).
- **Only changed tables & upload cap (#4342).** Pass `--changed-only` to skip tables whose COPY stream SHA-256
  matches the last published fingerprint saved locally in `data/cache/publish_fingerprints_<target>.json` (only the
  hash, byte size, row count and UTC timestamp are kept — no row data; override the path with `--fingerprint-file`).
  Every successful swap updates that file immediately so a mid-run abort keeps completed tables recorded. Pass
  `--max-upload-mb N` to stop before uploading a table whose COPY bytes would push the run past `N` MiB (exits 6).
  `--dry-run` prints each object's estimated size, the total incoming MiB, and whether it exceeds `--max-upload-mb`.
  The summary reports MiB sent and MiB skipped.
- **No size budget.** The 480 MB budget applies to Neon targets only; Lakebase has no 512 MB cap.
- **What is copied.** Every `public` object is on one list in `sync_public_to_neon.py` (#2416):
  - `CIVIC_SERVING`: copied to Neon and to Lakebase.
  - `LAKEBASE_SERVING`: copied to Lakebase only. These tables are read by the API but too big for Neon (about
    1.2 GB, for example `meeting_headline`, `meeting_openpublica`, `homeless_resource`, `public_service_link`).
  - `RUNTIME_OWNED`: written by the running app (users, claims, alerts). Never copied, and kept out of backups by
    the Makefile's `PII_EXCLUDE_TABLES`.
  - `NON_SERVING` and `DEDICATED_LOADER`: never copied by this tool.

  A dry run warns about any object on none of these lists. Classify it before publishing.
  A test (`test_publish_lists_4337.py`) fails when a relation the dbt macro publishes to `public` is on none of them, so
  a new served table is put on a list in the pull request that adds it. On 2026-12-17, 40 tables had been added without
  one, and 27 of them went onto `LAKEBASE_SERVING`
  ([#4337](https://github.com/getcommunityone/open-navigator/issues/4337)). Tables built from the Claude meeting reads
  stay on `NON_SERVING` until the owner chooses to publish them.

A full publish copies every served table, so it costs the most time. The daily `--from-dbt-run` mode copies
only what changed. A full dump and restore (as in the move above) is for a new database, not for routine
refreshes.

## Descriptions as database comments

Every dbt model and column has a description (#4185). The `apply_column_comments` macro copies them into the local
warehouse as `COMMENT ON TABLE` / `COMMENT ON COLUMN`, so anyone reading the database directly (a person, a SQL tool,
a model writing SQL) can see what a field means (#4205):

```bash
cd dbt_project
dbt run-operation apply_column_comments --args '{dry_run: true}'   # print the statements, write nothing
dbt run-operation apply_column_comments                            # write them
```

- It comments every model relation that exists, by schema and alias, and the served `public.<name>` copy of each
  `gold` model. It skips relations and columns that don't exist and empty descriptions, changes no data, and prints
  how many comments it set and skipped.
- It is a run-operation, not `persist_docs`. Turning on `persist_docs` changes a config in `dbt_project.yml`, and
  the nightly `state:modified+` run would then rebuild every model. No model calls this macro, so adding or
  changing it marks nothing as modified.
- **Nightly.** `/nightly-crawl` runs it after the dbt builds (step 4, #4240), because a rebuild replaces the tables and
  drops their comments. A failure is reported and doesn't block the publish.

  The Lakebase and Neon publishes don't need it: they re-apply the comments themselves after each swap (above).

## Rolling back to Neon

1. In the Space's settings (**Settings → Variables and secrets**), set `NEON_DATABASE_URL` back to the Neon URL
   (the local `.env` keeps it as `NEON_DATABASE_URL`).
2. Restart the Space.
3. Check `/api/jurisdictions/tuscaloosa_0177256/bodies` on www.communityone.com returns 200.

Neon wasn't changed by the move. Keep it until the site has run well on Lakebase for a few days; then downgrade
its plan. Accounts created on Lakebase after the switch would need copying back before a rollback.

## Cost

Scale-to-zero means compute bills only while the site is being used. The subscription has a $400 a month budget
alert (an alert, not a cap). The project's usage is in the Databricks account console under usage.
