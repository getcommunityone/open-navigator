---
pr: 3115
branch: feat/3085-meeting-reading-quote-name-filter
title: "feat(data): name filter for served Pass 2 quotes (#3085)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, workflow reviewer agent), every finding reproduced against the local warehouse
head_sha: 2387f639595ae371815afa187dc32f3b5978fc01
verdict: request-changes
---

# PR Review: feat(data): name filter for served Pass 2 quotes (#3085)

## Summary
The PR adds a dbt name filter to `meeting_reading_side`. It is a SQL port of the `pass2_review` patterns, plus cuts
of the names heard in each meeting and a rule that holds back any quote still holding a capitalised run it can't
explain. It serves `quote_served` and `quote_name_filter` in `public.meeting_reading_side`, and the raw `quote` stays
in gold. The design is sound and well documented. It builds, and all its tests pass locally. On the 102 loaded sides
(35 meetings) it leaks nothing today: 49 official, 53 kept, 0 cut, 0 held back. I read every capitalised run in the
served quotes and none is a person's name.

But the rule that proves a run is a place treats any run ending in a word such as Hall, Park, Lane, Church, Way or
Court as a place. So a private full name with one of those surnames is served whole ("Then Corin Park told me it was
fine" is served unchanged). That fails Done-when line 2 on a privacy gate whose whole purpose is to close name
shapes, so the verdict is **request-changes**. The fix is small.

## Scope of Change
- Files changed: 12 (+451 / -8), plus the bot's auto-review file. Generated: `meeting_reading_side.odcs.yaml` (+24 / -1).
- Areas touched: dbt_project (macro, intermediate model, mart, `publish_public_serving` projection, ODCS contract,
  3 singular tests), web_docs (2 pages).
- Commits:
  - 992d2b4a4 feat(data): name filter for served Pass 2 quotes, quote_served and quote_name_filter in meeting_reading_side (#3085)
  - 2387f6395 Merge branch 'main' into feat/3085-meeting-reading-quote-name-filter
  - 86123e006 docs(pr-3115): auto-write rubric review [skip review] (CI bot)
- Range reviewed: `06c7fd319..2387f6395`

## CI Status
Read at 2026-12-11 04:20 UTC on the run after the bot's review-file push:

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pending |
| API Types (OpenAPI -> TypeScript) | pending |
| PR conventions (linked issue) | pass |
| CodeQL (actions, js-ts, python) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. There are no keys, DSNs or `.env` content in the diff.
- **Fabricated data in a served path:** clean. The fixture strings live only in
  `tests/assert_meeting_reading_name_filter_fixtures.sql` and never reach a model.
- **Personal data:** the diff itself is clean (the fixture names are invented). The served path has the latent leak
  in Blocking 1 and the official-quote gap in Should fix 1. Neither leaks on today's 102 loaded sides: I checked every
  capitalised run in `gold.meeting_reading_side` by hand. The heard names in `int_meeting_reading_heard_name` stay in
  an internal table that is not in the `publish_public_serving` projection, which is fine under the bronze/gold rule
  (#2313).
- **Destructive or bulky data changes:** clean. The PR has no deletions, no raw files, and no warehouse change outside
  dbt.

## Strengths
- Privacy comes first by construction. A quote with an unexplained capitalised run is held back, the side is still
  counted, and the raw quote never reaches `public`.
- The heard-name source is right: `stg_meeting_pass2_turn` on the latest passed transcript. A name heard on any
  non-official turn is treated as private (`bool_or`), which errs toward cutting.
- The pattern text sits in Jinja set-blocks, so the backslashes survive. Escaping of heard and roster names
  (`'\\\1'`) is correct under standard_conforming_strings.
- The implementer tuned the rule on real data: an earlier version held back two clean quotes ("Street North",
  "So I'm"), and this one fixes that. A follow-up to measure the cut and hold-back rate exists (#3116).
- The docs change in the same PR names the filter, where it runs and its tests (`meeting-reading-tables.md`,
  `people-claim-and-privacy.md`).

## Findings

### 🔴 Blocking (Critical)
1. **A full name whose surname is also a place word is served whole.**
   - **Where:** `dbt_project/macros/meeting_reading_name_filter.sql:36-48` (`mr_place_suffix_words`) and `:130-131`.
   - **What's wrong:** a run whose last word is in the place list counts as a place and is never held back. That list
     includes common surnames: `hall`, `park`, `lane`, `church`, `way`, `court`, `place`, `power`, `bank`, `lake`,
     `chapel`, `circle`, `mayor`, `clerk`, `manager`, `staff`. Unless a pattern rule fires first, a private resident
     named Hall, Park, Lane or Church is served with their full name. The same words also block the pattern cut through
     the `n2` negative lookahead at `:78`. A run made only of exempt words is also passed, for example a state name
     plus such a surname ("Georgia Lane").
   - **How I verified it:** I compiled the fixture test with dbt and swapped in probe strings. I ran it read-only on
     the local warehouse with no heard names involved. The first names are swapped here for invented ones; the result
     depends only on the surname word. Results:
     - "Then Corin Park told me it was fine." was served unchanged (`unproven = f`).
     - "Tess Lane, 12 Oak Street, I oppose it." was served as "Tess Lane, [address removed], I oppose it."
     - "I talked to Mary Church about it." and "Then Dana Court told me." were served unchanged.
     - Controls: "Then Corin Hill told me." and "Then Corin Parker told me." were held back as they should be.
   - **Why it blocks:** Done-when line 2 says "every capitalised name pair the filter can't prove is an official, a
     body or a place" is cut or held back. A final word such as "Park" doesn't prove a place. This is a served-path
     privacy gate (`AGENTS.md`: a private resident is served only as "First L.").
   - **Fix:** split the list in two.
     - Unambiguous body and place words (county, city, commission, board, department, street, road, avenue, school,
       district, committee, university, hospital, …) can still prove a place.
     - For the words that double as surnames, prove a place only when the run is in the meeting's
       `body_heard`/`place_heard` text, has three or more words, or follows "the" (or is followed by a street number).
       Otherwise hold it back.
     - Keep the `n2` lookahead on the unambiguous list only.
     - Add fixtures for "Then Corin Park told me", "Tess Lane, I oppose it", and a state name plus a suffix surname
       (each `must_be_served = false` or cut).

### 🟡 Should fix (Important, non-blocking)
1. **Official and staff quotes keep every name, including a private resident's.**
   - **Where:** `dbt_project/models/marts/meeting_reading_side.sql:156,170`.
   - **What's wrong:** `is_official_voice` serves `quote_scrubbed`, with contact details removed but no name cut. A
     chair calling the next speaker ("Next up, Jane Doe…") is a common shape, and PR #3017 has just added detection of
     exactly those chair calls. So an official's quote can serve a resident's full name. The issue scoped the filter
     to non-official speakers, so this is not a Done-when miss, but `AGENTS.md` still applies.
   - **How I verified it:** I read the code path. On today's data, the 49 official quotes hold only three capitalised
     runs and all are places, so nothing leaks now.
   - **Fix:** apply the heard-name cuts (`e10`/`e11` with `nonofficial_full_alt`/`nonofficial_sur_alt`) to official
     quotes as well, without the hold-back. If that is out of scope, open an `action-item` issue and link it from the
     PR.
2. **Most of the PR #3080 leak-shape fixtures only test the heard-name path.**
   - **Where:** `dbt_project/tests/assert_meeting_reading_name_filter_fixtures.sql:11-21`.
   - **What's wrong:** the no-punctuation, dash, middle-name, title and possessive fixtures all use "Jane Doe", which
     is in `full_alt`, so the heard-name cut catches them before any pattern rule runs. PR #3080's shapes (#3082) were
     about names the pattern scrub has to catch without a heard name.
   - **How I verified it:** I probed the unheard variants. Today they behave: no punctuation, dash, middle name and
     the "I'm …" intro are cut; title and possessive are held back. But no test guards them.
   - **Fix:** add an unheard twin for each shape (a name not in `full_alt`/`sur_alt`).

### 🔵 Nits / suggestions (Minor)
1. **A middle initial leaves stray full stops.**
   - **Where:** `meeting_reading_name_filter.sql:110` (the cleanup regex).
   - "My name is Corin J. Pruitt." comes out as "My name is Corin P..." with three dots. The cleanup only collapses
     one doubled full stop.
2. **A name suffix becomes the initial.**
   - "Corin Pruitt Jr. lives next door." comes out as "Corin J. lives next door". The surname is removed, but the
     shown initial comes from "Jr". Exclude Jr/Sr/II/III as the last token in `n2`.
3. **The hold-back can't see names typed in lower case.**
   - 16 of the 53 public quotes have no capital letter. They are fragments that start mid-sentence, and their
     transcripts are properly cased, so this is low risk. But an unheard lower-case name ("i talked to corin pruitt")
     is served. The PR text says so already. Worth a line in #3116.
4. **`cut` also covers a quote that only lost contact details.**
   - **Where:** `meeting_reading_side.sql:175-178`.
   - `quote_cut = quote` is compared against the raw quote, so a quote with only a phone number scrubbed is labelled
     `cut`. Either compare against `quote_scrubbed` or say "names or contact details" in the column description.
5. **One test's name promises more than it checks.**
   - **Where:** `tests/assert_meeting_reading_side_public_view_no_raw_quote.sql:8-9`.
   - The test checks gold's `held_back` ⇔ null consistency, which the CASE guarantees by construction. It never looks
     at `public`. Rename it, or add a check that `information_schema.columns` for `public.meeting_reading_side` has no
     `quote` column.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/3085-…`; body says `Closes #3085`; the issue has all four parts; follow-up #3116 is filed |
| Conventional Commits | ✅ | `feat(data): …` with the co-author trailer; the merge commit is the default merge message |
| No fabricated data | ✅ | Fixtures stay in the test |
| New Python in `packages/` | n/a | No Python changed |
| dbt for transformations | ✅ | The filter is a dbt macro, and heard names come from an intermediate model, not Python |
| Naming | ✅ | No `dim_`/`fact_`; `state_code` and `state` already in the mart |
| Keys | ✅ | Mart contract enforced; PK and FKs unchanged; new `quote_name_filter` not_null with accepted_values; intermediate model unique/not_null on `video_id` |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | ✅ | Two governed pages updated in the same PR |
| Telemetry and logging | n/a | |
| Tests | ⚠️ | Tests added, but the place-suffix leak (Blocking 1) and the unheard shapes (Should fix 2) are not covered |
| Shared libraries | ✅ | `pytest packages/datamodels -k "odcs or contract"` was run by the implementer (33 passed); Backend Tests in CI is pending |

## Test Coverage
I ran these locally against the local warehouse (localhost:5433), using main's dbt by absolute path:
- `dbt test --select assert_meeting_reading_name_filter_fixtures assert_meeting_reading_side_no_heard_private_name
  assert_meeting_reading_side_public_view_no_raw_quote assert_meeting_reading_side_excludes_flagged
  int_meeting_reading_heard_name`: PASS=20, ERROR=0.
  - The project's on-run-end hook republished the local `public` views from this branch. `origin/main` had not moved
    past the merge base, so the views are the same ones the implementer published.
  - `topic_transcript_link` was not built or selected.
- `dbt ls --select meeting_reading_side+ int_meeting_reading_heard_name+`: the only downstream models are
  `meeting_reading_side` and `topic_place_reading`.
- I ran read-only probes of the compiled macro on 28 invented strings (Blocking 1, Should fix 2, Nits 1-3).
- I ran read-only counts on `gold`/`public.meeting_reading_side`: 49 official, 53 kept, 0 cut, 0 held back. Every
  capitalised run in the served quotes is a place or body name.
- Not run: ruff, tsc and vitest, because no Python or web_app code changed.

## Verdict
**request-changes.** Fix Blocking 1 first: stop treating a run that ends in a surname-like word (Hall, Park, Lane,
Church, Way, Court…) as a proven place, and add fixtures for those cases. Should fix 1 (official quotes keep residents'
names) and 2 (unheard twins for the PR #3080 shapes) can land in this PR or as linked `action-item` issues. The nits
are optional. Merge once Backend Tests and API Types are green.

## Fixes (2026-12-10)

Verified each finding against the code and the local warehouse; all were real and are fixed.

- **Blocking, surname-like place words.** `mr_place_suffix_words` is split: `mr_surname_like_words` (lake, power, bank, chapel, court, circle, place, park, hall, way, lane, church, mayor, manager, staff, clerk) leaves the place list. A run ending in one proves a place only when the meeting named it (body_heard/place_heard), it has 3 or more words (a capital that only starts a sentence is not counted, so "Then Corin Park" stays held), or it follows "the". The n2 lookahead now uses only the unambiguous list, so the pattern cut also reaches "Tess Lane, [address removed]". Fixtures added for Corin Park, Mary Church, Tess Lane, "the Central Park", "First Baptist Church". Today's 102 sides are unchanged (53 kept, 49 official, 0 held back, 0 cut).
- **Should-fix, official quotes.** `mr_cut_names` takes `heard_only`; official and staff quotes now get the heard non-official name cut (no pattern cuts, no hold-back) in `quote_official_cut`.
- **Should-fix, unheard twins.** Added unheard fixtures for no punctuation, dash, middle name, title, possessive and middle initial. The unheard possessive and title shapes are held back (safe), the rest are cut.
- **Nit, stray dots.** The cleanup regex now collapses any run of dots after an initial; the lower-case intro rule (e5) only fires on a lower-case first name, which also removed a double cut ("Corin a."). Fixture added.
- **Nit, Jr/Sr.** n2 no longer takes Jr/Sr/II/III/IV as the last name and swallows the suffix after a name; fixture added.
- **Nit, cut vs scrub.** `quote_name_filter` compares against `quote_scrubbed`, so a quote that only lost contact details is `kept`; the schema description says so.
- **Nit, tautological test.** Renamed to `assert_meeting_reading_side_held_back_has_no_quote`; it now also fails if `public.meeting_reading_side` has a `quote` column. Doc updated.
- **Not changed.** The lower-case hold-back blind spot (16 of 53 quotes have no capital) is noted in `meeting-reading-tables.md`; carry it in #3116.
- **Checks.** dbt: `meeting_reading_side` rebuilt, 24 tests pass (fixtures, held-back, heard-name, schema). `python -m models.odcs --write` ran; contracts are untracked so nothing to commit.
