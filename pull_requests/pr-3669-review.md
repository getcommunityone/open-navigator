---
pr: 3669
branch: perf/3663-grant-reuse-id-dup-indexes
title: "perf(dbt): grant reuses grant_id from int_grants__line; drop duplicate weekly_edition PK indexes"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (Claude Code /pr-review; no reviewer subagent available in this session), merged with the github-actions automated review
head_sha: 093cbdb02439c756fad89acf19d93f505ab58379
verdict: approve-with-nits
---

# PR Review: perf(dbt): grant reuses grant_id from int_grants__line; drop duplicate weekly_edition PK indexes

## Summary
Row 14 (PR J) of the #3642 dbt performance plan. `grant` now selects the `grant_id` that `int_grants__line` already
computes (the same `dbt_utils.generate_surrogate_key` over the same 15 uncast columns) instead of hashing again;
`grant` gets `set local maintenance_work_mem = '1GB'` after `swap_guard()`, `int_grants__line` gets
`set local work_mem = '128MB'`, and the `unique: True` index entries that duplicated the enforced contract PKs are removed
from `weekly_edition` and `weekly_edition_item`. I re-checked the output-equivalence claim on the implementer's sample
(0 rows in EXCEPT ALL both ways, identical columns, types and order) and traced it in the code: it holds. No speed-up
was measured on this loaded host, which the PR says plainly; the change is safe and cheap, so it goes in with nits.

## Scope of Change
- Files changed: 4 (+21 / -12, no generated files); this review file added by the bot and updated here
- Areas touched: dbt_project
- Commits:
  - 093cbdb02 perf(dbt): grant reuses grant_id from int_grants__line; drop duplicate weekly_edition PK indexes
  - b4f65af98 docs(pr-3669): auto-write rubric review [skip review] (CI bot)
- Range reviewed: `8c1121065..093cbdb02`

## CI Status
Read with `gh pr checks 3669` on head b4f65af98 (the bot's review commit on top of 093cbdb02).

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| Write pull_requests/pr-N-review.md | pass |
| CodeQL / Analyze (actions, js-ts, python) | pass |
| Docker Build Test (Full Stack) | skipped (no Docker files changed; not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (dbt config and SQL only).
- Fabricated data in a served path: clean (no `api/` or `web_app/src/` change; no constants).
- Personal data / privacy and data ethics: clean (no new columns or served fields; the grant rows are unchanged).
- Destructive or bulky data changes: clean in the diff. Nothing is dropped by this PR. The two existing duplicate
  indexes in gold and the two `perf_scratch."3663_*"` tables (83 MB each, confirmed present) are left for the owner,
  as the PR body says.

## Strengths
- The equivalence argument is tight: `grant`'s old hash read the 15 columns through `g.*` from `int_grants__line`
  with no cast in between, so it hashed exactly what `int_grants__line` hashed. The sample confirms it.
- `swap_guard()` stays the first in-transaction pre_hook, and no before-begin hook was added (manifest shows both
  `grant` pre_hooks with `transaction: true`), so the swap stays atomic and `SET LOCAL` ends with the model's
  transaction. The same `set local` pre_hook pattern is already used by eight other models.
- The PR is honest about results: timings within noise, spill not removed, full-size effect unmeasured.
- Removing the duplicate unique index entries is right: the enforced contracts still create `weekly_edition_pkey` and
  `weekly_edition_item_pkey`, and both models are incremental with `full_refresh=false`, so nothing in gold changes
  on the next run.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/intermediate/int_grants__line.sql:1-2`: the comment says the sort "spilled ~3.5 GB of temp
  files at the 4 MB server default", which reads as if 128 MB stops the spill. The PR's own EXPLAIN ANALYZE on an
  18% sample (1.85M rows) still shows an external merge of about 547 MB at 128 MB, so the full build will still spill
  gigabytes; the setting only cuts merge passes. Verified against the PR body's measurements. Fix: say "fewer merge
  passes; it still spills" so the next reader doesn't think `temp_file_limit` headroom was solved.
- `dbt_project/models/marts/grant.sql:7-8`: `maintenance_work_mem = '1GB'` was not measured (no index build was run),
  and GIN builds use their whole budget. At review time this host had 6 GB available and 7 of 8 GB swap in use.
  Not a reason to hold the PR (it is `SET LOCAL`, one build at a time, and `grant` is built by hand), but the next
  by-name `grant` rebuild should record the index-build time and memory, as the PR's "Not in this PR" already notes.
- `dbt_project/models/marts/grant.sql:1-6` (existing text, not this PR): the header still says "~6.7M rows" (gold.grant
  reltuples is 10,165,747) and "the first post_hook ensures" pg_trgm, but the only post_hook is
  `swap_guard_check()`. The PR edited the comment block next to it; worth correcting when the file is next touched.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `perf/3663-…`; body has `Closes #3663` and `Refs #3642`; #3663 has Problem, Done when, Contract, Read first, a `Story:` line and its Jira subtask (SCRUM-2403 under triage SCRUM-2091). PR conventions check passes. |
| Conventional Commits | Yes | `perf(dbt): …` with the Claude co-author trailer. |
| No fabricated data | Yes | Scan clean. |
| New Python in `packages/` | n/a | No Python. |
| dbt for transformations | Yes | All changes are dbt models/config. |
| Naming | Yes | No new names; no `dim_`/`fact_`. |
| Keys | Yes | PKs unchanged and constraint-backed. Checked in the warehouse: FK `weekly_edition_item_jurisdiction_id_week_start_fkey` depends on `gold.weekly_edition_pkey`, not on the duplicate unique index, so the owner's later `DROP INDEX gold."9b15a5527e2bd9cb74fb08a92ca55328"` will not be blocked by the FK. |
| Calendar years | Yes | `tax_year` still cast to integer; untouched. |
| Scope label / match evidence | n/a | No UI. |
| Docs | n/a | No behaviour, contract, operator UI or grain change; `models.odcs --check` passes per the PR. |
| Telemetry and logging | n/a | No Python. |
| Tests | Yes (equivalence) | No behaviour change to test; the EXCEPT ALL check and the existing `grant_id` unique/not_null tests cover it. |
| Shared libraries | n/a | No `packages/` change. |

## Test Coverage
Run locally for this review (worktree `/home/developer/projects/on-3663`, main's dbt 1.11.9 by absolute path, target
path in the session scratchpad):
- `dbt parse`: passes.
- `dbt compile --select grant int_grants__line weekly_edition weekly_edition_item`: no errors. Manifest confirms the
  pre_hooks (`swap_guard()` then `set local maintenance_work_mem = '1GB'` for `grant`, both in-transaction;
  `set local work_mem = '128MB'` for `int_grants__line`) and the remaining index lists.
- `dbt ls --select int_grants__line+ grant+ weekly_edition+ weekly_edition_item+`: `int_grants__line`, `grant`,
  `patient_assistance_grant`, `company_grant`, `serving_grant`, `weekly_edition`, `weekly_edition_item`; matches the
  PR. All are unaffected because the outputs are identical.
- Independent equivalence re-check on the implementer's sample (`perf_scratch."3663_old"` vs `"3663_new"`, grantor_ein
  94xxxxxxx; read-only, nothing created): 229,420 rows each; EXCEPT ALL old-new = 0 and new-old = 0 over all 21
  columns except `dbt_loaded_at`; column names, types and ordinal positions identical; 229,420 distinct non-null
  `grant_id`. The sample SQL files differ from the compiled models only in the grantor_ein filter and the `grant_id`
  line.
- `int_grants__line`: compiled SELECT unchanged (only a blank line differs), so its output is unchanged by
  construction; not re-run.
- Not run: a full rebuild of `grant` or `int_grants__line` (the build-time effect at full size is still unmeasured).
- Disk: C: had 52 GB free; nothing was written.

## Verdict
**approve-with-nits.** Nothing blocking: the change is output-identical, keeps the swap guard intact, and CI is green.
The nits are comment accuracy and recording the full-size effect on the next by-name rebuild. Left for the owner, not
for this PR: dropping `gold."9b15a5527e2bd9cb74fb08a92ca55328"` and `gold.f2580198fd8b2bb0f1fca6f8712c1180` (safe,
see Keys), and removing `perf_scratch."3663_old"` and `perf_scratch."3663_new"`.
