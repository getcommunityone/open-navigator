---
pr: 5509
branch: feat/5508-map-kind-switch
title: "feat(web_app): a Local government / Community data switch on the map page (#5508)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: an independent read by a second model (Claude Sonnet) that was given the diff and the issue, not the author's conclusions; then the author's own read against the rubric (Claude Fable 5.2). The automated scan ran first.
verdict: approve-with-nits
---

# PR Review: feat(web_app): a Local government / Community data switch on the map page (#5508)

## Summary
The map page (the Maps tab) draws two kinds of map: what local governments talked about in their meetings (the
meeting topics and the camera locations) and Census measures about the community. Nothing on the page said so. On a
phone the way into the meeting maps was a closed list named "Meeting topics and camera locations", and the way back
was a lone link, "Census measures". All three prototypes the owner supplied on 28 December 2026 put a two-way switch
at the top of Maps.

This PR adds that switch: two buttons, **Local government** and **Community data**, as the first row of the map view,
in the same place for both kinds and at every width, with the kind on screen marked pressed. It adds no address and
no data: the kind is read from the URL the page already uses, and each button calls a move the page already had.

## Scope of Change
- `web_app/src/components/explorer/MapKindSwitch.tsx` (new): the switch, and `mapKindOf(params)`.
- `web_app/src/pages/CensusDrilldownMapPage.tsx`: `onPickKind`; the switch as the first row of both returns; the
  "Census measures" link removed; the list of topics below 1280 px shows in the meeting and camera view only.
- `web_app/src/components/explorer/MapKindSwitch.test.tsx` (new): 13 tests.
- Docs: `web_docs/docs/development/top-navigation-decision.md` ("A switch names the two kinds of map (#5508)"),
  `web_docs/docs/guides/site-navigation.md` ("Maps opens the map"), `web_docs/docs/guides/data-explorer-matrix-map.md`.

## CI Status
See the PR checks on the latest commit. Backend Tests skips: no Python changed.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets / credentials: none.
- Fabricated data: none. No number is added to the site. The figures in the doc are measurements of the page.
- Personal data: none.
- Neutrality: the two labels name kinds of record, not a side. No wording about legislation, candidates or religion.
- Content safety: no new feed, text or media from a third party.
- Destructive data changes: none. No route, parameter or API changed.

## Findings

### 🔴 Blocking
None.

### 🟠 Should fix
All three came from the independent read. Each was checked against the code or the page, and fixed in the second
commit.

1. **The keyboard focus outline was clipped.** The switch's wrapper had `overflow-hidden` and was exactly as tall as
   its buttons, so the site's focus outline (2 px, 2 px outside the button, `web_app/src/index.css`) was cut off on
   three sides. **Fixed:** the wrapper clips nothing, the buttons carry the rounded corners, and the button in focus
   is drawn over its neighbour (`focus-visible:z-10`). Checked in the local browser: both buttons report the outline
   with no clipping parent, and the picture `after-focus-outline.png` shows it whole. A test checks that
   `overflow-hidden` does not come back.
2. **A doc sentence was wrong about an opened state.** It said the switch "opens the national map of the other kind".
   That is true only from a Census map to a topic map. Checked with real clicks: open Alabama on the Census map,
   press Local government (the national topic map), press Community data, and Alabama is open again, because the
   Census map keeps its opened state while the page stays up. **Fixed:** the doc now says exactly that, and that a
   state opened on a topic map is not carried to the Census map.
3. **A test passed with the feature broken.** "Keeps the topics list under local government only" counted one
   `SmallScreenTopics` in the whole page file, so the list could sit in the wrong view and pass. **Fixed:** the test
   cuts the page into its two views and checks the list is in the meeting view, between the switch and the map, and
   not in the Census view. Proved by moving the list back to the Census view: 12 passed, 1 failed, the one named
   here. The file was restored.

### Checked, and fine
- **The pressed button always matches the map drawn.** `mapKindOf` uses the same rule the page uses to pick its view
  (`meeting || cameras`): a meeting topic the site knows, or `cameras=1`. An unknown topic in the address is
  community data in both.
- **Nothing became unreachable.** Below 1280 px every topic, every question and the camera locations open from the
  list under Local government; the Census measures open from the measure list under Community data. From 1280 px the
  list beside the map is unchanged and holds both kinds, and the switch still works when that list is folded away.
- **Real clicks in a local browser, 390 px.** Local government opens `?meeting=data-centers` with that button
  pressed and the list of topics under it. Community data returns to the Census map. Pressing the pressed button
  leaves the address as it is. The switch sits at the same spot (189 px down) in both kinds.
- **Sizes, measured.** Buttons are 44 px tall at 320, 390, 768 and 1279 px, and 36 px from 1280 px. No sideways
  scroll at 320, 390, 768, 1024, 1279, 1280 and 1440 px, for a Census map, a topic map and the camera map.
- **What it costs, said plainly.** On a 390 px phone the map starts 360 px down on a Census map (354 on main) and
  353 px down on a topic map (331 on main). The issue's *Done when* said "no lower"; a dated note on issue #5508
  records the measured figures and why (a 44 px button is the smallest a thumb allows).
- **Wording.** Sentence case, no capitals forced, plain names for the two kinds. The group is named "What the map
  shows" for screen readers, and each button says whether it is pressed.
- **Tests.** `npx vitest run` on `MapKindSwitch.test.tsx`, `SmallScreenTopics.test.tsx` and the seven guard tests:
  38 passed, 0 failed. Scoped `tsc` on the changed files: exit 0. `eslint` on the two new files: no errors. The page
  file's two lint errors (`@ts-nocheck`, an unused name) are on main already.
- **Docs.** The three pages say what the code does. No bare tag or brace outside a code span.

### 🟡 Nits
- The page's heading still says "Explore community data" while the tab says Maps and the switch offers "Local
  government". The name is used in the menu, the footer and the 404 page too, so it is its own change: issue to
  follow this PR.
- The list of topics on a phone is named "Meeting topics and camera locations" and does not say which topic is on
  screen. The map's own caption does ("Data centers · Came up, by state, all time").
- Going back to Local government opens the first topic, not the one the reader last had. Back in the browser returns
  to it.
- The page-level tests read the page's source, because the page (2,500 lines, with maps) cannot be drawn in the node
  test environment. They now check placement, but a drawn test would be stronger.
- `MapKindSwitch.tsx` exports `mapKindOf` beside the component, which gives a fast-refresh warning in development.
  Other components here do the same (`Feed.tsx`).

## Not checked
A real phone, Safari, Firefox, and a screen reader. GitHub runs the whole suites.

## Pictures
- Phone, Census map: `pull_requests/assets/5509/before-390-census.png`, `after-390-census.png`
- Phone, topic map: `pull_requests/assets/5509/before-390-topic.png`, `after-390-topic.png`
- Computer: `pull_requests/assets/5509/before-1440-topic.png`, `after-1440-topic.png`, `after-1440-census.png`
- Keyboard focus: `pull_requests/assets/5509/after-focus-outline.png`

## Verdict
**approve-with-nits.** Nothing blocking; the three should-fix items are fixed and re-checked.
