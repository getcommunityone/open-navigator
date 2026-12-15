---
pr: 3676
branch: perf/3675-meeting-reading-materialize-ctes
title: "perf(dbt): materialize cut, filtered and state_allow in meeting_reading_side and _turn"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (Claude Code /pr-review; no reviewer subagent available in this run), merged over the github-actions heuristic review
head_sha: 20af388de239b2820bb22342e73853e378e8542e
verdict: approve-with-nits
---

# PR Review: perf(dbt): materialize cut, filtered and state_allow in meeting_reading_side and _turn

## Summary
The PR adds `AS MATERIALIZED` to three CTEs: `cut` and `filtered` in `meeting_reading_side.sql`, and `state_allow` in
the shared `mr_state_allow_ctes()` macro. That macro is also used by `meeting_reading_turn` and two fixture tests. Only
the planner's choices change, so the output stays the same. I re-checked that on the implementer's six-state sample
tables: EXCEPT ALL is 0 rows in both directions for both models, and both fixture tests return 0 failing rows. A
read-only re-run of the new side query also gave a byte-identical md5 over all its rows. The speed-up for
`meeting_reading_side` is real: about 35 to 44 s in my runs against the implementer's 72.5 to 98.9 s for the old SQL.
One code comment overstates how it works (nit below). Required CI is green. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 2 (+8 / -3), plus this review file
- Areas touched: dbt_project
- Commits:
  - 51b8fd6e0 perf(dbt): materialize cut, filtered and state_allow in meeting_reading_side and _turn
  - 20af388de docs(pr-3676): auto-write rubric review [skip review] (CI bot)
- Range reviewed: `2dd02d364..20af388de`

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
| Docker Build Test (Full Stack) | skipping (no Docker files changed; not required) |

GitHub reports the PR as MERGEABLE, with no conflict.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The diff adds only SQL keywords and comments.
- Fabricated data in a served path: clean. No `api/` or `web_app/` change.
- Personal data / privacy: clean. The quote privacy logic (the allowlist, `mr_unsafe_capitals`, the held_back rules,
  the flagged-turn drop) is not changed. On the sample, `quote_served` and `quote_name_filter` match gold row for row
  (0-row EXCEPT on `meeting_reading_side_id, quote_served, quote_name_filter`).
- Destructive or bulky data changes: clean. Nothing is deleted and no large files are committed. The implementer's
  four `perf_scratch."3675_*"` tables (about 19 MB) are still on the server, because the destructive-guard hook
  blocked their DROP. They are outside the diff, and the owner can drop them.

## Strengths
- The change is small and does exactly what the issue's Done-when asks for, with a reason in a comment at each site.
- The equivalence evidence is solid. The old and new CTAS scripts differ only in the three keywords and their
  comments (I checked with diff). Both directions of EXCEPT ALL were run, and the sample includes official,
  kept and held_back rows (53 / 132 / 33).
- `meeting_reading_turn.sql` was left alone, and the reason is given (its `filtered` is one boolean, so materializing
  it would only copy every turn again).
- The PR lists what it did not check (a full-size EXPLAIN ANALYZE or a real `dbt run`).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/marts/meeting_reading_side.sql:194-195`: the comment on `filtered` (repeated in the PR body and
  in #3675) says "Inlined, Postgres ran every name scan twice per row … materialized, each runs once." That counts
  SubPlans in the plan, not what runs. At runtime Postgres short-circuits `AND` and evaluates `CASE` branches lazily.
  In the old inlined form, an official row ran only `unsafe_official` (twice) and a resident row ran only
  `unsafe_resident` (twice): 2 scans per row. The materialized form runs both, once each: still 2 scans per row. I
  measured it with a read-only variant that computes only the relevant scan per row
  (`case when role in ('official','staff') then <official scan> else false end`, and the reverse). It gave the same
  md5 and the same speed as the PR (34.2 / 37.4 s against 34.5 / 43.7 s, alternating). So the scans are not where
  the time goes. The gain comes from `cut`: `quote_cut`, an expensive regexp expression, is no longer inlined into
  every place it is used. Fix: reword the comment (for example "keeps the name scans from re-expanding quote_cut"),
  or drop `filtered`'s materialization if a follow-up timing shows it adds nothing. No behaviour change either way.
- `dbt_project/macros/meeting_reading_name_filter.sql:579-581`: in the full-model plain EXPLAIN, the old plan already
  wrapped the `state_allow` GroupAggregate in a `Materialize` node, for both models (`plan_side_old.txt` line 132,
  `plan_turn_old.txt` line 65). So that plan does not re-run the aggregate per row. The keyword is a guard for the
  per-row nested-loop plan the issue saw on a subset. That is a fair reason, but the comment could say it is a guard
  against a plan flip and not a fix for the current full plan.
- The timing sample (AZ, CT, AR, TN, GA, OK) leaves out AL, which holds 632 of the 1,311 side rows and has the
  largest state allowlist. Equivalence does not depend on that. The "about 2x" figure is a sample result, and the
  first full nightly build of `meeting_reading_side` will confirm it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `perf/3675-…`; body `Closes #3675` / `Refs #3642`; the issue has Problem, Done when, Contract, Read first and a `Story:` line (filed under triage story SCRUM-2091 as SCRUM-2407) |
| Conventional Commits | Yes | `perf(dbt): …` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | Yes | A dbt-only change |
| Naming | Yes | No new names |
| Keys | Yes | No schema.yml change; PK and FKs unchanged; no ODCS regeneration needed |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | No change to behaviour, contract or grain. The `dbt-warehouse-performance.md` update is left to the #3642 lead, as the PR says |
| Telemetry and logging | n/a | |
| Tests | Yes | A perf-only change with identical output. The existing fixture tests cover the shared macro and pass |
| Shared libraries | n/a | Nothing in `packages/` |

## Test Coverage
Run locally for this review, read-only against the warehouse (`localhost:5433`):
- `dbt parse`: passes. `dbt compile` of both models and both fixture tests: the compiled SQL has `as materialized` 3
  times in side (`state_allow`, `cut`, `filtered`), 4 times in turn (`state_allow` plus its existing `cut`,
  `redacted` and `meeting_words`) and once in each fixture test.
- `assert_meeting_reading_name_filter_fixtures` and `assert_meeting_reading_turn_filter_fixtures`, run from the
  compiled SQL in a read-only transaction: 0 failing rows each.
- EXCEPT ALL in both directions on `perf_scratch."3675_side_old/new"` (218 / 218 rows) and
  `perf_scratch."3675_turn_old/new"` (26,278 / 26,278 rows): 0 / 0 for each model. The new side output equals
  `gold.meeting_reading_side` for those states on id, quote_served and quote_name_filter.
- `dbt ls --select meeting_reading_side+ meeting_reading_turn+ --resource-type model`: int_topic_place_reason_speaker,
  meeting_reading_mention, meeting_reading_side_reason, topic_place_reading, topic_place_reason,
  topic_place_reason_person. These are unaffected because the outputs are identical.
- Not run: a full-size `dbt run` or EXPLAIN ANALYZE of either model, as in the PR. No scratch tables were created
  by this review. C: had 49G free.

## Verdict
**approve-with-nits.** Nothing blocks the merge. The nits are comment wording and a note about the sample. Neither
changes the SQL's output or the measured speed-up.
