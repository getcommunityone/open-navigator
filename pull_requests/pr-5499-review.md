---
pr: 5499
branch: feat/5498-home-reels-link-mission
title: "feat(home): a Watch Reels link in the quotes heading replaces the phone clips row, and Our mission joins the tag line (#5498)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: an independent read-only reviewer (Claude Sonnet) against the rubric, then the author's own read (Claude Fable 5.2) after its findings were fixed; the automated scan ran first
verdict: approve-with-nits
---

# PR Review: feat(home): a Watch Reels link in the quotes heading replaces the phone clips row, and Our mission joins the tag line (#5498)

## Summary
The three Home prototypes were updated again on 28 December 2026. None shows a row of clips on Home any more, and all
three show an "Our mission" link beside the tag line. This PR removes the row of clips Home drew below 1200 px, puts one
"Watch Reels (N)" link in the heading of the quotes row, and adds "Our mission" to the tag line strip on every page. On
a 390 px phone the first card of the feed starts 267 px sooner (1,355 px down, from 1,622).

The independent reviewer found one blocking problem and two should-fix problems in the first commit. All three are fixed
in the second commit, which this review covers. The first commit is on this branch only; the merge is a squash, so only
the fixed code and docs reach `main`.

## Scope of Change
- `web_app/src/components/reels/ReelsStrip.tsx`: the row drawing and its `layout` prop are gone; the column card stays.
  New: `WatchReelsLink`, `WatchReelsLinkView`, `reelsWatchLabel`, `stripState`. `stripQuery` asks for three clips.
- `web_app/src/components/home/HomeQuotes.tsx`: a `reels` slot in the heading of `HomeQuotesView`.
- `web_app/src/pages/HomeV9.tsx`: no `ReelsStrip` between the quotes and the columns.
- `web_app/src/components/SiteHeader.tsx`: `.sh-tagline` is a strip with the tag line and the link.
- `web_app/src/pages/DataExplorerMatrixPage.tsx`: "Back to the top" focuses the home link by its own name.
- Tests for each, and `web_docs/docs/development/top-navigation-decision.md`,
  `web_docs/docs/guides/site-navigation.md`, `web_docs/docs/development/brand-kit.md`.

## CI Status
See the PR checks on the latest commit. Backend Tests skips: no Python changed.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets / credentials: none.
- Fabricated data: none. The one number shown, N in "Watch Reels (N)", is `total` from `GET /api/reels`, a count of
  served clips after the safety filter. No number is drawn while it loads, and tests check that 0 or "no answer" never
  shows as a number.
- Personal data: none added. The link and the strip show no record.
- Neutrality: no change to wording about legislation, candidates or religion. "Our mission" opens our own About page.
- Destructive data changes: none.

## Findings

### 🔴 Blocking (found by the independent reviewer in the first commit, fixed in the second)
- **The first commit deleted another change's docs.** Rewriting "Meeting clips on home" in
  `web_docs/docs/guides/site-navigation.md` also removed the whole "Back returns you to your place" section that #5497
  had added one commit earlier. Fixed: the section is restored word for word from `main`
  (`git diff origin/main -- web_docs/docs/guides/site-navigation.md` shows no removed line from it).

### 🟠 Should fix (both fixed in the second commit)
- **The focus ring on "Our mission" was mostly invisible on a wide screen.** The link fills the 25 px strip, so a ring
  drawn outside it had its top off the screen and its bottom white on the white header. Fixed: the ring is drawn inside
  the link (`outline-offset: -2px`), with 4 px of side padding so it clears the words. Seen in a local browser with the
  keyboard: `pull_requests/assets/5499/mission-link-focus.png`.
- **"Back to the top" on the state comparison page would have focused "Our mission".** `DataExplorerMatrixPage.tsx`
  focused the first link in the header, which was the home link until this PR put a link above it. Fixed: it focuses
  `[data-testid="header-home-link"]`, and `DataExplorerMatrixPage.topFocus.test.ts` checks the name and that the header
  has it. In a local browser the new selector found and focused the home link, and the old one found "Our mission". The
  button itself could not be pressed locally: the page drew no screens in the local copy.

### 🟡 Nits
- **The link depends on the quotes row.** With no quotes, or while they load, Home draws no "Watch Reels" link (the
  right-column card still shows from 1200 px, and the bottom bar and the tabs always reach Reels). The guide now says
  so. If the quotes row is ever empty for long, the link should move to a place of its own.
- **The strip is 17 px taller on a phone**, at the top of every page (42 px, from 25), because the tag line wraps beside
  the link. The header is sticky, so a phone screen shows 17 px less of every page. Letting the strip scroll away while
  the rest of the header stays would win that back, and 25 px more; it touches how every page measures the header.
- **The room held while the quotes load is close, not exact.** 468 px below 480 px, 416 px from 480 px, 400 px from
  900 px. The real row is 469, 417 and 401 px at 390, 480 and 1440 px, but 453 px at 430 px, where the note under the
  cards takes two lines and not three: a 15 px move there when the quotes arrive. It was 15 px off at some widths
  before this change too.
- **"Watch Reels" sits under a heading about quotes.** Reels are clips of decisions, not of these quotes. The prototype
  this follows does the same. A reader may expect the clips to be of the speakers quoted.
- **The count and the card can differ in one unlikely case:** if none of the three clips the API sends can be played,
  the card is not drawn and the link still shows the count. The count is still true (Reels pages through all of them).
- The first reviewer's test notes are handled: the two tests that could pass with the feature removed now also assert
  the link is drawn, and a failed request is tested through `stripState`. A first try at that test rendered a failed
  query on a fresh page, which React Query shows as loading again, so the test was wrong and was replaced.

## Follow-ups logged
None new. The two layout nits are ideas, not defects.

## Checks run
- `npx vitest run` on the five changed test files and the seven guard tests, at low priority, one run at a time:
  12 files, 95 tests, 95 passed.
- `npx tsc -p` on a config that includes only the changed files: exit 0. `npx eslint` on the changed files: exit 0. (One
  warning in `DataExplorerMatrixPage.tsx`, a missing hook dependency, is on `main` too.)
- A local browser against the worktree's web app, same reader (no town chosen) before and after:
  - 390 × 844: first feed card at 1,622 px before, 1,355 px after. The link reads "Watch Reels (2,325) →" on a line of
    its own, right-aligned; the strip is 42 px with "Our mission" on the right. No sideways scroll.
  - 430 and 480 px wide: the link is on its own line at 430 and beside the heading at 480.
  - 800 × 900: no row of clips, the link beside the heading, strip 25 px, no sideways scroll. The skip link is still
    the first thing the keyboard reaches, then "Our mission", then the logo.
  - 1440 × 900: nothing moved (header 117 px, quotes at 437 px, feed at 858 px before and after). The link reads
    "Watch Reels (2,325) →" and the card "See all (2,325) →".
  - "Our mission" opens `/about#impact` with "What we aim to do" 23 px under the header on a phone; Back returns to the
    same place on Home. "Watch Reels" opens `/reels`; Back returns to the same place.
  - Console: two 404s for YouTube pictures, which are on `main` too.
- Not checked: a real phone, Safari or Firefox, the e2e journeys, and the "Back to the top" button pressed for real.

Pictures: `pull_requests/assets/5499/` (before and after at 390 × 844, top and scrolled to 900 px; before and after at
1440 × 900; the focus ring).

## Verdict
**approve-with-nits**
