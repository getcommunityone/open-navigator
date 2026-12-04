---
pr: 1766
branch: fix/1764-story-topic-strip-phone
title: "fix(stories): on a phone a story's page does not draw the header's row of topic chips"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): on a phone a story's page does not draw the header's row of topic chips

## Summary

The PR closes #1764. On a phone a story no longer shows the site header's row of topic chips above its own bar, which
gives every screen of every story 53px. The reviewer read the header, the story's bar and the routes and found nothing
blocking. It found two things worth fixing. The rule went by the address, so an address with no story behind it lost
the chips and had no bar to choose a topic with. And the docs called the chips a repeat of the story's bar, when they
also carry trending topics that have no story. Both are fixed on the branch: the rule now follows the story's bar
itself, and the docs say what a reader gives up.

## Scope of Change

- Files changed: 6 (+167 / -12) when reviewed, 6 (+213 / -12) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges and the bot's review file): 934eb458 (the change), two docs commits, 5cb50158 (the review's
  fixes)
- Range reviewed by the subagent: `origin/main`..ebb3a67f. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | re-runs on the head commit |

Local, on the head commit: `npx vitest run` 157 files and 1,371 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files clean.

In a browser, by hand, against dev servers reading the live API, on the head commit's code unless said:

| | main (`e56c4872`) | this branch |
|---|---|---|
| Header while a story is on screen, 390 wide | 102px | 49px in Chromium, Firefox and WebKit; the screen starts right under the story's bar |
| `story-header-phone.check.mjs` | the check does not exist | 10 checked, 0 failed in each of three engines |
| `over-time-phone.check.mjs` | 49 checked, 0 failed | 49 checked, 0 failed (Chromium; three engines before the review's fixes) |
| Over time map at 390 x 664, Oregon | 60 to 77px | 93 to 108px (three engines, before the review's fixes) |
| Over time map at 390 x 664, the country | 36 to 56px | 87 to 90px |
| `story-fit.check.mjs`, screens that don't fit | 18 | 13 (before the review's fixes); five more fit and none that fitted fails |
| `story-deep-link.check.mjs` | 36 checked, 0 failed | 36 checked, 0 failed |
| `story-load-steady.check.mjs` (Chromium) | 20 checked, 0 failed | 20 checked, 0 failed |

The review's fixes changed which selector hides the row, not when a story hides it, so the sizes measured before them
stand; the header check, the deep-link check, the steady check and the Over time check were run again after them.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No figure is added to a served path; the numbers in the docs are
  measurements, with their date.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- Hiding the row cannot disturb the header's own code. With the row not drawn its observers see sizes of zero: the
  reveal of the chosen chip compares empty boxes and scrolls nothing, and the arrows' state computes the same value and
  is not set again. When the row comes back past 768px the observer fires and reveals the chosen chip.
- Nothing in the hidden row can be focused or announced.
- Every reader of the header's height reads it live. The story measures it on mount and on a resize of the window, and
  a navigation from the home page into a story changes the header in the same commit, before the story measures. On a
  phone the header's height no longer changes after a story mounts, so chips arriving late cannot leave the story with a
  stale height, which could happen before.
- A reader is not stranded: the story's Close goes to the home page, which has the chips, and both kinds of story have
  the bar with a topic control.
- The check cannot pass on nothing: it requires the chips to be in the page before it calls a height of zero "not
  drawn".

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking): both fixed on the branch

1. **An address with no story behind it lost the chips and had no bar.** The rule matched any `/stories/<id>`. A topic
   story returns early with no bar while its catalog loads, when that fails, and for an unknown id, so on a phone such a
   page had no way to choose a topic but a link back. The story's bar now marks itself (`data-story-bar`) when it
   carries the place and topic controls, and the header's rule is `body:has([data-story-bar]) .site-header .sh-trend`:
   the row is left out exactly while such a bar is in the page. `isStoryPage` and the header's attribute are removed.
   The check opens an address with no story and requires the row to be drawn there.
2. **The docs said the chips repeated the story's bar.** The bar lists the topics that have a story. The chips also
   carry trending topics with no story, drawn with a +, which open a search. The docs now say so, and that a reader
   inside a story on a phone closes it to reach those.

### 🔵 Nits / suggestions (Minor)

1. **The check loaded every page fresh.** It now also goes from the home page into the story by the Start link, with no
   reload, and requires the header to be one row tall and the screen to start under the story's bar. Fixed. A resize
   across 768px is still not exercised; the story measures the header on a window resize.
2. **Two helpers for "is this a story" disagreed** (`isStoryPage` and `isStoryPath` in `headerPlace.ts`). Gone with
   finding 1.
3. **The chips are still fetched on a phone while a story is on screen**, though not drawn. Cheap, and the check relies
   on them being in the page. Left.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1764-story-topic-strip-phone`; `Closes #1764`; a dated comment on #1359 holds the phone-fit counts |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Scope label matches filter | Yes | Unchanged: the story's bar still names the place and the topic in effect, and is now the one control for them on a phone |
| Docs | Yes | `guides/data-stories.md` ("What a story shows of the site's header on a phone"), the design page; corrected in review |
| Tests | Yes | A static-markup test of the bar's mark, written first; a browser check in three engines, run by hand |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Front end and docs only |

**Issue #1764 "Done when":** under 768px a story does not draw the header's row of topic chips, with the header's
first row, the story's bar and the bottom bar unchanged (met); the home page and every page that is not a story keep
the row (met, and an address with no story keeps it too); `story-fit.check.mjs` reports fewer screens that don't fit,
with both counts in the PR (met: 13 against 18); `over-time-phone.check.mjs` prints a taller map on the iPhone 13
profile (met: 93 to 108px against 60 to 77px); `story-deep-link` and `story-load-steady` still pass (met);
`data-stories.md` says what a story shows of the header (met).

A dated line on the issue records one change of name: the issue's contract said the rule would go by the address
(`/stories/:storyId`); it goes by the story's bar being in the page.

## Test Coverage

Unit: the bar's mark with and without the sentence heading. Browser, by hand, three engines: a story on a phone, the
home page and then the story without a reload, the home page, an address with no story, a story on a desktop. Not
covered: a resize across 768px in a browser; the `:has()` rule in a unit test (static markup has no layout); a real
phone.

## Verdict

approve-with-nits. Both Important findings are fixed on the branch. Merge when the required checks are green on the
head commit.
