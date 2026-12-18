---
pr: 4590
branch: fix/4511-channels-enriched-stale-tests
title: "fix(dbt): re-apply the stale-test removal on int_events_channels_enriched (#4511)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: coordinator (Claude Code cloud session, no subagent: one YAML file, 11 lines removed)
verdict: approve-with-nits
---

# PR Review: fix(dbt): re-apply the stale-test removal on int_events_channels_enriched (#4511)

## Summary
The PR removes three tests from `int_events_channels_enriched` in `_intermediate.yml` that came back with the #4490
revert: `not_null` on `full_name_normalized`, the `full_name_normalized` + `org_id` combination test, and `not_null` on
`latest_video_date`. The first two name columns neither the model nor `int_events_channels_registry` outputs; the third
fails for channels with no LocalView events, which the model labels `no_videos`. The grain stays tested by `unique` and
`not_null` on `channel_id`. Test change only, as the issue's Contract says. Verdict approve-with-nits: the last "Done
when" line (`dbt test` against the warehouse) needs someone with warehouse access.

## Scope of Change
- Files changed: 1 (+0 / -11)
- Areas touched: dbt_project
- Commits: 7218ef6 fix(dbt): re-apply the stale-test removal on int_events_channels_enriched (#4511)
- Range reviewed: `origin/main..fix/4511-channels-enriched-stale-tests`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (no served code).
- Personal data: clean.
- Destructive or bulky data changes: none; no model SQL or table change.

## Strengths
- Matches #4343's change line for line, now on a member branch as #4511 asks.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `dbt test --select int_events_channels_enriched` was not run: no warehouse from this session. The owner, or the next
  nightly build, confirms it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/4511-…`, `Closes #4511`, issue has the four parts |
| Conventional Commits | Yes | co-author trailer present |
| dbt for transformations | Yes | YAML tests only |
| Keys | Yes | `channel_id` keeps `unique` + `not_null` |

## Test Coverage
`grep` confirms neither `int_events_channels_enriched.sql` nor `int_events_channels_registry.sql` outputs
`full_name_normalized` or `org_id`; `latest_video_date` is `MAX(event_date)` from a left join, NULL with no events. The
YAML parses. No warehouse run.

## Verdict
approve-with-nits. Merge once the required checks pass.
