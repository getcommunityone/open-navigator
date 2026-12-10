---
pr: 3029
branch: feat/3025-al-topic-unit-readings
title: "feat(topics): Alabama unit readings for six more topics, with a topic gate (#3025)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: read-only reviewer subagent (Claude Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: feat(topics): Alabama unit readings for six more topics, with a topic gate (#3025)

## Summary

The PR makes the unit-reading pipeline of #3006 take any topic and adds six topics for Alabama, with one set of dbt
models that the data center tables now select from. The data center results did not change: the three tables were
compared row for row with copies taken before the work, after every rebuild. The first review found one real gap, a
window that skipped the possible-minor check; it was fixed on this branch and on the #3006 branch before any unit of
the new topics was sent.

Second pass, 10 December 2026: the owner approved the paid reading and it ran (4,710 units, $0.171). The six topics'
gates are measured and in the seed. Because most meetings are confirmed by a window alone, the on-topic gate is now
measured apart for windows, on 30 more labelled windows per topic; all seven topics pass both parts. A second reviewer
read the three new commits and found nothing to fix. Verdict: approve with nits. The PR stays a draft on hold: it is
stacked on #3016, and the owner has not said to merge.

## Scope of Change

- Files changed: 40 (+2,704 / -430, excluding `web_app/src/lib/api.types.ts` and this review)
- Areas touched: api / web_app / web_docs / dbt_project / packages
- Commits:
  - `15a3838a2` feat(unit-readings): cut and read units for any topic on the topic bar (#3025)
  - `b980bfa41` feat(api): GET /api/topics/{topic_slug}/unit-readings (#3025)
  - `07a9ed036` feat(web_app): a topic's state map draws from its unit readings, in the topic's words (#3025)
  - `7c16aa1c9` docs(web_docs): topic unit readings: each topic's sides, the two gates, Alabama so far (#3025)
  - `073361e91` fix(unit-readings): a window is checked for a possible minor's words before it is sent (#3025)
  - `628df4e6e` docs(web_docs): unit counts and the dry run after windows get the minor check (#3025)
  - `108dc22ca` feat(unit-readings): gate rows for the six Alabama topics, and windows pass the on-topic gate on their
    own labels (#3025)
  - `a38e83f11` fix(dbt): no_topic_item is an accepted held-back status for a reading meeting (#3025)
  - `f425e9cff` docs(web_docs): the six topics' measured gates, Alabama results and spend, and the windows gate (#3025)
- Range reviewed: `feat/3006-al-data-center-unit-readings..feat/3025-al-topic-unit-readings` (base `f401eae60`). The
  first reviewer read the first four commits and the coordinator the next two; a second reviewer read the last three
  (`5ef4b4296..f425e9cff`).

## CI Status

| Check | Status |
|---|---|
| PR conventions (linked issue) | pass |
| Write pull_requests/pr-N-review.md | pass |
| Frontend Build, Documentation Build, Backend Tests, API Types | not run by CI: the PR's base is the #3006 branch, not `main`. Run locally (see Test Coverage). They must be green on the PR once it targets `main`. |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No key, password, token or credentialed URL in the added lines, including `api.types.ts`.
- **Fabricated data in a served path:** clean. `api/` and `web_app/src/` add no number. `unitReadingTopics.ts` holds
  words only (what "for" and "against" mean per topic), and a test holds them to the reading questions' topics. A
  topic without readings answers `available: false` and keeps its earlier map. The 35 gate rows are measured counts of
  labelled units, flagged `labels_reviewed = false`.
- **Personal data and privacy:** one finding, fixed (below). Served models hold counts only: no caption text, no
  names. `int_topic_reading__passage` holds caption text and is intermediate, never served. `topic_place_reading`
  counts Open Publica meetings and is empty in the Neon build.
- **Destructive or bulky data changes:** clean. No deletion; the unit builder marks older units not current. No raw
  data committed. Label files (caption text, names as spoken) stay outside the repository.

## Strengths

- One implementation for every topic; the data center models are thin selections, verified identical (146 meetings,
  477 units, 20 places; 46 meetings and 101 public comments).
- Two guards were added before any reading: the topic gate (a topic's on-topic answers count only at 85% of at least
  20 labelled units), and no place rows for a topic that is not read, so an unread topic cannot blank its map.
- After the reading, the meeting counts were not taken on trust: windows confirm most meetings, the first sample held
  five per topic, so windows were given their own gate and 30 more labels each, under a rule written before the labels
  came back.
- A side is one action per topic, so opposite asks never share a colour (a request to clear a camp is not a side on
  shelters).
- Question versions are pinned per topic in a test, and the data center version is unchanged, so no stored reading is
  orphaned and no unit is paid for twice.
- The cost cap is stage-wide and counts every attempt.

## Findings

### 🔴 Blocking (Critical)

None open.

### 🟡 Should fix (Important, non-blocking)

1. **Fixed in `073361e91`.** `packages/ingestion/src/ingestion/meetings/reading_units.py:389`: a window never set
   `possible_minor`, and the reader sends every window that is not flagged, so a passage with a child's age, grade or
   school would have been sent and could confirm a meeting. Verified in the code (the other three builders set the
   flag) and on the warehouse: 164 of 2,879 Alabama windows match the check (health care 10, homelessness 22, jobs 88,
   short-term rentals 20, traffic safety 24; none of the 69 data center windows, and no window that was read). Fix: the
   window goes through `_possible_minor`, with a test; the same commit is on the #3006 branch (`f401eae60`); the six
   topics' units were rebuilt and the dry run is now 4,710 units. Nothing had been sent.

2. **Fixed in `a38e83f11`.** `dbt_project/models/staging/_schema_stg_meeting_reading.yml:20`: the accepted-values
   test on a reading meeting's `status` listed `no_data_center_item` only, and the builder writes `no_topic_item` for
   every other topic. Found by `dbt test` after the six topics were built (42 rows: 40 short-term rentals, 2 license
   plate readers). The value is now accepted and described; no data was wrong.

### 🔵 Nits / suggestions (Minor)

1. `dbt_project/models/intermediate/int_topic_reading__meeting.sql:40` and
   `dbt_project/models/marts/topic_unit_reading.sql:55`: the data center map now depends on the gate seed holding rows
   for the exact question version and model of the stored readings. Verified on the warehouse: all 497 data center
   readings are `45fdf0908d16` / `jev-1.14.0`, the seed's rows give 43 of 43 on speech units and 28 of 28 on windows,
   and the tables are unchanged. A test (`test_the_topic_gate_measures_windows_apart_and_data_centers_pass_both`)
   fails if the seed stops passing. No change needed; a reading made with another model would need its own gate rows,
   which is the intent.
2. `dbt_project/models/marts/topic_place_reading.sql`: a place whose read meetings are all "unclear" has a row with
   zero `discussion_meetings`. Verified that the API drops such rows from `by_place`
   (`api/routes/data_center_unit_readings.py:170`) and keeps them in the totals' `meetings_unclear`. No change needed.
3. The labels behind every gate are AI-made and not reviewed, and the samples are small (the jobs sample has 3 public
   comments). Tracked in #3026. The label files had a flaw (long units on one line, partly read) that was corrected
   before any reading by labelling the long units again from their full text.
4. The sampler and scorer that measure a gate live outside the repository. Tracked in #3027.
5. Units cut from untimed captions keep notes such as "[5 SECOND PAUSE]". Tracked in #3028.
6. `packages/llm/tests/test_unit_reading.py`: the gate test pins the rule as SQL text, so it does not run it. The
   behaviour was checked on the warehouse instead: the model's own compiled SQL, run as a read-only query with every
   window row of the gate set to nothing compared, confirms exactly the meetings a speech unit confirms (health care
   22, jobs 45, data centers 33) and calls no meeting with a read window "not the topic". A dbt unit test of the two
   gates belongs with the scorer in #3027.
7. The story's headline and overview on the left of each topic page still read the older tables, so they can disagree
   with the map beside them (health care: 176 meetings in the headline, 88 on the map; the homelessness headline
   states a lean while the unit readings publish no side for it). The data center page has the same gap (#3013).
   Tracked in #3030.
8. The 30 extra windows per topic were labelled after the reading. The draw did not use Jev's answers and the labeller
   did not see them, but it is weaker than a sample fixed before the call, and the docs say so.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/3025-al-topic-unit-readings`; `Closes #3025`; the issue has the four parts and dated contract changes; follow-ups #3026, #3027, #3028, #3030 |
| Conventional Commits | Yes | Every commit; co-author trailer present |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Nothing in `scripts/`; both entry points are `python -m` CLIs |
| dbt for transformations | Yes | Passages, meetings, units and places are dbt models; Python cuts units and calls the classifier |
| Naming | Yes | `state_code` and `state` on the marts; no `dim_`/`fact_` names |
| Keys | Yes | `topic_place_reading` (served) declares its primary key and the `jurisdictions` foreign key; `topic_slug` → `curated_topics.query_id` is a seed kept in gold, listed in `data-contracts.md` |
| Calendar years | n/a | No year column |
| Scope label matches filter | Yes | The map's notes and counts are worded for the topic and state asked for |
| Match evidence on filtered tiles | n/a | No filtered tiles |
| Docs | Yes | `web_docs/docs/development/topic-unit-readings.md` (new), `data-center-unit-readings.md`, `data-contracts.md` |
| Telemetry and logging | Yes | The route records a span; packages log with `loguru` |
| Tests | Yes | See below |
| Shared libraries | Yes | `packages/ingestion` and `packages/llm` tests run, with the API and contract tests that depend on them |

## Test Coverage

Run locally on the head commit:

- `pytest` on the cutter and reader tests, both API route tests, the ODCS/ODPS contract tests and the schema tests:
  151 passed.
- `ruff check` clean on the changed Python.
- `dbt test` on the 13 models and seeds of this work: 94 of 94. `python -m models.odcs --check`: 161 contracts
  current.
- `web_docs`: `npm run build` passes, with no broken link on the two reading pages. `web_app` has not changed since
  its last full check (`tsc --noEmit` clean; `vitest` 2,304 of 2,304; `npm run build` passes).
- Data center tables after the last rebuild: 146 meetings, 477 units, 20 places, no row different from the copies kept
  before this work.
- Local servers from this branch: the six topics' Alabama story pages each draw the map from the unit readings with
  the topic's notes, and no console or network error. The docs' result tables were checked against the warehouse by
  the second reviewer.

Paid compute: one Jev reading, approved by the owner in the session that ran it. 4,710 units, 4,071,194 input tokens,
$0.171 against a $0.50 cap; stage spend read before and after.

Not tested: a behavioural test of the two gates (nit 6), and the story headline against the new counts (#3030).

## Verdict

approve-with-nits. Nothing blocks the code. Do not merge yet: the PR is a stacked draft on hold for the owner, and the
required CI checks have to run once it targets `main`. Any further reading (another state, a reworded question, a new
topic) is a new paid run and needs the owner's yes.
