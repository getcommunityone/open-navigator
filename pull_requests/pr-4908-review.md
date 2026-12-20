---
pr: 4908
branch: fix/4858-catalog-month-state-code
title: "fix(dbt): read catalog month hole state_code from bronze YouTube"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (read-only review of the range; no specialist subagent)
verdict: approve
---

# PR Review: fix(dbt): read catalog month hole state_code from bronze YouTube

## Summary
`assert_government_channel_catalog_month_holes` selected `ecs.state_code` from `gold.events_channels_search`. Live inspection of `dev` (`localhost:5433`) confirmed that mart has `channel_id`, `channel_title` and `is_government`, and no `state_code`. The test failed with `column ecs.state_code does not exist`. This PR reads `max(y.state_code)` from `bronze.bronze_event_youtube` per channel/month, matching the nightly check from #4855, then rolls `state_code` up to the channel because a hole month has zero catalog rows. After the change, `hosting.dbt_guard -- test --select assert_government_channel_catalog_month_holes` completed with `ERROR=0` (warn severity, 66,013 hole rows). A pytest regression locks the SQL so it cannot select `ecs.state_code` again. Verdict: approve. This file replaces the CI bot auto-review.

## Scope of Change
- Files changed: 2 (+29 / -2), plus this review file
- Areas touched: dbt_project / packages
- Commits:
  - ceb59629a fix(dbt): read catalog month hole state_code from bronze YouTube
  - 3d6a5bf1a docs(pr-4908): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `10016cd45..ceb59629a`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |
| Trusted author | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Diff is SQL and a pytest that reads repo files.
- Fabricated data: clean. No served API or UI numbers.
- Personal data: clean. `state_code` is a two-letter place label from bronze YouTube catalog rows.
- Destructive data changes: clean. No table drops, no `data/cache/` deletes.

## Strengths
- Matches the already-merged #4855 pattern (`max(y.state_code)` from bronze) instead of adding a column to the mart.
- Hole months have no bronze rows, so rolling `state_code` up to the channel is the right grain for the warning output.
- Regression test would have failed on the old `ecs.state_code` select.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `assert_government_channel_catalog_freshness_45d.sql` still selects `state_code` from `events_channels_search` and fails the same `UndefinedColumn` on `dev`. Out of scope for #4858; tracked as #4910.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/4858-catalog-month-state-code`; PR closes #4858; issue has Problem, Done when, Contract, Read first |
| Conventional Commits | yes | `fix(dbt): ...` |
| No fabricated data | yes | |
| New Python in `packages/` | yes | Test lives in existing `packages/scrapers/tests/` |
| dbt for transformations | yes | Singular test SQL only |
| Naming | yes | Output still exposes `state_code` |
| Keys | n/a | No public model change |
| Calendar years | n/a | `calendar_month` remains `YYYY-MM` text |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | yes | Behaviour of the warning output is unchanged; governed page `tuscaloosa-youtube-catalog-gap-2026.md` already describes the hole test without naming `ecs.state_code` |
| Telemetry and logging | n/a | |
| Tests | yes | pytest regression plus live dbt test |
| Shared libraries | yes | scrapers tests ran |

## Test Coverage
- Reproduced the failure on `dev` before the change: `Database Error ... column ecs.state_code does not exist`.
- After the change: `python -m hosting.dbt_guard -- test --select assert_government_channel_catalog_month_holes` → `PASS=17 WARN=1 ERROR=0`. The warn is the test's configured severity.
- `pytest packages/scrapers/tests/test_check_channel_catalog_months_4332.py`: 6 passed.
- `ruff check packages/scrapers/tests/test_check_channel_catalog_months_4332.py`: clean.
- Warehouse: `bronze.bronze_event_youtube` has `state_code` on 299,250 of 302,306 rows.

## Verdict
approve. Merge once required CI is green on the latest commit and there is no conflict with `main`.
