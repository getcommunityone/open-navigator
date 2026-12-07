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
| Lakebase project | `opennav-prod` ("Open Navigator production"), branch `production`, endpoint `primary` |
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

Today the data in Lakebase is the copy of Neon production from 2026-12-07. Publishing the local warehouse's
`public` relations to Lakebase is the next step (the publish tool in `hosting.neon` only targets Neon so far). As
with Neon, a publish waits for the owner's yes.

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
