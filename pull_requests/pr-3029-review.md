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
compared row for row with copies taken before the work, after every rebuild. The reviewer found one real gap, a window
that skipped the possible-minor check; it is fixed on this branch and on the #3006 branch, before any unit of the new
topics was sent. Nothing of the six topics has been read: the paid run waits for the owner, so their gates are not
measured and their maps are unchanged. Verdict: approve with nits. The PR stays a draft on hold: it is stacked on
#3016 and leads to a paid run.

## Scope of Change

- Files changed: 38 (+2,548 / -424, excluding `web_app/src/lib/api.types.ts` and this review)
- Areas touched: api / web_app / web_docs / dbt_project / packages
- Commits:
  - `15a3838a2` feat(unit-readings): cut and read units for any topic on the topic bar (#3025)
  - `b980bfa41` feat(api): GET /api/topics/{topic_slug}/unit-readings (#3025)
  - `07a9ed036` feat(web_app): a topic's state map draws from its unit readings, in the topic's words (#3025)
  - `7c16aa1c9` docs(web_docs): topic unit readings: each topic's sides, the two gates, Alabama so far (#3025)
  - `073361e91` fix(unit-readings): a window is checked for a possible minor's words before it is sent (#3025)
  - `628df4e6e` docs(web_docs): unit counts and the dry run after windows get the minor check (#3025)
- Range reviewed: `feat/3006-al-data-center-unit-readings..feat/3025-al-topic-unit-readings` (base `f401eae60`). The
  reviewer read the first four commits; the coordinator reviewed the last two.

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
  topic without readings answers `available: false` and keeps its earlier map.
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

### 🔵 Nits / suggestions (Minor)

1. `dbt_project/models/intermediate/int_topic_reading__meeting.sql:40` and
   `dbt_project/models/marts/topic_unit_reading.sql:55`: the data center map now depends on the gate seed holding rows
   for the exact question version and model of the stored readings. Verified on the warehouse: all 497 data center
   readings are `45fdf0908d16` / `jev-1.14.0`, the seed's rows add up to 47 of 47, and the tables are unchanged. A
   test (`test_the_topic_gate_adds_up_the_kinds_and_data_centers_pass_it`) fails if the seed stops passing. No change
   needed; a reading made with another model would need its own gate rows, which is the intent.
2. `dbt_project/models/marts/topic_place_reading.sql`: a place whose read meetings are all "unclear" has a row with
   zero `discussion_meetings`. Verified that the API drops such rows from `by_place`
   (`api/routes/data_center_unit_readings.py:170`) and keeps them in the totals' `meetings_unclear`. No change needed.
3. The labels behind every gate are AI-made and not reviewed, and the samples are small (the jobs sample has 3 public
   comments). Tracked in #3026. The label files had a flaw (long units on one line, partly read) that was corrected
   before any reading by labelling the long units again from their full text.
4. The sampler and scorer that measure a gate live outside the repository. Tracked in #3027.
5. Units cut from untimed captions keep notes such as "[5 SECOND PAUSE]". Tracked in #3028.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/3025-al-topic-unit-readings`; `Closes #3025`; the issue has the four parts and dated contract changes; follow-ups #3026, #3027, #3028 |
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

Run locally:

- `pytest` on the cutter and reader tests, both API route tests, the ODCS/ODPS contract tests and the
  preserved-views test, on the head commit: 120 passed, 3 skipped.
- `ruff check` clean on the changed Python.
- `dbt test` on the 11 new or changed models and seeds: 86 of 86. `python -m models.odcs --check`: 161 contracts
  current. `dbt ls --select int_topic_reading__meeting+`: only the six models of this work are downstream.
- `web_app`: `tsc --noEmit` clean; `vitest` 2,304 of 2,304; `npm run build` passes. `web_docs`: `npm run build` passes.
- Local servers from this branch: the data center Alabama story draws the unit-reading map with no console or network
  error; the short-term rentals story still draws its earlier map.

Not tested: the six topics' maps with real readings, because nothing has been read. The map's unit-reading branch is
covered for data centers and by the helper tests for the topic words.

## Verdict

approve-with-nits. Nothing blocks the code. Do not merge yet: the PR is a stacked draft on hold for the owner, the
required CI checks have to run once it targets `main`, and the paid reading that gives the six maps their numbers
needs the owner's yes.
