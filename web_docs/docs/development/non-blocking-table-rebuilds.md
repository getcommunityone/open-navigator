---
sidebar_position: 39
title: Rebuilding a large table without locking readers
description: Why a dbt table rebuild froze the API and lost its indexes, the pattern that fixes it (indexes in config, swap_guard), and how it was measured on mdm_person.
---

# Rebuilding a large table without locking readers

[Issue #935](https://github.com/getcommunityone/open-navigator/issues/935). Rebuilding `gold.mdm_person` (13.8M rows)
used to freeze every API query on people for minutes, and on every other build it lost its trigram search index. This
page explains why and gives the pattern any large `table` model should use.

## Why it locked

dbt's `table` materialization (`dbt/include/global_project/macros/materializations/models/table.sql`) does this:

1. Build `<model>__dbt_tmp` with the model's SQL. This doesn't lock the live table.
2. Build the indexes declared in the model's **`indexes` config** on `<model>__dbt_tmp`. This doesn't lock the live
   table either.
3. Rename the live table to `<model>__dbt_backup` and rename `<model>__dbt_tmp` in. Each rename takes an ACCESS
   EXCLUSIVE lock.
4. Run the **post_hooks**, then commit.
5. Drop `<model>__dbt_backup`.

Three things went wrong:

- **An index built in a post_hook builds under the lock.** `mdm_person` built its GIN `gin_trgm_ops` index in a post_hook,
  so the index ran in step 4, after the renames. Every query on `mdm_person` waited while it built over 13.8M names.
- **A named index in a post_hook vanishes on every other build.** In step 4 the backup still owns the index name, so
  `CREATE INDEX IF NOT EXISTS <name>` finds the name taken and skips. Step 5 then drops the index along with the backup.
  `ensure_search_indexes` (on-run-end) rebuilt it after the run, so the index alternated between "built under the lock"
  and "missing until the backstop". This is the "trigram index drops after a rebuild" seen before.
- **The renames wait with no limit, and readers queue behind them.** A rename can't get its lock while any query is
  reading the table. While the rename waits, every new query waits behind it too. Two overlapping builds of the same
  model made this worse.

## The pattern

For a large `table` model:

```sql
{{
  config(
    materialized='table',
    indexes=[
      {'columns': ['state_code'], 'type': 'btree'},
      {'columns': ['full_name gin_trgm_ops'], 'type': 'gin'}   -- operator classes pass through as written
    ],
    pre_hook=["{{ swap_guard() }}"],
    post_hook=[
      "{{ swap_guard_check() }}"
    ]
  )
}}
```

- **Indexes go in `indexes`, never in a post_hook.** dbt builds them on the tmp table before the swap, under a generated
  name, so they never collide with the backup's and never build under the lock.
- **`swap_guard()`** (`dbt_project/macros/swap_guard.sql`) is an in-transaction pre-hook. It does three things:
  - It takes `pg_try_advisory_xact_lock` on the relation, so a second build of the same model fails immediately with
    "swap_guard: another build of … is running".
  - It records the transaction id.
  - It records the rename timeout (10s) as a transaction-local setting.

  The project's **`postgres__rename_relation`** (same file) applies that timeout immediately before each `ALTER TABLE …
  RENAME`. Each attempt to get the swap's locks waits at most 10s, so readers are never queued longer than that.
  Since #2345 an attempt that times out no longer rolls the finished build back. It is a rolled-back subtransaction,
  so it holds no lock while it waits. The macro pauses 5s to let queued readers through, then tries again, up to
  `swap_guard_max_attempts` (120 by default, about 30 minutes). Only then does the build roll back, with the old
  table still serving. A long reader therefore delays a swap instead of discarding hours of build. The timeout
  covers only the renames, not the build. A model with contract foreign keys creates its tmp table
  with `references <parent>`, which waits for sibling models building against the same parent. A timeout over the whole
  build would fail them for nothing, as review of #938 pointed out. Outside a guarded transaction the setting is empty,
  and the override is exactly dbt's own rename.

  All of this ends at the swap's COMMIT, so none of it applies to the backup drop or to other models.
- **`swap_guard_check()`** must be the **first** post-hook. It runs right after the renames, before COMMIT, and does two
  things:
  - It fails the build if the swap didn't run in the transaction `swap_guard()` started.
  - It ends the rename timeout (`lock_timeout` back to default, the setting cleared), so nothing after the renames
    inherits it.
- **Statements that lock other tables go in after-commit post-hooks:** `{'sql': "ALTER TABLE … ADD CONSTRAINT … FOREIGN
  KEY …", 'transaction': false}`. A foreign key needs a lock on the parent table, which a parallel model may hold for
  many minutes (`grant`'s build holds `mdm_organization` for 20-30). Inside the swap transaction the `ALTER` waits while
  still holding the swapped table's exclusive lock, so every reader waits too. After commit it holds only a lock that
  doesn't block reads.

  In #938's builds, `mdm_bridge_org_jurisdiction`'s in-transaction `ADD CONSTRAINT … REFERENCES mdm_organization` waited
  on `grant` and timed out twice. The four bridge models' foreign keys are now after-commit hooks.
- **`pg_trgm`** is created once per invocation in `on-run-start` (`dbt_project.yml`). Trigram indexes now build before
  any hook, so a per-model hook would come too late on a fresh warehouse.
- **No before-begin hooks** (`{'sql': ..., 'transaction': false}` in `pre_hook`) on these models. dbt sends a literal
  `commit;` before those, and psycopg2 then never opens another transaction on that connection. Every later statement
  autocommits, including the two renames, so they stop being atomic, and `SET LOCAL` and transaction locks end with
  their own statement. The first version of this fix had one (for `CREATE EXTENSION`), and it cost two things:
  - A reader caught between the renames got `relation "gold.mdm_person" does not exist`.
  - `lock_timeout` never applied, so one swap waited 365 seconds with readers queued behind it.

  `swap_guard_check()` now catches this. An after-commit post-hook (`'transaction': false` in `post_hook`) is harmless.
- **`ensure_search_indexes`** finds an index by definition when its entry has a `match` key, so it counts the config index
  (generated name) as present instead of building a duplicate. Only valid, non-partial indexes count.
- **Incremental models** (`grant_opportunity`): dbt builds `indexes` only when the table is first created or
  full-refreshed. An index added to the config later appears only after `--full-refresh`.

## Removing the old copy after a swap (#2345)

After a swap commits, dbt removes `<model>__dbt_backup`. Nobody reads that table any more, but removing a table with
foreign keys also locks each FK parent. While another build holds the parent, the removal waits. A contract-FK
build holds SHARE ROW EXCLUSIVE on its parent for the whole build. Because Postgres queues every later lock behind a
waiting one, every reader of the parent waits too. On 7 Dec 2026 that stalled `/api/topics` and the story pages for
up to 2½ hours: `topic_place_ranking`'s removal queued behind `topic_transcript_link`'s 2½-hour build against
`civicsearch_topic`.

The project's `postgres__drop_relation` (`macros/drop_backup_no_wait.sql`) changes this for backups only:

- Each attempt waits at most `backup_drop_lock_timeout` (5s), so readers are never queued longer than that.
- On a busy lock it pauses 5s and retries, up to `backup_drop_max_attempts` (12, about 2 minutes).
- If the lock is still busy, it renames the backup to `<model>__dbt_old_<timestamp>`. A rename locks only that
  table, never its parents. The next swap then finds the name free, and the leftover is removed by a later run.
- Each removal first tries, once and without waiting, to remove earlier `__dbt_old_` leftovers of the same model.
- A renamed parent keeps its child foreign keys, so the children point at the leftover. `ensure_declared_foreign_keys`
  (on-run-end) moves those keys back to the live parent ([#3385](./dbt-foreign-keys-cascade-drop.md#keys-left-on-a-stale-copy-of-the-parent-3385)).

Every other removal is dbt's own.

| Measured (scratch schema, 7 Dec 2026) | Result |
|---|---|
| FK parent held in SHARE ROW EXCLUSIVE by another session, 2 attempts of 150ms | The backup was renamed aside; a reader polling the parent the whole time never waited over 1s |
| Parent free, with an earlier `__dbt_old_` leftover | The backup and the leftover were both removed |

## Primary keys added in hooks (#941)

Models whose key isn't a dbt contract constraint add it with `gold_pk_post_hook('<cols>')`. On a model whose contract
already declares the key, the hook finds it and does nothing. Two rules, both learned the hard way
([#941](https://github.com/getcommunityone/open-navigator/issues/941)):

- **Pass the hook as a string:** `post_hook=["{{ gold_pk_post_hook('word') }}"]`. Called directly inside `config()`
  (`post_hook=[gold_pk_post_hook('word')]`), the macro renders when the model is parsed, when `{{ this }}` still points
  at `public.<model>` instead of the `gold` table. All 15 callers had that bug. Where `public.<model>` was a serving view
  or missing, the hook failed the build; where it was a table that already had a key, it silently did nothing.
- **Don't name the key.** Post-hooks run after the old table is renamed to `__dbt_backup`, which still owns an index
  called `<model>_pkey`. A fixed name fails every rebuild after the first ("relation … _pkey already exists"). The macro
  now leaves the name to Postgres. A new key (`add primary key …`) gets `<model>_pkey`, or `_pkey1` while the backup
  holds the first. A key built from an existing unique index (`add primary key using index …`) takes that index's name,
  which for a dbt `indexes` entry is a generated hash.

## Measured on mdm_person (local warehouse, 25 Nov 2026)

| Check | Result |
|---|---|
| Full rebuild (13.8M rows, ~5 min) with a reader querying every 0.1s | 2,812 reads, slowest 0.087s, none over 1s, no errors; `swap_guard_check` passed; nothing new in the Postgres log (no "does not exist", no "no transaction in progress") |
| Trigram index after consecutive builds | exactly one; `ensure_search_indexes` built nothing |
| Second build started during the first's index phase | refused in 0.12s ("another build … is running"); the first finished normally |
| A reader transaction holds the table open through the swap | the swap rolled back after 10s ("canceling statement due to lock timeout"); 3,012 reads, slowest 11.5s, none errored; the old table kept serving all rows; no tmp or backup table and no advisory lock left behind; re-run the model afterwards |

The cost is the timeout case: a build that can't swap within 10 seconds fails and must be re-run. That's the intended
trade-off, since the alternative was freezing every reader for as long as the blocking query ran.

## Other models

[#938](https://github.com/getcommunityone/open-navigator/issues/938) moved every other model's index hooks into `indexes`
config (29 files), plus `event_uncontested_item`'s unnamed one. It also gave `swap_guard` to the largest tables:

| Model | Size |
|---|---|
| `event_documents` | 8.5 GB |
| `grant` | 4.1 GB |
| `mdm_organization` | 2.2 GB |
| `mdm_bridge_org_jurisdiction` | 1.7 GB |
| `mdm_bridge_person_jurisdiction` | 1.5 GB |
| `bills` | 0.8 GB |
| `mdm_organization_nonprofit` | 0.7 GB |

`event_documents`' `ANALYZE` became an after-commit post-hook, so it no longer runs under the swap's lock. No model in
`dbt_project/models` builds an index in a hook any more.

## Preserving dependent views across the swap (#940)

Even after the swap itself became atomic and bounded by `swap_guard`, dbt still ran `drop table … __dbt_backup cascade`
after `COMMIT`. Because Postgres binds views to the underlying relation's OID rather than its name, every view over the
old table — both `public` serving views and unselected dbt `view` models (`staging.*`, `intermediate.*`, `gold.*`) —
still pointed at `__dbt_backup` and was dropped by `CASCADE`:

- `public` serving views disappeared until `publish_public_serving` ran at `on-run-end` (tens of seconds to minutes
  later), causing API queries in that window to fail with `relation "public.<model>" does not exist`;
- unselected dbt view models stayed dropped after any selected `dbt run`;
- at `on-run-end`, `publish_public_serving` also dropped and recreated PII-light projection views (`contact_official`,
  `person_government`, etc.) in separate statements, creating a brief missing-view window on every run.

### Chosen approach: in-transaction view rebinding in `postgres__rename_relation`

Rather than forking dbt's `table` / `view` / `incremental` materializations (which would drift on dbt upgrades) or
rebuilding views only after they vanish, the project's `postgres__rename_relation` override
(`dbt_project/macros/swap_guard.sql`, calling helpers in `dbt_project/macros/preserve_dependent_views.sql`) preserves
dependent views **inside the swap transaction itself**, automatically covering every `table` model, `view` model, and
`incremental --full-refresh` swap:

1. **Before Rename #1 (`<model> → <model>__dbt_backup`):** `capture_dependent_views_sql` queries `pg_depend` /
   `pg_rewrite` for every direct regular view (`relkind = 'v'`) depending on `<model>` and captures its definition via
   `pg_get_viewdef(oid, false)` (which still deparses the live relation's name, not `__dbt_backup`), its `reloptions`,
   and its dependency depth among captured views into `pg_temp._dbt_swap_dependent_views`.
2. **Deadlock-free pre-locking:** Before renaming `<model>`, the macro runs `CREATE OR REPLACE VIEW` on the captured
   views **outermost-first** (`dep_depth DESC`), acquiring `AccessExclusiveLock` in the exact same order concurrent
   readers acquire `AccessShareLock` (`view → base table`). This eliminates AB-BA deadlocks between a waiting swap and
   arriving view readers. Since #2345 this pre-lock runs inside the rename's retry loop, together with the rename: if
   a reader holds a view or the table open, the attempt times out after `swap_guard.lock_timeout`, releases
   everything, pauses and retries (see above).
3. **After Rename #2 (`<model>__dbt_tmp → <model>`), before `COMMIT`:** `rebind_dependent_views_sql` replays
   `CREATE OR REPLACE VIEW` **innermost-first** (`dep_depth ASC`) against the newly swapped `<model>`. Because
   `CREATE OR REPLACE VIEW` updates `pg_depend` in place **without changing the view's OID**, grants, owners, comments,
   `reloptions`, and any transitive views built over those views all stay intact.
4. **Post-commit `DROP … __dbt_backup CASCADE`:** No rebound view depends on `__dbt_backup` anymore, so `CASCADE` drops
   zero views — neither `public` serving views nor unselected dbt view models disappear.
5. **Breaking schema changes degrade cleanly:** Each `CREATE OR REPLACE VIEW` runs in its own PL/pgSQL subtransaction.
   If a model drops, renames, or retypes a column a view selects, only that incompatible view stays on `__dbt_backup`
   and is dropped by `CASCADE` (just as before), while every compatible sibling view still rebinds.
6. **Atomic `publish_public_serving` updates:** In `dbt_project/macros/publish_public_serving.sql`, view updates now
   try `CREATE OR REPLACE VIEW` first and fall back to `DROP VIEW` + `CREATE VIEW` inside a single `DO` block only when
   Postgres raises `invalid_table_definition` (narrowed/retyped projection columns), eliminating the `on-run-end` drop
   window on `contact_official` and other projection views.

### Measured for #940 (local warehouse, 5 Dec 2026)

| Check | Result |
|---|---|
| `dbt run --select cpi_annual` with a reader polling `public.cpi_annual` and `public.contact_official` every 10ms across the 20s window before `publish_public_serving` | 5,996 reads, **0 errors**; `public.cpi_annual` OID unchanged (`6544066 -> 6544066`) and `public.contact_official` OID unchanged (`15919517 -> 15919517`) |
| 4 consecutive swaps in a scratch schema (`tests/test_dbt_preserve_views_940.py`) with direct, transitive, diamond, and `security_barrier=true` views + additive column + concurrent reader | 0 errors; all 4 views survived `DROP TABLE … __dbt_backup CASCADE` with `reloptions` preserved |
| Breaking column drop in the scratch schema | Build succeeded; compatible `v_public` survived; only incompatible views dropped via `CASCADE` |
| Blocked view reader with `swap_guard.lock_timeout = 150ms` | Swap raised `LockNotAvailable` and rolled back cleanly; old table and view stayed intact |
| #2345: reader holds the view for 1.5s, `lock_timeout = 150ms`, up to 20 attempts | The swap waited, retried, and went through once the reader finished; the view now reads the new table. With a reader that never lets go and 2 attempts, the swap rolled back with the old table intact (7 Dec 2026) |
