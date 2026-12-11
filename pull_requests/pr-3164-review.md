---
pr: 3164
branch: fix/3162-name-filter-runs
title: "fix(dbt): quote name filter proves a run locally, reads governments only, checks official quotes (#3162)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (adversarial probes run read-only against the local warehouse)
head_sha: 24b8402c58f318c90729cac72e475479b05439ba
verdict: approve-with-nits
---

# PR Review: fix(dbt): quote name filter proves a run locally, reads governments only, checks official quotes (#3162)

## Summary
The PR closes the two should-fix findings from the review of #3115. Dashes, digits, brackets, slashes, `&` and quotes
now end a capitalised run. A proof word now clears only the words left over after the civic words are taken out. The
allowlist reads governments only. Official and staff quotes now run the allowlist too. I ran 52 probe strings
(compiled with `dbt compile --inline` and run read-only on localhost:5433): every probe from #3162 is held back, and
so are names with titles, middle names, middle initials, apostrophes (O'Neal), hyphenated surnames, "Ms./Mrs." plus a
full name, and Alabama place-name pairs ("Florence Madison", "Henry Lee", "Russell Walker"). The first run had one
blocking problem: the Documentation Build failed (MDX). It also had one regression (an invisible space split a full
name into two lone allowlisted words) and one unintended relaxation. I fixed all three on this branch, with fixtures
that fail without the fix. With those fixes the verdict is approve-with-nits.

## Scope of Change
- Files changed: 5 (+254 / -85 at review start), plus the review fixes (macro, fixture test, doc)
- Areas touched: dbt_project, web_docs
- Commits: 24b8402c5 fix(dbt): quote name filter proves a run locally, reads governments only, checks official quotes (#3162); 75fb8694f docs(pr-3164): auto-write rubric review; plus the review commit
- Range reviewed: `3e3565016..24b8402c5`

## CI Status
| Check | Status |
|---|---|
| Documentation Build | failed on 24b8402c5: MDX read `<full name>` in `meeting-reading-tables.md` as a JSX tag. Fixed in the review commit |
| Frontend Build | pass |
| API Types | pass |
| Backend Tests | pending at review time |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The fixture names exist only in the test.
- Personal data: the PR tightens what the served path can show. I found no common pattern that serves a resident's full
  name (probes below). `meeting_reading_side` stays NON_SERVING for Neon and Lakebase.
- Destructive data changes: none. Only `meeting_reading_side` was rebuilt, locally.

## Strengths
- The proof is now local. Before, one proof word anywhere in a run cleared every word in it ("Henry Taylor County
  Commission"). Now the leftover words must be one whole government name, or sit inside the meeting's body text.
- Street-type proof words never clear a leftover word, so "Margaret Street" is held back.
- `is_government` takes the census county divisions (surnames such as Williams, Jones and Davis) off the allowlist.
- Official quotes no longer bypass the filter. The roster and heard-name allowance is per meeting, and rosters are small
  (at most 29 current names per jurisdiction locally), so it lets very little through.
- Before and after counts are in the PR, and the fixture test runs against the real Alabama allowlist.

## Findings
### 🔴 Blocking (Critical)
1. **Documentation Build failed** (`web_docs/docs/development/meeting-reading-tables.md:62`). `("Thank you, <full name>,
   for coming")` is read as an unclosed JSX tag ("Expected a closing tag for `<full>`", CI job 149835706397).
   **Fixed:** changed to `[full name]`.

### 🟡 Should fix (Important, non-blocking): fixed in the review commit
2. **An invisible space between two allowlisted words served a full name** (macro `tokpat`). The new "any other mark
   ends a run" token class `[^[:alpha:][:space:].!?,;:]` matched a no-break space (U+00A0), a narrow no-break space and
   a zero-width space, because Postgres `[:space:]` does not include them. So `My name is Henry<NBSP>Walker` became two
   lone words, Henry and Walker, both Alabama county names, and was served (probe: `unsafe = f`). Before this PR the
   two words formed one run and were held back. No current turn contains these characters (0 of 154,829 in
   `stg_meeting_pass2_turn`), so it is latent. **Fixed:** those characters now act as spaces in the token pattern.
   Fixtures: `no-break space pair`, `zero-width space pair`, `narrow nbsp pair` and `official no-break pair`.
3. **A resident's run of civic words alone passed with no proof word.** `all_name` was meant for official quotes, but
   for a resident it is `bool_and(lw in civic)`, so a run of civic words alone passed unproven. That contradicts the
   doc ("a run of civic words only passes on its proof word"). Probes "Parish Mayor" and "Apple Power" were served. It
   is not a realistic name leak, but it is a silent loosening of the resident rule. **Fixed:** the name-run pass now
   applies only when `name_words` is non-empty (official quotes). Fixtures: `civic run no proof` (held) and
   `official civic run kept`.

All four new resident and official fixtures, five rows in all, fail without the macro change (verified by stashing the
change: `FAIL 5`). After `dbt build --select meeting_reading_side` (24 pass), the local counts are unchanged:
kept 100, held_back 43, official 170, cut 0.

### 🔵 Nits / suggestions (Minor): pre-existing or rare, for #3116
4. **Reversed name with a comma** (both words allowlisted): "Lee, Henry is my name" and "My name is Walker, Russell"
   are served. A comma ends the run, and each word is a county name. This form is rare in speech.
5. **Middle initial "I."**: "Henry I. Pruitt said ..." is served. The token "I" is skipped as the pronoun, and "Pruitt"
   then opens a sentence before a lower-case word. Other initials join the first name's run and are held back. Only 1
   of 95 middle-initial shapes in the local turns uses "I".
6. **A government name that is also a person's name** passes as a whole phrase in `names`, such as "Phil Campbell"
   (an Alabama town), or Ben Hill, Jim Wells or Jeff Davis counties in other states. This is a narrow edge case.
7. **Substring match on the body text**: `position(remainder in place_text)` does not respect word boundaries. It
   needs a strong proof word and every word on the allowlist, so the risk is low. Matching on `\m...\M` would be
   stricter.
8. **The official allowance mixes words**: a resident the transcript never heard, whose first name matches some
   speaker's first name and whose surname matches an official's, passes in an official quote. Rosters are small, so this
   is rare.
9. **False holds that are cheap to tune (#3116)**: "Yeah, I'm in favor as well." and "Listen, you know I support what
   you do." are held back because a discourse word before a comma is neither a sentence opener nor on the list (add
   yeah or listen). "While I can't speak for the entire Council" is held back because the sentence opener rule wants
   a lower-case next word, and "I" is capitalised.

## The 29 official quotes now held back
I read all of them in the private warehouse and do not quote them here. Most name streets, roads, neighbourhoods,
programs or organisations that are not on the allowlist. About six name a person by a title and surname, or by a first
name alone. None of them is a resident's full name that the old rule would have served. But the "Thank you, [full name],
for coming" pattern is real in official quotes, and an official quote has no other guard. Privacy wins over
completeness, so the cost is acceptable. Recovering some of these quotes is tuning work for #3116 (nit 9, plus street
names when a proof word follows).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `fix/3162-name-filter-runs`, `Closes #3162`; the issue has all four parts |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| New Python in `packages/` | n/a | |
| dbt for transformations | yes | all logic in macros and the mart |
| Naming | yes | no new columns |
| Keys | yes | PK `meeting_reading_side_id` and FKs unchanged |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | |
| Docs | yes | `meeting-reading-tables.md` updated (MDX fixed) |
| Telemetry and logging | n/a | |
| Tests | yes | every #3162 probe is a fixture; review fixtures added |
| Shared libraries | n/a | |

## Test Coverage
- `dbt test` on `meeting_reading_side` and the singular tests: 24 pass, before and after the review fixes.
- `assert_meeting_reading_name_filter_fixtures`: passes with 6 new fixtures. 5 of their rows fail on the PR's original
  macro.
- `dbt build --select meeting_reading_side`: 24 pass. Counts are unchanged.
- `dbt ls --select meeting_reading_side+`: `meeting_reading_side`, `topic_place_reading`.
- 52 adversarial probes, read-only, Alabama allowlist. Held back: all six from #3162, plus titles (Pastor,
  Commissioner, Dr., Ms., Mrs.), middle names, initials A and B, O'Neal (straight and curly), hyphenated surnames, "Jr.",
  "St.", newline and tab between the words, all caps, accents, "Florence Madison" and "Henry Lee". Served: the
  documented lone-word gaps ("Mrs. Madison", "O'Neal said"), plus nits 4 to 6. Lower-case names are not a live risk:
  the transcripts are cased (no lower-case "i" pronoun in any of the 313 quotes).

## Verdict
**approve-with-nits.** The blocking docs failure and the two should-fix items are fixed on this branch, with
regression fixtures. Nits 4 to 9 go to #3116.
