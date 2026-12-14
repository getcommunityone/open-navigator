---
pr: 3553
branch: fix/3385-fk-repoint-dbt-old
title: "fix(dbt): repoint foreign keys left on a __dbt_old copy of their parent (#3385)"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (no reviewer subagent available in this session)
verdict: approve-with-nits
---

# PR Review: fix(dbt): repoint foreign keys left on a __dbt_old copy of their parent (#3385)

## Summary
The `on-run-end` hook `ensure_declared_foreign_keys` failed on every run with "constraint ... already exists". When
`drop_backup_no_wait` renamed a busy parent to `<parent>__dbt_old_<ts>`, the child keys followed it. The macro then
tried to add a key of the same name against the live parent. Before it adds a key, the macro now finds stale keys on
the child: the same name pointing elsewhere, or the same columns pointing at a `<parent>__dbt_*` copy. It drops them
and adds the live key in one `ALTER TABLE`. Two consecutive `dbt run --select topic_place_reading` runs on the local
warehouse both finished with `ERROR=0`. The first repointed 17 keys and the second found all 235 present. The verdict
is approve-with-nits: the fix is narrow, tested, documented, and keeps the foreign keys that CLAUDE.md requires.

## Scope of Change
- Files changed: 4 (+134 / -5), plus this review file
- Areas touched: dbt_project, tests, web_docs
- Commits:
  - 7ed1e09aa fix(dbt): repoint foreign keys left on a __dbt_old copy of their parent (#3385)
  - 5c5f7e2b1 docs(pr-3553): auto-write rubric review [skip review]
- Range reviewed: `8b688c2de..7ed1e09aa`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| API Types | pass |
| Backend Tests | pending when this was written |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The DB URL was read from `.env` in-process and never printed or committed.
- Fabricated data: clean. Nothing in `api/` or `web_app/` changed.
- Personal data: clean.
- Destructive data changes: clean. The macro drops only foreign-key constraints, and only when it adds the
  replacement key in the same statement. No rows or tables are deleted. The 33 `__dbt_old_*` tables are left for the
  owner, as #3385 asks.

## Strengths
- The drop and the add happen in one `ALTER TABLE ... DROP CONSTRAINT IF EXISTS ..., ADD CONSTRAINT ...`, so a child
  never goes without its key, even for a moment.
- The dry run reports repoints without touching anything. It was run on the warehouse before the real run.
- The stale-copy match follows the `drop_backup_no_wait` naming (40-character prefix + `__dbt_`) and stays in the
  parent's schema.
- There's a regression test for the exact collision path, plus tests for multiple stale keys and the query's matching.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `dbt_project/macros/ensure_declared_foreign_keys.sql`, repoint branch: `DROP CONSTRAINT` takes ACCESS EXCLUSIVE on
  the child, and the plain add path took only SHARE ROW EXCLUSIVE. A long reader on the child would make the repoint
  wait, and readers would queue behind it. This happens once per stale rename, not on every run. A `lock_timeout`
  with skip-on-busy (as in `drop_backup_no_wait`) would bound it. Verified by reading the Postgres lock table for
  ALTER TABLE subcommands; not reproduced.
- When a child has both a live key and a stale key on the same columns, the "already present" branch leaves the stale
  one. This wasn't seen on the warehouse (0 live tables with stale keys after the run). It would matter only if both
  ever coexist.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `fix/3385-...`, `Closes #3385`. The issue has all four parts and its Jira subtask (SCRUM-1755 under OPS-1.2). |
| Conventional Commits | yes | Co-author trailer present |
| No fabricated data | yes | |
| New Python in `packages/` | n/a | No new runtime Python |
| dbt for transformations | yes | Macro change only |
| Naming | n/a | |
| Keys | yes | Keeps and restores the declared FKs on the live parent |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | |
| Docs | yes | `dbt-foreign-keys-cascade-drop.md` new section + check query; `non-blocking-table-rebuilds.md` link |
| Telemetry and logging | n/a | |
| Tests | yes | `test_macro_repoints_a_key_left_on_a_dbt_old_copy_of_the_parent` fails on main (no drop, add collides) |
| Shared libraries | n/a | No `packages/` change |

## Test Coverage
- `pytest tests/test_ensure_declared_foreign_keys_783.py tests/test_dbt_backup_drop_2345.py`: 17 passed, 2 skipped
  (the skips were already there).
- `ruff check tests/test_ensure_declared_foreign_keys_783.py`: clean.
- dbt (main's dbt, from the worktree, after merging origin/main): `run-operation ensure_declared_foreign_keys` dry run,
  then `dbt run --select topic_place_reading` twice. Both exit 0 with `PASS=16 ERROR=0`.
- Check query afterwards: 0 keys on live `gold` tables reference a `__dbt_old`/`__dbt_backup` relation.
- `dbt ls --select <model>+` doesn't apply: no model changed, only an on-run-end macro.

## Verdict
approve-with-nits. Nothing blocks the merge once Backend Tests is green. The nits are optional.
