---
pr: 4343
branch: fix/4197-events-channels-enriched-tests
title: "fix(dbt): drop stale tests on int_events_channels_enriched"
author: BrunoZoqbi
reviewed_at: 2026-12-17
reviewer: coordinator (Claude Code, no subagent)
verdict: approve-with-nits
---

# PR Review: fix(dbt): drop stale tests on int_events_channels_enriched

## Summary
The PR removes three dbt tests from the `int_events_channels_enriched` entry in `_intermediate.yml`: the `full_name_normalized` column with its `not_null`, the model-level `full_name_normalized` + `org_id` combination test, and `not_null` on `latest_video_date`. The first two name columns that neither the model SQL nor `int_events_channels_registry` outputs, so `dbt test` failed on a missing column. The third fails on real data, because `latest_video_date` is NULL for a channel with no LocalView events, which the model labels `no_videos`. The change is test-only and matches the issue's Contract. Verdict is approve-with-nits: the last "Done when" item (`dbt test` passing against the warehouse) was not run, as no warehouse was reachable.

## Scope of Change
- Files changed: 1 (+0 / -11)
- Areas touched: dbt_project
- Commits: 397047b fix(dbt): drop stale tests on int_events_channels_enriched
- Range reviewed: `2cce96e..397047b`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | pending when this review was written |
| PR conventions (linked issue) | pending when this review was written |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (no served code touched).
- Personal data: clean.
- Destructive data changes: clean (test metadata only, no data or tables).

## Strengths
- Minimal and on contract: one model's entry, no SQL change, no new names.
- Verified before removing: `full_name_normalized` and `org_id` appear in neither `int_events_channels_enriched.sql` nor `int_events_channels_registry.sql`, and the only downstream model, `marts/events_channels_search.sql`, does not use them.
- The real grain stays covered: `channel_id` keeps `unique` and `not_null`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `dbt test --select int_events_channels_enriched` was not run (no dbt or warehouse on the author's machine). Someone with warehouse access should run it once to close the issue's last "Done when" item.
- Checks: `dbt ls --select int_events_channels_enriched+` and `pytest` were not run for the same reason; no Python test covers this YAML.
