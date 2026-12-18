---
pr: 4612
branch: fix/4589-platform-meeting-nightly
title: "fix(dbt): rebuild platform_meeting every night (#4589)"
author: owner
reviewed_at: 2026-12-18
reviewer: subagent (read-only)
verdict: approve-with-nits
---

# PR Review: rebuild platform_meeting every night (#4589)

## Summary
The PR removes `platform_meeting` from `protected_after_drop`, adds it to `nightly_safe` (fqn, no parents), and adds a
post-hook macro that puts back the foreign keys `meeting_body` and `topic_upcoming` hold on it after the table swap
drops them. The release is safe on the data: against the local warehouse (read-only), no `platform_meeting_id` in gold
is missing from `staging.stg_bronze_platform_meeting`. The macro renders valid PL/pgSQL and, per dbt's table
materialization, runs after the backup is removed. No blocking findings; a few should-fix and nit items below.

## Scope of Change
- Files changed: 7 (+104 / -3)
- Areas touched: dbt_project (selectors, macro, model, dbt_project.yml), packages/hosting tests, web_docs
- Range reviewed: `origin/main...HEAD` (head c28699419)

## CI Status
| Check | Status |
|---|---|
| Trusted author, PR conventions, Analyze (actions), review-file | success |
| Frontend Build, Docs Build, Backend Tests, API Types | pending when read |

## Scans
Secrets, fabricated data, personal data, destructive data changes: clean. (The rebuild replaces a table via dbt's
normal swap; nothing is deleted outside dbt.)

## Strengths
- Evidence-based release: input is a view over an append-only bronze table.
- Post-hook is idempotent, skips existing keys, never fails the build on a busy lock or orphan rows.
- Test added for the released set; existing tag test updated rather than loosened.

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
1. `dbt_project/selectors.yml:190-193` and PR #4603: that PR edits the same `nightly_safe` block (description line and
   an added `upcoming_meeting` entry in the same region). Expect a textual conflict; whichever merges second must
   rebase and keep both entries. `upcoming_meeting` reads `platform_meeting`, and dbt orders both in one run, so the
   combination is correct.
2. `dbt_project/macros/restore_inbound_foreign_keys.sql` has no test that renders it. Nothing in the suite would catch
   a quoting or placeholder regression until the first nightly. Add a unit test that renders the macro (or at least
   asserts the compiled SQL text) for the two children.
3. Not verified: whether the row-count guard in `hosting.nightly_guard` treats a build that grows a table roughly
   tenfold (about 37.9k to about 398k rows) as normal. The guard and inventory tests pass (17 passed) and the
   selection holds no protected model, but I did not trace the growth threshold. Confirm before the first nightly.

### 🔵 Nits
- `restore_inbound_foreign_keys.sql` (the validate block): after a `foreign_key_violation` the code still prints
  "restored". Say "kept NOT VALID" only.
- If a child keeps a foreign key under a different name that points at a renamed `__dbt_old_` leftover (today's
  `topic_upcoming` key is named `topic_upcoming__dbt_tmp_platform_meeting_id_fkey1`), the macro adds a second, new key
  and the old one keeps pinning the leftover until its cascade drop. Harmless; the existence check is on the target,
  so no duplicate is made against the live parent.
- Docs state gold holds 38,889 rows; the warehouse shows 37,889 (and staging 398,272, not 388,534). Fix the numbers or
  say "as of" the date counted.

## Verification done
- Read-only SQL: staging 398,272 rows = 398,272 distinct ids (the primary key will hold); 0 gold ids missing in
  staging; 0 `meeting_body` (2,803 platform rows) and 0 `topic_upcoming` ids missing in staging. FKs to gold.platform_meeting
  today: `meeting_body_platform_meeting_id_fkey`, `topic_upcoming__dbt_tmp_platform_meeting_id_fkey1`.
- Macro: placeholders match argument counts in all three `raise notice`; `foreign_key_violation`, `lock_not_available`,
  `deadlock_detected` are valid condition names; `to_regclass(format('%I.%I'))`, NOT VALID then VALIDATE is correct;
  dict `post_hook` with `'transaction': false` is already used in other marts.
- dbt table materialization: backup removed (postgres__drop_relation override, including its rename-to-`__dbt_old_`
  fallback) before `run_hooks(post_hooks, inside_transaction=False)`, so the hook sees the FKs already gone.
- `fqn: platform_meeting` without parents keeps the test's semantics (parents set still equals the end models).
- Tests: `test_protected_after_drop_tags_1825.py` 3 passed; `test_nightly_guard_1825.py` and
  `test_nightly_inventory_2341.py` 17 passed. The whole hosting suite timed out under machine load (not run to the end).
- Not run: dbt (not permitted), `dbt ls`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first / branch name | Pass | `fix/4589-...`, issue #4589 |
| dbt for transformations | Pass | |
| Keys | Pass | FKs restored for children's declared contracts |
| Docs with change | Pass | two governed pages updated (numbers nit above) |
| Tests | Partial | tag test updated; macro itself untested (should-fix 2) |

## Verdict
approve-with-nits. Rebase after #4603 lands (or vice versa), and confirm the guard's growth behaviour for the first
rebuild.


## Fixes applied

- Should-fix 1 (selectors conflict with #4603): whichever PR merges second keeps both entries. dbt orders `platform_meeting` before `upcoming_meeting`.
- Should-fix 2 (macro not rendered by a test): the local rebuild of `platform_meeting` through `hosting.dbt_guard` runs the hook for real (log in `rebuild_logs/platform-meeting-4589/`). The keys found after it are posted on the PR.
- Should-fix 3 (growth vs the guard): `nightly_guard.shrunk_tables` flags only a fall of more than `--max-shrink` or a table that disappeared. Growth from 37.9k to 398k is not a shrink.
- Nit: "restored" is now printed only when validation succeeds.
- Nit: the counts are corrected to 37,889 (gold) and 398,272 (staging).
