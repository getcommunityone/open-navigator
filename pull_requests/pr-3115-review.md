---
pr: 3115
branch: feat/3085-meeting-reading-quote-name-filter
title: "feat(data): name filter for served Pass 2 quotes (#3085)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (Claude Opus 5.5, workflow reviewer agent; third review, after fix commit 6a235dccf). I reproduced every finding against the code and the local warehouse, read-only.
head_sha: 6a235dccf071b594d5f851b283a568bdeb2e369a
verdict: request-changes
---

# PR Review: feat(data): name filter for served Pass 2 quotes (#3085)

## Summary
This is the third review. It follows fix commit 6a235dccf, which answered the second review (request-changes on two
surname-like paths and a stale contract).

**What the fix closed:**
- All five named shapes are held back now: "June Park", "Will Hall", "Georgia Lane", "Corin J. Park" and
  "Mary Ann Church". I re-ran them against a fresh compile of this head.
- The ODCS contract is current, and every required CI check is green.
- The official heard-name cut has a fixture.

**What is still open:** the same root cause leaks private full names through the same two branches, by routes the
fix did not cover. The exempt word list (`mr_not_name_words`) holds months, states, directions and fillers. Several of
them are common given names or common surnames (May, June, April, August, Virginia, Georgia, Washington, West, North,
Strong, Small, Will). Two routes follow from that:
- **Every word on the list.** A run where every word is on the list is still treated as proven, so "Virginia
  Washington", "April West", "Will Strong" and "May Small" are served whole.
- **The three-word rule.** It accepts a run when any word before the last is on the list. A middle name from the list
  ("Mary June Park") passes. So does a capitalised filler that opens the sentence ("So Mary Ann Park told me"): that
  word is both taken off the word count and counted as the filler.

Nothing leaks in the 102 sides loaded today. The issue's Done-when line 2 still fails, and this is a check on a served
privacy path, so the verdict is **request-changes**. The fix is small, and I describe it below.

## Scope of Change
- Files changed: 11, plus the regenerated ODCS contract and this review file (+508 / -7 without those two).
- Areas touched:
  - dbt_project: the macro `meeting_reading_name_filter.sql`, `int_meeting_reading_heard_name` and its schema, the
    `meeting_reading_side` mart and schema, the `publish_public_serving` projection, and three singular tests.
  - web_docs: two pages.
- Commits (no merges):
  - 992d2b4a4 feat(data): name filter for served Pass 2 quotes, quote_served and quote_name_filter in meeting_reading_side (#3085)
  - 86123e006 docs(pr-3115): auto-write rubric review [skip review] (CI bot)
  - 5b1f784cf docs(pr-3115): rubric review, request-changes on place-suffix surname leak (#3085)
  - 88c0a8969 fix(meeting-reading): hold back surname-like place runs, name-cut official quotes, unheard fixtures (#3085)
  - d98f12f40 docs(pr-3115): re-review after fixes, request-changes on remaining surname-like paths and stale contract (#3085)
  - 6a235dccf fix(meeting-reading): close surname-like name paths, add official heard-name fixture, regenerate contract (#3085)
  - Merges: 2387f6395 and b480a8245, both merging main into the branch.
- Range reviewed: `c12541558..6a235dccf`. I focused on d98f12f40..6a235dccf and re-checked the macro as a whole.

## CI Status
Checks on `6a235dccf`:

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass (the contract is current again) |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL (actions, js-ts, python) | pass |
| Docker Build Test | skipped (not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean. The fixture strings stay in
  `tests/assert_meeting_reading_name_filter_fixtures.sql`.
- **Personal data:**
  - The diff is clean: the fixture names are invented.
  - The served path still has the latent leak in Blocking 1. It leaks nothing today:
    - All 53 resident quotes are `kept`, and the 49 official quotes are `official`.
    - The capitalised runs in the served resident quotes are places and phrases only.
    - `public.meeting_reading_side` has no raw `quote` column.
- **Destructive or bulky data changes:** clean.

## Strengths
- Taking `mr_surname_like_words()` out of the array of words that count as proof was the right fix for 1a.
- The three-word rule no longer counts initials or titles (new `mr_title_words()`). "Corin J. Park" and "Mr Corin Park"
  are held back.
- Seven new fixtures and the `heard_only=true` fixture for the official heard-name cut pass. The test catches a
  regression: the worktree's earlier compile (the 1a fix, but not yet 1b) returns 2 failing rows, "Mary Ann Church" and
  "Mr Corin Park". That is why the fix report saw 2 rows rather than 7: its "old macro" was already half fixed.
- The contract is regenerated, and `models.odcs --check` passes locally.
- The docs page names the known gaps ("Mr. Pruitt", "the Corin Park family") and links #3116.

## Findings

### 🔴 Blocking (Critical)
1. **Exempt words that are also common given names or surnames still count as proof that a run is not a name. Private
   full names are served whole by two routes.**
   - **Where:** `dbt_project/macros/meeting_reading_name_filter.sql`.
     - The list: `mr_not_name_words()` at `:14-33`. It includes `strong` (`:17`), `small` (`:21`), the months
       `april`, `may`, `june` and `august` (`:23`), `north`, `south`, `east` and `west`, and the states `georgia`,
       `virginia`, `indiana` and `washington` (`:27-29`).
     - Route (a), "every word is a title, filler, day, month, state or place word", at `:140-145`.
     - Route (b), the three-word rule, at `:153-166`. It needs any word before the last to be on the list, and that
       word may be the one already taken off the count as the opening capital of a sentence.
   - **How I verified it:**
     - I compiled `assert_meeting_reading_name_filter_fixtures` from this head with main's dbt, into my own target
       path. On the local warehouse, read-only, all 35 fixtures plus the official case return 0 rows.
     - I then swapped probe strings into the compiled fixtures CTE and ran them in a `begin read only` transaction. No
       names were heard, so only the hold-back decides.
     - `unproven = f` means the quote is served unchanged:

     | Probe | Route | Served unchanged? |
     |---|---|---|
     | `I talked to Virginia Washington about it.` | (a) state + state | yes, leak |
     | `I talked to June Washington about it.` | (a) month + state | yes, leak |
     | `I talked to April West about it.` | (a) month + direction | yes, leak |
     | `I talked to Georgia West yesterday.` | (a) state + direction | yes, leak |
     | `I talked to August North about it.` | (a) month + direction | yes, leak |
     | `I talked to Will Strong about it.` | (a) filler + filler | yes, leak |
     | `I talked to May Small about it.` | (a) month + filler | yes, leak |
     | `I talked to Mary June Park about it.` | (b) the middle name is a month | yes, leak |
     | `I talked to Anna May Hall about it.` | (b) the middle name is a month | yes, leak |
     | `I met Mary West Park there.` | (b) the middle name is a direction | yes, leak |
     | `So Mary Ann Park told me it was fine.` | (b) the opening "So" is taken off the count and also counts as the filler | yes, leak |
     | `Today Corin Lee Park spoke to us.` | (b) the same, with "Today" | yes, leak |
     | `Yes Mary Ann Church called me.` | (b) the same, with "Yes" | yes, leak |
     | `I talked to Mary Washington about it.` | control | held back |
     | `Also Corin Park told me.` | control | held back |
     | `We drove to West Alabama yesterday.` / `North Georgia needs water.` | places that must stay served | served |

     - Washington, West, North, Strong and Small are common US surnames, and Washington is especially common in the
       Alabama places this pipeline covers first. These are realistic resident names, not contrived ones.
   - **Why it blocks:**
     - Done-when line 2 says every capitalised name pair the filter can't prove is an official, a body or a place is
       cut or held back. "Virginia Washington" is none of those. The filter passes it only because both words are on
       a filler list.
     - The docs page (`meeting-reading-tables.md`) now says a first name that is also a month, state or filler word
       "gets no exemption", and that is not true for these routes.
     - This is a privacy gate on a served path (`AGENTS.md`: a private resident is served only as "First L.";
       rubric: private personal data in a served path is 🔴). The second review blocked on "June Park" and
       "Will Hall", which are this same defect.
   - **Fix (one change closes both routes):**
     - Split the words in `mr_not_name_words()` that can also be names into their own list, for example
       `mr_name_like_filler_words()`. The list: the months April, May, June and August; the states Georgia, Virginia,
       Indiana, Florida and Washington; the directions north, south, east and west; and will, strong, small, judge,
       chief, easter, christmas and good.
     - In route (a), a word from that list proves nothing. The run passes only if it also holds a place-suffix word,
       or if it is a direction followed by a state ("West Alabama", "North Georgia").
     - In route (b), a word from that list doesn't count as the filler before the last word. Neither does a word
       already discounted as the opening capital of a sentence. Simplest: drop leading capitalised fillers from the run
       before counting.
     - Add fixtures that must be held back: "Virginia Washington", "April West", "Will Strong", "Mary June Park" and
       "So Mary Ann Park told me". Add fixtures that must be served: "West Alabama" and "North Georgia".
     - Correct the docs sentence so that it matches.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. **A place name that opens a sentence is held back.** "First Baptist Church helped us." is held back: the opening
   capital is taken off the count, which leaves 2 words. The mid-sentence fixture passes. This is the safe direction,
   so it only costs a quote. Once more meetings load, measure it under #3116.
2. **`street` is on the place-suffix list, and it is also a real surname.** "I talked to Corin Street about it" is
   served unchanged. This is rare. Add it to #3116 next to "Mr. Pruitt" and "the Corin Park family".

## Done-when, line by line
| Line | Status |
|---|---|
| Non-official quotes served only after a dbt filter | ✅ The macro runs in the `meeting_reading_side` mart. Public serves only `quote_served` |
| Heard non-official names cut, and every name pair the filter can't prove is cut or held back | ❌ Heard names: ✅. Unproven pairs: Blocking 1, where name-like filler words prove a run by routes (a) and (b) |
| Flagged quotes never served | ✅ `assert_meeting_reading_side_excludes_flagged` returns 0 rows |
| dbt tests: no heard full name served; one case per PR #3080 leak shape | ✅ Both tests exist and pass. The middle-name shape is covered, but its month or direction variant is not (Blocking 1) |
| Counts in the PR | ✅ 102 sides: 53 kept, 49 official, 0 cut, 0 held back. I re-read the counts in gold and public, and re-ran this head's filter over the real quotes read-only: same split, so the new macro holds back nothing real |
| `people-claim-and-privacy.md` names the filter | ✅ |

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/3085-…`; `Closes #3085`; the issue has all four parts; follow-up #3116 is filed |
| Conventional Commits | ✅ | Every non-merge commit uses the format and has the co-author trailer |
| No fabricated data | ✅ | The fixtures stay in the test |
| New Python in `packages/` | n/a | No Python changed |
| dbt for transformations | ✅ | The filter is a macro. Heard names come from an intermediate model |
| Naming | ✅ | No `dim_`/`fact_` names; `state_code` and `state` are both present |
| Keys | ✅ | The contract is enforced. The PK and FKs are unchanged. `quote_name_filter` is not_null with accepted values |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | ⚠️ | Both pages are updated. One sentence overstates the month, state and filler exemption (Blocking 1) |
| Telemetry and logging | n/a | |
| Tests | ⚠️ | The new fixtures pass and catch a regression. The Blocking 1 shapes have no fixture |
| Shared libraries / contracts | ✅ | `PYTHONPATH=packages/datamodels python -m models.odcs --check`: 163 contracts current |

## Test Coverage
Everything I ran was read-only:
- **dbt compile, not dbt run:** I compiled the fixture test, `meeting_reading_side` and the three privacy tests with
  main's dbt, into my own scratch target path. I built no models, and I did not touch `topic_transcript_link`.
- **Fixture test:** all cases on the local warehouse, 0 failing rows. The worktree's earlier compile (old macro, new
  fixtures) returns 2 failing rows, so the test catches a regression.
- **Probe strings:** I ran 27 through the compiled filter. The table in Blocking 1 lists them.
- **This head's mart over the real quotes:** I ran the compiled `meeting_reading_side` select inside a read-only
  transaction. Result: 53 kept, 49 official, all with `quote_served` set. That matches `gold.meeting_reading_side`
  and `public.meeting_reading_side`.
- **Privacy tests:** `assert_meeting_reading_side_no_heard_private_name`,
  `assert_meeting_reading_side_held_back_has_no_quote` and `assert_meeting_reading_side_excludes_flagged` each return 0
  rows.
- **Contracts:** `models.odcs --check` passes.
- **Not run:** ruff, tsc and vitest, because no Python or web_app code changed. CI covers the Docusaurus build, and it
  passes.

## Verdict
**request-changes.** Before merge, close Blocking 1:
- Name-like filler words (months, states, directions, and will, strong, small and similar) must not prove a run on
  their own in route (a), or serve as the filler before the last word in route (b).
- The opening capital of a sentence must not be both taken off the count and counted as the filler.
- Add the five held-back fixtures and the two served controls, and correct the docs sentence.

Everything else is ready: the CI checks are green, the contract is current, and the counts are verified.

## Fixes (after the third review)
The coordinator replaced the pattern rules with an allowlist rule, so the next unimagined name cannot leak:
- **Rule:** a non-official quote is `kept` only if every capitalised word is safe: "I" and its contractions; a sentence
  opener followed by a lower-case word; or a word on the allowlist built in SQL from our data (the state's government
  names, US state names, the meeting's body and place words, a short civic list in `mr_civic_words()`). A run of
  capitalised words needs every word on the allowlist and a proof it is a place or body (a word from
  `mr_run_proof_words()`, a government or state name, `mr_civic_phrases()`, or the meeting's own body text). Otherwise
  `quote_served` is null and `quote_name_filter` is `held_back`. Officials and staff are served as before.
- **Removed:** the not-name word list, the place-suffix and surname-like proofs, the three-word rule and `mr_unproven_run`.
  The heard-name cut stays as optional shortening (`mr_cut_heard_names`) and is never the guard.
- **Blocking 1:** "Virginia Washington", "April West", "Will Strong", "Mary June Park", "So Mary Ann Park" and every other
  shape from the three reviews are fixtures that must be held back; they pass. Plain civic quotes stay kept ("West
  Alabama" now holds back: West is not allowlisted, the safe direction).
- **Counts (local warehouse, 102 sides):** 51 kept, 2 held back, 49 official (was 53/0/49 under the pattern rules).
- **Docs:** `meeting-reading-tables.md` and `people-claim-and-privacy.md` describe the allowlist and its known gaps.
