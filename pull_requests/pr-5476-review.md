---
pr: 5476
branch: fix/5465-meeting-summary-correction
title: "fix(dbt): correct two reviewed meeting summaries on event_meeting and test veto contradictions (#5465)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: read-only reviewer subagent (Sonnet), findings verified and fixed by the coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(dbt): correct two reviewed meeting summaries on event_meeting and test veto contradictions (#5465)

## Summary
Two served AI meeting summaries said the opposite of their own decision record (Bellevue, NE: a veto override; Beloit, WI:
a permit denial). The PR adds a seed of summaries a person checked against the transcript, a post-hook that writes the
corrected text onto the append-only `event_meeting` row, two tests and a docs page. The reviewer found nothing blocking.
It showed the veto test could miss plain wordings and could fail a correct summary; both are fixed in `37b50958a` and
proven. Nothing blocks the merge.

## Scope of Change
- Files changed: 7 (+181 / -1, excluding this review file)
- Areas touched: dbt_project (seed, macro, one model's hooks, two tests), web_docs
- Commits:
  - 2daea7fa9 fix(dbt): correct a reviewed meeting summary on event_meeting and test veto contradictions
  - 289f9b82f fix(dbt): correct a second reviewed meeting summary
  - 37b50958a fix(dbt): veto test reads negations and failed overrides; key the seed on recording and reviewed text
- Range reviewed: `origin/main...289f9b82f` by the reviewer; `37b50958a` by the coordinator

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | runs on the head commit |
| Documentation Build (Docusaurus) | runs on the head commit |
| Backend Tests (Python) | runs on the head commit |
| API Types (OpenAPI -> TypeScript) | runs on the head commit |
| PR conventions (linked issue) | pass |
| Trusted author | pass |

The merge waits for all four required checks on the head commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Each corrected summary changes only the wrong words (one clause for Bellevue, one word for
  Beloit), and the seed carries the transcript words that support it. Both quotes were found in the stored transcripts by
  the reviewer and by the coordinator; the Bellevue times (57:53, 67:43) match the captions.
- Personal data: clean. The evidence names one council member, in her role. The Beloit evidence holds only the chair's
  words; the applicant and the business are not named.
- Destructive data changes: none. The post-hook rewrites `meeting_summary` on rows whose current text matches the
  reviewed text by md5; it removes nothing. On the local warehouse it changed two rows; `event_meeting` has 7,824 rows
  before and after.

## Strengths
- The md5 check makes the correction safe to repeat and impossible to apply to anything but the reviewed text. A second
  run matches nothing, and a later re-read of the meeting is never overwritten.
- The correction lands where every reader takes the summary from, so the page, the API and chat agree.
- The evidence is in the row, so the next person can check the correction without the pull request.
- The PR says plainly what the word screens do not cover.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. `dbt_project/tests/assert_veto_summary_matches_decision_5465.sql`: the test missed plain contradictions. "The veto was
   not overridden", "the council did not override" and "overrode Mayor Smith's veto" matched neither side, and "the veto
   was not sustained" read as kept. Reproduced by the reviewer on sample sentences. Fixed in `37b50958a`: the negations
   are read, up to three words may stand before "veto", and "not sustained" counts as overridden.
2. Same file: a decision with outcome "Failed" and headline "Motion to override the mayor's veto" read as overridden, so
   a correct "kept the veto" summary would have failed the build. No current row does this. Fixed in `37b50958a`: a
   failed, denied or defeated outcome on an override motion counts as the veto staying, and in each text "the veto
   stayed" wins over "override".
   Proof for 1 and 2: on 13 sample sentences the test flags the 7 contradictions and none of the 6 consistent ones; on
   the real tables it returns 0 rows, and 1 with Bellevue's old wording put back. dbt: the seed's tests and both new
   tests pass (PASS=26, of which 9 tests).
3. The issue's "Done when" asks that a check cover a summary and a badge that disagree. The tests here cover the veto
   wording and the two reviewed rows; the Beloit kind (approved against denied) has no general test, and the 3,009
   meetings with more than one decision are unscreened. Handled: the new count is posted on #5465, and the wider check
   is #5477, with its own contract and the spending rule. `Closes #5465` stands on that basis.

### 🔵 Nits / suggestions (Minor)
- The seed was keyed on `video_id` alone, so a later re-read that is also wrong could not get its own row. Fixed in
  `37b50958a`: the key is `video_id` with `wrong_summary_md5`, recorded as a dated contract line on #5465.
- The docs said evidence holds the words "and their time"; the Beloit transcript has no times. Fixed.
- The docs' commands now name the main checkout's Python, as neighbouring pages do.
- A corrected row still carries the AI model's name, and nothing on the row says a person changed it. The seed is that
  record, and the docs page now says so. A served flag would need a new column on an append-only table; not done here.
- `test --select event_meeting` gave one warning: 7 rows on an existing relationship test from `stg_job_claim_ai`. This
  change adds and removes no meetings. Whether the warning is older than today was not checked.
- Running `event_meeting` alone on a database where the seed was never loaded would error. The documented order (seed
  first) avoids it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #5465 has the four parts; branch and `Closes #5465` match; new names are dated contract notes on the issue |
| Conventional Commits | yes | co-author trailers present |
| No fabricated data | yes | corrections change only the wrong words and carry their evidence |
| New Python in `packages/` | n/a | no Python |
| dbt for transformations | yes | seed, macro and tests; no SQL logic outside dbt |
| Naming | yes | no dim/fact names |
| Keys | yes | the seed's key is tested (`video_id`, `wrong_summary_md5`); no new table in `public` |
| Calendar years | n/a | |
| Trends are shares | n/a | |
| Privacy | yes | see Scans |
| Docs | yes | `web_docs/docs/development/reviewed-meeting-summary.md` |
| Downstream checked via the DAG | yes | only `meeting_browse` reads the summary, as a title when there is no body name; neither meeting is one of those |

## Test Coverage
- dbt on the local warehouse, through the build guard, named models only: seed PASS, `run --select event_meeting` PASS
  with 0 rows appended, the seed's tests and both new tests PASS after the review fixes.
- Read back from `public.event_meeting`: meeting 79424 starts "The council voted 4-1 to override the mayor's veto of
  ordinance 4222"; meeting 30813 starts "The Beloit City Council denied a conditional use permit".
- The Reels tables from #5472 are still served after the runs (`public` has 280 relations, as before).
- Not checked: search vectors and cached pages for copies of the old wording; the published copy of the warehouse, which
  this change does not touch.

## Verdict
**approve-with-nits.** No blocking finding. The two test defects are fixed and proven. Merge when the four required
checks are green on the head commit. Follow-up: #5477.
