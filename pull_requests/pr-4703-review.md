---
pr: 4703
branch: perf/2137-openstates-bills-cte
title: "perf(openstates): replace correlated child subqueries with single-pass CTEs (#2137)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 95bcccb2afc22bcc5fee95373df91aee067ef731
verdict: approve-with-nits
---

# PR Review: perf(openstates): replace correlated child subqueries with single-pass CTEs (#2137)

## Summary
Replaces the 4 correlated child subqueries in `ingestion.openstates.bills.build_fetch_sql` with single-pass hash-aggregated CTEs (`target_bills`, `sp`, `ab`, `ti`, `bi`) filtered by `WHERE bill_id IN (SELECT id FROM target_bills)` and pushes `LIMIT %s` inside `target_bills` (ordered by `b.id`). Keeps `_child_agg_subquery` intact and skips missing child tables gracefully. Fixes >6m hangs on unindexed local OpenStates dumps (`42,309` bills refreshed in `214.5s`). Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 2 (+165 / -41, excluding review file)
- Areas touched: packages/ingestion
- Commits: `95bcccb2a` perf(openstates): replace correlated child subqueries with single-pass CTEs (#2137)

## CI Status
| Check | Status |
|---|---|
| Trusted author / PR conventions / CI - Build & Test / CodeQL | Must pass on final commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
- **Personal data / Privacy and data ethics:** clean (public legislative bill records).
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean.

## Strengths
- Clean single-pass `GROUP BY bill_id` CTEs eliminate repeated full table scans when child tables lack `bill_id` indexes.
- Parameterized `LIMIT %s` pushed deterministically into `target_bills` (`ORDER BY b.id`).
- Preserves `_child_agg_subquery` and logs skipped child tables via `loguru`.
- Zero overlap with open PRs `#4699`, `#4700`, `#4701`, or `#4702`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/ingestion/src/ingestion/openstates/bills.py`: `_child_agg_cte` checks `usable` fields without checking `"bill_id" in present_cols` (same behavior as `_child_agg_subquery`; harmless on OpenStates schema).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `perf/2137-openstates-bills-cte` (slug 20 chars <= 40); `Refs #2137`; Jira Attributes table (`CORE` / `CORE-1.4`) |
| Conventional Commits | Yes | `perf(openstates): ...` |
| Telemetry and logging | Yes | Uses `loguru` |
| Tests | Yes | `pytest` `28 passed` (adds single-pass CTE, pushed `LIMIT`, and missing-table tests); `ruff` clean |
| Author trust | Yes | `jcbowyer` |

## Test Coverage
- Reported locally: `pytest packages/ingestion/tests/test_openstates_bills.py` (`28 passed`), `ruff check --select F,E9,W6` clean, live `--state ca --session 20252026 --limit 10 --dry-run` (`10` bills in `13.7s`).
- Pending in CI: full required suite.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
