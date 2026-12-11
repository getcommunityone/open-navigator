---
pr: 3078
branch: fix/3068-one-place-card
title: "fix(home): one place card, the state at rest and the county or state under the pointer"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (independent reviewer agent; read the diff, ran tsc, vitest and its own headless check on port 5194)
head_sha: e0c4f0c259d65018ef2858a6e95d44db7e923bd9
verdict: approve
---

# PR Review: fix(home): one place card, the state at rest and the county or state under the pointer

## Summary
The PR adds a small hover-place store (`homePlaceHover.ts`). The maps publish the place under the pointer, and the
numbers card (`HomeKpiRows` / `HomeOutcomesScroller`) follows it. At rest the card shows the page's state or the nation.
On a county it shows the county's own meetings and "—" for every other row. On the national squares a state's figures
load once the pointer has rested for 250 ms. On a wide screen this works: my headless run at 1280x800 showed "What happens
next · Jefferson County, Alabama" with 33 meetings and dashes, and "· Texas" with Texas's own rows. That screen has no
Public/Officials lines and no rank strip.
**On a phone the card still shows the retired Jev public line and the rank strip**, because only the in-column branch
was changed. The issue's Done-when says "No Jev public lines … anywhere in the card" and asks for the phone too, so this
is request-changes. The fix is small (see the blocking finding).

## Scope of Change
- Files changed: 14 (8 code/docs files +171 / -55, plus 6 PNG screenshots)
- Areas touched: web_app, web_docs, pull_requests (assets)
- Commits: e0c4f0c25 fix(home): one place card, the state at rest and the county or state under the pointer (#3068)
  (plus the CI bot's 20ad0526f docs(pr-3078): auto-write rubric review, replaced by this file)
- Range reviewed: `origin/main...e0c4f0c25`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending when reviewed |
| Documentation Build (Docusaurus) | pending when reviewed |
| Backend Tests (Python) | pending when reviewed (no Python changed) |
| API Types (OpenAPI -> TypeScript) | pending when reviewed (no API change) |
| PR conventions (linked issue) | pass |
| CodeQL (actions, javascript-typescript) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. A county's Meetings is `countyKpiCount(placesReady, id, countyMeetings)`,
  which is the map's own real sum, or null and "—" while it loads. Every other county row is `value = null`, so it shows
  "—" and never the state's figure. The only numbers in the test file are mocks in tests.
- Personal data: clean (no names, no storage; the hover store holds a place name and a count in memory).
- Privacy and data ethics: clean.
- Destructive or bulky data changes: clean (six small PNGs, 45–213 KB).

## Strengths
- `useHoverPlace` uses `useSyncExternalStore`, and `usePublishHoverPlace` clears the store on unmount, so a stale
  county can't stick after a drill-out.
- The 250 ms settle before reading a hovered state's figures stops a sweep across the national map from firing a query
  for every state it crosses. While a state is settling, the label stays on the nation, so the label and the rows never
  disagree.
- County rows are `plain` (`rowIsLink` honours it), so a county's Meetings number never links to a state-scoped screen.
- `failed: failed && !county` stops a state query error from showing a retry banner under a county's dashes.
- The docs page is in `web_docs/docs/guides/data-stories-changes/` with frontmatter and refines #2631.
- Follow-up #3079 is filed for the strip's Jev KPI that sits outside the card.

## Findings

### 🔴 Blocking (Critical)

**1. On a phone the card still shows the Jev public reading and the rank strip.**
`web_app/src/components/home/HomeShapeMap.tsx:726-736`
- What's wrong: the "one place" change only covers the `calloutInColumn && kpisShown` branch. On a phone (and anywhere
  the card sits over the map) the `else` branch still renders `readingNode` and `stripNode` above and below the rows.
  `readingNode` prints `callout.title`, `callout.rank` and `callout.line`. For a county, `callout.line` is
  `countyLine(id)` → `readingLine(...)`, which is the Jev text "N meetings read for the public's position: no one spoke
  to it in N" (`readingKey.ts:429-452`). `stripNode` is the rank strip that the PR body says was removed.
- How verified: headless Chromium on my own dev server (port 5194, the PR's worktree, live local API), 390x844, touch,
  `/?state=AL`.
  - Idle `[data-callout]` text: `Alabama | #11 of 30 states | What happens next · Alabama | … | most | i | fewest` (the
    rank and the rank strip are still there).
  - After tapping Jefferson County: `Jefferson County, Alabama | 7 meetings read for the public’s position: no one spoke
    to it in 7. | What happens next · Jefferson County, Alabama | — | Coming up | 33 | Meetings | …`.

  That is the exact line the issue quotes as the problem. The PR's `al-phone-hover.png` is scrolled below the top of the
  card, so it doesn't show this.
- Breaks: issue #3068's Done-when lines "No Jev public lines (… "no one spoke", "read for the public's position")
  anywhere in the card" and "Desktop and phone"; the PR body's "Removed … the rank strip from the card".
- Fix: when `kpisShown` is present, render the card as `kpisShown` alone in both branches. Drop `readingNode` and
  `stripNode` whenever the rows are drawn, not only in the column. Add a regression test that the phone or over-map
  callout markup has no `read for the`, `no one spoke` or `data-callout-rank` (a source check like the new
  `shapeMeasure.test.ts` case is enough). Then retake the phone hover screenshot with the card's top in view.

### 🟡 Should fix (Important, non-blocking)

**2. No test covers the maps publishing the pointed place, or the 250 ms settle.**
`web_app/src/components/home/HomeShapeMap.tsx:448`, `StoryStatesMap.tsx:585`,
`HomeOutcomesScroller.tsx:66-79`
- What's wrong: the new tests call `setHoverPlace` directly. Nothing checks that `HomeShapeMap` publishes a county only
  on a drilled map, that `StoryStatesMap` publishes a state only with `plainDrill`, or that a hovered national state
  swaps the label and rows only after the pointer settles (and that a drilled page ignores a `state` place).
- How verified: `grep -rl "usePublishHoverPlace\|settledState" web_app/src --include=*.test.*` finds only
  `HomeOutcomesScroller.test.tsx`, which never exercises the publishers or the timer.
- Fix: add a unit test for `useHomeKpiCards`'s choice. A `state` place with `stateCode: null` gives the state label
  after the timer (use fake timers). A `state` place with `stateCode: 'AL'` leaves "Alabama". A `county` place with
  `stateCode: null` is ignored.

### 🔵 Nits / suggestions (Minor)

**3. A stale comment over the Meetings splice.** `web_app/src/components/home/HomeOutcomesScroller.tsx:221-223` still
says "Nationally the map title already prints the meeting count … the Meetings card is not drawn again". The PR now
draws it nationally (a deliberate change, so the rows don't jump on hover). Update the comment. The national card's
Meetings row now repeats the number in the map title (#2518). That's acceptable, but the docs page could say so in one
line.

**4. `hideMeetingsCount` can drop the county's Meetings row.** `HomeOutcomesScroller.tsx:224`: the splice runs on the
state's values before the county override. When the step-up scope line hides the Meetings row
(`hideMeetingsCount === state value`), hovering a county shows six dashes and no Meetings. Skip the splice when `county`
is set.

**5. AGENTS.md #2630 wording.** The rule still says "A hover changes only the reading at the top of the card". This PR
(as the owner asked in #3068) makes the hover change the rows' place and values, and removes the reading. The rows stay,
so the spirit holds. An agent-rule edit is the owner's call: consider an `action-item` so the owner can update the
sentence.

**6. Asset folder name.** The screenshots are under `pull_requests/assets/pr-3068/` (the issue number) rather than
`pr-3078/` (the PR number). This is harmless; the links in the PR body work.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/3068-one-place-card`; body says `Closes #3068`; the issue has Problem, Done when, Contract and Read first; follow-up #3079 filed |
| Conventional Commits | Pass | `fix(home): …` with the co-author trailer |
| No fabricated data | Pass | County figures are real or "—"; never the state's |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | Partial | Desktop: the heading always names the rows' place. Phone: the rows' heading matches, but the Jev line above it (finding 1) is a different measure in the same card |
| Match evidence on filtered tiles | n/a | |
| Docs | Pass | `web_docs/docs/guides/data-stories-changes/2026-12-10-3068-one-place-card.md`, kebab-case, frontmatter |
| Telemetry and logging | n/a | |
| Tests | Partial | Row and label tests added; no regression test for the phone branch (finding 1) or the publishers (finding 2) |
| Shared libraries | n/a | |
| AGENTS.md #2630 (numbers card stays) | Pass | Card and all KPI rows stay on idle, county hover and state hover, at desktop and phone sizes |
| Jev public lines retired (#3043/#3044) | Fail | Still drawn in the phone card (finding 1) |

## Test Coverage
- Run locally in the PR worktree:
  - `cd web_app && npx tsc --noEmit`: clean.
  - `npx vitest run src/components/home src/utils --reporter=json`: 1537 passed, 0 failed.
- New tests: the idle heading and state rows; a county's heading, its own Meetings, "—" on the six other rows, exactly
  seven rows and no public/opposed wording; a county with unknown meetings showing "—". There's also a source check that
  `data-callout-sides` and the "not read yet" text are gone from `HomeShapeMap.tsx`.
- My headless check (port 5194, own dev server, stopped afterwards):
  - 1280x800 `/?state=AL`: idle "Alabama" (0 / 107 / 50 / 1 / 0 / 0 / 28); Jefferson County hovered "Jefferson County,
    Alabama" (— / 33 / — …); no reading or rank. Pass.
  - 1280x800 `/`: idle "National" with all seven rows; Texas hovered → "Texas" with 0 / 445 / 16 / 0 / 0 / 1 / 151 once
    loaded; the hover quote card sits below the numbers card. Pass.
  - 390x844 touch `/?state=AL`: rows correct, but the Jev line and the rank strip are in the card. Fail (finding 1).
- Committed screenshots: the desktop ones match my run. The phone hover shot omits the card's top.

## Verdict
**request-changes.** Remove `readingNode` and `stripNode` from the phone and over-map card whenever the KPI rows are
drawn, add a regression test for it, and retake the phone hover screenshot with the card's top visible. Findings 2–4 are
quick to do at the same time. Once finding 1 is fixed and required CI is green, this is ready to merge.

## Re-review 2026-12-10 (head 8aa180ea4)

Finding 1 (phone and over-map card still showed the Jev line and rank strip): fixed.
- `HomeShapeMap.tsx` now renders `kpisShown` alone whenever the rows are drawn (`{kpisShown ? (...)`), no longer only
  `calloutInColumn`. `readingNode` and `stripNode` remain only as the fallback when there are no rows.
- Regression test added in `shapeMeasure.test.ts` ("whenever the rows are drawn the card is the rows alone, on a phone and
  over the map too"). `npx tsc --noEmit` clean; `vitest run src/components/home`: 246 passed, 0 failed.
- Headless check on port 5184 at 390x844 touch `/?state=AL`: idle card text is the heading and seven rows only (no rank,
  no strip); tapping a county shows "What happens next · Fayette County, Alabama", "0 Meetings" and a dash for every other
  row, with no Jev line. Desktop 1280x800 hover gives the same. Phone hover screenshot retaken with the card's top visible
  (`pull_requests/assets/pr-3068/al-phone-hover.png`).
- Findings 2-4 (nits) were not part of the blocking list and are left as written.

Verdict: approve.
