---
pr: 1762
branch: feat/1690-home-map-first-on-phone
title: "feat(home): on a phone the map comes first, and a state too small to tap has a button"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: feat(home): on a phone the map comes first, and a state too small to tap has a button

## Summary

The PR closes #1690. On a phone the home story card now shows its map right under the headline, and a state too small
to tap has a button behind one control under the map. The reviewer read the styles, the components and the check and
found nothing blocking. It found five things worth fixing: a layout rule left in force that could collapse the map's
loading skeleton, a list rebuilt on every hover on a desktop, a claim in the docs the check did not prove, items in the
check that could pass without proving anything, and a reading order that differs from the order on screen. Four are
fixed on the branch. The fifth, the reading order, needs the card's markup reordered and is filed as #1763, with the
docs saying so.

## Scope of Change

- Files changed: 11 (+463 / -6) when the PR opened, 11 (+499 / -6) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from the bot's review file and a merge of it): 9aefc2eb (the change), c0d5cca0 (the review's fixes)
- Range reviewed by the subagent: `origin/main`..9aefc2eb. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | re-runs on the head commit |

Local, on the head commit: `npx vitest run` 151 files and 1,329 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files shows the eight warnings main has (seven in `StoryStatesMap.tsx`, one in `HomeV9.tsx`) and no others.

In a browser, by hand, against a dev server reading the live API, on the head commit:

| | main (`db21fb8d`) | this branch |
|---|---|---|
| Map's top at 390 x 844, Chromium | about 660px, under the paragraph and Start | 310px; the whole map (310 to 525) is in the first screen, above the pinned Start block (775) |
| `map-taps.check.mjs --only phone1690` | the group does not exist | 56 of 56 pass |
| `map-taps.check.mjs`, older items | 8 fail, and the run ends on a TypeError in its desktop part (#1722) | the same 8, the same TypeError |
| `hover-counts.check.mjs` (desktop, 1440 x 900) | 28 of 28 | 28 of 28 |

Three engines at 390 x 844 with touch (a script outside the repo): in Chromium, Firefox and WebKit the headline is above
the map, the map ends above the pinned Start block, the control lists 17 states, a tap on Hawaii's button opens
`/stories/data-centers?state=HI`, nothing scrolls sideways and no script error is raised. In Chromium the control lists
17 states at 430 wide and 29 at 360.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The buttons carry state names only; nothing is counted or estimated. The
  paragraph of counts is the same text, moved. No label states a zero. The made-up grid stays in the test file.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- Which states get a button is measured, not listed by hand, and measured on what a finger has to hit: the squares as
  drawn, at the width the map really has. The first build measured the state's outline and left Hawaii's three squares
  with no button; the browser check caught it, and the check's own measure is independent of the app's rule (it reads
  the drawn rectangles from the page).
- A button calls the same handler a tap on the state's squares reaches, so it opens the story the same way, for a state
  with meetings and one without.
- The phone rules tie in weight with the rules they follow and come later, so they win under 768px and do nothing from
  768px up. Every child of the card has its place for all three cards.
- The observer that measures the map only stores a width. It changes no size, so it cannot feed back.
- The disclosure is a real button with `aria-expanded` and `aria-controls`; the list is in the page and `hidden` while
  closed.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The card's parts did not stretch to its width at national and city scope. Fixed on the branch.** The phone rule
   made the card a column but left the base rule's `align-items: start` in force (only the state scope set `stretch`).
   Parts then took the width of their content, and the map's loading skeleton, 100% of a parent with no width of its
   own, could collapse to nothing until the map arrived. The phone rule now sets `align-items: stretch`. In Firefox the
   headline's box is the card's width again (it was 419px in a 342px card).
2. **The small states' boxes were rebuilt on every render, at every width. Fixed on the branch.** About 2,240 squares
   were mapped on every hover on a desktop, where the buttons do not exist. The list is memoized and is not worked out
   at 768px and wider.
3. **The docs said more than the check proved. Fixed on the branch.** The docs say the whole map is in the first
   screen; the check asserted its top and half of it. The check now asserts that the map's bottom is above the pinned
   Start block. The counts "17" and "29" follow the data (a state with no meetings is drawn smaller), so the docs now
   say "about", with the date they were measured.
4. **Items in the `phone1690` group could pass without proving anything. Fixed on the branch.** "Every state under 24px
   has a button" passed when no state was found; a new item fails then. Start's `position: sticky` was read and never
   asserted. A missing paragraph of counts or coverage line was skipped; it now fails. The last item expected a fixed
   address; it now takes the path from the card's own Start link.
5. **On a phone the reading and Tab order is not the order on screen. Open, filed as #1763.** The parts are reordered
   with CSS only, so a keyboard or switch user goes from the headline's controls to Start and then back up to the map,
   and a screen reader reads the paragraph before the map. The order read is the one a wide screen has (text, then
   map), so nothing is lost or misread, but it is not the order drawn. Matching them means rendering the map after the
   headline in the markup of three cards, with the choice known on the first render so the map is not built twice. That
   is a change of its own. The docs say what the order is until then.

### 🔵 Nits / suggestions (Minor)

1. **The opened list repeated its control's words** ("Small on this map" under "States that are small on this map") and
   was announced twice. The line is gone; the list is labelled by its control. Fixed.
2. **The text's fade on a change of topic did nothing on a phone**, because its wrapper is `display: contents` there.
   The wrapper's children take the same animation under 768px, off under reduced motion. Fixed.
3. **A state in pieces is judged by the box around all of them.** Two single squares far apart would count as large.
   No state is drawn that way today (Hawaii's islands are in a line and are listed). Left.
4. **When the list becomes empty on a resize the control goes, and focus with it.** A phone that turns wide enough to
   list no state is past 768px, where the control is not drawn at all. Left.

Found by the coordinator in the browser before the review:

- The first build showed all the buttons, about 310px of them at 390 wide, under the sticky Start. They are behind one
  control. A dated line on the issue records it.
- Text of the paragraph showed beside Start: its backdrop faded out at the top. It is solid and the card's width on a
  phone.
- The list was fixed at a 327px reference width; it is now worked out from the width measured in the page.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1690-home-map-first-on-phone`; `Closes #1690`; a dated line on the issue names what was added and the one line of "Done when" met differently; follow-ups #1760, #1761, #1763; a dated comment on #1722 |
| Conventional Commits | Yes | `feat(home): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Scope label matches filter | Yes | Unchanged: the card's place and counts are the ones it had; a button opens the state it names |
| Docs | Yes | `guides/data-stories.md`, "Phone layout of the home story", corrected in review |
| Tests | Yes | Unit tests for the squares' boxes, the 24px rule, the label and the disclosure, written first; a browser group that does not exist on main and passes here, run by hand |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Front end and docs only |

**Issue #1690 "Done when":** at 390 x 844 the map's top is in the first screen with the headline above it and at least
half of it visible (met: the whole map); the paragraph of counts is under the map (met); every state can be opened by
touch with a target of at least 24 x 24px, the small ones by labelled buttons under the map (met, behind one labelled
control, recorded on the issue); `map-taps.check.mjs` covers a small state at a phone size (met); `data-stories.md`
describes the phone layout (met).

## Test Coverage

Unit: the box around a state's squares (two squares, a block, two islands), the 24px rule in either direction and at
its edge, scaling with the drawn width, the accessible name, the disclosure closed and open, its empty case and the
order of names. Browser, by hand: the `phone1690` group in Chromium at 390 x 844, and the layout and the tap in three
engines. Not covered: the state and city views of the card in a browser (they get the same order and no list); the
topic and candidate cards in a browser (they share the rule and the map); a screen reader; a real phone.

## Verdict

approve-with-nits. Four of the five Important findings are fixed on the branch; the fifth is #1763 and is described in
the docs. Merge when the required checks are green on the head commit.
