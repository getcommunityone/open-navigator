---
pr: 4923
branch: fix/4909-catalog-freshness-state-code
title: "fix(dbt): read 45-day catalog freshness state_code from bronze YouTube"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (read-only review of the range; no specialist subagent)
verdict: approve
---

# PR Review: fix(dbt): read 45-day catalog freshness state_code from bronze YouTube

## Summary
`assert_government_channel_catalog_freshness_45d` selected `state_code` from `gold.events_channels_search`. Live `dev` confirmed that mart has no `state_code` column, so the test could not run. This PR reads `max(y.state_code)` per channel from `bronze.bronze_event_youtube`, matching #4855 and #4858, and keeps channel title, days since last video, and latest video date on the mart. After the change, `hosting.dbt_guard -- test --select assert_government_channel_catalog_freshness_45d` completed with `ERROR=0` (warn severity, 944 rows). A pytest regression locks the SQL. Verdict: approve. This file replaces the CI bot auto-review.

## Scope of Change
- Files changed: 2 (+35 / -9), plus this review file
- Areas touched: dbt_project / packages
- Commits:
  - 6615bd8f5 fix(dbt): read 45-day catalog freshness state_code from bronze YouTube
  - b062e82cc docs(pr-4923): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `4f54d17ac..6615bd8f5`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | skipped (no frontend change) |
| Documentation Build | skipped (no docs change) |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pass |
| Trusted author | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Diff is SQL and a pytest that reads repo files.
- Fabricated data: clean. No served API or UI numbers.
- Personal data: clean. `state_code` is a two-letter place label from bronze YouTube catalog rows.
- Destructive data changes: clean.

## Strengths
- Same bronze `max(y.state_code)` pattern as the merged #4858 hole test.
- Warning output columns stay the same: `channel_id`, `channel_title`, `state_code`, `days_since_last_video`, `latest_video_date`.
- Regression test would have failed on the old unqualified `state_code` select from the mart.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/4909-catalog-freshness-state-code`; PR closes #4909 |
| Conventional Commits | yes | `fix(dbt): ...` |
| No fabricated data | yes | |
| New Python in `packages/` | yes | Test lives in existing scrapers tests |
| dbt for transformations | yes | Singular test SQL only |
| Naming | yes | Output still exposes `state_code` |
| Keys | n/a | |
| Calendar years | n/a | |
| Docs | yes | Governed page already describes the 45-day test without naming mart `state_code` |
| Tests | yes | pytest regression plus live dbt test |
| Shared libraries | yes | scrapers tests ran |

## Test Coverage
- Live `dev`: `SELECT state_code FROM gold.events_channels_search` → `column "state_code" does not exist`.
- After the change: `python -m hosting.dbt_guard -- test --select assert_government_channel_catalog_freshness_45d` → `PASS=17 WARN=1 ERROR=0`.
- `pytest packages/scrapers/tests/test_check_channel_catalog_months_4332.py`: 7 passed.
- `ruff check` on the changed test file: clean.

## Verdict
approve. Merge once required CI is green on the latest commit and there is no conflict with `main`.
