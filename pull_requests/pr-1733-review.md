---
pr: 1733
branch: fix/1676-quote-start-seconds
title: "fix(data): a quote's start time is found in the meeting's captions when the analysis gave none"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(data): a quote's start time is found in the meeting's captions when the analysis gave none

## Summary

The PR is the data half of #1676. A new dbt model finds each public comment's quote in its meeting's timed captions
and the mart serves that second when the analysis gave the comment no time, so the story's watch button can open at
the quoted moment. The reviewer traced the matching by hand, without running dbt or touching a database, and found no
way for it to place a wrong second. It found nothing blocking and two things to fix: the matched time and the link
could in principle come from different recordings, and the unit test left the moved code path and three cases
untested. Both are fixed on the branch. On the local warehouse 27 of 29 quotes now have a start time; there were none.

## Scope of Change

- Files changed: 7 (+339 / -40) when the PR opened, 7 (+375 / -40) with the review fixes, plus this review file
- Areas touched: dbt_project (one new intermediate model, one macro, one mart, two schema files, one refactor),
  web_docs
- Commits:
  - 62acbd60 fix(data): a quote's start time is found in the meeting's captions when the analysis gave none
  - e0a00935 fix(data): a matched time is served only with its own recording, and the lookup is a join
- Range reviewed by the subagent: merge base with `main`..62acbd60. The second commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Backend Tests (Python) | re-runs on the head commit |
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

CI does not build dbt models. Local, on the head commit, against the local warehouse (`localhost:5433`):

- `dbt build --select int_data_center__public_comment_moment data_center_public_comment`: 30 of 30 pass (the unit
  test, the key, the foreign key, accepted values, "a time exactly when the status is placed", "a start time exactly
  when a basis").
- After the build: 27 rows with `start_basis` `transcript_match`, 2 with none; 25 placed by the whole quote, 2 by the
  first 8 words, 2 not found.
- The local API serves 14 quotes on `/api/data-centers/positions?limit=10`, all 14 with `start_seconds` and
  `jump_url`. The first three times are the same before and after the review fixes (1337.105, 1569.36, 2420.8).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. Database credentials were read from the environment; nothing is in the diff.
- Fabricated data in a served path: clean. A time is served only where the quote's words were found exactly once;
  otherwise it stays null.
- Personal data, privacy and data ethics: clean. No caption text and no name is added to a served column: the new
  columns are a number and a label. The quote was already served, with the speaker as "First L.".
- Destructive or bulky data changes: clean. Two small tables were rebuilt in the local warehouse (29 rows each). No
  full refresh, no remote database, no migration. The existing passage model was not rebuilt.

## Strengths

- The rule is strict where it matters: whole words, consecutive, exactly once in the meeting, and the same cleaning on
  both sides. An ambiguous whole quote does not fall back to its first words.
- Traced by the reviewer: the offsets line up (`cue_pos`, `word_pos`, the leading space of the needle); a quote that
  starts at a cue's first word, mid-cue, or at a cue's last word gets the right cue; a second occurrence that overlaps
  the first is still seen; no false second occurrence is possible because the needles are bounded by spaces; no row is
  duplicated at any join.
- The refactor of the existing passage model into a macro was compared, not assumed: the old SQL and the macro version,
  run read-only on the same data, both return 9,769 rows with no row in one and not the other.
- Every served time says where it came from (`start_basis`).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`data_center_public_comment.sql`, the time and the link could come from different recordings. Fixed on the
   branch.** The link's `video_id` comes from the position mart; the matched time's comes from the new model, which
   trims it. A padded id in one and not the other would pair a link with a time from elsewhere. Harmless in today's
   data. The mart now takes a matched time only when its `video_id` is the row's own.
2. **The unit test missed the moved code path and three cases. Fixed on the branch.** Added: captions with time
   markers and no segments (the macro's second branch), the transcript's very first words, two occurrences that
   overlap, and a first-8-words anchor said twice. All pass, as the reviewer's trace predicted.

### 🔵 Nits / suggestions (Minor)

1. **The final lookup scanned every meeting's cues once per comment. Fixed.** It is now a join on the video; the
   model builds in under a second where it took about fifteen.
2. **The read of the bronze transcript table can't use an index on `video_id`** because of `trim()`, as in the staging
   models. A comment says so. Left.
3. **A caption note is dropped with nothing in its place**, so "word[Music]word" would join into one word. The same
   on both sides, and rare. A comment says so. Left.
4. **Docs.** The page now names angle-bracket notes, says an ambiguous whole quote doesn't fall back, and says the
   time is served only with its own recording. Fixed.

Found by CI after the review:

- **The served table's data contract was stale.** Backend Tests failed on "data_center_public_comment.odcs.yaml is
  stale": the mart gained a column, and its ODCS contract is generated from its schema file. Regenerated with
  `python -m models.odcs --write` (one file changes: the new `start_basis` column and the `start_seconds`
  description). `python -m models.odcs --check` and the datamodels tests (38) pass locally.

Added by the coordinator before the review:

- A quote of fewer than 4 words is never placed (status `too_short`). The shortest placed quote today has 7 words.
- An intermediate model here reads a bronze source directly. That is the project's practice (24 of 93 intermediate
  models do), and the staging views for this table either lack the timed caption column or keep only transcripts that
  say "data center".

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1676-quote-start-seconds`; `Closes #1676` (the issue's other lines were met by #1686); a dated comment on the issue lists the new names |
| Conventional Commits | Yes | `fix(data): ...` with the co-author trailer |
| dbt for transformations | Yes | The matching is SQL in dbt; no Python |
| Naming and keys | Yes | Named by what it is, no dim_/fact_; the new model has a primary key and a foreign key; the mart's keys are untouched and its new column is tested |
| No fabricated data | Yes | Null unless found exactly once |
| Privacy | Yes | Scan clean |
| dbt DAG checked | Yes | `dbt ls --select data_center_public_comment+` lists only the mart and its tests |
| Docs | Yes | `development/data-center-who-spoke-up.md`, "When in the recording a quote is said" |
| Tests | Yes | A dbt unit test of eleven cases; schema tests on both models |
| Scope label, match evidence, years, telemetry | n/a | No UI or API change |

## Test Coverage

Unit, on made-up captions: a quote split across cues, said twice, not found, the first-8-words case, a two-word
quote, no transcript, no quote, captions with time markers, the transcript's first words, overlapping occurrences,
and an ambiguous anchor. On real data: five placed quotes were read beside the caption at the matched second, and the
story's first button was played in a browser against the local API (it opened at second 1337). Not covered: a
transcript whose `segments` is not an array (the code turns it into "no timed transcript"); the served site, which
shows the times only after the next publish.

## Verdict

approve-with-nits. Both Important findings are fixed on the branch. Merge when the required checks are green on the
head commit.
