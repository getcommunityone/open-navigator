---
title: dbt and warehouse performance
description: Why dbt builds on the local warehouse took hours, the verified fixes, the Postgres settings for this machine and how to undo them.
---

# dbt and warehouse performance

Issue: [#3642](https://github.com/getcommunityone/open-navigator/issues/3642). Related: slow home page calls,
[#3637](https://github.com/getcommunityone/open-navigator/issues/3637).

On 2026-12-14 the owner asked for the slowness to be diagnosed and fixed. Six read-only agents diagnosed the slowest models,
the server settings and how dbt is run. Three adversarial reviewers then tried to refute each proposed fix. This page
records what they found and what we changed.

## What we measured

- Longest model builds on record (from `run_results.json` across checkouts): `int_transcript_keyword_topic` 428 min
  (failed), `event_documents` 140 min, `meeting_passage_speaker` 91 min (failed), `int_transcript_keyword_cause` 36 min,
  `grant` 27 min and `recorded_meeting_year` 16 min. `jurisdiction_state_aggregate` passed 79 min while being measured.
- Postgres (cluster `16 navigator`, port 5433) ran with factory-default memory: `shared_buffers` 128 MB, `work_mem` 4 MB,
  `maintenance_work_mem` 64 MB and `effective_cache_size` 4 GB, on a 24 GB, 8-core WSL machine.
- `pg_stat_database` counted 4,699 GB of temporary files since its last reset, and the buffer hit ratio was 75.8%.
- Of 5,218 checkpoints, 823 were forced, and full-page images made up about 59% of 557 GB of WAL.
- The host itself was full: 8 GB available, swap 8 of 8 GB used, and load about 27 on 8 cores. Two dbt builds from different
  checkouts were running at the same time.

## Root causes

1. **Queries re-read a big input once per outer row.**
   - `jurisdiction_state_aggregate` scanned the 13 GB `mdm_bridge_person_organization` once per state, because a CTE used
     once was inlined into a correlated subquery.
   - `int_event_documents__source` re-scanned a spilled CTE for every row through an OR-wrapped `EXISTS`.
   - `meeting_comment` used a quadratic correlated `min()`.
2. **Transcripts were pulled out of TOAST storage again and again.**
   - `int_transcript_keyword_topic` read each transcript once per phrase pair (1,090 times), and the cause model 119 times.
   - `meeting_passage_speaker` searched the full transcript once per fragment.
   - `recorded_meeting_year` trimmed 12 GB of raw text just to list video IDs.
3. **Default memory settings**, so sorts and hashes spilled to disk.
4. **dbt sessions overlapped**, and nothing stops two builds from running at once.
5. **WAL churn**: `max_wal_size` was too small, so checkpoints were forced.
6. **Tables with no planner statistics** ([#3697](https://github.com/getcommunityone/open-navigator/issues/3697), found
   2026-12-15). Autovacuum analyzes a table only after more than 50 changed rows, and only after it commits. So a small
   table never gets statistics, and a table built a moment ago has none when the next model reads it. `topic_place_meeting`
   was still running after 9 hours because the 46-row `student_event_video` had none: the planner expected 1 row from a
   step that returns about 2 million, and chose a nested loop. With the condition rewritten, the same query took 3 min 52 s.
7. **No time limit**, so a query with a bad plan ran until someone noticed.

## Fixes

Each SQL fix is its own pull request. It must produce identical output, checked with `EXCEPT` both ways on a sample in the
`perf_scratch` schema, which is dropped afterwards.

| Fix | Models | Expected gain |
| --- | --- | --- |
| Materialize the leader-board CTE, then one ROLLUP pass | `jurisdiction_state_aggregate` | 79+ min to a few minutes |
| `AND NOT EXISTS` in place of an OR-wrapped `EXISTS` | `int_event_documents__source` | 3–8 min to about 1 |
| ANALYZE only on large runs; md5 compare only on candidates | `event_documents` | 6–17 min per run |
| Read each transcript once | `int_transcript_keyword_topic`, `int_transcript_keyword_cause` | cause 36 min to 3–10; topic about 1 h to about 5 min |
| `set local work_mem = '128MB'`; `set local jit = off` | `event_documents`, `meeting_passage_speaker` | not timed yet: more memory for sorts and hash joins than the server's 32 MB, for these two models only; #3925 |
| Locate all fragments against one copy of the transcript | `meeting_passage_speaker` | about 3–4 h to about 40 min |
| Count distinct leaders per city, state and nation from one sort, not three (#3827) | `jurisdiction_state_aggregate` | failed at the 5 GB temp cap after 30 min; now 8 to 11 min |
| Build on `int_recorded_meeting`; a cheap non-blank test | `recorded_meeting_year`, transcript staging | 8–16 min to under 1 |
| Hash self-join in place of a correlated `min()` | `meeting_comment` | up to 8.6 min to about 1 |
| Precomputed name join, materialized base CTEs | `int_jurisdiction_websites` | 4–9 min to 1–2 |
| Split names into words only for names that already match (#4056) | `int_jurisdiction_websites` | query alone: 4.6 min to about 35 s; it took 20 min in the 2026-12-16 rebuild, beside other work |
| Materialized filter CTEs | `meeting_reading_side`, `meeting_reading_turn` | 2–9 min to under 1 |
| Anchor-token hash join + `set local enable_mergejoin = off` (#4724) | `int_topic_bill_match` | 41+ min (cancelled) / 5 GB temp hit to `635.41s` (`173,215` rows across `1,556,774` bills) |
| Cut transcripts into words on parallel workers; join one phrase table, not two (#4055) | `int_transcript_keyword_topic_mentions` | 180 s to 90 s for 5,000 meetings, measured |
| Reuse `grant_id`; drop duplicate PK indexes | `grant`, `int_grants__line`, `weekly_edition*` | small |

Gains are estimates from samples and plan costs; each PR records its measured before and after.

The adversarial check refuted these, so we are **not** doing them: an incremental `meeting_passage_speaker`, an
autovacuum cost limit of 2000, named selectors as a speed fix, `options:` in profiles.yml (dbt-postgres ignores it),
`shared_buffers` of 6 GB on this host, `effective_io_concurrency` as a TOAST fix, and dropping either `event_documents`
full-text index before the API stops using it.

## What every build does now (#3697)

- **Statistics:** after each model or seed commits, `ensure_table_statistics` analyzes the table if it has no statistics.
  It skips views, and `event_documents`, which has its own rule. For tables that already exist, run
  `dbt run-operation analyze_missing_statistics`. The test `assert_built_tables_have_statistics` fails if a table with
  rows in `gold`, `intermediate` or `seeds` has no row count.
- **Time limit:** each model query is cancelled after 60 minutes ("canceling statement due to statement timeout").
  `event_documents` has 4 hours; `int_transcript_keyword_topic` and `meeting_passage_speaker` have 2. A model that needs
  longer adds `pre_hook=["set local statement_timeout = '3h'"]`. For one run, pass `--vars '{statement_timeout: 2h}'`.
  Tests and the run-end hooks have no limit.
- **SQL rule:** don't write `NOT EXISTS (... WHERE x.id IN (a.id, b.id))`. Write one plain `NOT EXISTS` per column, which
  Postgres can hash.

A cancelled model is a sign to read its plan, not to raise the limit.

## Profile a slow build

1. **Is it working or waiting?** Look at `wait_event_type`. `Lock` means another job blocks it, and `blocked_by` says
   which. `IO` means it is reading the disk. Blank with a busy CPU usually means a bad plan.

   ```sql
   SELECT pid, now() - query_start AS running, wait_event_type, pg_blocking_pids(pid) AS blocked_by,
          substring(query FROM 'node_id": "([^"]+)') AS model
   FROM pg_stat_activity
   WHERE application_name = 'dbt' AND state = 'active'
   ORDER BY query_start;
   ```

2. **Read the plan.** Put `EXPLAIN` in front of the model's SQL from `target/compiled/`. It takes seconds and doesn't run
   the query. Look for `rows=1` on a step that should return many rows, under a `Nested Loop`.
3. **Test a fix without changing anything.** Run `BEGIN; ANALYZE <table>; EXPLAIN ...; ROLLBACK;`, or `EXPLAIN` the
   rewritten SQL. Then time it with `EXPLAIN (ANALYZE, BUFFERS)` and a `statement_timeout`.
4. **Find the slowest models.** Sort `target/run_results.json` by `execution_time`.
5. **Log slow plans as they finish.** This needs no restart. A query that is cancelled isn't logged, so use step 2 for it.

   ```bash
   PGOPTIONS="-c session_preload_libraries=auto_explain -c auto_explain.log_min_duration=5min" dbt build --select <model>
   ```

## Postgres settings for this machine (live audit 2026-12-19)

Change only cluster `16 navigator` (port 5433), never `16 main` (port 5432). Run the read-only checker before and after
any change:

```bash
python scripts/maintenance/check_postgres_tuning.py --emit-sql
```

### Live status on 2026-12-19 (read-only audit)

- **Host:** 23 GiB RAM (`14 GiB` available, `Swap: 6.2 / 8.0 GiB` used), 8 cores, `395 GB` free on `/dev/sdd`. Two
  Postgres 16 clusters run (`16/navigator` on port 5433, `16/main` on port 5432).
- **Databases:** `open_navigator` **`247 GB`**, `openstates` **`16 GB`**.
- **Cache & IO:** buffer hit ratio **`53.94%`** (`1,178,185,994` disk reads vs `1,379,938,404` hits; was `75.8%` on
  2026-12-14). `pg_stat_bgwriter` (since `2026-12-17 23:47`): `130` timed checkpoints vs **`1` forced** (down from
  `823 / 5,218` = 15.8%), but **`11,004,735` backend buffer writes vs `67,733` checkpoint writes (99.4% backend writes)**
  because `shared_buffers` is still **`128 MB`** (0.05% of the database).
- **Temp spills:** `53 GB` across `1,548,612` temp files since stats reset (vs `4,699 GB` across `254,521` files on
  2026-12-14).

### Applied reload-only settings (verified live in `postgresql.auto.conf`)

All 13 reload-only settings plus the `temp_file_limit = 5GB` guard are **already live** in
`/var/lib/postgresql/16/navigator/postgresql.auto.conf`:
`max_wal_size = 4GB`, `min_wal_size = 1GB`, `checkpoint_timeout = 15min`, `wal_compression = lz4`, `work_mem = 32MB`,
`maintenance_work_mem = 256MB`, `autovacuum_work_mem = 256MB`, `effective_cache_size = 8GB`,
`effective_io_concurrency = 200`, `maintenance_io_concurrency = 100`, `log_temp_files = 100MB`, `track_io_timing = on`,
`log_autovacuum_min_duration = 5min`, `temp_file_limit = 5GB`.

### Still pending (waiting on the owner)

**Additional reload-only settings (no restart):**

```sql
ALTER SYSTEM SET random_page_cost = 1.1;  -- still HDD factory default 4 on SSD/NVMe
ALTER SYSTEM SET jit = off;               -- dbt models and API pool already override per query/connection
SELECT pg_reload_conf();
```

Per process:
- **dbt:** `PGOPTIONS='-c work_mem=64MB -c maintenance_work_mem=512MB -c jit=off'`.
- **The crawler:** `PGOPTIONS='-c synchronous_commit=off'`.

**Restart required (still factory default on 2026-12-19: `shared_buffers = 128MB`, `wal_buffers = 4MB`,
`shared_preload_libraries = ''`, `track_activity_query_size = 1024B`).** First free memory on the host (swap was
`6.2 / 8.0 GiB` used on 2026-12-19) by closing unused IDE/dev servers, and make sure no dbt build holds `dbt_guard`:

```sql
ALTER SYSTEM SET shared_buffers = '2GB';
ALTER SYSTEM SET wal_buffers = '64MB';
ALTER SYSTEM SET shared_preload_libraries = 'pg_stat_statements,auto_explain';
ALTER SYSTEM SET track_activity_query_size = 8192;
```

```bash
sudo pg_ctlcluster 16 navigator restart
```

Then run `CREATE EXTENSION IF NOT EXISTS pg_stat_statements;` in `open_navigator`, and verify with
`python scripts/maintenance/check_postgres_tuning.py --check`. `SELECT name FROM pg_settings WHERE pending_restart;`
should return no rows.

**Undo:**
- Print safe per-setting reset SQL with `python scripts/maintenance/check_postgres_tuning.py --emit-undo`.
- The four restart settings need another restart after `ALTER SYSTEM RESET <name>;`.
- Never run `ALTER SYSTEM RESET ALL`. It would also remove the `temp_file_limit = 5GB` guard that protects the C: drive.

Disk note: WAL can grow to about `max_wal_size` (4 GB) on the C: drive, which had 56 GB free on 2026-12-14.

## One build at a time (#3751)

Run every `build`, `run`, `seed` and `snapshot` on the local warehouse through the guard, from any checkout:

```bash
~/projects/open-navigator/.venv/bin/python -m hosting.dbt_guard -- build --select <model>
```

- It takes one lock for the whole machine (`~/.cache/open-navigator/dbt-build.lock`), then becomes dbt. The lock goes when
  that dbt process ends, even if it is killed.
- If another build holds the lock, it waits and says which one: its process ID, start time, folder and command. After 60
  minutes it gives up with exit code 75. Change that with `--wait-minutes 180`.
- dbt started directly stops before the first model and prints the command to use (`require_build_guard`, the first
  `on-run-start` hook). `test`, `compile`, `ls`, `show`, `run-operation` and targets other than `dev` are not affected.
- A checkout without this hook can still build directly, so merge `main` into old branches.
- A killed dbt can leave its query running in Postgres after the lock is released. Check `pg_stat_activity` before you
  start the next build.

## Grant tables: only new and changed filings (#4054)

`int_grants__line` and `grant` used to rebuild all 10 million grant lines every time. On 2026-12-16 that took 78 minutes,
including one failed try, although no filing had been loaded since December 9. Both are now incremental:

1. `int_grants__filing` (a small table, rebuilt each run) has one row per tax filing with a hash of its grant lines. Load
   times can't show what is new, because the loaders reload whole files and every row gets a new one. Its query reads all
   10.3 million lines in 5.7 minutes on five processes (664,156 filings, local warehouse, 2026-12-16). On one it took 11.5:
   the two forms had different amount types, and Postgres doesn't split the work after such a union.
2. `int_grants__line` deletes the lines of filings that are gone, amended or changed, then reads only the latest filings it
   has no lines for. A change to the `patient_assistance_pattern` seed reads every line again.
3. `grant` writes only the grants that are missing or whose organization match, state or city changed, and keeps its
   indexes. It updates rows in place because `company_grant` has a foreign key to them. Then it deletes the grants whose
   line is gone or left out, or whose grantor has no organization record.

**Safety stop.** A run stops and undoes everything if more than 10% of filings are gone from bronze, or if it would remove
more than 10% of grants. Check the load first. If the drop is real, pass `--vars '{grant_max_removed_share: 0.5}'` for that run.

**When you change the rules.** Raise `line_rules` in `macros/incremental_grants.sql` when you change how
`int_grants__line`, `is_same_charity` or the staging cleaning sets a value. Otherwise old lines keep the old value.

**First run after #4054.** The old `int_grants__line` has no `filing_key`, so it must be built from scratch once. The run
stops with a message until then. `grant` needs no such step. The owner runs it, after `int_grants__filing` is built.

**Reading every line (#4129).** A build from scratch, or a change of patterns or `line_rules`, sorts all 10 million lines. The
first try on 2026-12-16 failed at the 5 GB temp limit: the join to the filings and the removal of identical lines were two big
sorts on disk at once, in one process. Now there is one sort, shared by five processes, and the filing's hash is joined after
it. On the local warehouse, read-only and with other jobs running, the query took 33 minutes and gave the same 10,054,923
rows as the table it replaces.

The test `packages/hosting/tests/test_incremental_grants_4054.py` runs the real models on a throwaway Postgres and
compares each kind of change with a build from scratch.

## Search (#4140)

On 2026-12-16 a search for "data centers" took 47 to 50 seconds on the local site, and its Meetings tab was missing:
`/api/search` drops any result type that takes more than 10 seconds, and the results page hides a tab with no count.
After these fixes a full search took 3.6 to 5.3 seconds on the same busy machine. The times below are for one query.

| Cause | Fix | Before | After |
| --- | --- | --- | --- |
| Postgres compiles a query it expects to be large (JIT) before running it | `jit=off` on the API's connections (`create_serving_pool`) | 22.9 s | 1.3 s |
| One `OR` over the title and the transcript text re-read every transcript on the matching pages | Look the two up apart (`transcript_rows_sql`) | 28.7 s | 5.4 s |
| The check for copies of analysed meetings ran once per transcript | Run it once per query (`not_copy_of_sql`) | about 10 s | under 0.1 s |
| Ranking 400 transcripts parsed their full text again | Rank on the stored `content_tsv` where it exists; the production copy has none | 11.3 s | 0.3 s |
| The public view shortened document text by looking in a second table, which no index can cover | `meeting_document_served_content_sql`, used by both the view and the index | 28 to 87 s | under 0.1 s |
| Every matching document was ranked and up to 50 highlighted, some 3 million characters long | Rank the newest 200 on their opening text; highlight one page | 38 to 48 s | 0.7 to 1.6 s |

- **Keep the view and the index on one expression.** If they differ, every search parses all 479,623 documents.
- **Order on common words:** meeting documents are now ranked among the newest 200 matches, as transcripts already were
  among the newest 400. The total still counts every match.
- **The "Search in" counts** come in two calls, so the quick numbers don't wait for the transcript counts.

## Long-transcript phrase matching (#3049)

PostgreSQL's `tsvector` caps lexeme positions at 16,383 (roughly 2 hours of speech), so `content_tsv @@ phraseto_tsquery(...)` cannot match a multi-word phrase ("data center", "short-term rental", "license plate reader") that first appears late in a long meeting.

**Choice:** instead of materializing a chunked `event_document_chunk` table (which would add gigabytes of duplicated `tsvector` storage and another GIN index on a disk-constrained host), `int_topic_phrase` carries `q_plain` (`plainto_tsquery`, unordered AND — unaffected by the 16,383 position cap), `is_multi_word`, and `kw_regex` (the same word-start regex `topic_transcript_link` uses, with `[\s-]+` between words). Inside `int_transcript_keyword_topic`:

- Short transcripts (`content_length < 60,000` chars) never touch `q_plain` or `content`.
- Long transcripts (`content_length >= 60,000` chars, safely below 16,383 words) evaluate `e.tsv @@ vp.q_plain` against the already-detoasted `content_tsv` in the same parallel scan, then detoast `event_documents.content` at most once per candidate document (`unnest(array[d.content])`) to verify `d.content ~* c.kw_regex`.

**Cost and measured lift (2026-12-15, local warehouse, AL 2026 transcripts, 2.9 s for 3 curated topics):**
- **Disk:** 0 extra tables, 0 extra indexes (+3 small columns on the ~1,000-row `int_topic_phrase`).
- **Recall on long transcripts (≥90,000 chars, n = 131):** Data centers (`100001`) rose from 17/131 (12.98%) to 29/131 (22.14%, +12 meetings including `weQsRvG1wrA`, `Z2AUbYjFEcc`, `mAeYclXKwO8`); Short-term rentals (`100003`) from 26/131 (19.85%) to 29/131 (22.14%, +3); Flock and license plate readers (`100004`) from 8/131 (6.11%) to 14/131 (10.69%, +6).

## Long-document phrase matching in `topic_document_link` (#4655)

Unlike transcripts, only `474` of `535,333` rows in `event_meeting_document` have `word_count >= 12,000`, though individual PDFs reach `3.1 MB`. Combining `q_plain` with `content ~* kw_regex` and un-materialized `regexp_instr` / `ts_headline` expressions took `1,542.90s` (~25.7 min) on the initial `#4636` build.

**Choice:** materialize a tiny tail-chunk table `intermediate.int_meeting_document_tail_chunk` (`2,376` rows, overlapping 60,000-char `tsvector` chunks with 500-char overlap starting at char 30,000, GIN-indexed on `content_tsv`, built in `33.37s`). `topic_document_link` then runs two GIN-backed `phraseto_tsquery` legs (`word_count > 0` on the head table plus the tail-chunk table for multi-word phrases), materializes `doc_pos`, `doc_win`, and `passage` so Postgres never inlines `regexp_instr`/`ts_headline` into the `Join Filter`, and caps the full-document `ts_headline` fallback at `length(content) <= 200,000` chars.

**Measured result (2026-12-18, `dev`):** `topic_document_link` dropped from **`1,542.90s` to `247.39s` (6.2× faster)**, preserving `31,037` of `31,214` rows (`99.4%` parity; `165` of `183` dropped are `> 200,000`-char PDFs where `window_hl` returned no `<mark>`). All `9` Tuscaloosa County Commission `#4333` shelter minutes documents remain linked (`44` rows for topic `100017`).

## Later (owner decisions)

- **The nightly builds only what changed:** `state:modified+` with source freshness, plus a `tag:daily` for models that
  use `current_date`.
- **Move API full-text search to the stored `content_tsv` column**, then drop the expression index on `event_documents`.

## How we measure

Measure each of these before and after one nightly build. Most of them are running totals, so compare the difference:

- `pg_stat_database` `temp_files` and `temp_bytes`;
- `checkpoints_req` and `checkpoints_timed`;
- the buffer hit ratio;
- each model's `execution_time` in `run_results.json`;
- the four slow home page calls from #3637, timed with `curl` 5 times each.
