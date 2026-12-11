---
pr: 3087
branch: feat/3076-load-pass2-readings
title: "feat(data): load the checked Claude meeting reads into the warehouse (#3076)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (agent /pr-review), findings verified against the code and the local warehouse (read-only)
head_sha: 2b1bb330b
verdict: request-changes
---

# PR Review: feat(data): load the checked Claude meeting reads into the warehouse (#3076)

## Summary
The PR adds a `python -m llm.claude.load_pass2` loader that puts the Pass 2 reports and their numbered transcript turns
into two bronze tables. It also adds two staging views and four marts (`meeting_reading`, `meeting_reading_vote`,
`meeting_reading_side`, `topic_place_reading`) with enforced contracts, primary keys and foreign keys, public views,
ODCS contracts and a docs page. The structure is sound and the counts in the PR match the local warehouse (60 / 108 /
465 / 770, and the Birmingham data-centers row matches). Two things block it. First, the privacy filter in
`meeting_reading_side` misses sides that Pass 2 itself marked `flagged`: 6 such rows are in
`public.meeting_reading_side` today, 2 of them from a possible minor. Second, the loader's DSN f-string fails the
repo's `tests/test_no_hardcoded_dsn.py`, so Backend Tests will go red. Verdict: request-changes.

## Scope of Change
- Files changed: 20 (+2,177 / -0); 14 files, +1,417 excluding the generated ODCS contracts and the review file
- Areas touched: packages (llm, hosting), dbt_project, web_docs
- Commits:
  - 0d3a2721c feat(data): load the checked Claude meeting reads into bronze and build meeting_reading marts (#3076)
  - c5c7fae4c Merge branch 'main' into feat/3076-load-pass2-readings
  - 2b1bb330b docs(pr-3087): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `b6ca5ce82..2b1bb330b`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pending on c5c7fae4c. **Will fail**: the same suite run locally gives 1 failed, 5,444 passed (`tests/test_no_hardcoded_dsn.py`, see B2) |
| API Types (OpenAPI -> TypeScript) | pending |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The CI bot's 🔴 "credential pattern" hit is `load_pass2.py:190`,
  `f"postgresql://{user}:{pw}@{host}:{port}/{db}"`. That is an env-var template, not a credential, so it is a false
  positive as a secret. It still trips the repo's DSN guard test, though (B2).
- **Fabricated data:** clean. No `api/` or `web_app/` change, and every count comes from loaded reports. See S1 for
  zero counts on topics Pass 2 never reads.
- **Personal data / privacy:** **finding (B1).** Pass 2 marked six kept sides `flagged` (2 `possible_minor`, 4
  `individual_case`), and they are served in `public.meeting_reading_side` and counted in `topic_place_reading`. Two
  of those rows show a "First L." name. Bronze keeping names whole is fine (owner, #2313). `speaker_label` is
  `s<slice>:S<n>`, never a name. All 26 non-null public `speaker_display` values match `^\S+ [A-Z]\.$`. The 60 public
  summaries name no residents (spot-checked with a pattern scan).
- **Destructive or bulky data changes:** clean. No `data/cache/` deletion and no large files. The bronze tables are
  created by the loader, which is the usual pattern for bronze loaders.

## Strengths
- Enforced dbt contracts with explicit primary and foreign keys on every mart. Every row carries `state_code`,
  `state`, `video_id`, `video_url` and `loaded_at` (source and freshness, AGENTS.md "Context").
- All JSON extraction is in dbt staging and nothing is computed in Python beyond the turn numbering. That numbering
  reuses Pass 2's own `number_turns`, so a side's `turn_id` joins straight to its turn.
- The quote is kept out of `public` with a projection. The tables are classified `NON_SERVING`, so nothing goes to
  Neon or Lakebase. `dbt ls --select stg_meeting_pass2+ stg_meeting_pass2_turn+` shows only the six new models, so no
  existing model is affected and `topic_transcript_link` is untouched.
- The topic_place_reading header says plainly that its counts are for one load, are not a period, and must not be
  ranked (CLAUDE.md "Trends Are Shares"). It also carries `meets_floor`.
- The docs page is under `web_docs/docs/development/`, and the naming changes are recorded as a dated issue comment
  without rewriting the issue.

## Findings
### 🔴 Blocking (Critical)

**B1. `dbt_project/models/marts/meeting_reading_side.sql:49-56`: Pass 2's own `flagged` sides are served, including
possible minors.** The `kept` CTE drops a side only when its `turn_id` equals a `flags[].turn_id`.
`llm.claude.meeting_pass2.check_sides` (`meeting_pass2.py:301-310`) marks a kept side `flagged` in three cases: when
its turn is flagged, when the turn it was corrected from is flagged, or when **its speaker** is flagged on any turn.
Its docstring says "so nothing downstream serves it". The mart never reads that key.
- Verified on the local warehouse. Seven latest-passed sides carry `flagged`. Only one (`d9C8LcNrfno` T879) is
  dropped. The other six are in `public.meeting_reading_side`:
  - `I2PsxTgk39k` T488 and T506 (`possible_minor`);
  - `9Z82kOV1AJM` T309, `B4Yz2RTVXaI` T224, and `zh_Hs7_SmzA` T98 and T277 (`individual_case`; the `zh_Hs7_SmzA`
    rows show a "First L." name).
- All six are public speakers tagged with a stance, so they are also counted in `topic_place_reading`'s
  `speakers_public_*` and `meetings_public_*`. This breaks AGENTS.md "Minors and students" and the issue's contract
  ("the Pass 2 privacy flags drop flagged turns from served rows").
- Fix: in `kept`, also require `not (s.value ? 'flagged')`. Carry the flag through the `side` CTE, or filter on the
  jsonb in `side`. Keep the turn_id check as a second guard. Then add a singular dbt test that fails if any
  `meeting_reading_side` row comes from a `sides_kept` element that has a `flagged` key. Rebuild only
  `meeting_reading_side` and `topic_place_reading`, and update the counts in the PR body.

**B2. `packages/llm/src/llm/claude/load_pass2.py:181-190`: the DSN f-string fails `tests/test_no_hardcoded_dsn.py`
(#1625), and the writer falls back to `DATABASE_URL` (#1627).**
- Verified locally: `pytest tests/` gives `FAILED tests/test_no_hardcoded_dsn.py::test_no_credentialed_postgres_dsn_outside_tests
  ... packages/llm/src/llm/claude/load_pass2.py:190`. Backend Tests (required) will fail the same way.
- Separately, `database_url()` returns `DATABASE_URL` first. Repo writers resolve their target through
  `core_lib.db.target_url.resolve_target_database_url()`, which uses `OPEN_NAVIGATOR_DATABASE_URL` and then
  `NEON_DATABASE_URL_DEV` and never `DATABASE_URL`. That way a stray env var can't point a write at production. llm
  already depends on core-lib.
- Fix: replace `database_url()` with `resolve_target_database_url()` (dev target). Locally both variables point at
  localhost:5433. Keep `--database-url` as the explicit override and update the docs and `--help` text.

### 🟡 Should fix (Important, non-blocking)

**S1. `dbt_project/models/marts/topic_place_reading.sql:128-138`: rows for 61 topics Pass 2 never reads.** The
`discussed` leg adds a key for every `topic_place_meeting` topic at a read place. Of the 770 rows, 67 distinct topics
appear, but only 6 have any side or vote. Topics like Budget, Backyard chickens and Pickleball get
`meetings_read = 7` and `meetings_with_sides = 0` at Birmingham, which reads as "read seven meetings and found no
sides". Pass 2 asks only its 26 sub-questions, so that zero is unmeasured, not measured (AGENTS.md "Prove every
claim"). Fix: limit keys to topics that have a Pass 2 sub-question. For example, take the topic slug prefixes of the
sub-question registry Pass 2 reads (`llm.typesafe.propositions` / `curated_topics`), or at least the topics present in
`meeting_reading_side` or `meeting_reading_vote`. Otherwise null `meetings_read` for uncovered topics.

**S2. `dbt_project/models/marts/meeting_reading_vote.sql:8` and `_schema_meeting_reading.yml:247-252`:
`motion_by` and `second_by` are documented as "local speaker labels, never names", but they hold heard names.**
Verified: in `public.meeting_reading_vote`, 134 of 465 `motion_by` values and 122 `second_by` values are names or
titles plus names (for example "Commissioner Billingsley", "Councilor Smith", or a bare surname). These are body
members making motions, so they are public-role speech and not a privacy block. Still, the contract and ODCS file
promise the opposite, and the names are not roster-checked. Fix: map them to the turn's speaker label in dbt (or null
them when they aren't a label), or correct the description and contract to say "as heard (label or name of the
member)".

### 🔵 Nits / suggestions (Minor)

**N1. `meeting_reading_side.sql:67-106`: the roster path never fires, and a surname-only match can misattribute.**
`speaker_roster_confirmed` is false on all 108 rows. Current `person_government` coverage for these places is 0 to 1
person, for example 1 for Birmingham. When it does fire, a heard "Bob Jones" matches a sole roster "Mary Jones" and
shows "Mary Jones". Require the heard first name, when there is one, to agree with the roster first name. Also say in
the docs that the roster path is empty today.

**N2. `meeting_reading_side.sql` first_last: an initialism becomes a mixed-case name.** A heard "DC Boakle" is served
as "Dc B.". This is harmless, but `initcap` should be skipped when the first token is all capitals.

**N3. Done-when: "Alabama counties covered".** The PR gives 17 governments and samples, not the count of Alabama
counties. Add the county count, including cities placed by point-in-polygon, or say it isn't computed.

**N4. PR body: the backticks are escaped (`\``).** They show as literal backticks instead of code spans.

**N5. Docs `dbt build` command:** add `--profiles-dir .` and the note that the command runs from `dbt_project/`, as
the other loader pages do.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `feat/3076-load-pass2-readings`; `Closes #3076`; the issue has all four parts; the naming changes are a dated comment |
| Conventional Commits | Pass | `feat(data): ...` with the co-author trailer |
| No fabricated data | Pass (see S1) | Real counts only; S1 is unmeasured zeros, not invented numbers |
| New Python in `packages/` | Pass | `python -m llm.claude.load_pass2`, argparse `main()` |
| dbt for transformations | Pass | JSON extraction in `stg_meeting_pass2*`; Python only loads |
| Naming | Pass | `state_code` and `state` on every mart; no `dim_`/`fact_` |
| Keys | Pass | PKs and FKs enforced via contracts on all four public marts |
| Calendar years | n/a | No year columns |
| Scope label / match evidence | n/a | No UI |
| Docs | Pass | `web_docs/docs/development/meeting-reading-tables.md`, kebab-case, frontmatter |
| Telemetry and logging | Pass | loguru in the loader |
| Tests | Partial | The loader is tested offline; the privacy logic in dbt has no test (B1 asks for one) |
| Shared libraries | Partial | Package tests ran, but the repo-level `tests/` suite (which Backend Tests runs) fails on B2 |
| Privacy (AGENTS.md) | **Fail** | B1: flagged sides, including possible minors, are served |

## Test Coverage
- What is tested: `test_load_pass2.py` covers the file-name stamp, turn numbering and kept names, skipping failed
  reports, and loading one transcript for two runs. The dbt tests cover not_null and unique, accepted values for
  `side` and `speaker_group`, and the unique combinations.
- What is missing: no test of the privacy filter (flagged sides, "First L." shape) and none of the upsert SQL.
- Run locally by this review:
  - `pytest` for `test_load_pass2.py` plus `packages/hosting/tests`: 79 passed, 1 skipped.
  - `pytest tests/` (the repo suite): 5,444 passed, **1 failed** (`test_no_hardcoded_dsn`, B2).
  - `ruff check` on the new files: clean. The 32 errors in `sync_public_to_neon.py` are the same at the base.
  - `dbt ls --select stg_meeting_pass2+ stg_meeting_pass2_turn+`: only the six new models.
  - Read-only SQL on localhost:5433 to verify the row counts, the leaked flagged rows (B1), the topic spread (S1),
    the `motion_by` contents (S2) and the roster coverage (N1).

## Verdict
**request-changes.** Fix B1: drop every side with a `flagged` key and add a dbt test for it. Fix B2: resolve the
target URL through `core_lib.db.target_url` so the DSN guard test passes. Then rebuild only `meeting_reading_side` and
`topic_place_reading` and refresh the PR counts. S1 and S2 should land in the same PR if they are quick. Otherwise
open `action-item` issues for them before merging.

## Fixes (2026-12-10)

- B1 fixed. `meeting_reading_side` now drops a kept side that carries Pass 2's `flagged` key, as well as the turn-id match. New singular test `assert_meeting_reading_side_excludes_flagged` passes. Rebuilt only `meeting_reading_side` and `topic_place_reading`; the 6 named sides (I2PsxTgk39k T488/T506, 9Z82kOV1AJM T309, B4Yz2RTVXaI T224, zh_Hs7_SmzA T98/T277) are no longer in `public.meeting_reading_side`.
- B2 fixed. `load_pass2.database_url()` uses `core_lib.db.target_url.resolve_target_database_url("dev")` (no DSN f-string, no `DATABASE_URL`); `--database-url` stays as the override. `pytest tests/` passes (2,376 passed, 92 skipped); the `llm.claude` tests pass.
- S1 fixed. The `discussed` leg of `topic_place_reading` is limited to topics that have a Pass 2 side, so 67 topics became 6. The remaining `all` rows with no side at a place are measured (the meeting was read and no one took a side).
- S2: the review was right that the descriptions were wrong. I corrected the model comment, schema.yml and the ODCS contract: `motion_by` and `second_by` are the mover and seconder as the model gave them (a speaker label or the name heard; officials acting in their role). I did not map them to labels in dbt, since the names are public-record officials and no private person is named.
- N1 fixed. A roster name is used only when the heard first name agrees with the roster's (when a first name was heard).
- N4 fixed. The docs command is now `cd dbt_project && dbt build --profiles-dir . ...`, and the load line names the dev target.
- N2 (`DC Boakle` shown as `Dc B.`) and N3 (the PR's count is governments, not Alabama counties) not changed in code. N2 is a cosmetic initcap case and is left for a follow-up; N3 is PR text.
