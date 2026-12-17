---
pr: 4165
branch: feat/1292-overview-meetings-drill
title: "feat(stories): open the Overview's meetings count as a list of its meetings"
author: jcbowyer (opened by cloud worker 2)
reviewed_at: 2026-12-16
reviewer: data-dbt-specialist subagent and coordinator
verdict: approve-with-nits
---

# PR Review: feat(stories): open the Overview's meetings count as a list of its meetings

## Summary

This PR moves `topic_meeting_year`'s per-meeting steps into a new mart, `topic_meeting`, and makes `topic_meeting_year`
aggregate it. It serves `GET /api/topics/{topic}/counted-meetings` and makes the Overview's meetings tile open that
list. The reviewer traced the refactor against `origin/main` and found it equivalent: same CTEs, same `current_date`
filter on the raw date, the same md5 primary key input, and the same `latest_meeting_date`. One Should-fix was found and
fixed in this PR: when caption-facts fell back from `topic_meeting_year`, the tile could disagree with the list. The
verdict is approve-with-nits, and the PR is held for the dbt rebuild.

## Scope of Change

- Areas touched: dbt_project (new mart, refactored mart, test, publish macro, contracts), api, web_app, web_docs, tests.
- Commits: the feature commit, plus a fix (`meetings_listed` gating) together with this review.
- Range reviewed: `b620ff960..HEAD`.

## CI Status

| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on the head commit; the owner merges after the rebuild |
| PR conventions | read on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. Before publish, `total` is null and `available` is false, never 0. Test rows are labelled
  test-only.
- Personal data: clean. The meetings are public records, and the rows carry no speakers.
- Destructive data changes: none. `topic_meeting_year` keeps its contract and grain.

## Strengths

- The list adds up to the tile by construction (`topic_meeting_year` is built from `topic_meeting`), and the dbt test
  checks every topic, state and year.
- The real-Postgres test of the student-event exclusion now builds both models.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- Fixed: `api/routes/topics.py` `_fetch_topic_state_counts` falls back to `topic_transcript_link` or the browse marts
  when a topic has no `topic_meeting_year` rows. The tile would then show N while `/counted-meetings` showed 0. The
  fix: caption-facts now returns `meetings_listed` (`meetings_listed()` in `topic_caption_facts.py`, using the row's
  `from_topic_meeting_year` flag), and `meetingsDrillTopic` drills only when it is true. A pytest covers each case.

### 🔵 Nits / suggestions (Minor)

- `assert_topic_meeting_adds_up_to_topic_meeting_year` is close to tautological now that the year mart aggregates the
  meeting mart. It still guards a future edit that splits them again.
- Fixed: the `meetingsTopic ?? 'data-centers'` fallback in `StatRow.tsx` could never be reached.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/1292-…`, `Closes #1292` (the last item on the issue's checklist) |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| dbt for transformations | ✅ | The per-meeting logic lives in dbt; the API only filters and pages |
| Naming | ✅ | `state_code` and `state` |
| Keys | ✅ | PK and FK constraints, unique combination test |
| Scope label matches filter | ✅ | The sheet's label is the scope's; a city scope never opens the list |
| Docs | ✅ | `data-stories.md` |
| Telemetry | ✅ | `topics.counted-meetings` span |
| Tests | ✅ | pytest, DB test, vitest, tsc |

## Test Coverage

Run locally:
- the full root and package suite (9,067 passed);
- `tests/test_api_topic_counted_meetings_1292.py` and the caption-facts tests (56 passed after the fix);
- vitest over `components/stance`, `pages` and `dataStory` (794 passed);
- `tsc --noEmit`, `dbt parse`, `dbt ls --select topic_meeting+` and `models.odcs --check`.

The warehouse isn't reachable here, so the models weren't built against real data.

## Verdict

approve-with-nits. Held for `dbt rebuild`: build `topic_meeting` and `topic_meeting_year+`, run
`publish_public_serving`, then merge.
