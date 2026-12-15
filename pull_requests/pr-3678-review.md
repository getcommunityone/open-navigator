---
pr: 3678
branch: perf/2848-recorded-meeting-year-on-int
title: "perf(dbt): recorded_meeting_year reads int_recorded_meeting; staging tests text from a 256-char slice"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (agent /pr-review), merged with the github-actions automated review
head_sha: a5fe4137e4f4c93cb21190a35913ff2dd62e1206
verdict: approve-with-nits
---

# PR Review: perf(dbt): recorded_meeting_year reads int_recorded_meeting; staging tests text from a 256-char slice

## Summary

The PR drops `recorded_meeting_year`'s own copy of the recorded-meeting catalog and aggregates `int_recorded_meeting`
instead (#2848). It also makes the "has text" test in `stg_bronze_event_youtube_transcript` read only a 256-character
slice of the transcript, falling back to the full text. The dbt change is correct. I traced the logic and it matches
the old SQL line for line. I re-ran the comparisons myself and the output is the same: EXCEPT is 0 both ways against
`gold.recorded_meeting_year` (14,448 rows, 343,348 meetings), 0 both ways on a fresh 2.5% sample built from the source
tables, and 0 both ways on the staging scratch tables. The verdict is **request-changes** for one reason. The line this
PR adds to the nightly command breaks the code block it sits in. Run as written in one shell, the
`dbt build --select tag:serving` step never runs, and the build check then stops the night's publish.

## Scope of Change

- Files changed: 4 (+20 / -107)
- Areas touched: dbt_project, agents (`.claude/commands/nightly-crawl.md`)
- Commits:
  - `cbc5b6675` perf(dbt): recorded_meeting_year reads int_recorded_meeting; staging tests text from a 256-char slice
  - `a5fe4137e` docs(pr-3678): auto-write rubric review [skip review] (CI bot)
- Range reviewed: `2dd02d364..a5fe4137e`

## CI Status

All checks ran on head `a5fe4137e`.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze (actions, js-ts, python) | pass |
| Docker Build Test | skipped (no Docker changes; not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No `api/` or `web_app/` change, and no constants.
- Personal data and privacy: clean. No new columns, and no names or person data.
- Destructive or bulky data changes: clean in the diff. Outside git, the two scratch tables from the implementer's
  checks are still on the local warehouse: `perf_scratch."2848_stg_old"` and `perf_scratch."2848_stg_new"`, 13 MB
  each, read by nothing. The destructive-guard hook blocked dropping them, so the owner has to remove them. This review
  created no tables.

## Strengths

- A real fix for drift. The share denominator and the meeting list that `meeting_body_type` and `meeting_source_map`
  use now come from one catalog.
- A big speed-up. The new SELECT runs in about 3.2 s on full data in my run, against builds of 8.5 to 15.8 min before.
- The staging predicate is provably the same as before. `TRIM` with no characters given strips only U+0020, so
  `NULLIF(TRIM(x), '') IS NOT NULL` holds exactly when `x` contains a character other than a space. The regex
  `'[^ ]'` tests exactly that (in a Postgres ARE it also matches newlines). The full-text `OR` arm covers a text that
  opens with 256 spaces. Postgres evaluates OR arms left to right and the planner doesn't reorder them, so the
  TOAST-heavy arm runs only when the slice fails.
- The PR body is careful about verification: plain EXPLAIN against EXPLAIN ANALYZE, contended timings flagged, and
  EXCEPT run both ways.

## Findings

### 🔴 Blocking (Critical)

1. **`.claude/commands/nightly-crawl.md:324-326`: the new line breaks the block's `cd` chain, so `tag:serving` never
   builds.** The block was written for one shell: line 1 `cd dbt_project && …`, and the last line `cd .. && …` returns
   to the root. The PR adds `cd dbt_project && dbt build --select int_recorded_meeting` above the existing
   `cd dbt_project && dbt build --select tag:serving`. After line 1 the shell is already in `dbt_project`, so line 2's
   `cd dbt_project` fails and its `&&` skips the serving build. Line 3 then runs `hosting.serving_build_check` on the
   `run_results.json` from the `int_recorded_meeting` build. Every served model reports `not in this run`
   (`serving_build_check.py:47`), and the runbook says to stop before publishing. The night fails safe, but it neither
   rebuilds nor publishes.
   *Verified:* I ran the three lines in one `bash -c` against a stand-in `dbt_project/` folder. The output was
   `cd: dbt_project: No such file or directory`, and the third line then ran from the root.
   *Fix:* chain the two builds in one line so a failure in the first also stops the second:
   ```bash
   cd dbt_project && .venv_dbt/bin/dbt build --select int_recorded_meeting && .venv_dbt/bin/dbt build --select tag:serving
   cd .. && .venv/bin/python -m hosting.serving_build_check --target-dir dbt_project/target
   ```
   (Dropping the second `cd dbt_project &&` also works.)

### 🟡 Should fix (Important, non-blocking)

1. **`web_docs/docs/development/meeting-body-filter.md:104` is now wrong.** Under "Not here" it says
   "`recorded_meeting_year` still has its own copy of the meeting catalog; moving it onto `int_recorded_meeting` is a
   follow-up." This PR is that follow-up. AGENTS.md ("Docs with the change") asks for the governed page to be fixed in
   the same PR. Delete the bullet, or replace it with a line saying the catalog is now shared (#2848).
2. **`web_docs/docs/data-sources/florida-meeting-coverage.md:17` gives a rebuild recipe that now reads a stale catalog.**
   "Free linking after transcripts land" runs `dbt build --select … recorded_meeting_year` without
   `int_recorded_meeting`. Before this PR, that rebuild picked up the new transcripts. Now it re-aggregates the last
   built `int_recorded_meeting` table and misses them. Add `int_recorded_meeting` (it is a table, built before
   `recorded_meeting_year`) to the selector there. I grepped `.claude/` and `web_docs/docs/` and found no other runbook
   that rebuilds `recorded_meeting_year` by name.

### 🔵 Nits / suggestions (Minor)

1. **The PR body says "`recorded_meeting_year` has no model children."** `dbt ls --select recorded_meeting_year+` lists
   `topic_place_reading`, `topic_place_reason`, `topic_place_reason_person` and `int_topic_place_reason_speaker`. The
   output is identical, so they are unaffected, but the sentence should be corrected.
2. **`student_event_video` is in `tag:serving` and isn't reached by the step-4 selector.** So `int_recorded_meeting`,
   built before `tag:serving`, filters on the previous night's student list. `recorded_meeting_year` filters again
   against the fresh list on both copies, so the share is right. Only `int_recorded_meeting`'s own readers can lag a
   night, and only when a video comes off the list. That is acceptable. A comment line in the nightly step would make
   it explicit.
3. **Existing gap, not caused by this PR: `int_meeting_copy__overlap` (a table and a parent of `meeting_source_map`)
   is rebuilt by neither the step-4 selector nor `tag:serving`.** New Open Publica copies of YouTube meetings get no
   shared `meeting_key` until someone rebuilds it by hand, and they count twice in the shares meanwhile. That was true
   before this PR as well. If confirmed, it is real work for an `action-item` issue, not a change to this PR.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `perf/2848-…`; body has `Closes #2848` and `Refs #3642`; #2848 has all four parts, the Jira line (SCRUM-1947, OPS-5.1) and a dated scope comment |
| Conventional Commits | Yes | `perf(dbt): …`, with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | Yes | All logic stays in dbt models |
| Naming | Yes | No new names; `state_code` and `state` kept |
| Keys | Yes | Contract, PK and indexes unchanged; no schema.yml change, so no ODCS regeneration is needed |
| Calendar years | Yes | `meeting_year` stays an integer |
| Scope label / match evidence | n/a | No UI |
| Docs | Partly | `meeting-body-filter.md:104` is stale and the Florida recipe is incomplete (🟡 1 and 2). The performance doc is left to the #3642 lead, as the PR says |
| Telemetry and logging | n/a | |
| Tests | Yes | A refactor with identical output; existing dbt tests (`unique_recorded_meeting_year_recorded_meeting_year_id`, `assert_topic_meetings_within_recorded`) still apply. No unit tests cover `recorded_meeting_year` |
| Shared libraries | n/a | No `packages/` change |
| Merge hold | Yes | Waits for the owner: it changes the nightly command, as the PR states |

## Test Coverage

Run locally on 2026-12-15 against the local warehouse (localhost:5433). C: had 49G free before and after, and I created
no tables.

- `dbt parse` passes. I compiled `recorded_meeting_year`, `int_recorded_meeting` and
  `stg_bronze_event_youtube_transcript` into a scratch `--target-path`, not the shared target.
- `dbt ls --select recorded_meeting_year+ int_recorded_meeting+`: downstream checked (see 🔵 1).
- `dbt ls` on the step-4 selector reaches `event_documents`, `event_youtube_with_jurisdiction`, `jurisdictions`,
  `meeting_openpublica` and `stg_bronze_event_youtube_transcript`, but not `int_recorded_meeting`. That confirms the
  named build is needed.
- I compared the compiled new `recorded_meeting_year` SELECT with `gold.recorded_meeting_year`: EXCEPT is 0 / 0, with
  14,448 rows and 343,348 meetings on each side (3.2 s).
- Independent sample, old SQL (from `2dd02d364`) against new SQL with `int_recorded_meeting` inlined. I filtered the
  transcript, document and YouTube inputs to `abs(hashtext(video_id)) % 40 = 0`, which is a different sample from the
  implementer's 10%. EXCEPT is 0 / 0, with 4,923 rows and 8,640 meetings on each side (53 s, one CTE query).
- Staging: `perf_scratch."2848_stg_old"` against `"2848_stg_new"`: 305,863 video_ids each, EXCEPT 0 / 0.
- I simulated the nightly block in a shell. It fails as described in 🔴 1.

## Verdict

**request-changes.** Fix the nightly block (🔴 1) so that `tag:serving` still builds after `int_recorded_meeting`.
Fixing the two docs (🟡 1 and 2) in the same push is recommended. The dbt change itself is correct and gives the same
output, so once the block is fixed this can move to approve-with-nits. It then still waits for the owner, because it
changes the nightly command.


## Re-review (2026-12-15, after ce386b834)

The blocking finding is fixed: the `int_recorded_meeting` build now runs in a subshell in its own block, so the
`cd dbt_project && … tag:serving` / `cd ..` chain is unchanged and the serving build and check run as before. Verdict
moves to approve-with-nits. The PR still waits for the owner because it changes the nightly command.
