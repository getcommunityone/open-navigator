---
pr: 3659
branch: perf/3654-meeting-comment-person-join
title: "perf(dbt): meeting_comment finds a speaker's first spelling with a hash self-join"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (Claude Code /pr-review, no subagent tool in this session), merged with the github-actions auto-review
head_sha: 9b39c0585752b1c9b7cabffeabc26f55cc8551a0
verdict: approve-with-nits
---

# PR Review: perf(dbt): meeting_comment finds a speaker's first spelling with a hash self-join

## Summary
The PR replaces the correlated `min(first_index)` subquery in `meeting_comment`'s `person` CTE with an inner hash
self-join of `heard` on `(video_id, display_name)`, keeping the same `first_index <=` and levenshtein surname
conditions, and groups by the `heard` key. The rewrite gives the same result: the join predicate is the same per-pair
predicate as the old `WHERE`, `heard` is unique on the group key, and the only rows the inner join drops (a heard name
whose match set is empty) received a null from the old subquery and still receive a null from the `left join person`
in `f1`. I re-ran the output check on the implementer's sample myself: the two tables match exactly. EXPLAIN cost fell
from about 33.7M to 324,775. All required CI checks are green. Verdict: approve-with-nits. Nothing blocks the merge;
the one nit is a missing unit test that would protect the speaker-merging rule.

## Scope of Change
- Files changed: 1 code file, `dbt_project/models/marts/meeting_comment.sql` (+9 / -5), plus this review file
- Areas touched: dbt_project
- Commits:
  - 01cb21ce3 perf(dbt): meeting_comment finds a speaker's first spelling with a hash self-join
  - 9b39c0585 docs(pr-3659): auto-write rubric review [skip review]
- Range reviewed: `869190770..9b39c0585` (code: `869190770..01cb21ce3`)

## CI Status
Status on head `9b39c0585`. Its code is the same as `01cb21ce3`; the second commit adds only the review file.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze (actions, javascript-typescript, python) | pass |
| Write pull_requests/pr-N-review.md | pass |
| Docker Build Test (Full Stack) | skipped (not required; no Docker files changed) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The diff is one SQL CTE.
- Fabricated data in a served path: clean. No constants or numbers were added.
- Personal data / privacy: clean. `heard_name` and the surname are still used only inside the model, to build
  `speaker_key`. They are never selected, so no surname leaves the model. `possible_minor` handling is unchanged.
- Destructive or bulky data changes: clean in the diff. Outside the diff, the implementer's sample tables
  `perf_scratch."3654_old"` and `perf_scratch."3654_new"` are still in the local warehouse because the
  destructive-guard hook blocked agents from dropping them. They are sample copies only, so the owner can drop them:
  `DROP TABLE perf_scratch."3654_old", perf_scratch."3654_new";`

## Strengths
- A small, targeted change: only the `person` CTE changes. The compiled diff between origin/main and the branch is
  exactly that CTE plus its comment. I confirmed this by diffing the compiled SQL.
- The equivalence argument is written in the PR body and in a SQL comment, and the data supports it: `EXCEPT ALL`
  returns 0 rows in both directions on 105,427 rows. The sample includes 20 rows with `same_name_number > 1`, so the
  levenshtein split path really runs.
- No change to columns, types, keys or `schema.yml`, so no ODCS regeneration is needed.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/marts/_schema_meeting_comment.yml`: no dbt unit test pins the speaker-merging rule. The rule
  says "kettleson" / "ketelson" share one `speaker_key`, while "price" / "phelps" (same "First L.") get two keys and
  `same_name_number` 1 and 2. This PR's output is shown to be identical on real data, so nothing is wrong today. A
  small `unit_tests:` entry on `meeting_comment` (or on an extracted intermediate) would catch a later rewrite of this
  CTE that changes the result. How I checked: searched the marts schema files for `unit_tests` and found none for
  `meeting_comment`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `perf/3654-meeting-comment-person-join`; body says `Closes #3654` (and `Refs #3642`); #3654 has Problem, Done when, Contract and Read first, plus a Jira line (SCRUM-2401 under triage SCRUM-2091) |
| Conventional Commits | Yes | `perf(dbt): ...` with the Co-Authored-By trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | N/A | No Python |
| dbt for transformations | Yes | The change stays in a dbt mart |
| Naming | Yes | Unchanged; `state_code` and `state` are both still selected |
| Keys | Yes | `meeting_comment_id` PK unchanged in `_schema_meeting_comment.yml` |
| Calendar years | N/A | |
| Scope label matches filter | N/A | |
| Match evidence on filtered tiles | N/A | |
| Docs | Yes | No behaviour, contract or grain change, so no governed page is needed; the #3642 lead owns `dbt-warehouse-performance.md` |
| Telemetry and logging | N/A | |
| Tests | Yes (nit) | No behaviour change; equivalence was shown by EXCEPT ALL. A unit test is suggested above |
| Shared libraries | N/A | No `packages/` change |

## Test Coverage
Run locally by this reviewer:
- `dbt compile --select meeting_comment` on the branch (main's `.venv_dbt` dbt, separate target path) passed, so the
  project also parses. The compiled SQL is byte-identical to the implementer's `target_perf` output, which means the
  sample tables were built from this exact SQL.
- `dbt ls --select meeting_comment+ --resource-type model` lists `data_center_comment`, `data_center_comment_place`,
  `data_center_openpublica_comment`, `topic_place_comment`, `topic_top_concern` and `trending_term_evidence`. All are
  unaffected because the output is identical.
- Plain `EXPLAIN` of the new compiled model on the full local warehouse: total cost 324,775. `person` is a Hash Join
  of `heard` with itself under a HashAggregate, with no SubPlan over `heard`. The only SubPlans left are the per-row
  name macro in `f0` and the hashed `not in` filters.
- Re-ran the equivalence check on `perf_scratch."3654_old"` / `"3654_new"`:
  - 105,427 rows each, 18,678 named, 20 with `same_name_number > 1`, 103,671 distinct `speaker_key` in both;
  - `old EXCEPT ALL new` = 0 and `new EXCEPT ALL old` = 0 across all 32 columns.

  No tables were created or dropped. C: had 52G free.
- Not re-run: the timing (45.0 s new, cold cache, against 226.7 s old, warm cache). The order favoured the old query,
  so the speedup is if anything understated.

## Verdict
**approve-with-nits.** Nothing blocks the merge. Optional follow-up: add a unit test for the speaker-merging rule.
Owner housekeeping, outside the PR: drop the two `perf_scratch."3654_*"` sample tables.
