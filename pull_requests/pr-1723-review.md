---
pr: 1723
branch: fix/1702-phone-deep-link-lands
title: "fix(stories): a link to a story screen opens that screen and keeps its address on a phone"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): a link to a story screen opens that screen and keeps its address on a phone

## Summary

The PR fixes #1702: on a phone a link naming a story screen ended on that screen with its address rewritten to
another, and the last screen could come to rest at the end of the document. Two lines of behaviour change in
`useStoryScreens.ts`, each tied to a cause that was reproduced first. The reviewer traced the first cause through the
code and agrees; nothing else in the landing code depends on what changed. The new e2e check fails on main and passes
here. It runs by hand, like every other e2e check in the repository, and the PR says so.

## Scope of Change

- Files changed: 3 (+134 / -1 before the review fixes), plus this review file
- Areas touched: web_app, web_docs
- Commits:
  - f74db3b1 fix(stories): a link to a story screen opens that screen and keeps its address on a phone
  - a follow-up commit with the review fixes below
- Range reviewed: merge base with `main`..f74db3b1

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 140 files and 1,211 tests pass; `npx tsc --noEmit` and `npx eslint` on the
changed file clean. The new check, by hand against dev servers reading the live API: on unmodified main 18 checked,
8 failed (every failure on a phone profile); on this branch 36 checked, 0 failed, 0 skipped.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No number or text is added to the page.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean. The check only reads pages.

## Strengths

- The first cause is right and the fix sits at the right layer. `useActs(...)` is called before the landing effect;
  its effect re-runs when the number of screens changes and ends with a synchronous `check()` that calls `onActive`;
  `onActive` returns early only on `settling` or `!ready`. Clearing `ready` in the teardown closes exactly that gap.
- Nothing else is disturbed. `ready` is read in two places; the second already saw it false at the start of every
  run. `goTo`, the keys and the focus logic don't read it. The re-landings and the desktop correction loop already
  scroll instantly, and none of them depends on the landing being animated. No other code relies on the page's smooth
  scroll for landing.
- The causes were confirmed one change at a time, and a hypothesis that was wrong (the snap point after the last
  screen) is recorded as ruled out.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The check runs in no CI job, and the first PR body didn't show it failing on main. Fixed in the PR body.** No
   workflow runs any `e2e/*.check.mjs`. The PR now says the check is run by hand and gives both runs: 8 of 18 failed
   on main, 36 of 36 pass here.
2. **No unit test.** The rubric asks for a test that would have failed before. The fault needs real effects, layout
   and scrolling, which the unit tests (static markup) can't give; the e2e check is that test. Accepted, with the
   caveat that it doesn't run automatically. Whether the e2e checks should run in CI is part of #1722.

### 🔵 Nits / suggestions (Minor)

1. **`e2e/story-deep-link.check.mjs`, skips. Fixed on the branch.** A link whose screen is missing was skipped, so a
   run could pass with every state link skipped. A skipped link now fails unless `--allow-skips` is given.
2. **`e2e/story-deep-link.check.mjs`, the "in view" rule. Fixed on the branch.** On a desktop the screens are pinned
   over each other, so their boxes couldn't tell which one was showing. The rule is now "the screen under the middle
   of the window is the one asked for", which holds in both layouts.
3. **A change of place or of layout now jumps to its screen where it used to scroll.** The first landing of each run
   is a reset of position, so this is judged an improvement; readers who ask for reduced motion already had it.
4. **Docs.** The paragraph in `guides/data-stories.md` is accurate. A pointer was added to
   `development/topic-story-screens.md`.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1702-phone-deep-link-lands`; `Closes #1702`; the issue has the four parts and a dated comment with the causes and the one name that changed; follow-up #1722 |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Scope label matches filter | Yes | The fix keeps the address, which carries the place and the screen, in step with the page |
| Docs | Yes | `guides/data-stories.md`, and a pointer in `development/topic-story-screens.md` |
| Tests | Partly | An e2e check that fails before and passes after; run by hand, no unit test (finding 2) |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Frontend and docs only |

## Test Coverage

The e2e check covers six `?screen=` links (national, two states, a middle screen and the last screen) on Pixel 7,
iPhone 13 and a 1440 x 900 desktop: the address, stray writes while loading, and which screen is showing. Not
covered: a real phone (the profiles are device emulation); the topic stories, which share the hook; the "stuck blank"
state an outside review reported, which was not reproduced.

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit.
