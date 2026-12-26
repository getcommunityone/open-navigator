---
pr: 5361
branch: fix/5338-edition-archive-late-meetings
title: "fix(editions): reconcile late-arriving meetings in archive and edition (#5338)"
author: John Bowyer
reviewed_at: 2026-12-25
reviewer: coordinator (read the diff and traced the SQL against the dbt models `weekly_edition` and `weekly_edition_item`)
verdict: approve-with-nits
---

# PR Review: fix(editions): reconcile late-arriving meetings in archive and edition (#5338)

## Summary
A meeting analysed after its week's edition was published appears on a later edition under `analysed_since`. Because the published `weekly_edition` row never changes, the archive and the edition page kept saying "no meetings" for that week. The PR adds a read-time `held` CTE that counts meetings per ISO week from `weekly_edition_item`, covering both the `meetings` and `analysed_since` sections. It takes `GREATEST(published, held)` for `meeting_count` and `pending_analysis_count`, and it recomputes `is_quiet` and `last_meeting_week_start`. `LINES_SQL` now also returns those late meetings under `meetings`, so the edition page matches the archive count.

I traced the SQL against `dbt_project/models/marts/weekly_edition_item.sql` and `weekly_edition.sql`. The approach is sound, and it keeps the append-only contract for published rows. I found no blocking problems. The weaknesses are that the regression tests only match SQL text, and that the archive loses its graceful fallback if `weekly_edition_item` is missing. There are also two smaller edge-case nits.

## Scope of Change
- Files changed: 4 (+140 / -13, no generated files)
- Areas touched: api, web_docs, tests
- Commits:
  - `62392eee2 fix(editions): reconcile late-arriving meetings in archive and edition (#5338)`
- Range reviewed: `4c4899a78..62392eee2` (merge base with `origin/main`)

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | Not checked: `gh` is not installed here and the GitHub MCP server failed to connect. Read these on `62392eee2` before merging. |
| `pytest tests/test_api_editions.py tests/test_api_editions_late_meetings_5338.py` | Not run: the sandbox refused the command. CI's Backend Tests will cover it. |
| `ruff check` on changed Python | Not run, for the same reason. |
| `dbt ls --select weekly_edition_item+` | Not applicable. No dbt model changed. |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. Every figure comes from `weekly_edition_item`. The `10000 +` offset in `rank_in_section` is a sort key, not a displayed number.
- **Personal data and privacy:** clean. The late lines carry the same public-meeting fields the published lines already served.
- **Nonprofit and neutral wording:** clean. There is no new user-facing copy.
- **Destructive or bulky data changes:** clean. These are read-only queries, and published rows are not rewritten.

## Strengths
- It reconciles at read time, so the append-only `weekly_edition` and `weekly_edition_item` contract and the stable links and emails stay intact.
- `COUNT(DISTINCT source_id)` guards against one meeting appearing in several `analysed_since` weeks. `DISTINCT ON (source_id) ... ORDER BY week_start DESC` in `LINES_SQL` does the same for lines.
- The `NOT EXISTS` against the week's own `meetings` rows prevents double-listing.
- The late-lines `UNION ALL` has the same 21 columns, in the same order, as `_BASE_LINES_SQL`. `$2` is typed consistently as `date`. The late rows rank at 10000 and above, so they sort after the published meetings.
- `is_quiet` is recomputed together with `last_meeting_week_start`. The detail route only exposes `last_meeting_week_start` when `row["is_quiet"]` is true, so the header and the "last meeting" pointer cannot disagree.
- The legacy-column fallback still works. The `start_time`/`location` `.replace` hits only `_BASE_LINES_SQL`, because the `late` CTE never selects those columns.
- `LIVE_LINES_SQL` is unchanged in behaviour and correctly excludes `analysed_since`. The live table has no such section (`weekly_edition_live_item.sql:27`).
- The design doc is updated in the same PR.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **The tests only match SQL text, so they would not catch a wrong count or a wrong join.** `tests/test_api_editions_late_meetings_5338.py` normalises the SQL strings and asserts that substrings exist. The `FakeConn` branch added in `tests/test_api_editions.py` returns `self.editions` for `LIST_SQL` unchanged. Nothing runs the SQL against rows. A change that broke the join or the `GREATEST` would still pass. Examples are a swapped `week_start` alias or a dropped `section IN (...)`. The rubric asks for a regression test that would have failed before the fix.
   - Fix: add a DB-backed test next to `tests/db/test_weekly_edition_3511.py`. Seed a quiet week-W edition and an `analysed_since` meeting in W+1 with `occurred_on` in W. Assert `meeting_count = 1`, `is_quiet = false` and `pending_analysis_count` in `LIST_SQL` and `EDITION_SQL`. Assert the meeting line appears under `meetings` in `LINES_SQL`. Also cover a meeting repeated across two later weeks (counted once) and a county roll-up row.

2. **`LIST_SQL` and `EDITION_SQL` now depend on `weekly_edition_item`, which breaks the graceful fallback** (`api/routes/editions.py:361-367` and `:403-413`). Before this PR the archive read only `weekly_edition`. Now an `UndefinedTableError` or `UndefinedColumnError` from the CTE, for example on a database where `weekly_edition_item` or its `occurred_on`, `source_kind` or `decision_count` columns are not built yet, is caught as "weekly_edition isn't here yet".
   - Effect: the archive returns an empty list with `NO_EDITIONS_REASON` even though `weekly_edition` exists. The detail route returns 404 for a week that exists.
   - The code already has the `start_time`/`location` precedent of retrying on a column error (#4765).
   - Fix: add a retry that uses a no-CTE variant of each query on `UndefinedTable` or `UndefinedColumn`. Or accept the risk and say so in the PR, since the lines query already needs `weekly_edition_item` in every deployment that serves editions.

### 🔵 Nits / suggestions
1. **Key on `(from_jurisdiction_id, source_id)`, not `source_id` alone** (`HELD_MEETINGS_CTE`, `LINES_SQL` `DISTINCT ON` and `NOT EXISTS`). The dbt model keys "already published" on `(from_jurisdiction_id, source_kind, source_id)`. County roll-ups mix meetings from several member governments. If two sources ever reuse a `source_id`, one would be undercounted and dropped from the late lines. Meeting ids are probably globally unique today, so this is defensive only.
2. **`GREATEST` assumes the `meetings` lines mirror the published `meeting_count`.** It is correct while `meeting_count` is a plain count and the meetings section is uncapped. The `weekly_edition_item.sql` header says `meeting_count` is a plain count, and the topic cap is the only cap I saw. If a cap is ever added to the `meetings` section, the held count would drop below the published count, and `GREATEST` would hide the late meeting. A one-line comment on `HELD_MEETINGS_CTE` would record the assumption. Adding the count of late-only meetings to the published count would remove it.
3. **`pending_analysis_count` stays "as published".** A meeting published as pending (`decision_count IS NULL` on its `meetings` line) and analysed later stays pending in the archive. That matches the append-only contract and the existing behaviour, and late meetings that arrive already analysed do not inflate it. A sentence in the design doc would stop a reader from taking it for a bug.
4. **Weeks with no `weekly_edition` row get no archive entry.** The `LEFT JOIN held` starts from `weekly_edition`, so a late meeting in a week that never got an edition (not even a quiet one) is still invisible in the archive. The doc says quiet editions exist from launch, so this is probably moot. I did not confirm that every place-week has a row.
5. **`decision_count` and `topic_count` are not reconciled.** Only meetings are. That fits the issue's scope, but a late decision still does not show in the week's header count. Say so in the doc, or open an `action-item` if it matters.
6. **Wording in the new test.** `test_lines_sql_includes_late_meetings_and_live_lines_sql_does_not` checks the live and legacy variants too. A split into two tests would make failures easier to read. This is minor.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass (partly unchecked) | The branch is `fix/5338-edition-archive-late-meetings`. I did not read the PR body or the issue. Confirm `Closes #5338` and the four parts. |
| Conventional Commits | Pass | `fix(editions): ...`. Check that the `Co-Authored-By` trailer is present. |
| No fabricated data | Pass | |
| New Python in `packages/` | Pass | The change is in `api/routes/`, and nothing was added to `scripts/`. |
| dbt for transformations | Pass | This is an API read-time reconciliation over dbt marts. It is the one place that adjusts counts in SQL, and it is justified by the append-only mart. |
| Naming, keys, calendar years | Pass | No schema change. |
| Docs | Pass | `web_docs/docs/development/weekly-edition-design.md` is updated. |
| Telemetry and logging | Pass | The existing spans and `loguru` are untouched. |
| Tests | Partial | Regression tests exist but only assert SQL text (finding 1). |
| Shared libraries | Not applicable | No `packages/` change. |

## Test Coverage
- **Added:** four string-assertion tests over `LIST_SQL`, `EDITION_SQL`, `LINES_SQL`, `LIVE_LINES_SQL` and the legacy variants. In `tests/test_api_editions.py`, `FakeConn` now returns `editions` for `LIST_SQL`, and the 404 test now checks `LINES_SQL` and `LINES_LEGACY_SQL` instead of any SQL that mentions `weekly_edition_item`. That adjustment is needed because `EDITION_SQL` now mentions the table.
- **Not covered:** the real counts and joins, county roll-ups, a meeting repeated across `analysed_since` weeks, and the undefined-table and undefined-column behaviour of the archive.
- **Run locally:** nothing. The sandbox refused `pytest` and `ruff`, so rely on the Backend Tests check on the PR head.

## Verdict
**approve-with-nits.** The SQL is correct on the paths I traced, and the fix matches the stated bug. Before merging, confirm the required CI checks are green on `62392eee2`. I recommend following up on finding 1, a data-backed regression test, and finding 2, the fallback regression. Neither blocks the merge, but finding 1 is the weaker spot, because the current tests would not catch a broken join. The nits can stay here.
