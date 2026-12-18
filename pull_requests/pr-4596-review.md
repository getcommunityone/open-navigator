---
pr: 4596
branch: fix/4511-channels-enriched-tests
title: "fix(dbt): drop stale channel tests that name columns the model does not output"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve
head_sha: d63bf4b05
---

# PR Review: drop stale channel tests that name columns the model does not output

## Summary
After #4490 reverted #4343, `int_events_channels_enriched` again declared tests on `full_name_normalized` and `org_id`, which the SQL does not output, and a `not_null` on `latest_video_date`, which is null when a channel has no LocalView events. The missing-column tests are removed. The date test now applies only where `event_count > 0`. `channel_id` stays unique and not null. Verdict is approve: this is the test change #4511 asked for, and `dbt test --select int_events_channels_enriched` passed.

## Scope of Change
- Files changed: 1 (+4 / -10)
- Areas touched: dbt_project
- Commits: d63bf4b05 fix(dbt): drop stale channel tests that name columns the model does not output
- Range reviewed: `main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | not started at review |
| Documentation Build | not started at review |
| Backend Tests | not started at review |
| API Types | not started at review |

The local dbt test passed. Merge waits until the required checks are green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. No figures are shown to a reader.
- Personal data: clean. No person columns.
- Destructive data changes: clean. No SQL change and no table drop. The project's test hooks ran on the local warehouse: foreign keys already present, public views republished locally. Nothing was published to Neon.

## Strengths
- The grain test stays on `channel_id`, which the model already declares unique.
- The date test still fails if a channel with events has no latest date.
- No SQL change, as the issue required.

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
| Issue first | Yes | Branch `fix/4511-channels-enriched-tests`; `Closes #4511`. The issue has the four parts. |
| Conventional Commits | Yes | `fix(dbt): …` |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | No Python |
| dbt for transformations | Yes | Test YAML only |
| Naming | Yes | No new columns |
| Keys | Yes | `channel_id` remains the unique key |
| Calendar years | Yes | None |
| Scope label matches filter | Yes | No browse surface |
| Match evidence on filtered tiles | Yes | No search tile |
| Docs | Yes | No behavior or grain change |
| Telemetry and logging | Yes | None |
| Tests | Yes | The dbt tests are the check |
| Shared libraries | Yes | None |

## Test Coverage
`./scripts/dbt.sh test --select int_events_channels_enriched` — 6 data tests passed, including `not_null_int_events_channels_enriched_latest_video_date` with the new `where`.

## Verdict
approve. Merge once Frontend Build, Documentation Build, Backend Tests, and API Types are green and the branch has no conflict.
