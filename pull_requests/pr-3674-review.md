---
pr: 3674
branch: perf/3666-event-documents-analyze-md5
title: "perf(dbt): event_documents skips ANALYZE on small runs and compares text for candidates only"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (Claude, /pr-review), merged over the github-actions heuristic review
head_sha: 310d9b69a3a33624380e40f89397d2180585f552
verdict: approve-with-nits
---

# PR Review: perf(dbt): event_documents skips ANALYZE on small runs and compares text for candidates only

## Summary

The PR removes two fixed costs from the incremental build of `gold.event_documents` (#3666, part of #3642). First,
the post-hook ANALYZE (6 to 17 min) now runs only on a full refresh, with `full_run`, with the new
`event_documents_analyze` var, on a never-analyzed table, or when `n_mod_since_analyze` is above 10% of `reltuples`.
Second, the candidate ids and their source rows are now fenced in `MATERIALIZED` CTEs, so the md5 text compare runs only
on candidates, with a byte-length check before it. The compiled SQL is logically equivalent to main: the length check
can only be true where the md5s already differ. An independent sample, a different slice from the implementer's and with
extra NULL and multibyte edge cases, gave identical output (EXCEPT ALL both ways = 0). The ANALYZE decision block
resolves the three-part relation name on the live table and skips today (13,916 of 356,665 changed). All required CI is
green. Verdict: **approve-with-nits**. Nothing blocks.

## Scope of Change

- Files changed: 3 (+140 / -45, excluding this review file)
- Areas touched: dbt_project, web_docs
- Commits:
  - 310d9b69a perf(dbt): event_documents skips ANALYZE on small runs and compares text for candidates only
  - e44d47c52 docs(pr-3674): auto-write rubric review [skip review] (CI bot)
- Range reviewed: `92e8cd5eb..310d9b69a`. `event_documents.sql`, the intermediate views and `event_documents_sync`
  are unchanged on `origin/main` since the merge base.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze (actions, js-ts, python) | pass |
| Docker Build Test | skipping (no Docker files changed; not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No credentials, DSNs or `.env` content in the diff.
- **Fabricated data in a served path:** clean. No `api/` or `web_app/src/` change. The figures in the doc and comments
  (356k rows, 6 to 17 min, 135k legacy ids) trace to #3666 and `pg_stat_user_tables`.
- **Personal data / privacy:** clean. No new columns, nothing new served.
- **Destructive or bulky data changes:** clean. No index dropped, no STATISTICS target changed, no table removed,
  nothing in `data/cache/` touched. Output grain, columns, PK and FKs are unchanged. The doc's new full-refresh rule
  keeps the full refresh with the owner.

## Strengths

- The fix targets the measured cause in both cases: the expression GIN's `compute_index_stats`, and the md5 filter
  sitting below the candidate join in main's plan. The wrong "md5 is computed for candidates only" comment is fixed.
- The ANALYZE gate fails safe. A NULL row from `pg_stat_user_tables` (stats reset after a crash, a new table) gives
  `v_never IS DISTINCT FROM FALSE` = true, so ANALYZE runs. `reltuples = -1` is covered too.
- The `coalesce(..., '')` on both sides of the `octet_length` check keeps main's rule that NULL and empty text count
  as equal.
- The full-build and `full_run` branches render the same `src` as before. Only the incremental branch changed.
- The STATISTICS-target and index-drop ideas are left out on purpose, with the API query sites named.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **`dbt_project/macros/event_documents_analyze.sql:12` and `web_docs/docs/development/incremental-nightly-build.md:93`:
   "rows changed" overstates what the 10% threshold measures.** `n_mod_since_analyze` adds inserts, updates and
   deletes. The incremental `delete+insert` rewrite of a held row counts twice, and the sync hook's updates count too.
   So the hook fires when roughly 5% of rows are rewritten, not 10%. That is the safe direction, so it's only a wording
   fix: say "row modifications (a rewritten row counts as a delete and an insert)". Verified by reading the
   materialization (`incremental_strategy` delete+insert) against what PostgreSQL counts in `n_mod_since_analyze`.
2. **`incremental-nightly-build.md:100`: nothing flags the 20% case.** The owner-run full refresh above about 20% is
   only a written rule. The hook already reads `v_changed` and `v_rows`. A `RAISE WARNING` when `v_changed > 0.4 *
   v_rows` (about 20% of rows rewritten, counting each rewrite twice) would put the trigger in the dbt log where the
   nightly agent reads it. Optional.
3. **No automated test for the ANALYZE gate.** It's a behaviour change, and its only check was manual: the rendered
   `DO` block run against a temp table (never analyzed → ran, 0 changes → skipped, 20% → ran). The review added a dry
   run on the live table. A `tests/db` case would need a scratch database, and existing `tests/db` fixtures are risky
   against the live warehouse. So this stays a nit, not a request.
4. **Worktree housekeeping (not in the PR).** `dbt_project/target_perf/` and `dbt_project/target_perf_old/` are
   untracked, not ignored, in `/home/developer/projects/on-3666`. Remove them before anyone runs `git add -A` on the
   branch.

### Checked and not a finding

- **`%` in `RAISE NOTICE` through dbt.** dbt's `SQLConnectionManager.add_query` calls `cursor.execute(sql, bindings)`
  with `bindings=None` for hooks, so psycopg2 doesn't interpolate `%`. Safe.
- **`'"open_navigator"."gold"."event_documents"'::regclass`.** The three-part name resolves to the same oid as
  `gold.event_documents` on PostgreSQL 16.15. The rendered decision block, with `EXECUTE` swapped for a NOTICE and run
  on the live table, printed `13916 rows changed ... of about 356665; ANALYZE skipped`.
- **Stats visibility after commit.** On PG16 the backend flushes pending table counters when it goes idle after the
  model's commit, unless it flushed less than 1 s earlier. The last flush was before the model's transaction began, so
  the `transaction: false` hook sees the night's changes. If a non-blocking flush is skipped under contention, the
  hook undercounts for one night, and the next night catches it.
- **Autoanalyze interplay.** The table has no reloptions, and autovacuum is on (scale factor 0.1, threshold 50). Below
  the hook's threshold, autoanalyze wouldn't run either, so a skipped night leaves statistics no staler than autovacuum
  allows. `autoanalyze_count` is 0 today.
- **`event_document_id` holders for the doc's renumbering note.** Only `meeting_digest` stores the id.
  `topic_company_mention`, `meeting_policy_question_jev`, `int_business_mention__source`,
  `short_term_rental_company_mention` and `int_transcript_keyword_topic` use it only for ordering or for joins inside
  one build. The doc's "today only `meeting_digest`" holds.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `perf/3666-…`. Body says `Closes #3666`, `Refs #3642`. #3666 has Problem, Done when, Contract and Read first. `Story:` line gives the reason no story fits; filed under triage as SCRUM-2405 |
| Conventional Commits | ✅ | `perf(dbt): …` with the Claude co-author trailer |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | ✅ | All logic in the dbt model and a macro |
| Naming | ✅ | No new columns, no `dim_`/`fact_` |
| Keys | ✅ | PK, FKs and indexes unchanged. No `schema.yml` change, so no ODCS regen needed |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | ✅ | `incremental-nightly-build.md` updated in the same PR, as #3666 Done when asks |
| Telemetry and logging | n/a | |
| Tests | ⚠️ | Output equivalence shown on samples. The ANALYZE gate was tested by hand only (nit 3) |
| Shared libraries | n/a | No `packages/` change |

## Test Coverage

Run locally for this review:

- `dbt parse` on the branch: passes.
- `dbt compile --select event_documents` on the branch and on main. The compiled diff touches only the incremental
  `src` construction.
- **Independent equivalence sample** (session TEMP tables only, gone at session end; nothing written to perf_scratch,
  gold, public or bronze; C: free was 49G before and after):
  - Held rows of a different 1/256 slice (`md5(video_id)` in `[a7, a8)`), 1,361 rows read from gold, plus 25 new ids
    we don't hold, one with NULL text and one with empty text.
  - Perturbations:
    - text longer;
    - same-length ASCII change at the first character;
    - same-length change at the last character;
    - first character swapped for a 2-byte `é`;
    - text NULL where held text is non-empty;
    - segments appearing;
    - `coalesce(text, '')` (unchanged);
    - segments removed (must not rewrite).
  - Every sample id was made a candidate, so the compare predicate saw all of them. The meta, source and
    events_text_search refs were swapped for temp tables. `this` stayed the live `gold.event_documents`.
  - Result: old 514 rows, new 514 rows, EXCEPT ALL old−new = 0 and new−old = 0. The changed buckets came out as
    expected (75/89/87/79/84/75), all 25 new ids came out, and the unchanged and segments-removed buckets gave 0 rows.
  - Timing: old 28.2 s, new 25.5 s, under heavy concurrent load. Every row was a candidate here, which is not the
    nightly shape, so this doesn't measure the nightly gain.
- **Plain EXPLAIN** of both compiled SELECTs could not be repeated. Both waited on relation locks held by another
  session's `int_jurisdictions` dbt rebuild and hit a 120 s timeout. The implementer's cost figures (44.35M → 24.34M,
  md5 filter moved above the candidate join) are not independently confirmed. The logical argument doesn't depend on
  them: the result is the same either way, and only the work done differs.
- `dbt ls --select event_documents+`: not re-run (the implementer reports about 120 models). Downstream is unaffected
  because the output rows are identical.

## Verdict

**approve-with-nits.** Nothing blocks. The change is output-equivalent, and an independent sample confirms it. The
ANALYZE gate fails safe and works on the live relation, and required CI is green. The nits are a wording fix on what
the 10% counts, an optional warning for the 20% case, a missing automated test for the gate, and worktree cleanup.
