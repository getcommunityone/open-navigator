---
pr: 1735
branch: feat/1675-speaker-card
title: "feat(stories): speaker quotes show the role and the position as labelled chips, on one card"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: feat(stories): speaker quotes show the role and the position as labelled chips, on one card

## Summary

The PR builds the speaker card of #1675: one component draws a quoted speaker on the story's quote lists, the home
map's hover card and the video player, with a role chip and a position chip, and "Who spoke up" gets two labelled
groups, the public and officials. The reviewer found nothing blocking and one thing that mattered: the role helper
matched any word inside the served role, so a resident whose role mentions an office would have been drawn as an
official. That is fixed on the branch with tests written first. One line of the issue waits on the owner, so the PR
says `Refs #1675`.

## Scope of Change

- Files changed: 14 (+465 / -125) when the PR opened, 15 (+534 / -182) with the design page update and the review
  fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits:
  - 512c50e8 feat(stories): speaker quotes show the role and the position as labelled chips, on one card
  - 278039a3 docs(web_docs): the design page marks the speaker card and the quote start times built
  - 44004075 fix(stories): a role is read from the whole served value, never from a word inside it
- Range reviewed by the subagent: merge base with `main`..278039a3. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 146 files and 1,287 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files: no errors, and the three warnings `QuoteCard.tsx` has on main. In a browser, by hand:

- Against the live API, 1440 x 900: five quote cards on "Who spoke up", each with a role chip (Resident on four,
  Advocacy group on one) and a position chip (Spoke for on two, Spoke against on two, Asked a question on one); the
  groups read "The public" and "Officials"; no script error.
- Against the local API, 390 x 844 touch window: the cards are full width, the chips sit on one row, the watch button
  is 145 x 44px, nothing is wider than the window.
- The player shows the same card beside the recording. The home map's hover card for Montana shows a dashed "Role not
  on record" chip and no position chip, because that passage has no stance on record.
- `e2e/map-taps.check.mjs`, which reads the hover card: 20 ok and 8 FAIL on this branch and the identical 20 and 8 on
  main (#1722).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The chips print the served role and the served stance; the officials group
  prints the counts the screen already showed and one fixed sentence. No count is computed here, and no sentence can
  state a zero: the existing line helpers leave an empty side out.
- Personal data, privacy and data ethics: clean after the fix below. A name is printed as served ("First L." for a
  resident); nothing builds, expands or derives one, and the initials avatar is gone. No new field about a private
  person is shown.
- Destructive or bulky data changes: clean.

## Strengths

- One component on three surfaces. The player and the hover card already used `QuoteCard`, so they got the chips with
  no change of their own; the quote lists now use it too.
- No role chip uses a stance colour. Kinds differ by words and by icon and outline.
- The position chip's contrast was computed by the reviewer from the code: 5.47 for and against, 9.11 question, 4.79
  no side. All pass 4.5:1.
- The chips are real text; their icons are hidden from assistive technology.
- Nothing still styles or reads the classes that were removed.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`utils/speakerRole.ts`, a role read from a word inside the served text. Fixed on the branch.** The reviewer ran
   the helper: "Resident, former mayor" came out as an official, "Resident (city staff spouse)" as staff,
   "Developer's neighbor" as the applicant, "Former council member" as an official. The words come from the record,
   but reading one of them is a guess, and it can draw a private person as an official. A kind is now read only when
   the whole served value names it, with a place or body allowed before it ("City resident", "County commissioner",
   "School board member", "Planning staff"). Anything else keeps its own words in the neutral chip. A job title alone
   ("Attorney") is staff only with the government named before it. Eleven cases were added first and seen to fail.

### 🔵 Nits / suggestions (Minor)

1. **`initialsOf` and `recordedRole` had no user left** once the card dropped the initials avatar. Removed with their
   tests. Fixed.
2. **The role chip's colours are fixed stone tones.** The rest of the card's stylesheet is written the same way, and
   the app has no dark theme (no `prefers-color-scheme: dark` rule and no dark mode setting in `web_app`). Left.
3. **`e2e/map-taps.check.mjs` reads `.qcard-where` as the card's place**, and that line now starts with the speaker's
   name. The check only compares it between states, and its results are the same on main and here. Left; the check's
   older failures are #1722.

Found by the coordinator in the browser before the review:

- In the quote lists the card's large opening quote mark sat on top of the first letters: the old list's left bar and
  8px padding still applied to the quote inside the card. The list variant now has room for its mark and no bar.
- Two helper exports had added lint warnings to the component's file; they moved to `quoteCardUtils.ts`.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1675-speaker-card`; `Refs #1675`; a dated comment on the issue records the roles served, the added `other` kind, and the line that waits on the owner; follow-up #1734 |
| Conventional Commits | Yes | `feat(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Privacy | Yes | Names as served; a role is never guessed (finding 1) |
| Scope label matches filter | Yes | Unchanged: the screen's place and counts are the ones it had |
| Docs | Yes | `guides/data-stories.md` (the card's order and the role list) and the design page: rule 2 and rule 3 marked built, "Where it stands" updated |
| Tests | Yes | Unit tests for the role helper (24 cases), the card, and the two groups |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Frontend and docs only |

**Issue #1675 "Done when":** a role chip and a position chip on every speaker quote, before the place and date (met
on the three surfaces); residents and officials differ by label and by icon (met); two labelled groups, and the
officials group says its statements are not on record (met); "Role not on record" for an unknown role, never guessed
(met, finding 1); names stay "First L." (met); one component on all three surfaces (met); a quote under a position
only when its words support it (open: the owner's call, a paid classifier pass or a rule); the design page names the
role list and the card layout (met).

## Test Coverage

Unit: every served role value, missing values, case and spacing, whole values with a place before them, and eleven
phrases that only mention a kind; the card's chips, their order before the place and date, a missing name, no stance
colour on a role chip, the position chip's colour and contrast for each stance; the officials group's sentence. In a
browser by hand: the three surfaces on a desktop and the quote list on a phone-sized touch window. Not covered:
Firefox and WebKit (nothing here handles a pointer or places anything in an svg); the topic stories' quote lists in a
browser (they share the component); a real phone.

## Verdict

approve-with-nits. The Important finding is fixed on the branch. Merge when the required checks are green on the head
commit; #1675 stays open for the owner's decision.
