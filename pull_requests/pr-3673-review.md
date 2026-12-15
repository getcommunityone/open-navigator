---
pr: 3673
branch: perf/3671-jurisdiction-websites-name-joins
title: "perf(dbt): int_jurisdiction_websites joins on precomputed names and splits census_cog"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (agent /pr-review, no subagent available), merged with the github-actions automated review
head_sha: db7dd92fa6b94d0eadea12fadce131942245777a
verdict: approve-with-nits
---

# PR Review: perf(dbt): int_jurisdiction_websites joins on precomputed names and splits census_cog

## Summary
The PR rewrites four legs of `int_jurisdiction_websites` so that they produce the same rows faster. The USCM and league
legs now compare the precomputed `jurisdictions_name_normalized.name_norm` instead of running the 6-regex macro per join
pair, and their base CTEs are `AS MATERIALIZED`. `gsa_domain_compact_hint` equi-joins on a new internal `name_compact`
column. `census_cog_rows` replaces an OR join with a UNION ALL of three disjoint equi-joins. I re-checked equivalence
at full size, not only on the implementer's sample: each changed leg gives the same rows before and after (EXCEPT ALL is
0 rows in both directions), and the old legs took about 16.7 min against about 49 s for the new ones. Required CI is
green on the head commit. Verdict: approve-with-nits. Nothing blocks, but one follow-up should be filed as its own
issue.

## Scope of Change
- Files changed: 1 model file (+75 / -40); the earlier bot review file `pull_requests/pr-3673-review.md` is replaced by this one
- Areas touched: dbt_project
- Commits:
  - 5a6aa834a perf(dbt): int_jurisdiction_websites joins on precomputed names and splits census_cog
  - db7dd92fa docs(pr-3673): auto-write rubric review [skip review] (CI bot)
- Range reviewed: `456b031e6..db7dd92fa`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze (actions, js-ts, python) | pass |
| Docker Build Test | skipping (no Docker changes; not required) |

All on head `db7dd92fa`.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The diff contains no keys, passwords or credentialed URLs.
- Fabricated data in a served path: clean. Only dbt SQL changed, with no constants or numbers added.
- Personal data / privacy: clean. The legs join government places to their websites, and no person-level data is touched.
- Destructive or bulky data changes: clean. The diff drops and deletes nothing and commits no data files. The
  implementer's scratch tables `perf_scratch."3671_old"` / `"3671_new"` (68,226 rows each) are still in the warehouse,
  outside git. The owner can drop them (see the PR body). This review created only session `TEMP` tables, and they are
  gone.

## Strengths
- Each rewrite is algebraically the same as the code it replaces, not just "close":
  - `name_norm` is the same macro on the same column (`name` vs `j.name`).
  - `COALESCE(j.is_government, FALSE)` equals the old `COALESCE(j.funcstat IN ('A','B','C'), FALSE)` and is FALSE when nothing matches.
  - The three `census_cog` branches are disjoint by `unit_type_code`, so the UNION ALL keeps the OR's rows exactly, fan-out included.
- `jurisdictions_name_normalized` only adds a column through `n.*`. No `j.*` select leaks `name_compact` into any output
  (checked every `SELECT *`).
- Old and new were compiled from separate target paths. The sample's "new" SQL matches this branch's compiled SQL line for line,
  apart from the NY/PA/TX filter (diffed).
- The PR body is clear. It gives the EXPLAIN cost per node, the timing in both orders to rule out a warm cache, and says
  plainly that full-size timing was not measured.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **The nightly double build lives only in PR and issue text** (`.claude/commands/nightly-crawl.md:281`). Verified:
  `dbt ls --select +meeting_browse` includes `int_jurisdiction_websites`, so the line-244 rebuild already builds it, and
  line 281 builds it again by name with unchanged inputs. Removing it saves a whole model build (now well under a
  minute, before this PR 4 to 9 min) every night. That is real work, and `AGENTS.md` (#3360) says it needs its own
  `action-item` issue under a story, not a "Not in this issue" note. Fix: open the issue (owner decision on dropping
  it from line 281) and link it from this PR.

### 🔵 Nits / suggestions (Minor)
- **The branch is one commit behind `main` on this same file.** #3672 (`2dd02d364`) changed `jurisdiction_match` after
  the merge base, so the PR's sample and EXPLAIN describe the file as it was before #3672. Verified:
  - `git merge-tree` merges cleanly.
  - The merged file compiles (`dbt compile --select int_jurisdiction_websites`).
  - #3672 reads only `j.name_norm` from `jurisdictions_name_normalized`, which this PR doesn't change.

  So the two don't interact. A quick "Update branch" before merge would let CI run on the merged file.
- `AS MATERIALIZED` is the first use in `dbt_project/`. It needs Postgres 12 or later; the local warehouse runs 16.15 and
  this project targets Postgres only, so it's fine. Lakebase/Neon publish copies tables, not this SQL.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass (see 🟡) | Branch `perf/3671-…`; body `Closes #3671`, `Refs #3642`. #3671 has Problem, Done when, Contract, Read first. Filed as Jira SCRUM-2406 under triage story SCRUM-2091 ("Story: none fits yet", with a reason). The nightly follow-up isn't an issue yet. |
| Conventional Commits | Pass | `perf(dbt): …` with the co-author trailer |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | N/A | No Python |
| dbt for transformations | Pass | SQL-only change inside dbt |
| Naming | Pass | No new output columns; `state_code`/`state`, `website_url` unchanged; no dim/fact |
| Keys | N/A | Intermediate model, not in `public`; grain and keys unchanged |
| Calendar years | N/A | |
| Scope label / match evidence | N/A | No UI |
| Docs | Pass | No change to behaviour, contract or grain; the perf doc is the #3642 lead's (`dbt-warehouse-performance.md`) |
| Telemetry and logging | N/A | |
| Tests | Pass | Refactor with identical output; equivalence shown by EXCEPT ALL (sample by implementer, full size by this review). Existing schema tests unchanged. |
| Shared libraries | N/A | No `packages/` change |

## Test Coverage
Run locally for this review:
- `dbt parse` and `dbt compile --select int_jurisdiction_websites`: both pass, on the branch and on the branch merged with
  current `main`.
- `dbt ls --select int_jurisdiction_websites+ --resource-type model`: 220 models, the model itself plus 219 downstream,
  which matches the PR.
- The implementer's scratch tables still exist. Re-running `EXCEPT ALL` on them gives 68,226 rows each, and 0 rows in each direction.
- **Full-size check (beyond the PR):** I ran the old (`origin/main` merge base) and new compiled CTE chains against the
  full `int_jurisdictions` (82,921 rows). For each changed leg I compared every output column except the two
  `CURRENT_TIMESTAMP` ones, with EXCEPT ALL in both directions. The machine was running other dbt jobs at the same time,
  so the timings are rough.

  | Leg | Rows old / new | old−new | new−old | Old time | New time |
  |---|---|---|---|---|---|
  | `census_cog_rows` | 16,036 / 16,036 | 0 | 0 | 7 m 34 s | 3.7 s |
  | `uscm_rows_raw` | 1,431 / 1,431 | 0 | 0 | 2 m 58 s | 4.6 s |
  | `league_rows_raw` | 4,596 / 4,596 | 0 | 0 | 1 m 30 s | 5.8 s |
  | `gsa_rows` | 15,822 / 15,822 | 0 | 0 | 4 m 41 s | 34.7 s |

- **Tie check:** `ROW_NUMBER` order could be plan-dependent when the top candidates tie. At full size, no USCM or
  league partition ties at rank 1 (`area_sq_miles`; `is_government` + `area_sq_miles`). The plan change therefore can't
  change which jurisdiction wins today.
- C: free space was 49G before and after.

Not run: no full `dbt run` of the model, since the PR doesn't need a warehouse rebuild before merge. No ruff or pytest,
because no Python changed.

## Verdict
**approve-with-nits.** Before or right after merge, open the `action-item` issue for the nightly double build
(`nightly-crawl.md:281`) and link it here. Optionally update the branch from `main` so CI runs on the merged file. The
owner still needs to drop the two `perf_scratch."3671_*"` tables.
