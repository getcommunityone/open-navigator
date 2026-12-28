---
pr: 5478
branch: feat/5474-home-town-first
title: "feat(home): the town card comes first on a phone and Follow is its first button (#5474)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: read-only reviewer subagent (Sonnet), findings verified and fixed by the coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: feat(home): the town card comes first on a phone and Follow is its first button (#5474)

## Summary
A small screen change to Home. On a phone (one column, under 900 pixels) the "Your place" card is drawn above the headline
and search, so the ZIP box, or the chosen town with its Follow button, is in the first screen. Inside the card, Follow now
comes before the three links. On a computer the card stays at the head of the left column. No API, table, route or count
changes.

## Scope of Change
- `web_app/src/components/feed/FeedRails.tsx`: `PlaceAndFollows` split into `YourPlace` and `FollowedTopics`; Follow moved
  above the links.
- `web_app/src/pages/HomeV9.tsx`: `YourPlace` drawn once, above the hero on a phone and in the left column otherwise.
- `web_app/src/pages/HomeV9.sectionOrder.test.ts`, `web_app/src/components/feed/FeedRails.test.tsx` (new).
- `web_docs/docs/development/top-navigation-decision.md`: the phone order.

## CI Status
See the PR checks on the head commit. Merge waits for Frontend Build, Documentation Build, Backend Tests and API Types to be
green or skipped.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none in the diff.
- Fabricated data: none. The card shows only the reader's saved town and follows; test names ("Tuscaloosa") stay in tests.
- Personal data: none added. A ZIP is used to find a town, as before, and is not stored by this change.
- Destructive changes: none.

## Strengths
- The card is drawn once, so `id="town"` stays unique and a screen reader does not meet it twice.
- `useMediaQuery` reads the real match on the first render, so a phone never paints the card in the left column first.
- The render tests cover the four states of the card: no town, a town, a town already followed, a town with no id.

## Findings

### Fixed in this PR after review
1. **Docs line was left wrong.** `web_docs/docs/development/top-navigation-decision.md` said a phone shows "headline and
   search, left column, feed". It now gives the new order. (Should-fix, fixed in `3484d647a`.)
2. **The left column's label on a phone.** The `aside` was labelled "Your place and follows" while holding only the followed
   topics on a phone. The label now follows the layout. (Should-fix, fixed in `3484d647a`.)
3. **Two breakpoint queries.** The script asked `(max-width: 899px)` and the styles `(min-width: 900px)`; between 899 and
   900 pixels (zoom, part-pixel widths) both were false. The script now asks the styles' own query and negates it. (Nit,
   fixed in `3484d647a`.)

### Nits (not fixed)
- Crossing 900 pixels (a tablet turned on its side) remounts the card, so a ZIP half typed in "Find your town" is lost.
- On a phone the card's `h2` ("Your place") now comes before the page's `h1`. Not a failure, but not the usual order.
- After a reader presses Follow, the button leaves the top of the card and the town shows under "Places you follow", as
  before this change; the move is now easier to see.
- The Follow button's email note ("you'll get Our Town Weekly…") wraps to four lines beside the button in the 270 pixel
  left column on a computer. It did before this change too; the button is shared, so it is left alone here.
- `HomeV9.sectionOrder.test.ts` reads the source text. It does not render Home at two widths; the order at 390 and 1440
  pixels was checked in a browser instead (below).

## Repo-Rule Compliance
- Issue first: #5474, with the four parts, `Story: CORE-4.2`, and a dated correction of its first Problem text. PR says
  `Closes #5474`; branch `feat/5474-home-town-first`.
- UX, simple first: nothing added; one card moved, one button moved. No new control, colour or count.
- The home numbers card rule does not apply: this page has no map and no numbers card (owner's decision of 25 December,
  #5385).
- Neutrality, privacy, content safety: no text about legislation, candidates or religion; no third-party content added.
- Docs with the change: `top-navigation-decision.md` updated in this PR.

## Test Coverage
- `npx vitest run src/components/feed/FeedRails.test.tsx src/pages/HomeV9.sectionOrder.test.ts`: 2 files, 16 tests passed
  (after the review fixes). With the three keep-list tests, before the fixes: 5 files, 32 passed.
- Type check on the changed files and eslint: clean.
- Browser, this branch against the local warehouse: 390 by 844 with no town (card first, no sideways scroll), 390 by 844
  with a town (Follow first, 44 pixels tall), 1440 by 900 (one card, in the left column). Checked before the review fixes;
  the fixes change a label, the query's wording and a docs line.
- Not checked: a real phone; a signed-in reader pressing Follow from this card.

## Verdict
**approve-with-nits.** Nothing blocking. Merge when the required checks are green.
