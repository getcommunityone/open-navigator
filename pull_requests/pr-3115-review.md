---
pr: 3115
branch: feat/3085-meeting-reading-quote-name-filter
title: "feat(data): name filter for served Pass 2 quotes (#3085)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (Claude Opus 5.5, workflow reviewer agent; fourth review, after the allowlist rewrite in e45963b33). Every finding was reproduced against the compiled macro on the local warehouse, read-only.
head_sha: e45963b33b12b2a3618f2ff1a2c02294710d498f
verdict: approve-with-nits
---

# PR Review: feat(data): name filter for served Pass 2 quotes (#3085)

## Summary
This is the fourth review. Commit e45963b33 replaces the pattern rules with an allowlist rule. A resident's quote is
served only when every capitalised word in it is safe:
- the word "I" and its contractions;
- a sentence opener followed by a lower-case word;
- a word on the allowlist, which is built from `jurisdictions`, the US state names, the meeting's body and place words,
  and a civic list.

A run of capitalised words also needs every word on the allowlist and some proof that it is a place or a body.

**What this fixes.** It closes the whole class the third review blocked on. Every earlier probe is held back now,
including "Virginia Washington", "April West", "Will Strong", "Mary June Park" and "So Mary Ann Park". A plain pair of
allowlisted words with no proof, such as "Douglas Jackson", is held back too. Nothing leaks in the 102 loaded sides:
51 are kept, 2 are held back and 49 are official, and none of the 51 kept quotes holds a name. CI is green, and the
contract is current.

**What is left.** I tried hard to get a private full name served. Every leak I found needs every word of the name on
the allowlist, which is the narrow case. Two weaknesses make that narrow case wider than it has to be:
- **Finding 1:** the proof covers the whole run, and dashes, digits, brackets, slashes and quotation marks don't break
  a run. A name followed by a place word is served whole, for example "Margaret Allen - Tuscaloosa County" or
  "Kimberly Jones District 4".
- **Finding 2:** the allowlist reads every `gold.jurisdictions` row, not only the governments. That adds 390 census
  county divisions and other places, and with them names such as Williams, Jones and Davis.

The orchestrator's brief treats the narrow case as minor unless it is common. Both findings are latent, and both fixes
are small. So the verdict is **approve-with-nits**, and I recommend fixing both before merge.

## Scope of Change
- **Files changed:** 11 (+585 / -7), not counting the regenerated ODCS contract and this review file.
- **Areas touched:**
  - dbt_project: the macro `meeting_reading_name_filter.sql`, `int_meeting_reading_heard_name`, the
    `meeting_reading_side` mart and its schema, the `publish_public_serving` projection, and three singular tests.
  - web_docs: `meeting-reading-tables.md` and `people-claim-and-privacy.md`.
- **Commits** (no merges):
  - 992d2b4a4 feat(data): name filter for served Pass 2 quotes, quote_served and quote_name_filter in meeting_reading_side (#3085)
  - 86123e006 docs(pr-3115): auto-write rubric review [skip review] (CI bot)
  - 5b1f784cf docs(pr-3115): rubric review, request-changes on place-suffix surname leak (#3085)
  - 88c0a8969 fix(meeting-reading): hold back surname-like place runs, name-cut official quotes, unheard fixtures (#3085)
  - d98f12f40 docs(pr-3115): re-review after fixes, request-changes on remaining surname-like paths and stale contract (#3085)
  - 6a235dccf fix(meeting-reading): close surname-like name paths, add official heard-name fixture, regenerate contract (#3085)
  - 206c8e858 docs(pr-3115): third review, request-changes on name-like filler words proving a run (#3085)
  - e45963b33 fix(meeting-reading): serve a resident quote only when every capitalised word is on an allowlist (#3085)
- **Range reviewed:** `c393107c3..e45963b33`. I focused on e45963b33 and re-read the macro and the mart in full.

## CI Status
Checks on `e45963b33`:

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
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
  - The public view has no raw `quote` column. It has `quote_served` and `quote_name_filter`.
  - Both `held_back` rows have a null `quote_served`.
  - No kept quote among the 51 holds a name. Findings 1 and 2 are latent paths.
- **Destructive or bulky data changes:** clean.

## Strengths
- Moving to an allowlist is the right design. A name nobody imagined is held back by default, and that ends the
  game of patching one name shape after another, which the last three reviews played.
- The fixture test runs against the real Alabama allowlist, through `mr_state_allow_ctes()` shared with the mart, so a
  change to the list is tested where it matters. All 57 cases pass. I compiled the test from this head and ran it
  read-only: 0 rows.
- Treating a comma, colon or semicolon as the end of a safe sentence opener closes "Pruitt, my house…".
- The heard-name cut stays only as shortening for official quotes, and the docs say it is never the guard.
- The docs list the known gaps of the rule plainly.
- I checked the implementer's claim that transcripts are cased. Turns in every one of the 35 meetings are 97-100%
  cased. The 16 resident quotes with no capital letter are mid-sentence fragments with no proper nouns, not uncased
  captions.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **A full name made only of allowlisted words is served when a place word follows it with no comma between them.**
   - **Where:** `dbt_project/macros/meeting_reading_name_filter.sql`, `mr_unsafe_capitals`.
     - `tokpat` (`:112`) counts only letters and `.!?,;:` as tokens. A dash, an en or em dash, a digit, a bracket, a
       slash, an ampersand or a quotation mark between two capitalised words therefore doesn't break the run.
     - `has_proof` (`:149`, a `bool_or` over the run) proves the whole run when any single word in it is a proof word.
   - **How I verified it:** I compiled the fixture test from this head into my own target path and swapped in probe
     strings. I ran them in a `begin read only` transaction against the real AL allowlist, with the meeting body
     "Tuscaloosa City Council".

     | Probe | Result |
     |---|---|
     | `My name is Margaret Allen - Tuscaloosa County resident and I oppose it.` | served whole |
     | `My name is Margaret Allen — Tuscaloosa County and I oppose it.` | served whole |
     | `My name is Kimberly Jones (District 4) and I oppose it.` | served whole |
     | `My name is Kimberly Jones District 4 and I oppose it.` | served whole |
     | `thank you Henry Taylor County Commission needs to wait` (no punctuation) | served whole |
     | `my name is Douglas Jackson City of Northport resident and I oppose it` | served whole |
     | `Susan Webb / Tuscaloosa City Council should wait.` | served whole |
     | `Douglas Jackson Data Center plans are bad.` | served whole |
     | `I talked to Margaret Street about it.` (Street is a proof word and a surname) | served whole |
     | Control: `I talked to Douglas Jackson about it.` | held back |
     | Control: `My name is Margaret Allen, District 4, and I oppose it.` | held back |

   - **How common:**
     - Every leak needs both words on the allowlist. In Alabama that covers a real share of residents. The common
       given names on it include Susan, Margaret, Kimberly, Douglas, Henry, Lee, Ray, Dale, Vincent and Tyler. The
       common surnames include Williams, Jones, Davis, Taylor, Moore, Jackson, White, Walker, Allen, Hill and
       Washington.
     - The shape is a speaker giving a name and then a district or place. That is the "no punctuation" and "dash"
       leak shapes from PR #3080 that Done-when line 4 names, but with allowlisted names. The fixtures for those
       shapes use names that aren't on the allowlist (Jane Doe, Randall Pruitt).
     - Today 0 of 53 resident quotes hold "my name is" or a separator between capitals. But 19 of 53 have no comma or
       period at all, so the punctuation-less shape is real.
   - **Fix:** two changes, either of which closes most of it.
     - **(a)** Make the other separators end a run. Add `[-–—()/&"“”0-9]+` as a token, or split islands on any
       non-space gap between the words.
     - **(b)** Make the proof local. A run with a proof word passes only if the words that are neither proof words nor
       civic words form, together, one whole entry in `names`, a civic phrase, or text inside `place_text`. "Tuscaloosa
       City Council" leaves "tuscaloosa", which is a government name, so it passes. "Margaret Allen District" leaves
       "margaret allen", which is not, so it is held back. "Margaret Street" leaves "margaret", a single word: decide
       whether a lone given name next to a proof word should count. Holding it back is the safe choice.
     - Add the probes above as fixtures that must be held back, and keep "The Tuscaloosa County Commission should wait"
       and "Traffic on Highway 82…" as quotes that must be served.

2. **The allowlist reads every `gold.jurisdictions` row, not only the governments. The docs and the macro comment say it
   holds "the names of governments in the meeting's state".**
   - **Where:** `mr_state_allow_ctes()` (`:168-180`), in the `us_state` and `state_allow_names` CTEs. Neither filters on
     `is_government`.
   - **How I verified it:**
     - `gold.jurisdictions` has 1,193 AL rows, and only 531 have `is_government = true`.
     - 390 of the rows are census county divisions ("Abbeville CCD", "Addison CCD"…) typed `town`, all with
       `is_government = false`. The rest of the non-government rows appear to be census places.
     - Of the common names on the AL allowlist, these come only from non-government rows: Williams and Jones (the two
       most common surnames in Alabama), Davis, Green, Victoria, Samantha, Catherine, Isabella, Tyler, Ray, Jack,
       Leroy, Theodore and Clarence.
     - That widens Finding 1, and the "every word allowlisted" case behind it. For example, "Susan Williams - Tuscaloosa
       County" is served whole.
   - **Fix:**
     - Restrict `state_allow_names` to `j.is_government` (state names still come from `us_state`).
     - Re-check the cost on the 102 sides. The fixture "place kept" cases should still pass, because Tuscaloosa and the
       county names are governments.
     - If some real municipalities are missing the flag, file that as its own data issue rather than keeping the
       CCDs.

### 🔵 Nits / suggestions (Minor)
1. **The PR's explanation of the null `state_code` cost is wrong.** The implementer's report says one meeting has a null
   `state_code`. In `gold.meeting_reading_side`, 15 meetings (37 sides, 15 of them resident sides) have a null
   `state_code` and a null `jurisdiction_id`, so they get no state allowlist. Both held-back quotes come from those
   meetings. This errs on the safe side, but a third of the sides lose the state allowlist. Correct the PR text, and
   file or link the upstream gap: `meeting_reading` doesn't resolve a jurisdiction for those 15 meetings.
2. **#3116 doesn't yet list the residual risks the docs say it tracks.** Its body is about measuring hold-back rates,
   and its one comment describes the old pattern rule ("Mr. Pruitt", "the Corin Park family"). Add a dated comment
   that lists the allowlist gaps:
   - a lone opener before a lower-case word;
   - a lone allowlisted given name ("Georgia", "Marion");
   - the hold-back cost of places off the list ("First Baptist Church", "West Alabama");
   - the null `state_code` meetings;
   - Findings 1 and 2 above, if they are deferred.
3. **Official quotes still serve a resident's full name when the transcript never heard it as a speaker name.** For
   example: "Thank you, [resident's full name], for coming". This is outside Done-when, which covers non-official
   speakers only, and the docs describe it, so it doesn't block. Running the allowlist over the non-official words of
   an official quote is a natural follow-up to note in #3116.
4. **The "names" path also serves real place names that read as full names**, such as "Phil Campbell", an Alabama
   town, in "I talked to Phil Campbell about it". This is rare and inherent to the rule. Mention it next to "Georgia"
   in the known-gaps list.

## Done-when, line by line
| Line | Status |
|---|---|
| Non-official quotes served only after a dbt filter | ✅ The `mr_unsafe_capitals` allowlist runs in the `meeting_reading_side` mart. Public serves only `quote_served` |
| Heard non-official names cut, and every capitalised name pair the filter can't prove is cut or held back | ✅ with a caveat. Heard names are cut. A pair is held back unless it is proven, and the proof is too loose when a place word follows the pair (Finding 1) or when the allowlist holds non-government names (Finding 2) |
| Flagged quotes never served | ✅ `assert_meeting_reading_side_excludes_flagged` returns 0 rows |
| dbt tests: no heard full name served; one case per PR #3080 leak shape | ✅ Both tests exist and pass, with 57 fixtures. The no-punctuation and dash shapes are covered, but not with allowlisted names (Finding 1) |
| Counts in the PR | ⚠️ The report gives 51 kept, 2 held back, 49 official, which matches gold and public (`count(quote_served)` is 51 / 0 / 49). The PR body still shows the old split (53 / 0 / 0 / 49) and should be updated. The note about null-state meetings is wrong (Nit 1) |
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
| Docs | ⚠️ | Both pages are updated. "Names of governments" overstates what the allowlist reads (Finding 2) |
| Telemetry and logging | n/a | |
| Tests | ✅ | 57 fixtures run against the real allowlist. The Finding 1 shapes have no fixture yet |
| Shared libraries / contracts | ✅ | `PYTHONPATH=packages/datamodels python -m models.odcs --check`: 163 contracts current |

## Test Coverage
Everything I ran was read-only:
- **dbt compile, not dbt run:** I compiled `assert_meeting_reading_name_filter_fixtures` and `meeting_reading_side` with
  main's dbt, into my own scratch target path. I built no models, and I did not touch `topic_transcript_link`.
- **Downstream:** `dbt ls --select meeting_reading_side+ int_meeting_reading_heard_name+` lists `topic_place_reading`.
  It reads only side, group and topic columns, not the quote, so it is unaffected.
- **Fixture test:** 0 failing rows on the local warehouse.
- **Probe strings:** I ran 20 through the compiled filter in a `begin read only` transaction. Finding 1 lists the leaks
  and the controls.
- **Real data:**
  - The counts per `quote_name_filter` and `count(quote_served)` in public match the report.
  - Both held-back rows come from null-state meetings.
  - Casing per meeting is 97-100% of turns cased.
  - The allowlist's makeup by `is_government`: 531 of 1,193 AL rows are governments.
- **Not run:** ruff, tsc and vitest, because no Python or web_app code changed. CI ran the Docusaurus build, and it
  passes.

## Verdict
**approve-with-nits.** The allowlist closes the defect class that blocked the last three reviews, and nothing real
leaks. Every remaining leak needs every word of a name on the allowlist.

Before merge, I recommend the two small fixes. Each is about one SQL change plus fixtures:
- make other separators end a run, and make the proof local (Finding 1);
- build the allowlist from `is_government` rows only (Finding 2).

Also update the PR body's counts. If the fixes are deferred, record them in #3116 with these probes (Nit 2) before
merging.
