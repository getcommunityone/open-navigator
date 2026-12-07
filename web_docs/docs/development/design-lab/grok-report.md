---
title: Grok 4.7 design-lab report
description: Three homepage concepts (search, map, stories) built on live CommunityOne data, with independent review scores, checks and open gaps.
sidebar_position: 91
---

# Grok 4.7 design-lab report

Issue [#2118](https://github.com/getcommunityone/open-navigator/issues/2118), refs [#2034](https://github.com/getcommunityone/open-navigator/issues/2034). Branch `feat/2118-design-lab-grok`. No pull request is open and nothing is merged.

## Run

| Item | Value |
|---|---|
| Model | Grok 4.7 (folder slug `grok` to match the shared registry) |
| Started | 2026-12-06 12:52 CST |
| Finished | 2026-12-06 16:55 CST (about 242 minutes, wall clock) |
| Tokens or cost | Not reported by the tool |

## Result

The brief's bar was every score of the recommended concept at 9 or higher. **That bar is not met.** The recommended concept, `stories`, scored 6 to 7 on the first independent review. Its mean is 6.5. The fixes made after that review target its findings, but no second review was run, so no score above 7 is on record.

## Score rounds

### Round 1

Reviewer: a fresh sub-agent that was given the screenshots only. It did not see the author's ratings or reasoning.

| Concept | Visual | Usability | Trust | Discoverability | Mobile | Engagement |
|---|---|---|---|---|---|---|
| search | 7 | 6 | 6 | 6 | 5 | 7 |
| map | 6 | 6 | 6 | 6 | 4 | 6 |
| stories | 7 | 7 | 6 | 6 | 6 | 7 |

Main findings and what changed:

- **Phone overflow.** The explorer pages were 528px wide at a 390px viewport. Fixed: `.lab-grok` clips horizontal overflow. Checked afterwards: `scrollWidth` equals 390.
- **Header clipping.** The scope chip collided with the wordmark on phones. Fixed: the header wraps, and the chip takes the full width below `sm`.
- **Upcoming meetings quoted speech.** Cards for future meetings showed meeting-day speech as if it were a record. Fixed: quotes were removed from the rail, so the cards now show only the meeting, its government, and its official link.
- **Out-of-scope rail.** A Tuscaloosa page listed Mississippi and Arizona meetings with only a small scope note. Fixed: widened lists sit in an amber note, and the rail shows the widened scope label.
- **Duplicate meeting.** The same meeting appeared under data centers and Flock. Fixed: duplicates are dropped by date, title and place.
- **Grey and the legend.** The "not recorded" grey was hard to separate from the low end of the scale. The stance caption said red, green and purple were stance-only, but the map had none. Fixed: the caption now says darker grey means more meetings, and that red, green and purple appear only when the record has a for-or-against reading. The grey-scale contrast was not re-measured.
- **Explorer year.** The Year select showed 2024 while the map showed 2022 for a city. Fixed: the select shows the year actually drawn, with a note when a city figure falls back to 2009–2012 or 2022.
- **Quote highlights.** "Safety" was highlighted for the word "cameras", and "Healthcare" inside an agency name was highlighted. Fixed: the cleaner keeps marks only on topic words.
- **Discoverability of the explorer.** The "See the numbers" card had no link. Fixed: it now says "Open the place explorer".

### Round 2

Not run. The fixes above were lint-checked, built, and their screenshots re-shot. They were not scored by an independent reviewer. The scores in `scores.json` remain round 1 values.

## Screenshots

Screenshots are at `/design-lab/grok/shots/`. All 27 were re-shot on 2026-12-06 from the rebuilt bundle at the final code (`useUpcoming.ts` type fix included). Round 1 was scored on shots taken before the round-1 fixes, so **the round-1 scores still describe the older screenshots, not the current build.** Nothing has been re-scored since.

- Search: [1440](/design-lab/grok/shots/search-1440.png), [768](/design-lab/grok/shots/search-768.png), [390](/design-lab/grok/shots/search-390.png), [Tuscaloosa 1440](/design-lab/grok/shots/search-scoped-1440.png)
- Map: [1440](/design-lab/grok/shots/map-1440.png), [768](/design-lab/grok/shots/map-768.png), [390](/design-lab/grok/shots/map-390.png), [Tuscaloosa 1440](/design-lab/grok/shots/map-scoped-1440.png)
- Stories: [1440](/design-lab/grok/shots/stories-1440.png), [768](/design-lab/grok/shots/stories-768.png), [390](/design-lab/grok/shots/stories-390.png), [Tuscaloosa 1440](/design-lab/grok/shots/stories-scoped-1440.png)
- Place explorer: [nation](/design-lab/grok/shots/map-explorer-nation-1440.png), [Alabama](/design-lab/grok/shots/map-explorer-state-1440.png), [Tuscaloosa county](/design-lab/grok/shots/map-explorer-county-1440.png)

Note on the screenshot run: the shoot script's fixed 2-second wait was not always long enough. Two 1440 shots (`stories-1440`, `map-explorer-county-1440`) first caught the "Loading…" fallback, and an earlier run caught a 404 page because the preview server had no build. The final set was taken with a temporary driver outside the repo. It is `tools/design-lab/shoot.mjs` plus a wait for the page text to clear "Loading" and for `main` to fill. The driver was removed afterward and is not in the branch. Every shot is now a rendered page, not a fallback.

## Checks

| Check | Result | Note |
|---|---|---|
| `tsc --noEmit` | pass | Re-run on the final tree. It had failed on `useUpcoming.ts` (a `meeting` null-check after use), which is fixed. |
| eslint on `src/pages/design-lab`, `src/App.tsx` | pass | Re-run on the final tree. |
| `vite build` | pass | Built to a temp directory. `npm run build` was not run here. It writes into `api/static`, which is gitignored. |
| axe-core, WCAG 2.2 AA (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`) | 0 violations at 1440 and 390 on search, map, stories, and the map's numbers view (8 runs) | Re-run on the final build. |

## Recommendation

**`stories`**, provisionally. It has the highest mean of the three (6.5 against 6.2 for `search` and 5.7 for `map`). It has the strongest editorial lead, and the address search sits above the fold. It is not yet a 9-level concept.

Known weaknesses:

- **Mobile.** Phone pages are long, and the map needs a state picker to be usable. The state `<select>` is there, but it sits below the map.
- **National stance map.** Every state shows grey. Production's `/api/topics/100001/state-map?side=public` has no side counts (every row has `public_for_meetings` and `public_against_meetings` at 0), so the national map cannot show stance. The concept shows meeting counts only.
- **Explorer placement.** The place explorer lives on the map concept. Search and stories link to it rather than embed it.
- **Production gaps.** `default-proposition`, `divergence` and `recorded-meetings/by-state` return 404 on production. The concepts render without them.

## What the brief asked for that is not done

- A second and later independent review. Without it, nothing shows a score above 7, and the 9+ bar is not met.
- `npm run build` (the full script, which writes into the gitignored `api/static`). The equivalent `vite build` passed to a temp directory.
- The later blind cross-judgement and the merge into `chore/<issue>-design-lab-compare`. Those are for the later chat.
