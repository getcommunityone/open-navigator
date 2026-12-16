# PR #3943 Review — perf(dbt): scan-log guard and work_mem override for three slow models

Reviewed by: data-dbt-specialist (Cursor agent)  
Branch: `perf/3925-slow-model-spill` → `main`  
Diff range: `origin/main..063505242`

## verdict: approve

No blocking findings. One nit.

---

## Scans

| Scan | Result |
|---|---|
| Secrets | ✅ None. No API keys, passwords, tokens, or credentials in the diff. |
| Fabricated data in a served path | ✅ None. Changes are dbt config and Jinja only; no data values. |
| Personal data | ✅ None. |
| Privacy and data ethics | ✅ None. |
| Destructive / bulky data | ✅ None. |

---

## Compliance

| Rule | Status |
|---|---|
| Issue first | ✅ Issue #3925 opened with four parts (Problem, Done when, Contract, Read first). Branch matches `perf/3925-slow-model-spill`. |
| Conventional Commits | ✅ `perf(dbt): scan-log guard and work_mem override for three slow models (#3925)` |
| No fabricated data | ✅ |
| New Python in `packages/` | n/a — no Python changed |
| dbt for transformations | ✅ — changes are dbt Jinja config and pre_hook settings only |
| Naming | n/a — no new columns |

---

## Findings

### int_transcript_keyword_topic

The Jinja guard correctly uses `information_schema.tables` to test for the scan log before
querying it, preventing a "relation does not exist" error when the table hasn't been created
yet (pre_hook runs after Jinja compilation). When the log exists but is empty, `full_scan`
is set to `true`, which is correct: leg 1 covers all transcripts (no `created_at >` filter),
so leg 2 (all old transcripts × all changed topics) would be pure redundant work.

The only code path that runs `run_query` twice (once for exists check, once for count) is
guarded by `execute and not full_scan`, so it doesn't slow down parse phase or non-incremental
runs.

### event_documents and meeting_passage_speaker

`set local work_mem = '128MB'` and `set local jit = off` are session-local (`SET LOCAL`)
overrides that last only for the duration of the model's transaction. Each dbt thread has
its own connection, so this doesn't interfere with other parallel models. The same pattern
was already used by `int_transcript_keyword_topic` (#3648, comment in the existing code).

`set local jit = off` is appropriate because: at 4 MB work_mem the planner's cost estimates
are wrong (it underestimates hash join cost), which triggers JIT compilation for queries
that are fast once given adequate memory. With 128 MB work_mem, JIT adds overhead without
benefit for these medium-size queries.

---

## Nits

🔵 The two `run_query()` calls for the scan-log check in `int_transcript_keyword_topic`
(exists + count) could be combined into one SQL call:
```sql
select coalesce((select count(1)::int from <schema>.int_transcript_keyword_topic_scan
                 where exists (select 1 from information_schema.tables ...)), 0)
```
Not blocking: the two-call form is easier to read and runs in milliseconds at compile time.

---

## What was not run

- `dbt run` / `dbt build` on these models was **not** run (the 428-min model is explicitly
  prohibited by the task).
- `dbt compile` on all three models **succeeded** with no errors.
- Tests that read the full relations (`assert_event_documents_*`,
  `assert_topic_link_place_matches_keyword_topic`, `assert_school_board_recording_held_out_*`)
  were **not** run because they build the full relation.
- The `tracker_sync.py attach --apply` was run but timed out; the owner should run it to
  attach the Jira subtask to issue #3925.

---

## CI

Required checks (Frontend Build, Documentation Build, Backend Tests, API Types) must be green
before merge. If green and no conflicts: squash-merge with `gh pr merge 3943 --squash --admin`.
