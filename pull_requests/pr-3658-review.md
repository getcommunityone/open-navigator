---
pr: 3658
branch: perf/3648-keyword-links-detoast-once
title: "perf(dbt): keyword topic and cause links read each transcript from TOAST once"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (Claude Code /pr-review), merged over the github-actions heuristic review
head_sha: fab62ee1eec54e3e34810d2548693409c0fc9274
verdict: approve-with-nits
---

# PR Review: perf(dbt): keyword topic and cause links read each transcript from TOAST once

## Summary
The PR changes `int_transcript_keyword_topic` and `int_transcript_keyword_cause` so each transcript's `content_tsv`
leaves TOAST once (`unnest(array[e.content_tsv])` in a subquery) instead of once per phrase. It moves the cause
vocabulary and its tsqueries into a new contracted table, `int_cause_phrase`, adds `jit = off` and `work_mem = 128MB`
as SET LOCALs, and reads the topic model's incremental high-water mark once at compile time. I rebuilt old and new SQL
on a second sample of my own, and both models give identical rows, about 10x faster. The implementer's scratch tables
also re-check at EXCEPT 0 both ways. Every required CI check is green. Nothing blocks the merge; four nits follow.
Verdict: approve-with-nits.

## Scope of Change
- Files changed: 7 (+309 / -152)
- Areas touched: dbt_project, tests
- Commits:
  - fab62ee1e perf(dbt): keyword topic and cause links read each transcript from TOAST once
  - 0f3865f73 docs(pr-3658): auto-write rubric review [skip review] (CI bot)
- Range reviewed: `7c1e340be..fab62ee1e`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze (actions, js-ts, python) | pass |
| Write pull_requests/pr-N-review.md | pass |
| Docker Build Test (Full Stack) | skipping (not required, no Docker changes) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, passwords, DSNs or cookies in the diff.
- **Fabricated data in a served path:** clean. The only literals are the curated cause keyword vocabulary, moved
  byte for byte. Checked with `diff`: the VALUES block in `int_cause_phrase` is identical to the base
  `int_transcript_keyword_cause`, to `int_meeting_cause` and to `int_decision_cause`. Nothing is in `api/` or
  `web_app/src/`.
- **Personal data / privacy:** clean. Output columns are unchanged, and there are no new person fields.
- **Destructive or bulky data changes:** clean in the diff. Outside the diff, the implementer's five
  `perf_scratch."3648_*"` tables (about 9 MB) and four untracked `dbt_project/target_perf*` folders in the worktree
  remain because the destructive-guard hook blocked their removal. None of them were committed. The owner can drop them.

## Strengths
- The equivalence holds on an independent sample. Sample `event_document_id % 100 = 13` (3,532 transcripts) went
  into session temp tables, with old SQL from the base model and new SQL compiled from the head:
  - cause: 13,433 / 13,433 rows, EXCEPT ALL 0 both ways, 20.9 s down to 1.35 s;
  - topic, full scan: 21,639 / 21,639 rows, EXCEPT ALL 0 both ways (`_scanned_at` excluded: it is the compile time),
    77.0 s down to 7.5 s (host load about 27);
  - `int_cause_phrase`: 119 rows.

  The implementer's `% 100 = 7` tables also re-check at EXCEPT ALL 0 both ways: cause 13,614, topic 21,722, and the
  column types match.
- The compiled old SQL (`target_perf_old*`) matches the base model: its diff against the source is only the
  resolved refs, and its diff against the head compile is only the raw_hit block.
- The plans are as claimed. In the incremental compile, leg 1 is Gather > Nested Loop > ProjectSet > Parallel Seq Scan
  with the literal mark (`'2026-12-08 07:38:14.209141'::timestamp`), the two `max(doc_created_at)` InitPlans over the
  table are gone, and leg 2 has `One-Time Filter: (cardinality($6) > 0)`.
- The compile-time mark is type-safe. `doc_created_at` and `event_documents.created_at` are both
  `timestamp without time zone`, so the `::text` and `::timestamp` round trip is exact to the microsecond.
- `int_cause_phrase` has an enforced contract with a PK on (cause_id, keyword), a unique-combination test and
  not_null tests. The `content_tsv is not null` filter dropped from raw_hit is harmless: `NULL @@ q` never matches, and
  `doc` still filters.
- There is no extra work from matching non-chosen transcripts: there are 356,679 transcripts and 356,679 distinct
  video_ids.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. **The new dependency for a hand build isn't written down in a governed doc.**
   - Where: `dbt_project/models/intermediate/int_transcript_keyword_cause.sql:122`, the `ref('int_cause_phrase')`.
   - Problem: `int_transcript_keyword_cause` isn't in the nightly selector and is built by hand. A hand build of
     `--select int_transcript_keyword_cause` alone fails until `int_cause_phrase` exists. Later it quietly uses a
     stale phrase table if the vocabulary was edited without rebuilding `int_cause_phrase`.
   - How verified: `dbt ls -s int_transcript_keyword_cause+` lists only the browse_* marts, and nightly-crawl.md has
     no step for the cause model.
   - Fix: put `dbt build --select int_cause_phrase int_transcript_keyword_cause` (or `+int_transcript_keyword_cause`)
     in the #3642 performance page or in `incremental-nightly-build.md`. Today the PR body is the only place that
     says it.
2. **The comment on leg 2 says it runs in parallel. It doesn't, before or after this PR.**
   - Where: `int_transcript_keyword_topic.sql:224`, "An array computed once (an InitPlan), not an IN subquery, so the
     scan still runs on parallel workers".
   - How verified: EXPLAIN of both the base and the head incremental compile shows leg 2 as a serial Seq Scan with
     no Gather.
   - This is not a regression. With detoast-once, leg 2 is cheaper than before.
   - Fix: reword the comment so nobody relies on it.
3. **Nothing guards the detoast-once shape.** A later edit back to `e.content_tsv @@ vp.q`, or back to the
   subquery mark, would pass every test and only show as a slow build.
   - Fix: a cheap test that renders both models and asserts that each raw_hit leg contains
     `unnest(array[e.content_tsv])` and that the incremental leg 1 has no `select coalesce(max(` would hold the gain.
4. **The compile-time mark goes through the session's DateStyle.** `max(doc_created_at)::text` is parsed back by
   `::timestamp`, so both directions use the session DateStyle. The round trip is consistent on one dbt connection.
   Writing it out with `to_char(..., 'YYYY-MM-DD HH24:MI:SS.US')` would make it independent of DateStyle.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `perf/3648-…`; body has `Closes #3648`, `Refs #3642`. #3648 has Problem, Done when, Contract, Read first, and a triage Story line (SCRUM-2399 under SCRUM-2091) |
| Conventional Commits | Pass | `perf(dbt): …` with the Claude co-author trailer |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | n/a | Only a test file changed |
| dbt for transformations | Pass | All logic is in dbt SQL; `run_query` reads only a high-water mark |
| Naming | Pass | No dim_/fact_; `int_cause_phrase` is named for its entity |
| Keys | Pass | `int_cause_phrase` (intermediate, not public) still declares an enforced PK; it has no FK, and the reason is given |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | Pass (nit 1) | Output, grain and contracts unchanged; `incremental-nightly-build.md` still describes the scan correctly |
| Telemetry and logging | n/a | |
| Tests | Pass | Output is identical, checked by EXCEPT on two samples; the #2510 incremental tests updated for `run_query` |
| Shared libraries | n/a | `packages/` not touched |

## Test Coverage
Run locally for this review:
- `dbt parse` and `dbt compile -s int_transcript_keyword_topic int_transcript_keyword_cause int_cause_phrase`, both
  incremental and `--vars '{full_run: true}'`: both pass.
- `dbt ls -s int_cause_phrase+ int_transcript_keyword_cause+`: the downstream models are int_browse_entity_transcripts
  and four browse_* marts. None change, because the output is identical.
- `python -m models.odcs --check`: 177 contracts current.
- `pytest` on a throwaway cluster (TEST_PG_DSN unset): 13 passed. Files:
  - `test_keyword_topic_incremental_2510.py`
  - `test_topic_link_start_seconds_2547.py`
  - `test_topic_counts_exclude_non_meetings_1241.py`
  - `test_topic_link_first_person_status_1135.py`
  - `test_student_event_exclusions_2030.py`
  - `test_topic_transcript_link_passages_1915.py`
- `ruff check` on the test file: six findings (FURB167 `re.S`, C408 `dict()`), plus `ruff format` drift. Both are
  pre-existing: the base version of the file shows the same six. Not introduced here.
- Independent EXCEPT ALL on a second sample, in session temp tables (dropped when the session closed). Results are
  under Strengths. C: had 52 GB free before and after.

Not covered by an automated test: the cause model (it has no DB test before or after this PR) and the detoast-once
plan shape (nit 3).

## Verdict
**approve-with-nits.** Nothing blocks the merge. The nits can land as a follow-up: the build-order line in the #3642
doc, the leg-2 comment, and an optional shape test. The owner still needs to drop the five `perf_scratch."3648_*"`
tables, and the untracked `target_perf*` folders in `/home/developer/projects/on-3648/dbt_project` can be deleted.
