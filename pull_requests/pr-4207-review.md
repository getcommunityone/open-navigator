---
pr: 4207
branch: feat/4205-dbt-descriptions-as-comments
title: "feat(dbt): copy dbt descriptions into the database as comments, without a rebuild"
author: claude (cloud session)
reviewed_at: 2026-12-17
reviewer: data-dbt-specialist subagent and coordinator
verdict: approve-with-nits
---

# PR Review: feat(dbt): copy dbt descriptions into the database as comments, without a rebuild

## Summary
The PR adds the `apply_column_comments` run-operation, which writes dbt model and column descriptions as Postgres
comments. It also makes the Lakebase/Neon publish re-apply them after each swap. No model, config or
`dbt_project.yml` changes, and `dbt ls --select state:modified` against a manifest from `origin/main` lists
nothing. The reviewer found no blocking issues and two should-fix items. Both are fixed in the second commit: the
manifest-shape guard, and tests that run the macro body itself. The verdict is approve-with-nits.

## Scope of Change
- Files changed: 6 (macro, publish tool, two test files, docs page, this review)
- Areas touched: dbt_project (new macro only) / packages (hosting) / tests / web_docs
- Commits: see `git log 2075ec7..HEAD` (feat commit and the review-fix commit)
- Range reviewed: `2075ec7..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean (no served numbers; comments come from dbt descriptions).
- Personal data: clean.
- Destructive data changes: clean. Only `COMMENT ON` statements; no data or relation changes.

## Strengths
- Avoids `persist_docs` and any config change, so the nightly `state:modified+` run is untouched (verified,
  with a control edit that does flag a model).
- Descriptions go in as parameters on the Python path; identifiers are quoted with inner quotes doubled.
- A failing comment, or a missing or odd manifest, only warns; the swap has already committed.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
1. Fixed. Tests only exercised the SQL helper, not the macro body (catalog read, skip rules, gold→public
   mirror, dry run, counters). `tests/db/test_apply_column_comments_4205.py` now runs the whole macro with
   dbt's globals stubbed.
2. Fixed. `load_model_docs` could raise `AttributeError` on valid JSON of an unexpected shape (e.g. `[]`),
   which would abort the publish. It now warns and returns `{}`; there is a regression test.
### 🔵 Nits / suggestions (Minor)
- Fixed: `dry_run: "true"` (a string) was truthy-but-ignored; the macro now accepts it.
- Fixed: the public mirror counted skipped columns a second time in the summary.
- `DEFAULT_MANIFEST = Path(__file__).resolve().parents[5]` assumes the source checkout layout. The rest of
  `hosting.neon` already does the same, and a wrong path only warns.
- A relation name containing `%` would break the parameterised COMMENT; served names never do.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/4205-…`, `Closes #4205`, issue has the four parts |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | Nothing in `scripts/` |
| dbt for transformations | ✅ | No SQL logic in Python; comments only |
| Docs | ✅ | `web_docs/docs/deployment/lakebase-production.md` |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | Macro SQL + body, publish swap on throwaway Postgres, unit tests |
| Shared libraries | ✅ | `packages/hosting/tests` run: all pass except 2 tests in `test_regenerate_bills_map.py`, which fail on `main` too here because the local venv lacks `pytest-asyncio` |

## Test Coverage
- Ran `REQUIRE_DB_TESTS=1 pytest tests/db/test_apply_column_comments_4205.py packages/hosting/tests`: 237 passed
  (2 failures, environment-only as above).
- Ran `dbt run-operation apply_column_comments` (dry and real) on a throwaway Postgres: the comments are set with
  the quotes intact.
- `dbt ls --select state:modified --state <main manifest>`: no nodes selected, re-run after the fixes.

## Verdict
approve-with-nits. Merge once the required checks are green.
