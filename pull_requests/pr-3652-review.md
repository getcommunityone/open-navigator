---
pr: 3652
branch: perf/3647-jsa-materialize-board-state
title: "perf(dbt): compute jurisdiction_state_aggregate's state board counts once"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (agent /pr-review, no subagent), merged over the github-actions automated review
head_sha: d569e4e56241f0de004fb5c273d2d769ca11ae4f
verdict: approve
---

# PR Review: perf(dbt): compute jurisdiction_state_aggregate's state board counts once

## Summary

The PR adds `AS MATERIALIZED` to the `leader_board_state_stats` CTE in `jurisdiction_state_aggregate`, plus a
comment explaining why. Before the change, Postgres inlined that CTE, because it is used only once, inside the
correlated scalar subquery in `state_stats`. It then pushed `state_code = nps.state_code` into it, which seq-scanned
the 13 GB `mdm_bridge_person_organization` once per state. I checked both saved plans. The old plan has SubPlan 34
running `Seq Scan on mdm_bridge_person_organization ... Filter: (... state_code = (nps.state_code)::text)`. The new
plan has `CTE leader_board_state_stats`, computed once, and SubPlan 35 becomes `CTE Scan on leader_board_state_stats
(cost=0.00..1.21)`.

`AS MATERIALIZED` changes only how Postgres runs the query, not what it returns. The CTE has no volatile functions,
and I re-ran the EXCEPT ALL on the sample: 0 rows each way. The verdict is approve. Nothing is blocking and nothing
needs fixing.

## Scope of Change

- Files changed: 1 (+5 / -1), not counting this review file
- Areas touched: dbt_project
- Commits:
  - 1fed90d3a perf(dbt): compute jurisdiction_state_aggregate's state board counts once
  - d569e4e56 docs(pr-3652): auto-write rubric review [skip review] (github-actions bot)
- Range reviewed: `7c1e340be..d569e4e56`

## CI Status

Checks below ran on 1fed90d3a, the code commit. The bot's review commit runs with `[skip review]`.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pending when this review was written |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze (actions, js-ts, python) | pass |
| Write pull_requests/pr-N-review.md | pass |
| Detect Docker-relevant changes | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff is one SQL keyword and a comment.
- Fabricated data in a served path: clean. No numbers, constants or fallbacks were added.
- Personal data / privacy and data ethics: clean. The output is aggregate counts only, the same as before.
- Destructive or bulky data changes: clean in the diff. No files are deleted and no warehouse changes happen outside
  dbt. The scratch tables live outside the PR (see Test Coverage).

## Strengths

- It is the smallest change that fixes the problem. One keyword removes the per-state scan, and the comment says why
  the keyword must stay. That matters because a later edit to this CTE could silently bring the scan back.
- The evidence is strong. The PR gives the plain EXPLAIN before and after (total cost 2.06e10 down to 7.58e7), names
  the plan node that changed, runs a bounded EXCEPT both ways, and runs `dbt ls <model>+` downstream.
- It deliberately stays out of the CTEs that local branch `fix/3404` edits, and it moves the optional ROLLUP
  collapse to "Not in this PR", with reasons.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

None in the diff.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `perf/3647-jsa-materialize-board-state`. The body has `Closes #3647` and `Refs #3642`. #3647 has Problem, Done when, Contract and Read first, plus a `Story:` line that explains the triage placement (filed to Jira as SCRUM-2397). |
| Conventional Commits | Yes | `perf(dbt): ...`, with the Co-Authored-By trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | Yes | SQL change in a dbt mart |
| Naming | n/a | No new names |
| Keys | Yes | PK `(level, state_code, county, city)` and the post_hook are unchanged. No schema.yml change, so no ODCS regen. |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | n/a | No change to behaviour, contracts or grain |
| Telemetry and logging | n/a | |
| Tests | Yes (perf) | No behaviour change. Equivalence is shown by EXCEPT on a sample. The existing `assert_national_stats_jurisdiction_counts` test still covers the model. |
| Shared libraries | n/a | Nothing in `packages/` |

## Test Coverage

What I ran locally, in `/home/developer/projects/on-3647`, using main's dbt by absolute path and a scratchpad
target path:

- `dbt parse`: passes (deprecation warnings only).
- `dbt compile --select jurisdiction_state_aggregate`: one `AS MATERIALIZED` in the compiled SQL. It matches the
  implementer's `jsa_new.sql` exactly.
- `dbt ls --select jurisdiction_state_aggregate+ --resource-type model`: lists only the model itself.
- Plan check: I read the implementer's `explain_old.txt` and `explain_new.txt`. The per-state seq scan of the bridge
  (old SubPlan 34) is replaced by a CTE computed once and a 54-row CTE Scan. The city (`leader_board_stats`) and
  national bridge passes are unchanged.
- Equivalence, re-run on the implementer's sample tables `perf_scratch."3647_old"` and `perf_scratch."3647_new"`
  (3 rows each, state rows AL, DE and WY). Both tables have the same columns and types (18 columns; `last_updated`
  was left out). EXCEPT ALL returns 0 rows in each direction. The column this change touches,
  `nonprofit_leaders_count`, is non-zero (AL 136,646, DE 41,058, WY 31,008), so the comparison actually exercises
  it. Those values also match the live `gold.jurisdiction_state_aggregate` state rows built 2026-12-14 21:48.
- No Python changed, so `ruff` and `pytest` don't apply.

Not verified:

- No full build of the model on the new SQL has run. The "79+ min down to a few minutes" figure is extrapolated
  from the plan and the 3-state sample, and the new sample (6 min 37 s) was slower than the old 3-state sample
  (4 min 59 s), with load around 30. Record the first full-build time on #3647 or #3642 after merge.
- When I reviewed, another session was running `dbt build --select jurisdiction_state_aggregate` from the main
  checkout (old SQL, pid 1781498). Its time is the old-code baseline, not this PR's.

Housekeeping outside the PR (no effect on the verdict): the two scratch tables in `perf_scratch` and the detached
worktree `/home/developer/projects/on-3647-old` are still there for the owner to clear, as the implementer
reported.

## Verdict

**approve.** Nothing needs to change first. Merge once Backend Tests (Python) is green on the head commit.
