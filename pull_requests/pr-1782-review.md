---
pr: 1782
branch: fix/1774-headlines-say-what-there-is
title: "fix(stories): a screen's headline says what there is first, never \"None of the 1 ...\""
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): a screen's headline says what there is first, never "None of the 1 ..."

## Summary

The PR closes #1774. The owner found the Agendas headline "None of the 1 meeting agenda that names a data center in
Alabama is for an upcoming meeting." very hard to read. Four sentences had that form; each now says what there is first,
then what is missing, for one and for many. The reviewer read the four functions against every combination of their
inputs and found nothing blocking. It found one sentence that said more than the record holds ("Its meeting has already
been held", where the record has only the agenda's date), and three small things. All are fixed on the branch.

## Scope of Change

- Files changed: 7 (+146 / -14) when reviewed, 7 (+153 / -14) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges and the bot's review file): 731f3bd7 (the change), then the review's fixes
- Range reviewed by the subagent: `origin/main`..731f3bd7. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | re-runs on the head commit |

Local, on the head commit's code: `npx tsc --noEmit` clean; `npx vitest run src/utils` 93 files and 998 tests pass (the
whole suite, 159 files and 1,394 tests, passed before the review's fixes, which touch `src/utils` only); `npx eslint` on
the changed files clean. No browser was run: the change is in pure functions whose output the screens print as is.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean after the fix to finding 1. Every number is a count the screen already loads.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- No new sentence states a count of 0: each leaves its empty side out, and the tests assert it. Two of the old sentences
  did state one ("and 0 for past ones", "0 are planned or under construction").
- No headline starts with a figure: the place comes first ("In Alabama, ...", "Nationally, ..."), which an existing test
  requires.
- The Sites sentence stays true when the total includes cancelled or no-longer-listed sites: it says the sites "are
  listed" and "none as operating", and the next line lists the rest.
- The readers' sentence is shown only when nobody in the group chose that answer, so the group's total cannot include
  the reader's own answer.
- The docs table matches what the code prints, character for character, before and after.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking): fixed on the branch

1. **"Its meeting has already been held" said more than the record holds.** A past agenda is one whose date has passed
   (`doc_date < current_date` in the route). A cancelled or postponed meeting with a past-dated agenda would have been
   called held. The issue asked for that sentence, so the PR followed the issue; the rule on stating only what the record
   supports wins. **Fixed:** "Its meeting date has passed." and "All are for meetings whose date has passed.", with a
   comment saying why, and the docs say the same.

### 🔵 Nits / suggestions (Minor)

1. **A comment block sat on the wrong function** in `stanceContinuum.ts` (the new function was inserted under another
   function's comment). Fixed.
2. **National cases were missing from the tests** for one agenda, all agendas upcoming and one site. Added.
3. **At a city's scope the lead has two commas** ("In Tuscaloosa, Alabama, 3 data center sites ..."). It parses and is
   how the place is written everywhere else. Left.
4. **"The 1 reader ... so far gave a different answer" cannot be reached today**, because a group is shown only above a
   minimum number of answers. It is still right if that minimum changes. Left.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1774-headlines-say-what-there-is`; `Closes #1774`; a dated comment on the issue records the changed forms |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Finding 1 fixed; no 0 stated |
| Scope label matches filter | Yes | Each sentence names the place in scope, or "Nationally" |
| Docs | Yes | `development/story-captions.md` (a dated decision with the before and after), `data-center-who-spoke-up.md` |
| Tests | Yes | Written first and watched failing; an existing test then caught the first version starting with a figure |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Front end and docs only |

**Issue #1774 "Done when":** no headline or line starts with "None of the" (met); each says what there is first and
reads right for one and for many (met); the Agendas headline for Alabama reads as the issue gave it (changed twice, both
recorded on the issue: the place comes first, and "its meeting date has passed"); no sentence states a 0 (met); tests
cover one and many, a state and the nation (met after the review); the docs show the new forms (met).

## Test Coverage

Unit: every form for one and many, a state and the nation, an empty side, and the three sentences other tests already
held. Not covered: the sentences inside a rendered screen (they are printed as returned); a browser.

## Verdict

approve-with-nits. The one Important finding is fixed on the branch. Merge when the required checks are green on the
head commit.
