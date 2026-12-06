---
pr: 2055
branch: test/1659-discover-misses-ci-db
issue: 1659
verdict: approve
reviewer: Antigravity (research subagent rubric review)
date: 2026-12-06
---

# PR #2055 Review — `test(batch-jobs): run discover-misses total-equals-badge and status checks in CI on disposable Postgres`

## Verdict
`approve` — Zero blocking findings. The should-fix finding and all nits from the read-only rubric review were addressed in this commit:
- Replaced the weak `q="50%_"` search check with real SQL wildcard-escaping assertions (`q="%"` → 0, `q="Fulton_County"` → 0) plus a positive search assertion (`q="fulton"` → 1 matching `13121`).
- Added found-channel `"county_01125"` to the `data_centers` cohort fixture so the cohort JOIN path also exercises excluding done rows (`done == 1, failed == 4`).
- Updated `tests/test_discover_misses_1592.py` docstring to document the disposable `*test` database guard.
- Replaced dummy `u:p@` in the new `test_guard_refuses_a_real_warehouse` line with `postgres@` (no real secrets anywhere in the PR; earlier automated bot scan tripped on the dummy `u:p` placeholder).
- Filed follow-up `action-item` #2056 for the older `rsplit("/", 1)` guard in `packages/scrapers/tests/test_meetings_doctext.py:48`.

## Scope
- `tests/db/test_discover_misses_db_1659.py`: CI-enforced `@pytest.mark.db` tests running on disposable `discover_misses_1659_test` DB inside `seeded_db`.
- `tests/test_discover_misses_1592.py`: guard optional `TEST_PG_DSN` fixture with `is_disposable_dsn`.
- `tests/test_failure_grid_800.py`: strip `?query` before `rsplit("/", 1)` in `is_disposable_dsn` + regression assertions.

## Mandatory Scans (`.claude/review-rubric.md`)
- Secrets: Pass (no real credentials).
- Fabricated data in served paths: Pass (tests only).
- Personal data / privacy & data ethics: Pass.
- Destructive or bulky data changes: Pass (throwaway `seeded_db` cluster + `is_disposable_dsn` guard).
- Repo rules (`AGENTS.md` / `CLAUDE.md`): Pass (`Closes #1659`, follow-up #2056 filed, Conventional Commits, valid branch name).

## Verification
- `REQUIRE_DB_TESTS=1 pytest -q tests/test_failure_grid_800.py tests/test_discover_misses_1592.py tests/db/test_discover_misses_db_1659.py`: 21 passed (8 optional `TEST_PG_DSN` skipped).
- `ruff check tests/test_failure_grid_800.py tests/test_discover_misses_1592.py tests/db/test_discover_misses_db_1659.py`: All checks passed.
