---
title: Design lab, Claude report
description: How the Claude design-lab homepage concepts were built, reviewed and checked, and which one is recommended (#2114).
---

# Design lab: Claude report

Issue: [#2114](https://github.com/getcommunityone/open-navigator/issues/2114). Branch: `feat/2114-design-lab-claude`.
The design system is [Claude design system](./claude-design-system.md). Scores and rounds are in
`web_app/public/design-lab/claude/scores.json`.

## Run

| | |
|---|---|
| Model | Claude Opus 5.5 (Cursor reports the model as "Auto") |
| Started | 2026-12-06 12:50 (UTC−6) |
| Finished | 2026-12-06 19:40 (UTC−6) |
| Minutes | About 410 of wall-clock time. That includes a machine reboot that lost the scratch work in `/tmp`, and long waits while four model runs shared one machine. |
| Tokens or cost | Not reported by the tool |
| Review rounds | 2 of 12. The owner asked to finish after round 2, with further rounds on demand. |

## The concepts

- **Search first** (`/design-lab/claude/search`):
  - One question and an address box.
  - Then an answer: one line per story, each with its count, its scope, a quote and numbered source chips, and a
    sources list beside it.
  - Then what's coming up, Census facts, and how to take part.
- **Map first** (`/design-lab/claude/map`):
  - **"What's being decided"** puts the live stance map beside the topic's story and location cards. A state picker
    sits under the map, and the other three stories sit below it.
  - **"Facts about my place"** is the place explorer: US, then state counties, then county towns, with a grouped
    measure picker, breadcrumbs, a ranked list and a region card.
- **Story first** (`/design-lab/claude/stories`):
  - An editorial masthead with the address box above the fold.
  - A lead story with a serif pull quote and its live map, then three more stories.
  - Then what's coming up, Census facts and how to take part.

All three read live data through the site's own API and Census files, behind a local Vite proxy to
communityone.com that is not committed. No sample data is shown. When a place has nothing on record, the page says
so, or widens the scope and says so.

## Rounds

Each reviewer was a fresh sub-agent. It saw only the screenshots, the brief's requirements and the list of problems
that cost points, never earlier ratings.

| Round | Concept | Visual | Usability | Trust | Discover | Mobile | Engage |
|---|---|---|---|---|---|---|---|
| 1 | Search first | 7 | 6 | 6 | 6 | 6 | 6 |
| 1 | Map first | 6 | 5 | 5 | 6 | 5 | 5 |
| 1 | Story first | 7 | 6 | 5 | 6 | 6 | 6 |
| 2 | Search first | 7 | 7 | 7 | 6 | 7 | 6 |
| 2 | Map first | 7 | 6 | 7 | 8 | 6 | 7 |
| 2 | Story first | 6 | 7 | 6 | 7 | 7 | 7 |

### Round 1: main findings

- **Privacy.** The data-centers quote named a resident by first name only, and the passage included their
  self-described ethnicity and a caption error.
- **State and city scope.** The data-center and Flock stories failed at state and city scope, and the scoped map
  was blank.
- **Wrong matches.** "Property tax" counted a false match. The healthcare quote matched the name "Healthcare
  Authority" and ended on a dangling word.
- **Duplicates.** "Coming up" listed one meeting twice, and Search first showed every figure twice.
- **Inconsistent labels.** Pills and headings changed between views, and the explorer showed the state level
  while it was still finding the city.
- **Layout.** The tablet hero was cramped and the phone masthead was tall.

### Round 1: what changed

- **Privacy:**
  - Speakers are named only in "First L." form, or not at all.
  - Quotes that mention a sensitive personal trait, or read as caption errors, are skipped.
- **The scope failures:** the live API allows at most 6 quotes per state, and the lab asked for 12, so every state
  and city request returned HTTP 422. It now asks for 6.
- **Decision counts:**
  - Only records that contain the exact phrase are counted.
  - "At least" appears where the search matched more decisions than it returned.
  - Singular grammar is fixed.
- **Quotes:**
  - Matches on part of a name don't count.
  - Hanging connecting words are trimmed before an ellipsis.
- **Duplicates:**
  - Meetings listed under both topics merge into one row with both tags.
  - Search first lost its repeated story grid.
- **Wider-scope notes:** "Take part" says when the next meeting is outside the place.
- **Explorer:**
  - It waits for the city's county instead of showing the wrong level.
  - The numbers view drops its second address box and scope bar, because the breadcrumbs carry the scope.
- **Labels:**
  - The four topic pills are fixed, plus "More topics".
  - The Facts heading holds the city while its figures load.
- **Layout:**
  - A state picker sits under every stance map, for phones.
  - Map first shows the other three stories.
  - The tablet hero spacing and the phone masthead are fixed.

Decision: the reviewer asked for blue instead of greys on the stance maps' meeting counts. The brief fixes that rule
for stance maps ("greys darker for more meetings"), and the maps are production components reused unchanged, so
the greys stay. Every scale that isn't about stance uses blue.

### Round 2: main findings, not yet fixed

1. On scoped pages, the headings name Tuscaloosa while every count is for Alabama. They should say "In Alabama",
   with "nothing recorded for Tuscaloosa yet" underneath.
2. "Coming up" lists only data centers and Flock cameras, whatever the lead topic.
3. In the local-taxes quote, "property" is highlighted on its own ("assessed property values").
4. The Flock lead quote at state scope reads like a caption error. The national healthcare quote ends mid-sentence.
5. Explorer county view: the year picker says 2024 while the city map shows 2022 beside it. A note says so, but the
   two still sit side by side.
6. Legend bins share their edges ("… to $95,166" and "$95,166 or more").
7. Columns are unbalanced beside the long ranked list at 1440.
8. Phones show two state pickers (the production map's own plus the lab's). Map-first story cards carry three
   calls to action.
9. At 390, the pill row has no cue that it scrolls, "↑ National" and the breadcrumbs wrap, and the measure name is
   cut off.
10. Ranks are worded differently in two places, and "Take part" says "neighbours".
11. Search first offers few routes to the map or the explorer.

The reviewer also said "Coming up" jumps from the city straight to the nation. It does try the state first, but
Alabama has no upcoming meeting on these topics, so its note correctly says "from across the country".

The only change after round 2 was to re-take `stories-1440` and `map-1440` with reduced motion. The production map
fades in over 200 ms, and the first capture caught it mid-fade.

## Recommendation

**Map first.** It is the only concept that carries both views the brief asks for: the live stance map with location
cards, and the full place explorer. Round 2 scored it highest on discoverability (8), and it ties the best trust
score (7).

The two reviewers disagreed: round 1 preferred Search first for its sources panel. Round 2 judged the fixed build,
so its choice stands.

Map first's known weaknesses:

- duplicate pickers on phones, partly from the reused production map;
- the city-versus-state heading on scoped pages;
- unbalanced columns in the explorer at 1440.

## Screenshots

All are in `/design-lab/claude/shots/` at 1440, 768 and 390.

| View | Files |
|---|---|
| Search first | [1440](/design-lab/claude/shots/search-1440.png), [768](/design-lab/claude/shots/search-768.png), [390](/design-lab/claude/shots/search-390.png), scoped to Tuscaloosa: [1440](/design-lab/claude/shots/search-scoped-1440.png), [390](/design-lab/claude/shots/search-scoped-390.png) |
| Map first | [1440](/design-lab/claude/shots/map-1440.png), [768](/design-lab/claude/shots/map-768.png), [390](/design-lab/claude/shots/map-390.png), scoped: [1440](/design-lab/claude/shots/map-scoped-1440.png), [390](/design-lab/claude/shots/map-scoped-390.png) |
| Place explorer | nation [1440](/design-lab/claude/shots/map-explorer-nation-1440.png), Alabama [1440](/design-lab/claude/shots/map-explorer-state-1440.png), Tuscaloosa County [1440](/design-lab/claude/shots/map-explorer-county-1440.png), Tuscaloosa [1440](/design-lab/claude/shots/map-explorer-city-1440.png), [390](/design-lab/claude/shots/map-explorer-city-390.png) |
| Story first | [1440](/design-lab/claude/shots/stories-1440.png), [768](/design-lab/claude/shots/stories-768.png), [390](/design-lab/claude/shots/stories-390.png), scoped: [1440](/design-lab/claude/shots/stories-scoped-1440.png), Flock in Alabama: [1440](/design-lab/claude/shots/stories-flock-state-1440.png) |

How the screenshots were taken:

- `node tools/design-lab/shoot.mjs claude <baseUrl>` was run against the production build, served by `vite preview`
  behind the same uncommitted proxy. `EXTRA` added the four explorer levels and the Flock lead.
- The script waits 2 seconds after the network goes idle. On a machine shared by four runs, that caught several
  pages still loading.
- Every view was then re-taken with a scratch script outside the repo. It uses the same URLs, viewports and
  full-page capture, but waits until no skeleton or `aria-busy` region remains. Two views were re-taken again with
  reduced motion.
- The scaffold script is unchanged.

## Checks

| Check | Result |
|---|---|
| `tsc` | Pass, as part of `npm run build` and on its own |
| eslint (`src/pages/design-lab`, `src/App.tsx`, `--max-warnings 0`) | Pass |
| `npm run build` | Pass |
| axe-core 4 (`@axe-core/playwright`, WCAG 2.0/2.1/2.2 A and AA tags), the three concepts plus the explorer's city level | 0 violations at 1440, 0 at 390 |

axe was installed in a scratch folder outside the repo, so the project gained no dependency.

## What I couldn't do

- **Reach 9 on every axis.** The run stopped after 2 of 12 rounds at the owner's request. The round 2 findings
  above are the next fixes.
- **Fix the stance maps' own wording.** "Hover a state… click any state" and the phone picker labelled "States that
  are small on this map" live in the production components, which the brief says to reuse unchanged. The lab adds
  its own state list instead.
- **Silence the console 404s.** The production maps request `/api/topics/{id}/default-proposition`,
  `/divergence` and `/api/coverage/recorded-meetings/by-state`, which the live API doesn't serve. They come from
  shared components, not from the lab.
- **Follow a topic.** The site has no follow feature, so "Follow a topic" links to the story pages, which are
  rebuilt from new meeting records.
- **Rebase onto the newest `main`.** The branch is based on the `main` of the run's start. `main` has since
  changed `App.tsx`, so the later merge-and-judge branch will take the four route lines when it merges.
