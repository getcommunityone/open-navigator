---
pr: 2063
branch: test/1604-related-bills-live-warehouse
title: "test(api): add live warehouse and real-Postgres tests for related_bills on meeting passages"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: research subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: test(api): add live warehouse and real-Postgres tests for related_bills on meeting passages

## Summary
This PR closes #1604 by adding live-warehouse tests (`tests/test_api_topic_related_bills.py`) and a CI-enforced real-Postgres test (`tests/db/test_topic_related_bills_db_1604.py`) for `api/routes/topic_related_bills.py`. The live suite (`@pytest.mark.live`, gated by `RUN_LIVE_TESTS=1`) verifies that `public.topic_legislation_bill` exposes all 10 columns queried by `RELATED_BILLS_SQL`, that `fetch_related_bills` attaches valid bills to Alabama data-center passages, and that `GET /api/data-centers/meeting-mentions?state=AL` returns passages carrying `related_bills`, skipping cleanly whenever the warehouse or marts are unavailable. The `@pytest.mark.db` test exercises `RELATED_BILLS_SQL` and `fetch_related_bills` in an isolated disposable database inside `seeded_db` whose DDL matches `dbt_project/models/marts/topic_legislation_bill.sql` column-for-column. Local `ruff`, DB tests, unreachable-warehouse skip tests, and live-warehouse tests all pass; both minor nits from the initial review were addressed on the branch, so the verdict is `approve-with-nits`.

## Scope of Change
- Files changed: 2 (+361 / -0, excluding this review file)
- Areas touched: tests (`tests/test_api_topic_related_bills.py`, `tests/db/test_topic_related_bills_db_1604.py`)
- Commits:
  - `ab55d773` test(api): add live warehouse and real-Postgres tests for related_bills on meeting passages
  - `b5dda48c` docs(pr-2063): auto-write rubric review [skip review]
  - follow-up commit addressing both minor nits and updating this review
- Range reviewed: `origin/main..HEAD` (excluding this review file)

## CI Status
| Check | Status |
|---|---|
| PR conventions | pass |
| Write pull_requests/pr-N-review.md | pass |
| Detect Docker-relevant changes | pass |
| Documentation Build (Docusaurus) | pass |
| Frontend Build (TypeScript + Vite) | pass |
| Backend Tests (Python) | re-verify on final head commit (verified locally with `REQUIRE_DB_TESTS=1`) |
| API Types (OpenAPI -> TypeScript) | re-verify on final head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. Connection settings read environment variables (`NEON_DATABASE_URL_DEV`, `DATABASE_URL`, `TOPIC_TEST_DB_HOST`, `TOPIC_TEST_DB_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD`) with an empty default password and no hardcoded credentials, tokens, or `.env` values.
- **Fabricated data in a served path:** clean. Only files under `tests/` are added; nothing in `api/` or `web_app/src/` is modified. Synthetic bill rows live exclusively inside `tests/db/test_topic_related_bills_db_1604.py`.
- **Personal data / Privacy and data ethics:** clean. Only public state legislative records (`topic_legislation_bill`) and synthetic bill fixtures are used; no private person details, sensitive traits, minors, or scraping code.
- **Destructive or bulky data changes:** clean. Live tests are read-only (`SELECT` only). The `@pytest.mark.db` test operates solely inside the ephemeral `seeded_db` cluster (`tests/db/conftest.py`), isolates its DDL in a dedicated database (`related_bills_1604_test`) built via `_dsn_for_db` (which preserves `?host=...&port=...` query parameters), and drops that database in a `finally:` block without touching `seeded_db`'s shared `postgres` tables.

## Strengths
- `_DDL` in `tests/db/test_topic_related_bills_db_1604.py` matches all 20 columns and types of `dbt_project/models/marts/topic_legislation_bill.sql` (`introduced_date date`, `last_action_date date`, etc.), and `_REQUIRED_BILL_COLUMNS` in `tests/test_api_topic_related_bills.py` matches all 10 `b.*` columns referenced by `RELATED_BILLS_SQL`.
- Adding a `@pytest.mark.db` test in addition to the `@pytest.mark.live` tests means SQL syntax, `unnest(...)` parameter casts, coalesce date-window bounds, closest-in-time ordering, `MAX_BILLS_PER_MEETING=3` capping, unmapped-category filtering (`study`), `aligns_with_title` for both stances, and missing-table degradation are all enforced on real Postgres on every CI run.
- Clean-skip semantics cover connection refused/timeouts, auth errors (`asyncpg.PostgresError`), missing schemas/tables (`UndefinedTableError` / `InvalidSchemaNameError`), and empty Alabama fixtures, and are directly verified by `test_live_helper_skips_cleanly_when_warehouse_unreachable`.
- `_dsn_for_db` strips and re-attaches `?query` before splitting on `/`, avoiding the Unix-socket query-param DSN bug (#2058).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- **Fixed on branch:** `tests/test_api_topic_related_bills.py:132-138` — replaced `SELECT DISTINCT ON (video_id) ... ORDER BY video_id, meeting_date DESC LIMIT 40` with `GROUP BY video_id, state_code ORDER BY max(meeting_date) DESC, video_id LIMIT 40` so the sample truly selects the 40 newest Alabama videos rather than alphabetically first `video_id`s.
- **Fixed on branch:** `tests/db/test_topic_related_bills_db_1604.py` — added `WITH (FORCE)` to `DROP DATABASE IF EXISTS related_bills_1604_test` matching `tests/db/test_social_follows_tag_db.py:81`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `test/1604-related-bills-live-warehouse`, PR says `Closes #1604`, issue #1604 has Problem, Done when, Contract, and Read first |
| Conventional Commits | Yes | `test(api): ...` with `Co-authored-by: Antigravity <antigravity@google.com>` |
| No fabricated data | Yes | Scan clean; test-only diff |
| New Python in `packages/` | Yes | Only test modules under `tests/` and `tests/db/`; nothing in `scripts/` |
| dbt for transformations | n/a | No dbt models or transformations added; test DDL matches `topic_legislation_bill.sql` |
| Naming | Yes | `state_code` and `state` both present in test DDL; no `dim_`/`fact_` names |
| Keys | n/a | No `public` model or `schema.yml` changed |
| Calendar years | n/a | Test DDL uses `year integer` matching `topic_legislation_bill.sql` |
| Scope label matches filter | n/a | No UI or filter change |
| Match evidence on filtered tiles | n/a | No frontend or snippet change |
| Docs | n/a | Test-only PR; no behavior, contract, UI, or grain changes |
| Telemetry and logging | n/a | Test-only PR; no API route or package code changed |
| Tests | Yes | Adds unit, clean-skip, CI real-Postgres (`@pytest.mark.db`), and live-warehouse (`@pytest.mark.live`) tests for `topic_related_bills` |
| Shared libraries | n/a | `packages/` not touched |

## Test Coverage
- **Ruff:** `ruff check --no-cache tests/test_api_topic_related_bills.py tests/db/test_topic_related_bills_db_1604.py` — `All checks passed!`.
- **Unit + DB (CI mode):** `REQUIRE_DB_TESTS=1 pytest -p no:cacheprovider -v tests/test_api_topic_related_bills.py tests/db/test_topic_related_bills_db_1604.py` — 3 passed, 3 skipped (`@pytest.mark.live`).
- **Live clean-skip (no warehouse credentials):** `RUN_LIVE_TESTS=1 pytest -p no:cacheprovider -v -rs tests/test_api_topic_related_bills.py` — 2 passed, 3 skipped cleanly.
- **Live warehouse (local `.env` / `localhost:5433`):** `RUN_LIVE_TESTS=1 pytest -p no:cacheprovider -v -rs tests/test_api_topic_related_bills.py` — 5 passed.

## Verdict
`approve-with-nits`. No blocking or important issues found; both minor nits addressed on the branch. Ready to merge once required CI checks are green on the final head commit.
