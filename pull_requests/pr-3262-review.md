---
pr: 3262
branch: fix/3218-one-meeting-key
title: "fix(dbt): one government meeting on YouTube and OpenPublica is counted once (#3218)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: subagent (general-purpose, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(dbt): one government meeting on YouTube and OpenPublica is counted once (#3218)

## Summary
The PR gives every copy of a government meeting (YouTube, Granicus captions, OpenPublica) one `meeting_key` through the new
served model `meeting_source_map`. An OpenPublica copy merges only on evidence: same recording, same Granicus clip, or
shared spoken lines with dates that agree (strong overlap merges on its own). Following the owner's warning, a date
alone never merges.

`recorded_meeting_year` and `topic_meeting_year` count one row per key. The meeting page shows our Claude summary, then
"Summary from OpenPublica". OpenPublica ids resolve to the one page, and the side/vote candidate list skips a meeting
whose key was already read.

The reviewer found two real issues in the count models: the place label of a merged copy, and the student-event
exclusion per copy. Both were fixed in this PR and rebuilt. What remains is minor. The verdict is approve-with-nits.

## Scope of Change
- Files changed: 25 (+1,228 / -75, excluding `api.types.ts`, `dbt_project/contracts/` and this review)
- Areas touched: api / web_app / web_docs / dbt_project / packages
- Commits:
  - 5d7b70eec fix(dbt): one government meeting on YouTube and OpenPublica is counted once (#3218)
  - d7088e427 docs(pr-3262): auto-write rubric review [skip review]
  - the review-fix commit carrying this file
- Range reviewed: `origin/main..fix/3218-one-meeting-key`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | pass |
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

The merge waits for all four required checks to be green (`merge_when_green.py`).

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The diff has no keys, passwords, tokens or credentialed URLs.
- **Fabricated data:** clean.
  - Every figure in the PR, the docs and the issue comment comes from read-only SQL on the local warehouse.
  - The UI shows the OpenPublica block only when a real summary exists, and returns null otherwise.
  - Test fixtures stay in tests.
- **Personal data and privacy:** clean.
  - The OpenPublica summary is credited and linked. It is the same text the existing `/meetings/openpublica/:id` page already serves.
  - Nothing new is stored about users, and nothing is logged with an identity.
- **Destructive data changes:** clean.
  - The changes are dbt models only. Bronze is unchanged, and the raw OpenPublica date is kept.
  - `data/cache/` is not touched, and no large files are committed.

## Strengths
- No match beats a wrong merge. The rule was tuned on 2,998 real pairs, and the gray zone was inspected by hand. Every wrong pair found (a council and a county commission two days apart; a planning commission and a utilities board) is rejected by the date check.
- The dates come from the YouTube or government side. OpenPublica's date error rate is measured and documented.
- The unit tests cover Birmingham 2026-04-28 and the other cases:
  - same_recording, same_clip, and a weak overlap with disagreeing dates (kept apart);
  - a strong overlap with OpenPublica 5 days late (merged, YouTube date wins);
  - the overlap scorer itself.
- The API degrades gracefully when `meeting_source_map` is missing, and tests cover that path.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
Both were fixed in this PR.
1. **Place label of a merged copy** (`dbt_project/models/marts/topic_meeting_year.sql`, `keyed`).
   - The problem: when only the OpenPublica copy was linked to a topic, its own `jurisdiction_name` was used. Measured: 21 copies, for example "Yakima" vs "Yakima city". The topic count could then land under a different place label than `recorded_meeting_year`'s denominator.
   - Fixed: a merged copy now takes its main copy's state and place from `meeting_source_map`. That place matches `recorded_meeting_year`'s labels: Yakima city has 31 meetings in both.
2. **Student-event exclusion per copy** (`recorded_meeting_year.sql` and `topic_meeting_year.sql`, `keyed`).
   - The problem: an OpenPublica copy of a student-event video would have stayed counted. Today 0 copies are affected (checked), but the gap was real.
   - Fixed: both `video_id` and `meeting_key` are now checked against `student_event_video`.

### 🔵 Nits / suggestions (Minor)
1. **`CANDIDATES_SQL` test** (`packages/llm/src/llm/claude/side_vote_score.py:698`). The test checks the SQL text, not its behaviour, because no throwaway Postgres exists for this suite. The SQL was run read-only on the warehouse: Alabama 2026 gives 259 candidates. A missing `gold.meeting_source_map` raises an error; the model is built on merge.
2. **`stg_openpublica__meetings.title_meeting_date` has no reader yet.** `meeting_source_map` calls the same macro on `meeting_openpublica.title` so its unit test needs no extra input. The column is documented as evidence beside the raw date.
3. **Ruff** reports 6 more UP045/UP006 findings on the new Pydantic models. They follow the file's existing `Optional[...]` / `List[...]` style; the base already had 75 findings in these files.
4. **Candidate ranking** in `overlap_pair` uses score alone. It is conservative, because it can only lose a match, never make a wrong one.

The reviewer also flagged `generate_series(date, date, interval)` as dependent on the time zone. Not kept: date → timestamptz → date keeps local midnight across days and DST changes, so the series is correct.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/3218-one-meeting-key`; `Closes #3218`; the issue has the four parts; the owner's date warning is answered in a dated comment |
| Conventional Commits | yes | Co-author trailer present |
| No fabricated data | yes | Scan clean |
| New Python in `packages/` | yes | Nothing in `scripts/` |
| dbt for transformations | yes | Matching, dates and dedup are all dbt; Python only reads the map |
| Naming | yes | `state_code` and `state` both present; no `dim_`/`fact_` names |
| Keys | yes | `meeting_source_map`: PK `source_id`, FK `jurisdiction_id` → `jurisdictions`, `meeting_key` relationship test |
| Calendar years | yes | Integer `meeting_year`; dates are `date` |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | No `dangerouslySetInnerHTML`; the summary renders through the existing markdown component |
| Docs | yes | `web_docs/docs/development/trend-measures.md`, "One meeting, one count" |
| Telemetry and logging | yes | The existing spans cover the routes; errors are logged with loguru |
| Tests | yes | dbt unit tests (2), pytest (7 new), vitest (5 new) |
| Shared libraries | yes | `packages/llm` tests pass (19); `packages/datamodels` tests pass (38) |

## Test Coverage
Run locally:
- pytest, 62 passed: `tests/test_api_meeting_summary.py`, `tests/test_api_openpublica_meetings.py`, `tests/test_api_app_meeting_routes.py`, `test_side_vote_score.py`.
- pytest `packages/datamodels/tests`: 38 passed.
- `models.odcs --check`: current.
- Vitest: 21 passed. `tsc --noEmit`: clean.
- dbt: the builds of `int_meeting_copy__overlap`, `meeting_source_map`, `recorded_meeting_year` and `topic_meeting_year` pass, including both unit tests and `assert_topic_meetings_within_recorded`.
- `dbt ls --select <model>+` checked downstream. `recorded_meeting_year` feeds only `topic_place_reading`; `topic_meeting_year` feeds nothing.

CI's first run failed Backend Tests: `tests/db/test_student_event_exclusions_2030.py` renders `topic_meeting_year` against temp tables, and the new `meeting_source_map` ref had no temp table. Fixed: the test now creates it and checks that an OpenPublica copy of a student event is left out as well. The test body was re-run locally on temp tables only and passes.

Not covered: a behaviour test of `CANDIDATES_SQL` against a throwaway database.

## Verdict
approve-with-nits. The two Important findings are fixed in this PR. Merge when the required checks are green.
