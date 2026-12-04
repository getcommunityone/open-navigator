---
pr: 1744
issue: 1278
branch: fix/1278-topic-milestone-outcome-group
title: "fix(api): topic milestone tracks read outcome_group, so votes reach the track"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Fable 5.2, nightly self-patch run); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(api): topic milestone tracks read outcome_group, so votes reach the track

## Summary

For topics other than data centers, the timeline's milestone query filtered `topic_meeting_lean.outcome` on the
data-center words, so only `tabled_or_deferred` ever matched. The PR reads `outcome_group` instead and maps
`advanced` / `blocked` / `tabled_or_deferred` to the approved / denied / tabled lanes, as #1278 asks. The change is
small, its tests failed before it and pass after it, and the data-center branch is untouched. Nothing blocks. Two
things are not proven and are listed below: the query was not run on Postgres or on real rows, and the live story page
was not opened.

## Scope of Change

- Files changed: 3 (+94 / -11), plus this review file
- Areas touched: api, web_docs
- Commits: 3ef8634 fix(api): topic milestone tracks read outcome_group, so votes reach the track
- Range reviewed: merge base with `main` (9ce0f3f)..3ef8634

## CI Status

| Check | Status on 3ef8634 |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | running when this was written |
| API Types (OpenAPI -> TypeScript) | running when this was written |
| PR conventions (linked issue) | pass |

Local, on 3ef8634: `REQUIRE_DB_TESTS=1 python -m pytest -q -p no:cacheprovider` 3940 passed, 82 skipped (main: 3934
passed, 82 skipped). `ruff check api/routes/topic_timeline.py` clean. dbt was not run (no model changed; no warehouse
here).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The route adds no figure; it changes which stored rows become milestones.
  The place names and video ids in the new test rows are test fixtures and stay in `tests/`.
- Personal data, privacy and data ethics: clean. Milestones carry a government's name, a date and a meeting link.
- Destructive or bulky data changes: clean.

## Strengths

- The filter and the map now use the column whose values are the same for every topic, and the model's own
  `accepted_values` test lists them. A parametrized test reads that list from `_schema_topic_meeting_lean.yml`, so a new
  group value fails the test until someone decides whether it is a lane.
- `test_lean_queries_read_only_columns_in_the_model_contract` (#1207) still passes: `outcome_group` is in the model's
  contract, so the serving copy has it.
- The response contract is unchanged (`kind` stays approved / denied / tabled / moratorium / bill_enacted), so the
  frontend needs no change.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The issue's second "Done when" line is not verified.** `/stories/water-fluoridation` was not opened and no query
   ran on a warehouse; the tests use a stand-in connection. The fix is about which SQL is sent, which the tests do
   prove, but whoever merges should load that page (or run the milestone query for topic 100002) and see approved and
   denied squares.
2. **"Approved" / "Denied" may be the wrong words for some topics.** A fluoridation vote to end fluoridation lands in
   the "Denied" lane, and a vote to keep it in "Approved". The issue's contract asks for exactly this mapping, and the
   naming question is #1214, which stays open. Traced in `TOPIC_OUTCOME_KIND` and `web_app/src/utils/storyTimeline.ts`
   (`MILESTONE_LABELS`, not changed here).

### 🔵 Nits / suggestions (Minor)

1. `tests/test_api_topic_timeline.py`: an existing fixture row changed from `outcome: "denied"` to `"blocked"`. The
   old value was a data-center word the model never holds for this topic; the assertion is the same. Said in the PR
   body.
2. The SQL aliases `l.outcome_group AS outcome` so `shape_milestones` reads one key for both branches. Fine, but the
   row key no longer names the column it came from.
3. `tests/test_api_topic_timeline.py` has an import-order finding (I001) that is also on `main`. Left.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1278-topic-milestone-outcome-group`; `Closes #1278`; the issue has the four parts |
| Conventional Commits | Yes | `fix(api): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | Route change only |
| dbt for transformations | Yes | The roll-up stays in the dbt model; the route only reads it |
| Keys, naming, calendar years | n/a | No model or column change |
| Scope label matches filter | n/a | Scope handling (`_where`) untouched |
| Docs | Yes | `development/story-charts-timeline-dumbbell.md` |
| Telemetry and logging | n/a | No new operation |
| Tests | Yes | 4 tests failed before the fix, pass after |
| Shared libraries | n/a | Nothing in `packages/` changed |

## Test Coverage

Covered: the SQL sent for another topic (filter and selected column), the data-center SQL unchanged, a fluoridation
response with a keep vote, an end vote, a tabling and two non-milestones, and every `outcome_group` value. Not covered:
the query on Postgres, and the chart in a browser.

## Verdict

approve-with-nits. Nothing must change first. The owner merges; check the fluoridation story's track when it does.
