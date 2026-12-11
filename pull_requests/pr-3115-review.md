---
pr: 3115
branch: feat/3085-meeting-reading-quote-name-filter
title: "feat(data): name filter for served Pass 2 quotes (#3085)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (Claude Opus 5.5, workflow reviewer agent, re-review after fix commit 88c0a8969); every finding reproduced against the code and the local warehouse (read-only)
head_sha: 88c0a89699bfb7a82337eaebffef414644d56df0
verdict: request-changes
---

# PR Review: feat(data): name filter for served Pass 2 quotes (#3085)

## Summary
This is a re-review after fix commit 88c0a8969, which answered the first review (request-changes, surname-like place
words). The fix is real but only partial:
- **What it fixes:** "Then Corin Park told me" and "I talked to Mary Church" are now held back. Official quotes get
  the heard-name cut. The unheard twins, the Jr/Sr handling and the stray full stops are fixed and tested.
- **Where a name still gets through:** the surname-like words (Park, Hall, Lane, Church…) still prove a place in two
  ways, so a private full name is served whole:
  - a run of three words: a middle name or a middle initial ("Mary Ann Church", "Corin J. Park"), or a title written
    without a full stop ("Mr Corin Park");
  - a run where every word is on an exempt list. The fix added the surname-like words to that list, so a first name
    that is also a month, a state or a filler word plus such a surname passes ("June Park", "Will Hall",
    "Georgia Lane"). The first review named "Georgia Lane" and asked for a fixture for it. None was added.
- **CI:** Backend Tests fails on the head commit. `meeting_reading_side.odcs.yaml` is stale because the fix changed
  the `quote_name_filter` description in schema.yml and the contract was not regenerated. The fix report says the
  contracts are untracked. That is wrong: the file is tracked, and this PR's first commit changed it.

Nothing leaks in today's 102 loaded sides: 49 official, 53 kept, 0 cut, 0 held back. Two blocking findings remain,
so the verdict is **request-changes**.

## Scope of Change
- Files changed: 11, excluding the generated ODCS contract and this review file. Areas touched: dbt_project (the
  macro, `int_meeting_reading_heard_name`, the `meeting_reading_side` mart and schema, the `publish_public_serving`
  projection, three singular tests) and web_docs (two pages).
- Commits:
  - 992d2b4a4 feat(data): name filter for served Pass 2 quotes, quote_served and quote_name_filter in meeting_reading_side (#3085)
  - 2387f6395 Merge branch 'main' … into feat/3085-meeting-reading-quote-name-filter
  - 86123e006 docs(pr-3115): auto-write rubric review [skip review] (CI bot)
  - 5b1f784cf docs(pr-3115): rubric review, request-changes on place-suffix surname leak (#3085)
  - 88c0a8969 fix(meeting-reading): hold back surname-like place runs, name-cut official quotes, unheard fixtures (#3085)
- Range reviewed: `06c7fd319..88c0a8969`. The re-review focus was 5b1f784cf..88c0a8969, and I re-checked the whole
  range.

## CI Status
Run 48714449537 on `88c0a8969`:

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | **fail**: step "Data contracts are current", `meeting_reading_side.odcs.yaml is stale` |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL (actions, js-ts, python) | pass |
| Docker Build Test | skipped (not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean. The fixture strings stay in
  `tests/assert_meeting_reading_name_filter_fixtures.sql`.
- **Personal data:** the diff itself is clean (fixture names are invented). The served path still has the latent
  leak in Blocking 1. It leaks nothing today: the only capitalised runs in the 53 served resident quotes are "City
  Council", "Jackson Hospital", "So I'm" and "Street North". `public.meeting_reading_side` has `quote_served` and
  `quote_name_filter` and no raw `quote` column.
- **Destructive or bulky data changes:** clean. The fix commit's one deleted file is a renamed test.

## Strengths
- The split between `mr_place_suffix_words` and `mr_surname_like_words` is the right shape. The `n2` lookahead now
  uses only the unambiguous list, so "Tess Lane, [address removed]" is cut.
- The sentence-start discount works: "Then Corin Park" (3 tokens, 1 of them only capitalised as a sentence start)
  stays held back.
- Official and staff quotes now go through the heard-name cut (`heard_only=true`, no pattern cuts, no hold-back).
  That closes the chair-calls-a-resident gap.
- The six unheard twins, the Jr/Sr fixture and the stray full stops fixture all pass. The held-back test now also
  checks that the public view has no `quote` column.
- `kept` vs `cut` now compares against `quote_scrubbed`, and the column description says so.

## Findings

### 🔴 Blocking (Critical)
1. **Surname-like last words still prove a place in two ways, so private full names are served whole.**
   - **Where:** `dbt_project/macros/meeting_reading_name_filter.sql`.
     - Path (a), the all-exempt branch, `:132-137`. The fix added `mr_surname_like_words()` to the exempt array at
       `:136`.
     - Path (b), the three-or-more-word rule, `:141-148`.
   - **How I verified it:**
     - I took the compiled fixture test (`target/compiled/.../assert_meeting_reading_name_filter_fixtures.sql`,
       built from this head; it has the new fixtures and the `mr_surname_like_words` array).
     - I swapped in probe strings and ran it on the local warehouse in a read-only transaction. No heard names were
       involved.
     - `unproven = f` means the quote is served unchanged:

     | Probe | Path | Served unchanged? |
     |---|---|---|
     | `I talked to Corin J. Park about it.` | (b) middle initial gives 3 tokens | yes, leak |
     | `I talked to Mary Ann Church about it.` | (b) middle name | yes, leak |
     | `I talked to Mr Corin Park about it.` | (b) title without a full stop | yes, leak |
     | `I talked to June Park about it.` | (a) month + surname-like | yes, leak |
     | `I talked to Will Hall yesterday.` | (a) filler + surname-like | yes, leak |
     | `Georgia Lane spoke before me.` | (a) state + surname-like | yes, leak (named in the first review) |
     | `I talked to Virginia Hall about it.` | (a) state + surname-like | yes, leak |
     | `Then Corin Park told me it was fine.` | control | held back |
     | `I talked to Virginia Pruitt about it.` | control | held back |
     | `Good evening, Dr. Corin Park, I oppose this.` | "Dr." breaks the run at the full stop | held back |

   - **Why it blocks:**
     - Done-when line 2 asks that "every capitalised name pair the filter can't prove is an official, a body or a
       place" is cut or held back.
     - Middle name is one of the PR #3080 leak shapes the issue lists.
     - This is a served-path privacy gate (`AGENTS.md`: a private resident is served only as "First L.").
   - **Fix:**
     - (a) Keep `mr_surname_like_words()` out of the all-exempt array. A run whose words are all exempt and whose last
       word is surname-like should go through the surname-like branch only (proved by "the" or a place the meeting
       named).
     - (b) Don't count middle initials (`[[:upper:]]\.`), title words (Mr/Mrs/Ms/Dr) or words on `mr_not_name_words`
       toward the three-word threshold. A simpler alternative: require the earlier words to include a place-suffix
       word or a known place word, so "First Baptist Church" passes and "Mary Ann Church" doesn't.
     - Add fixtures for "Corin J. Park", "Mary Ann Church", "Mr Corin Park", "June Park" and "Georgia Lane", each
       held back or cut.

2. **Backend Tests is red: the ODCS contract is stale.**
   - **Where:** `dbt_project/contracts/meeting_reading_side.odcs.yaml`. The fix changed the `quote_name_filter`
     description in `dbt_project/models/marts/_schema_meeting_reading.yml:157-160`.
   - **How I verified it:**
     - The CI log shows `ERROR … meeting_reading_side: meeting_reading_side.odcs.yaml is stale … Regenerate with:
       python -m models.odcs --write`.
     - I got the same error locally from the worktree with
       `PYTHONPATH=packages/datamodels python -m models.odcs --check`. `REPO_ROOT` comes from the module path, so
       without that PYTHONPATH it reads the main checkout.
     - `git ls-files` shows the contract is tracked.
   - **Fix:** from `/home/developer/projects/on-3085`, run `PYTHONPATH=packages/datamodels python -m models.odcs
     --write`, then commit the regenerated `meeting_reading_side.odcs.yaml`. Required checks must be green before
     merge.

### 🟡 Should fix (Important, non-blocking)
1. **No test covers the official heard-name cut.**
   - `quote_official_cut` (`meeting_reading_side.sql:147,171`) is new behaviour. The fixture test only calls
     `mr_cut_names` without `heard_only`, and `assert_meeting_reading_side_no_heard_private_name` exempts official
     and staff quotes (`:20`).
   - Add a fixture row that runs `mr_cut_names(..., heard_only=true)` on, for example, "Next up, Jane Doe." and
     expects "Jane D.". The rubric asks for a test that would have failed before the change.

### 🔵 Nits / suggestions (Minor)
1. **The PR body is out of date.** It still names `assert_meeting_reading_side_public_view_no_raw_quote`, which was
   renamed to `assert_meeting_reading_side_held_back_has_no_quote`. It also doesn't mention the official heard-name
   cut. Update it when you push the fix.
2. **A title plus a surname alone is served** ("I talked to Mr. Pruitt"; "Mr Park"). That is not a name pair, so
   Done-when doesn't cover it, and a heard surname is still cut. Worth a line in #3116 next to the lower-case blind
   spot.
3. **"the" also proves a family name as a place** ("I spoke with the Corin Park family" is served). This is rare.
   Consider excluding a run that is followed by "family".

## Done-when, line by line
| Line | Status |
|---|---|
| Non-official quotes served only after a dbt filter | ✅ The macro runs in the `meeting_reading_side` mart; public serves only `quote_served` |
| Heard non-official names cut, and every name pair the filter can't prove is cut or held back | ❌ Heard names: ✅. Unproven pairs: Blocking 1 (surname-like words via the 3-word and all-exempt paths) |
| Flagged quotes never served | ✅ `assert_meeting_reading_side_excludes_flagged` returns 0 rows |
| dbt tests: no heard full name served; one case per PR #3080 leak shape | ⚠️ Both tests exist and pass. The middle-name shape passes only for non-surname-like surnames (Blocking 1) |
| Counts in the PR | ✅ 102 sides: 53 kept, 49 official, 0 cut, 0 held back. I re-read these live in gold and public |
| `people-claim-and-privacy.md` names the filter | ✅ |

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/3085-…`; `Closes #3085`; the issue has all four parts; follow-up #3116 is filed |
| Conventional Commits | ✅ | All commits use the format with the co-author trailer; the merge commit is the default merge message |
| No fabricated data | ✅ | The fixtures stay in the test |
| New Python in `packages/` | n/a | No Python changed |
| dbt for transformations | ✅ | The filter is a macro; heard names come from an intermediate model |
| Naming | ✅ | No `dim_`/`fact_`; `state_code` and `state` are present |
| Keys | ✅ | The contract is enforced; PK and FKs are unchanged; `quote_name_filter` is not_null with accepted values |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | ✅ | `meeting-reading-tables.md` and `people-claim-and-privacy.md` are updated in the PR |
| Telemetry and logging | n/a | |
| Tests | ⚠️ | Blocking 1 shapes and the official cut have no test |
| Shared libraries / contracts | ❌ | `models.odcs --check` fails (Blocking 2) |

## Test Coverage
Everything I ran was read-only. I started no dbt run, because `origin/main` has no dbt changes since the merge base
and the local public views already come from this branch:
- I ran the compiled fixture test (all 27 cases) on the local warehouse: 0 failing rows.
- The compiled `assert_meeting_reading_side_no_heard_private_name`, `assert_meeting_reading_side_held_back_has_no_quote`
  and `assert_meeting_reading_side_excludes_flagged` each return 0 rows against gold.
- I ran 14 probe strings through the compiled filter. They are in the Blocking 1 table.
- Live counts: gold and `public.meeting_reading_side` both have 53 kept and 49 official, all with `quote_served` set.
  The public columns do not include `quote`.
- `PYTHONPATH=packages/datamodels python -m models.odcs --check` failed, which reproduces CI.
- Not run: ruff, tsc and vitest (no Python or web_app changed). `topic_transcript_link` was not touched.

## Verdict
**request-changes.** Before merge:
1. Close the two surname-like paths (Blocking 1) and add the five fixtures.
2. Regenerate and commit `meeting_reading_side.odcs.yaml` so Backend Tests passes (Blocking 2).

Should fix 1 (a test for the official heard-name cut) belongs in the same push.

## Fixes (2026-12-10)

Each finding was checked against the code and all were real.

- **Blocking 1a, surname-like words in the all-exempt array.** Real: `mr_surname_like_words()` was added to the array
  that exempts a run whose every word is a filler, so "June Park" and "Will Hall" passed. Removed it from that array
  (`meeting_reading_name_filter.sql`, `mr_unproven_run`); those runs now go through the surname-like rule.
- **Blocking 1b, three-word rule counted initials, middle names and titles.** Real. The count now skips initials and
  titles (new `mr_title_words()`), and a run only passes when a word before the last is a filler, place or body word
  ("First Baptist Church" stays served; "Corin J. Park", "Mary Ann Church", "Mr Corin Park" are held back).
  Five name fixtures plus two extra (month, state) were added to `assert_meeting_reading_name_filter_fixtures`; the test
  passes with the fix and fails without it.
- **Blocking 2, stale contract.** Real. Regenerated with `PYTHONPATH=packages/datamodels python -m models.odcs --write`;
  `--check` now passes. The contract file is tracked and is committed.
- **Should-fix 1, no test for the official heard-name cut.** Real. Added a `heard_only=true` case to the fixture test
  ('Next up, Jane Doe.' becomes 'Jane D.').
- **Nit, PR body.** Updated the test name and added the official heard-name cut.
- **Nit, "Mr. Pruitt" and "the Corin Park family".** Both real and left as known gaps: they need a title or
  determiner list that a first-name or place exemption cannot tell from a legitimate use. Noted in the docs page and on
  #3116.
