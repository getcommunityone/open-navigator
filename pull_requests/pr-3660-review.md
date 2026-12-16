---
pr: 3660
branch: perf/3646-event-docs-source-anti-join
title: "perf(dbt): plain NOT EXISTS in int_event_documents__source so the Open Publica filter is one anti-join"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (agent /pr-review; replaces the github-actions heuristic review of 7870c0080)
head_sha: d746033a932035b2ba3c64dbb3ac6d381d64adce
verdict: approve
---

# PR Review: perf(dbt): plain NOT EXISTS in int_event_documents__source so the Open Publica filter is one anti-join

## Summary
The PR changes one predicate in the Open Publica part of the view `int_event_documents__source`. It replaces
`NOT (o.video_id IS NOT NULL AND EXISTS (...))` with `NOT EXISTS (...)` and adds a two-line comment. The two forms
are logically the same. When `o.video_id` is NULL, the old form is `NOT (FALSE AND ...)`, which is TRUE. The new
form's `y.video_id = NULL` never matches, so `NOT EXISTS` is TRUE as well. When `o.video_id` is not NULL, both forms
run the same test. Postgres can now plan the filter as a Hash Right Anti Join instead of a per-row SubPlan that
rescans the `transcripts` CTE. I re-ran the output equivalence checks and both hold. CI is green and the branch
merges cleanly with current main. Verdict: **approve**.

## Scope of Change
- Files changed: 1 (+3 / -1), excluding this review file
- Areas touched: dbt_project
- Commits:
  - `7870c0080` perf(dbt): plain NOT EXISTS in int_event_documents__source so the Open Publica filter is one anti-join
  - `d746033a9` docs(pr-3660): auto-write rubric review [skip review] (CI bot)
- Range reviewed: `7c1e340be..d746033a9`

## CI Status
Checked on head `d746033a9`.

| Check | Status |
|---|---|
| Backend Tests (Python) | pass |
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze (actions, python, js-ts) | pass |
| Write pull_requests/pr-N-review.md | pass |
| Docker Build Test (Full Stack) | skipped (not required; no Docker files changed) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The diff is a SQL predicate and a comment.
- Fabricated data in a served path: clean. Nothing changes in `api/` or `web_app/src/`, and no constants are added.
- Personal data / privacy: clean. Columns and rows don't change, and no new source is read.
- Destructive or bulky data changes: clean. Nothing is deleted and no large files are committed. The worktree's
  untracked `dbt_project/target_perf*/` folders are not in the PR.

## Strengths
- It is a small, targeted fix with an in-code comment that explains why the predicate is written this way and why
  NULL `video_id` rows are still kept.
- The equivalence evidence covers both the rows a sample would miss (the filter alone, over the full population) and
  whole output rows (the Kentucky part of the query, EXCEPT ALL both ways).
- The PR body states its limits. It explains why the full-view timing could not be measured (the fixed costs of the
  materialized `transcripts` CTE and the staging segment rebuild) and lists that work under "Not in this PR".

## Independent verification (this review)
- **Logic:** traced by hand as above. The rows are the same for every value of `o.video_id`.
- **Kentucky sample:** `perf_scratch."3646_old"` and `"3646_new"` were still present. Each has 338 rows and 338
  distinct `video_id`s. `EXCEPT ALL` returns 0 rows in both directions, across all 16 columns (`segments` is jsonb, so
  it is compared too).
- **Full population, filter only:** I rebuilt this in session temp tables (ids only, dropped when the session ended).
  There are 65,153 not-archived `gold.meeting_openpublica` rows, 6,838 of them with a `video_id`. Both forms keep
  64,140 rows, and `EXCEPT ALL` on `meeting_id` returns 0 rows in both directions. That matches the PR body.
- **Plain EXPLAIN of the compiled view (today's statistics):** the old form shows
  `Seq Scan on meeting_openpublica o (cost=0.00..306117.67)` with
  `Filter: ... ((video_id IS NULL) OR (NOT (SubPlan 2)))`. The new form shows
  `Hash Right Anti Join (cost=12899.01..24426.77)` with `Hash Cond: (y.video_id = o.video_id)`. Total cost goes from
  1,196,929 to 905,745. The PR body says 958,629 to 677,306. The absolute numbers differ because the statistics have
  changed since then, but the saving of about 290k is the same. The remaining `SubPlan 2` in the new plan is the
  staging segment rebuild (`jsonb_array_elements`), not the transcripts probe.
- **dbt:** `dbt parse` passes. `dbt compile --select int_event_documents__source` emits the new predicate at
  compiled line 196. `dbt ls --select int_event_documents__source+ --resource-type model` lists 99 models, the view
  plus 98 downstream. The direct children are `int_event_documents__meta` and `event_documents`.
- **Merge:** main has no commits to this file since base `7c1e340be`, and `git merge-tree` against `origin/main`
  merges cleanly.
- I did not re-run the 40.8 s vs 12.6 s timing. The plan change and the per-row cost recorded in #3642 explain it.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
None that need a change. The EXPLAIN totals quoted in the PR body depend on the statistics at the time (see above).
The change itself is unaffected.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `perf/3646-...`. Body says `Closes #3646` and `Refs #3642`. #3646 has Problem, Done when, Contract and Read first, plus a `Story:` line that explains why it sits on triage (Jira SCRUM-2396, under 2026-Q4/TRIAGE). |
| Conventional Commits | Yes | `perf(dbt): ...`, with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | N/A | No Python |
| dbt for transformations | Yes | The change is inside the dbt model |
| Naming | Yes | No new names. `state_code` and `state` are unchanged. |
| Keys | N/A | The view is intermediate. No schema.yml change, and the grain is unchanged. |
| Calendar years | N/A | |
| Scope label / match evidence | N/A | No UI |
| Docs | Yes | Behaviour, contract and grain don't change, so no governed page is required. The performance write-up is tracked by the lead (#3642). |
| Telemetry and logging | N/A | |
| Tests | Yes | Not a behaviour change. Equivalence was shown with EXCEPT ALL both ways, and the existing unique/not_null tests on the view still apply. |
| Shared libraries | N/A | |

## Test Coverage
This is a refactor that keeps the output the same, so no new test is needed. I ran `dbt parse`, `dbt compile`,
`dbt ls`, plain EXPLAIN of both forms, and the EXCEPT ALL checks on the Kentucky sample and on the full population.
No dbt run, build or test was run against shared targets.

## Verdict
**approve.** There are no blocking or should-fix findings and required CI is green.
