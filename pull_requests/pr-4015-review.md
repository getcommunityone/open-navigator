---
pr: 4015
branch: test/2926-live-counts-match-marts
title: "test(api): compare live topic counts to the meeting marts"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (no nested subagent)
verdict: approve-with-nits
---

# PR Review: test(api): compare live topic counts to the meeting marts

## Summary

The live place-sum check compared `topic_place_meeting` to distinct videos in `topic_transcript_link`. The year-over-year check compared guns and data centers to raw video tables, and summed every topic id that shares the affordable-housing slug. The pages read `topic_meeting_year`, one row per topic id. Data-center meetings are counted from `data_center_meeting_mention` into that mart, so a place sum can sit above the transcript-link count and still be inside the year mart. Theme 83 is merged and is not a year-over-year row of its own. The tests now follow those rules. `pytest` of `tests/test_api_topic_yoy.py` and the place-sum test passed (15). Approve with nits.

## Scope of Change

- Files changed: 3 (+67 / −44, excluding generated files)
- Areas touched: tests / web_docs
- Commits: `3678ea8b8` test(api): compare live topic counts to the meeting marts
- Range reviewed: `d5b13c110..3678ea8b8`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | not reported yet (one-shot follows this review commit) |
| Documentation Build | not reported yet |
| Backend Tests | not reported yet |
| API Types | not reported yet |
| PR conventions | not reported yet |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens, or credentialed URLs.
- Fabricated data: clean. The tests assert equality with the warehouse. The guide explains which mart is the total and does not add a new civic figure.
- Personal data: clean. No names, addresses, or private records.
- Destructive or bulky data changes: clean. Tests and one guide paragraph. No warehouse write.

## Strengths

- The place-sum check matches the model header and `assert_topic_place_meeting_within_topic_meeting_year`: placed meetings are a subset of `topic_meeting_year`.
- Year-over-year counts are read per `topic_id`, so the curated housing topic is not added to the merged CivicSearch theme.
- The merged theme stays out of the response, which the existing unit test already requires.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `3678ea8b8` has no `Co-authored-by` trailer. The rubric asks for one when an agent wrote the commit. Non-blocking.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `test/2926-live-counts-match-marts`. PR says `Closes #2926`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | Yes | `test(api): compare live topic counts to the meeting marts`. Co-author trailer missing; see nits. |
| No fabricated data | Yes | See scans |
| New Python in `packages/` | Yes | No new package or `scripts/` file |
| dbt for transformations | Yes | No model change |
| Naming | Yes | No new columns |
| Keys | Yes | No new public model |
| Calendar years | Yes | Years stay integers in the SQL filters |
| Scope label matches filter | Yes | Not a filtered page |
| Match evidence on filtered tiles | Yes | Not a result list |
| Docs | Yes | `web_docs/docs/guides/data-stories.md` |
| Telemetry and logging | Yes | No new route |
| Tests | Yes | The two live checks named in the issue |
| Shared libraries | Yes | No `packages/` change |

## Test Coverage

Covered: a place sum never exceeds `topic_meeting_year` for that topic and state; national and Georgia year-over-year rows for guns, data centers, and the served affordable-housing topic equal that topic's mart rows; recorded totals equal `recorded_meeting_year`; the merged housing theme is not the served row.

Not covered: a fresh dbt build of the marts. The checks read the local warehouse as it is. Run locally: `pytest tests/test_api_topic_places.py::test_warehouse_place_sums_never_exceed_the_state_totals tests/test_api_topic_yoy.py` (15 passed). `ruff check` on the two test files passed.

## Verdict

approve-with-nits. Nothing blocking. Do not merge until Frontend Build, Documentation Build, Backend Tests, API Types, and PR conventions are green and the PR is mergeable.
