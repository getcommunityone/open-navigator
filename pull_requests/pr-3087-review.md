---
pr: 3087
branch: feat/3076-load-pass2-readings
title: "feat(data): load the checked Claude meeting reads into the warehouse (#3076)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (agent /pr-review, re-review after fixes), findings verified against the code and the local warehouse (read-only)
head_sha: aedd6b27b
verdict: approve-with-nits
---

# PR Review: feat(data): load the checked Claude meeting reads into the warehouse (#3076)

## Summary
This is a re-review after fix commit `aedd6b27b`. The PR adds a `python -m llm.claude.load_pass2` loader, which writes
the Pass 2 reports and their numbered turns into two bronze tables. It also adds two staging views and four marts
(`meeting_reading`, `meeting_reading_vote`, `meeting_reading_side` and `topic_place_reading`) with enforced contracts,
primary keys and foreign keys, plus public views, ODCS contracts and a docs page.

Both blocking findings from the first review are fixed, and I checked each on the local warehouse:
- **B1 (flagged sides):** none of the 7 latest-passed sides that Pass 2 marked `flagged` is in
  `public.meeting_reading_side` now (0 of 7). The new singular test returns 0 rows.
- **B2 (DSN guard):** the loader resolves its URL through `core_lib.db.target_url`, and `tests/test_no_hardcoded_dsn.py`
  passes.

S1, S2, N1 and N4 are fixed as well. What is left is non-blocking: the PR body still shows the counts from before the
fix, the docs page doesn't describe the three new rules, and there are small nits. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 21 (+2,313 / -0 against main). Leaving out the 5 generated ODCS/ODPS files and this review, that is
  15 files and about +1,437.
- Areas touched: packages (llm, hosting), dbt_project, web_docs
- Commits:
  - 0d3a2721c feat(data): load the checked Claude meeting reads into bronze and build meeting_reading marts (#3076)
  - c5c7fae4c Merge branch 'main' into feat/3076-load-pass2-readings
  - 2b1bb330b docs(pr-3087): auto-write rubric review [skip review] (CI bot)
  - 08387a941 docs(pr-3087): review of the meeting reading load, request changes (#3076)
  - aedd6b27b fix(data): drop Pass 2 flagged sides, use the dev target resolver, limit topic reads to asked topics (#3076)
- Range reviewed: `b6ca5ce82..aedd6b27b` (fix commit read line by line)

## CI Status
Status on `aedd6b27b` when this review was written:

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| Backend Tests (Python) | pending. Locally, the guard that failed before (`tests/test_no_hardcoded_dsn.py`) now passes, and the implementer reports `pytest tests/` at 2,376 passed, 0 failed |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze | actions pass; python and JS pending |

Merge only once Backend Tests is green on the head commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The DSN f-string is gone, and the loader reads `OPEN_NAVIGATOR_DATABASE_URL` or
  `NEON_DATABASE_URL_DEV` through the resolver. Locally, both point at `localhost:5433/open_navigator` (checked with
  `dsn_host`, so no credentials were printed).
- **Fabricated data:** clean. No `api/` or `web_app/` change. Every count comes from the loaded reports.
- **Personal data / privacy:** clean now.
  - Sides Pass 2 marked `flagged` (2 `possible_minor`, 4 `individual_case`, plus the one the turn check already caught)
    are all out of `public.meeting_reading_side`: 0 of the 7 are served.
  - The singular test `assert_meeting_reading_side_excludes_flagged`, run as SQL on the warehouse, returns 0 rows.
  - Of the 102 public rows, 26 have a `speaker_display`, and all 26 have the "First L." shape. The other 76 are null.
  - No roster name is shown (`speaker_roster_confirmed` is false on every row). The public view has no `quote` column.
  - Bronze keeps names whole, which is allowed (owner, #2313).
- **Destructive or bulky data changes:** clean. The bronze tables are created by the loader, as bronze loaders do.
  Nothing is deleted.

## Strengths
- **B1 fix:** it checks two things, Pass 2's own `flagged` key and the turn-id match. It also comes with a dbt test
  that would have returned the six leaked rows before the fix.
- **B2 fix:** the loader now uses the repo's writer resolver, which never falls back to `DATABASE_URL` or prod, and
  `--database-url` still works as the explicit override.
- **S1 fix:** `topic_place_reading` went from 67 topics to 6 (106 rows), all Tier 1 topics with sides. The 68 of 85
  `all` rows with zero sides are real measured zeros. Pass 2 asks every Tier 1 sub-question in every read
  (`tier1_subquestions()` feeds `build_system`), so "read, and nobody took a side" is true for those rows.
- **ODCS contracts:** `python -m models.odcs --check` on the worktree reports 163 contracts current and valid.
- **Unchanged from the first review:** contracts are enforced with PKs and FKs, JSON extraction stays in dbt, the
  marts are classified NON_SERVING for Neon and Lakebase, and `topic_transcript_link` is untouched.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)

**S1. The PR body's counts are from before the fix, and Done-when's "Alabama counties covered" is still missing.**
The body says 108 sides, 770 `topic_place_reading` rows, Traffic safety 15, Short-term rentals 12 and Homelessness 10.

What the local warehouse shows now:
- 102 sides and 106 `topic_place_reading` rows, across 6 topics;
- sides by topic: Data centers 65, Traffic safety 11, Short-term rentals 11, Homelessness and shelters 9, Local
  taxation 3, Jobs and workforce 3;
- all 17 places are in Alabama: 6 county governments (Baldwin, Chilton, Coffee, Jackson, Jefferson and Montgomery) and
  11 cities (Anniston, Athens, Auburn, Birmingham, Calera, Cullman, Decatur, Fairhope, Hoover, Jackson and Montgomery).

Fix: update the PR body's run section with these numbers. Done-when asks for the counts in the PR. If you want a
county count, note that the cities have no `county_name` (they are placed in a county by point-in-polygon).

### 🔵 Nits / suggestions (Minor)

**N1. `web_docs/docs/development/meeting-reading-tables.md:44-49` and the `meeting_reading_side.sql` header still
describe the rules before the fix.**
- The docs don't say that a side Pass 2 marked `flagged` is dropped (only the flagged turn is mentioned).
- Neither place says that a heard first name must agree with the roster's first name.
- The docs don't say that `topic_place_reading` covers only the topics with a Pass 2 side.

Fix: add one line for each. AGENTS.md "Docs with the change" asks for this.

**N2. `meeting_reading_side.sql:111-115`: a title plus surname can never give a roster name now.**
- For a heard "Commissioner Billingsley", the first-name check compares "commissioner" with the roster's first name.
  That fails, so the roster path is skipped and `first_last` is null for a title, which leaves `speaker_display`
  null.
- This is safe and conservative, and the roster path fires on 0 rows today. Still, it rules out the most common way
  an official is heard.
- Fix, when the roster path matters: skip the first-name check when the first token is in the title list.

**N3. `load_pass2.py:224`: `ruff format --check` fails.** The `--database-url` `add_argument` line is too long. CI
doesn't run ruff, so this is cosmetic. Fix: run `ruff format` on the file.

**N4. Carried over:**
- "DC Boakle" is served as "Dc B." (an `initcap` case).
- The PR body has escaped backticks.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `feat/3076-load-pass2-readings`; `Closes #3076`; the issue has all four parts; the naming changes are a dated comment |
| Conventional Commits | Pass | `feat(data)`, `fix(data)` and `docs(pr-3087)`, each with the co-author trailer |
| No fabricated data | Pass | Real counts only; the zero-side rows are measured |
| New Python in `packages/` | Pass | `python -m llm.claude.load_pass2`, with an argparse `main()` |
| dbt for transformations | Pass | JSON extraction is in staging; Python only loads |
| Naming | Pass | `state_code` and `state` on every mart; no `dim_`/`fact_` |
| Keys | Pass | Enforced PKs and FKs on all four public marts |
| Calendar years | n/a | No year columns |
| Scope label / match evidence | n/a | No UI |
| Docs | Pass (N1) | The page exists and its `--profiles-dir` command is fixed; three of the new rules aren't described yet |
| Telemetry and logging | Pass | loguru in the loader |
| Tests | Pass | The privacy filter now has a singular dbt test; the loader has offline tests |
| Shared libraries | Pass | llm tests and the repo DSN guard pass locally; Backend Tests is pending in CI |
| Privacy (AGENTS.md) | Pass | No flagged side is served; names shown are "First L." only; the quote stays in gold |

## Test Coverage
- What is tested:
  - `test_load_pass2.py` covers the loader offline.
  - The dbt schema tests cover keys and accepted values.
  - The new `assert_meeting_reading_side_excludes_flagged` covers the privacy filter.
- Not tested: the upsert SQL against a database (it is idempotent by its keys, and the implementer reran it).
- Run locally by this review:
  - `pytest tests/test_no_hardcoded_dsn.py packages/llm/src/llm/claude/tests/test_load_pass2.py`: 5 passed.
  - `ruff check` on the loader and its test: clean. `ruff format --check`: one line (N3).
  - `python -m models.odcs --check --dbt-dir <worktree>/dbt_project`: 163 contracts current and valid.
  - Read-only SQL on localhost:5433:
    - mart counts: 60 / 102 / 465 / 106;
    - 0 of the 7 flagged sides served, 0 of the 6 named rows;
    - the singular test's SQL returns 0 rows;
    - the "First L." shape, the absent quote column, and the topic and place spread.
  - No dbt run by this review. The implementer reports `dbt build` PASS=25 on the affected models.

## Verdict
**approve-with-nits.** Nothing blocks the merge once Backend Tests is green on `aedd6b27b`. Before merging, update the
PR body's counts (S1). N1 is a one-paragraph docs edit, and it is worth doing in this PR. N2 to N4 can wait.
