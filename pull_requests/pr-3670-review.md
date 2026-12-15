---
pr: 3670
branch: perf/3665-passage-speaker-locate-once
title: "perf(dbt): locate meeting_passage_speaker fragments against one copy of each transcript"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (agent /pr-review), merged over the github-actions automated review
head_sha: a7906c20601399b0fa10629e1ddb6d8d818d4a75
verdict: approve-with-nits
---

# PR Review: perf(dbt): locate meeting_passage_speaker fragments against one copy of each transcript

## Summary

The PR rewrites the `located` step of `meeting_passage_speaker` so each recording's fragments are searched against
one in-memory copy of its transcript, not a fresh TOAST read per fragment. It also carries `n_fragments` on each
fragment instead of joining back a `fragments_total` aggregate, and drops a final `join intro` that filtered nothing.
The output is unchanged. I re-ran EXCEPT both ways on the implementer's 1/256 sample and on a second sample that the
implementer did not use. Both gave 0 rows each way, and I reproduced the plain EXPLAIN cost drop at full size
(75,734,797 to 1,539,306). The verdict is approve-with-nits. The full-size build time is still unmeasured, and the
one plan risk the PR leaves should be written on an issue, not only in the PR text. Neither blocks the merge.

## Scope of Change

- Files changed: 1 (+62 / -24)
- Areas touched: dbt_project
- Commits:
  - a7906c206 perf(dbt): locate meeting_passage_speaker fragments against one copy of each transcript
  - 4e276f4c3 docs(pr-3670): auto-write rubric review [skip review] (CI bot)
- Range reviewed: `e266bdf7f..a7906c206`

## CI Status

Read with `gh pr checks 3670` on the branch head (4e276f4c3, the bot's review commit on top of a7906c206).

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze (actions, javascript-typescript, python) | pass |
| Write pull_requests/pr-N-review.md | pass |
| Docker Build Test (Full Stack) | skipping (not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff is one SQL model with no credentials or URLs.
- Fabricated data in a served path: clean. No constants. Every value comes from `meeting_speaker_intro`,
  `topic_transcript_link`, `data_center_meeting_mention` and `event_documents`.
- Personal data / privacy: clean. The served columns are unchanged. The school-board exclusion (#3322) still applies,
  because `intro` filters `int_school_board_recording` and every intro id reaches the output only through `intro`.
  Suppressed introductions are still served with a null name: `speaker_display_name` now comes from the same
  `meeting_speaker_intro` row through the PK join in `scored`.
- Destructive or bulky data changes: clean. Nothing in `data/cache/` is touched, and no warehouse table is changed
  outside dbt. The verification runs on both sides used session TEMP tables only.

## Strengths

- The diagnosis is measured, not guessed. 95% of the plan cost sat in a per-fragment `strpos`/`substr` against the
  TOASTed `content`. The fix targets exactly that step.
- The equivalence arguments are sound, and I checked them against the code:
  - **Byte vs character uniqueness test.** A UTF-8 needle starts with a lead byte, and a lead byte never equals a
    continuation byte. So a byte match can only start on a character boundary, and "no second match after the first
    match's first byte" means the same on bytes as on characters. When a needle is not found, both forms give 0, the
    row passes, and `fragment_offset = -1` is dropped later by `fragment_offset >= 0`, as before.
  - **`max(n_fragments)` vs `fragments_total`.** `cardinality(string_to_array(excerpt, ' … '))` is the number of rows
    the `unnest` makes, and it counts short needles too, as the old count did. `max()` over one passage's rows equals
    the old count because `(passage_source, passage_id)` is unique in `passage`. `topic_transcript_link_id`
    (`_schema_topic_transcript_link.yml`) and `data_center_meeting_mention_id`
    (`_schema_data_center_meeting_mention.yml`) are both declared and enforced primary keys.
  - **Dropped `join intro`.** `per_passage.meeting_speaker_intro_id` can only come from `intro_by_seq` ← `counted` ←
    `stream`'s intro leg, which reads `intro`. `meeting_speaker_intro_id` is the PK of `meeting_speaker_intro`, so the
    inner join in `scored` gives the same row and the same three speaker columns.
- The `<= 0` choice is explained in a code comment, including the planner guess it works around.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The remaining plan risk is recorded only in PR text** (`meeting_passage_speaker.sql:157-171`, `assigned` →
   `intro_by_seq`). The PR says the join rests on statistics-less CTE estimates and planned a Nested Loop on samples.
   The `<= 0` predicate in `located` (line 124) was chosen to keep the full-size plan on a Merge Left Join. That is a
   selectivity nudge, not a guarantee. If input sizes shift, the plan can flip back to a per-row rescan of the
   kind behind the 26-hour run (#3469). AGENTS.md ("Log what you find") says a real follow-up gets an issue or goes
   on an existing one, never only a line of PR text.
   - Verified: in my full-size plain EXPLAIN the join is a `Merge Left Join (cost=22653.51..22692.74 rows=2486)`, and
     the implementer reports a Nested Loop on samples.
   - Fix: add a comment to #3340, which stays open for the full rebuild, naming this risk and its check: the
     `intro_by_seq` join type in the full-size EXPLAIN ANALYZE. Or open an `action-item` under #3642.
2. **The full-size gain is projected from plain EXPLAIN costs only.** End-to-end sample timings improved 15-25% for
   the implementer. On mine, the 1/256 sample took 36.5 s old vs 14.4 s new (new ran first) and the 1/128 sample
   took 74.2 s old vs 56.2 s new, on a warehouse shared with two other dbt sessions. The PR claims nothing beyond
   this, and its "Not in this PR" section says so. Before #3340 is closed, the next nightly or an owner-started run
   should record the real build time of `meeting_passage_speaker`. No code change is needed here.

### 🔵 Nits / suggestions (Minor)

1. **Issue #3665's Done when asks for "a window count".** The PR uses `cardinality()` instead (the same number,
   with no sort), and explains why in the PR body. AGENTS.md says to add a dated line to the issue when a name or
   approach changes, never to rewrite the text. Add one line to #3665 so the closed issue matches what shipped.
2. **Comment wording at line 121-122.** "33% pass `<= 0`" is the planner's default guess for an inequality, not a
   measured share. Saying "the planner's default guess" would stop a reader taking it as data.
3. **The worktree holds untracked `dbt_project/target_perf`, `target_perf_old` and copied `dbt_packages`.** They are
   not committed. Clear them before the worktree is reused so they don't get committed by accident.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `perf/3665-...`. The body says `Closes #3665` and `Refs #3642`. The issue has all four parts. Its `Story:` line says why no story fits, and it is filed in Jira under the triage story. |
| Conventional Commits | Pass | `perf(dbt): ...`, with the co-author trailer |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | N/A | No Python |
| dbt for transformations | Pass | The change is SQL in a dbt mart |
| Naming | Pass | No new names, and no `dim_`/`fact_` |
| Keys | Pass | No schema.yml change. The PK, FKs and enforced contract are unchanged. The `relationships`/`unique` tests still apply. |
| Calendar years | N/A | |
| Scope label matches filter | N/A | |
| Match evidence on filtered tiles | N/A | |
| Docs | Pass | Behaviour and grain are unchanged, so no governed page changes. The #3642 lead writes `dbt-warehouse-performance.md`. |
| Telemetry and logging | N/A | |
| Tests | Pass (perf refactor) | No behaviour change. Equivalence is shown by EXCEPT both ways on two samples, and the existing schema tests still run. |
| Shared libraries | N/A | Nothing in `packages/` |

## Test Coverage

Run locally by the reviewer, against the shared warehouse, read-only. The sample tables were session TEMP tables
that vanish at session end. Nothing was written to `perf_scratch` or any other schema, and nothing was left to drop.

- `dbt parse`: passes.
- `dbt compile --select meeting_passage_speaker` for the new model (PR branch) and the old one (a detached
  worktree at `e266bdf7f`).
- `dbt ls --select meeting_passage_speaker+ --resource-type model`: only `meeting_passage_speaker`. Its downstream
  nodes are its own schema tests and the singular test `assert_school_board_recording_held_out_of_data_center`.
- **EXCEPT both ways**, old vs new compiled SELECT, restricted at the `intro` CTE, on every served column except
  `attributed_at` (`now()`):
  - `substr(md5(video_id),1,2) = '00'` (the implementer's 1/256 sample): 438 rows old, 438 new; old−new 0, new−old 0;
    0 duplicate PKs (377 rows with a name).
  - `in ('7f','c4')` (an independent 1/128 sample): 811 old, 811 new; old−new 0, new−old 0; 0 duplicate PKs
    (682 named).
- Plain EXPLAIN at full size: old `Hash Join cost=75673838..75734797`, 7 Nested Loops. New
  `Hash Join cost=1534878..1539306`, 5 Nested Loops. `CTE located` is now `Nested Loop cost=1128408..1194748`, and
  `intro_by_seq` is a Merge Left Join.
- C: free space was 52G before and 51G after. The 45G stop line was never reached.
- No `ruff` or `pytest` run: no Python changed.

Not covered: a full rebuild, a full-size EXPLAIN ANALYZE, and the singular school-board test on rebuilt data.
These belong to #3340.

## Verdict

**approve-with-nits.** The change is correct, and I independently showed it is output-equivalent on two samples.
CI is green on the head commit. Nothing blocks the merge. Before #3340 is closed, put the `intro_by_seq` plan risk
on #3340 (or an action-item), and record the real full-build time from the next nightly. The nits are optional.
