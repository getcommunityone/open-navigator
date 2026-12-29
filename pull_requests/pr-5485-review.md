---
pr: 5485
branch: feat/5484-home-top-headline-search-weekly
title: "feat(home): open Home with the headline, one search box and the weekly email button (#5484)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: an independent read-only reviewer (Claude Sonnet) against the rubric, then the author's own read (Claude Fable 5.2) after its findings were fixed; the automated scan ran first
verdict: approve-with-nits
---

# PR Review: feat(home): open Home with the headline, one search box and the weekly email button (#5484)

## Summary
Home now opens with a picture band that holds the headline, one search box and the weekly email button, as all three
prototypes do. The header's search box moves into the band on Home only, so the top of Home has one typing box, where it
had three. A ZIP typed there opens the reader's town. The place card loses its own ZIP box and Follow button, and no
longer comes before the feed on a phone. Every other section of Home is unchanged.

## Scope of Change
- `web_app/src/components/home/HomeHero.tsx` (rewritten) and `HomeV9.tsx` (band first, grid areas).
- `web_app/src/components/HeaderSearch.tsx`: a `hero` variant, `submitAction`, `zipHandOff`, `onZip`, `onEdit`.
- `web_app/src/components/SiteHeader.tsx`: no search box on `/`.
- `web_app/src/components/home/FindMyTown.tsx`: `useTownFinder`, `runTownLookup`, `townProblem`, `TownAnswerView` split
  out; the old box behaves as before.
- `web_app/src/components/NewsletterSignup.tsx`: `buttonLabel`, `brief`, `BriefSubscribed`.
- `web_app/src/components/feed/FeedRails.tsx`: the place card without its ZIP box and Follow button.
- Tests beside each, `web_app/e2e/journeys.e2e.ts`, three docs pages, pictures in `pull_requests/assets/5485/`.

## CI Status
See the PR checks on the head commit. Frontend Build, Documentation Build and API Types must be green; Backend Tests
skips (no Python change).

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. The edition link shows only when the place has an edition on record; a reader with no town gets
  no sample edition, because we hold none that isn't tied to a place.
- Personal data: none. No email address is asked for before a town is known. A ZIP is looked up and not kept.
- Neutrality: the headline and subline describe the record and take no side.
- Content safety: no new feed of third-party text or media. The picture is our own `city-hall.webp`, with its credit.
- Destructive changes: none.

## Strengths
- One search box, with the reader's place carried into the search (`heroSearchPlace`), state scope included.
- The weekly button says what it does before the press, and names the town.
- Behaviour is tested through pure functions (`submitAction`, `runTownLookup`, `heroZipProblem`, `heroSearchPlace`,
  `weeklyPlaceId`), because the test environment has no DOM.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟠 Should fix (found by the independent reviewer, all fixed in this PR)
1. **ZIP messages told the reader to type a city, which this box searches.** Fixed: the band has its own message naming
   the ZIP, and a "Find your town by city or county" button that opens the town picker.
2. **The type list was hidden on a phone, so a keyboard reader couldn't choose a type.** Fixed: it stays, 58 pixels wide
   while it says All. Measured at 390 pixels wide: the placeholder is 182 pixels and has 200.
3. **State scope was lost on `/?state=AL`.** Fixed with `heroSearchPlace`. Checked in the browser: "zoning" from
   `/?state=AL` lands on `/search?q=zoning&state=AL`.
4. **Stale ZIP answers.** A second ZIP while the first was looking, an answer left on screen after the box was edited, and
   a late answer after leaving. Fixed: a guard in `onZip`, `onEdit` clears the answer, and `runTownLookup` drops a late
   answer.
5. **Tests didn't exercise the behaviour.** Fixed with the pure-function tests named under Strengths, and journey 01's
   headline assertion in `web_app/e2e/journeys.e2e.ts`.

Also fixed: a sharper picture on a phone (`srcSet`), room held for the weekly block while the town's record loads, the
edition link only when an edition exists, an `aria-label` that says what the box takes, an empty search that puts the
cursor in the box, and split-ZIP answer buttons 44 pixels tall inside the band (they were 38).

### 🟡 Nits
- The picture credit's two links are about 15 pixels tall. It is the brand kit's standard small credit; issue #5484 has a
  dated note that it sits outside the 44 pixel rule.
- After a town is picked from the band's button, keyboard focus goes back to the top of the page, not the band.
- A place we know only as a county in the address gets no weekly offer in the band. The same rule already applies in
  `NewsletterSignupByName`.
- `findTown` logs a console warning (`State name "35405" not found in mapping`) for every ZIP. It did so before this PR.

## Follow-ups logged
- A ZIP we don't know (00000, 99999) is sent to the geocoder as plain text and comes back with places it isn't in. This
  was true of the old box too. Logged as #5486 and linked from the PR.

## Checks run
- `npx vitest run` on the 12 changed test files: 131 passed, 0 failed. After the last style change, the 5 files that touch
  the band again: 69 passed, 0 failed.
- `npx tsc -p` on the changed files: 0 errors. `npx eslint` on the changed files: 0 problems.
- Browser, local copy of this branch against the local API, at 390 by 844 and 1440 by 900, with and without a saved town:
  one typing box before the feed; no sideways scroll; every control in the band at least 44 pixels tall except the
  credit's links; ZIP 35405 asks the city-limits question; editing the box clears the answer; the by-name button opens
  the picker; the edition link shows for Tuscaloosa.
- Not checked: a real phone, a signed-in reader, the email form after the press (this machine can't send the
  confirmation email), and the e2e browser journeys (edited, not run).

## Verdict
approve-with-nits
