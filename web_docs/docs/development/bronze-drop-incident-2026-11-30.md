---
title: Bronze schema drop, 2026-11-30
description: How the local warehouse lost its bronze schema, what survived, and the rules that stop it happening again (#1607).
---

# Bronze schema drop, 2026-11-30

## What happened

At about 07:05 CST, an agent verifying a batch-jobs change ran `tests/test_failure_grid_800.py` with `TEST_PG_DSN`
set to the live local warehouse (`localhost:5433/open_navigator`). That test's fixture runs
`DROP SCHEMA IF EXISTS bronze CASCADE; CREATE SCHEMA bronze`. It dropped all 127 bronze source tables and the
staging views built on them.

The cluster had `archive_mode = off` and no dumps, so it could not be rolled back.

## What survived

- `gold` (282 tables, 69 GB), `intermediate` (75 tables, 29 GB) and the `public` serving views.
- The production site, which serves from Neon, not the local warehouse.
- `data/cache/` (225 GB of raw sources), including 87,716 saved Gemini analysis files that reload without billing.

The rebuild, table by table, is in [Bronze rebuild plan](./bronze-rebuild-plan-2026-11-30.md).

## Rules from now on

- **A test DSN must name a disposable database.** Any test that creates, drops or truncates runs only when its DSN's
  database name ends in `test` (`tests/test_failure_grid_800.py`, `packages/scrapers/tests/test_meetings_doctext.py`).
- **Never point a test DSN at the warehouse.** Check live data with read-only queries, not the test suite.
- **Keep a restore point.** The warehouse needs scheduled dumps or WAL archiving; a full `pg_dump` taken after the
  drop is in `/home/developer/backups/`.
