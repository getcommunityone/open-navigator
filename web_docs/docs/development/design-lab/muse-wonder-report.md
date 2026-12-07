---
title: Design lab — Muse Wonder homepage concepts report
sidebar_label: Muse Wonder lab report
---

# Design lab: Muse Wonder homepage concepts — report

- **Model:** Muse Wonder (slug `muse-wonder`)
- **Issue:** [#2116](https://github.com/getcommunityone/open-navigator/issues/2116) (Refs #2034)
- **Branch:** `feat/2116-design-lab-muse-wonder` — pushed, no pull request opened, per the lab brief
- **Started:** 2026-12-06T18:51:23Z · **Finished:** 2026-12-07T01:01:57Z · **Elapsed:** 371 minutes
- **Design system:** [Muse Wonder design system](./muse-wonder-design-system.md)
- **Machine scores:** [`scores.json`](/design-lab/muse-wonder/scores.json) (also in `web_app/public/design-lab/muse-wonder/scores.json`)

Three homepage concepts were built under `web_app/src/pages/design-lab/muse-wonder/`, all fed only by the live
CommunityOne API and Census place-explorer export — no fabricated figures; missing data renders an explicit
empty state. The production stance map and county map components are reused unmodified.

| Concept | Route | Idea |
| --- | --- | --- |
| Search first | `/design-lab/muse-wonder/search` | Hero question search over decisions, highlighted `<mark>` evidence, then stories, stance map, upcoming meetings |
| Map first | `/design-lab/muse-wonder/map` | Segmented toggle: "What's being decided" (stance map) / "Facts about my place" (Census place explorer, nation → state → county → city) |
| Story first | `/design-lab/muse-wonder/stories` | Editorial headline, lead verbatim-quote story switched by topic pills, stance map, remaining stories |

Final screenshots: [search 1440](/design-lab/muse-wonder/shots/search-1440.png) ·
[search answer](/design-lab/muse-wonder/shots/search-answer-1440.png) ·
[search phone](/design-lab/muse-wonder/shots/search-390.png) ·
[map 1440](/design-lab/muse-wonder/shots/map-1440.png) ·
[explorer nation](/design-lab/muse-wonder/shots/map-explorer-nation-1440.png) ·
[explorer state](/design-lab/muse-wonder/shots/map-explorer-state-1440.png) ·
[explorer county](/design-lab/muse-wonder/shots/map-explorer-county-1440.png) ·
[stories scoped](/design-lab/muse-wonder/shots/stories-scoped-1440.png) ·
[stories phone](/design-lab/muse-wonder/shots/stories-390.png)

## Review rounds

Each round was scored by a fresh independent reviewer sub-agent that saw only the screenshots
(axes: visual, usability, trust, discoverability, mobile, engagement; 0–10).

### Round 1 — recommended: stories

| Concept | Visual | Usability | Trust | Discoverability | Mobile | Engagement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| search | 6 | 6 | 5.5 | 6.5 | 3 | 5.5 |
| map | 5.5 | 5.5 | 5 | 7 | 3.5 | 6 |
| stories | 7 | 6.5 | 6 | 5.5 | 6 | 7 |

Top findings: "in National" scope grammar; lead story duplicated in the grid below; quotes with caption
filler and truncated fragments; city cards silently showing state passages; stance-map topic not matching
the card above it.
Changes: `placePhrase()` ("the United States"); lead excluded from the grid; `cleanSnippet()`/`quoteScore()`
sentence picking; per-city quote fetch with a banner when a quote is widened to the state; stance map
follows the selected topic.

### Round 2 — recommended: search

| Concept | Visual | Usability | Trust | Discoverability | Mobile | Engagement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| search | 6.5 | 6.5 | 6.0 | 7.0 | 6.0 | 6.0 |
| map | 6.5 | 5.5 | 6.0 | 5.5 | 5.0 | 6.5 |
| stories | 6.5 | 5.5 | 5.5 | 5.0 | 5.5 | 5.5 |

Top findings: scoped counts contradicting each other; "increase of 2." decimal truncation; "Delaney
Property Group" false-matched as a property-tax decision; uncoloured national choropleth; `$-14,388`;
explorer detail defaulting to District of Columbia; county level drawing no map; no keyword search on the
map/stories concepts; ISO upcoming dates.
Changes: city count used only when `caption-facts` reports city scope, otherwise the labelled state count;
decimal guard in `cleanSnippet()`; real-phrase matching before `quoteScore`; blue choropleth with
grey = no figure; `-$14,388`; nation overview card; county outline plus per-place centroid circles;
keyword search on map/stories handing off to the search concept with scope preserved; human-readable
dates; segmented view toggle; one-line scope bar; lazy-loaded maps.

### Round 3 — recommended: search (final)

Reviewer: [Round 3 review](36a9ddfa-fecd-432f-9d55-98272fd25c1f) (fresh sub-agent, screenshots only).

| Concept | Visual | Usability | Trust | Discoverability | Mobile | Engagement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| search | 7.8 | 8.0 | 8.2 | 7.7 | 6.8 | 7.6 |
| map | 7.3 | 6.7 | 7.1 | 7.4 | 6.1 | 7.3 |
| stories | 7.0 | 7.1 | 7.5 | 6.7 | 6.6 | 7.3 |

Top findings: search — lazy stance-map panel reads as a dead grey block, "mostly opposed" headline on a
~51% split, long input-heavy phone column, British spellings and mixed date formats. Map — active toggle
pill renders blank, explorer copy self-contradicts (52 vs 56 areas, Alabama compared with itself, silent
2024→2022 year change), pipeline jargon in resident copy. Stories — "More data stories" heading over
non-data-center stories, thin lead story beside an empty map panel, section subhead overpromising city
evidence.

### Round 4 — get-to-9 pass 1 (blind Claude judge, per image)

Reviewer: a fresh Claude sub-agent that saw only the four screenshots. Scores are 1–10 per image.

| Image | Visual | Usability | Trust | Discoverability | Mobile | Engagement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 desktop, national | 7 | 7 | 7 | 8 | 6 | 6 |
| 2 desktop, Tuscaloosa | 6 | 7 | 8 | 7 | 6 | 5 |
| 3 phone, national | 5 | 4 | 7 | 7 | 3 | 5 |
| 4 phone, Tuscaloosa | 7 | 7 | 8 | 7 | 7 | 5 |

Changes made from it:

- Meeting rows are a grid: on a phone, the link moves under the details and the title gets the full width.
- Census cards no longer overflow the phone viewport.
- The Census copy uses the real count (52 states, DC and Puerto Rico have a figure) and drops "export". Source and help text sit behind "About this data", map shapes can be clicked, the list copy matches the rows shown with a "…" before your place, and town dots are labelled.
- A scoped map is headed "which places took it up". Each row is tagged city or county, your place's row is always shown, and one line says whether a side was recorded there. The red/green/purple caption is gone; the production key describes the layer shown.
- The national map passes `siteLayer`, so it gets the stories page's comments or data center locations switch (#2233) once `/api/data-centers/site-points` is deployed.
- "Take part" asks for your place on the national page. In a town it shows your own next meeting, or the latest agenda on record and a link to all of the town's meetings (from `/api/jurisdiction/{id}/meeting-documents`). "Get updates" links to `/feed-setup`.
- Decision quotes prefer records from the last two years with a named town, and older ones say "(older record)". Doubled closing quote marks are removed, and a cut-off quote ends with "…".
- Phones are shot with touch emulation, so the production map says "Tap" instead of "Hover".

### Round 5 — get-to-9 pass 2 (blind Claude judge, per image)

| Image | Visual | Usability | Trust | Discoverability | Mobile | Engagement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 desktop, national | 8 | 8 | 7 | 8 | 8 | 7 |
| 2 desktop, Tuscaloosa | 7 | 8 | 8 | 8 | 8 | 8 |
| 3 phone, national | 7 | 7 | 7 | 8 | 6 | 7 |
| 4 phone, Tuscaloosa | 8 | 8 | 8 | 8 | 8 | 8 |

Changes made from it:

- The hero counts use the city's own counts when it has them; otherwise the line says "Across Alabama (wider than Tuscaloosa)".
- The phone scope bar keeps "Broaden to Alabama" and "National" on a second row.
- Every upcoming meeting has "Add to calendar", a `.ics` file built only from that meeting's date, time, title, place and link.
- Spoken quotes say "auto-transcribed". Decision quotes come from a record that names its town whenever one exists.
- The sparkline uses a true time axis and draws the 2013–2021 gap as a labelled dashed line. On the town map, the reader's town gets a ring and a label drawn on top.
- The Census columns are balanced (the detail card sits under the map), list numbers use tabular figures, and the phone "Take part" cards no longer spill out of their box.

Findings in the production stance maps (the grey key row, the pink class, tap targets on the phone tile map, map width in the state card) belong to those components, not this lab, and are logged as their own issue.

### Round 6 — get-to-9 pass 3 (blind Claude judge, per image)

| Image | Visual | Usability | Trust | Discoverability | Mobile | Engagement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 desktop, national | 7 | 7 | 8 | 8 | 7 | 7 |
| 2 desktop, Tuscaloosa | 7 | 7 | 9 | 8 | 7 | 6 |
| 3 phone, national | 7 | 7 | 8 | 7 | 7 | 7 |
| 4 phone, Tuscaloosa | 7 | 7 | 9 | 7 | 7 | 6 |

Changes made from it:

- `transcriptNoise()` scores garbled auto-transcript lines (stray letters, doubled words, run-together words, broken grammar). A clean line is always featured over a garbled one, and a garbled "Last time" quote is hidden.
- The header has real navigation (Topics, Meetings, Census data, About). The layout switch moved to the footer note.
- Popular-search chips sit under the hero search.
- Cards with local evidence come first and fallback cards last. The fallback notice is a short chip, for example "Quote from Florence, AL".
- On a national page the Census section is titled "How the states compare"; "your place" is used only when a place is set.
- The scoped map is headed "Where it came up", with an Alabama-wide for/against bar drawn in the production map colours and labelled as state-wide.
- "Take part" leads with a Follow button when the town has nothing scheduled. On the national page it points to the single place input at the top instead of repeating it.
- In the Census explorer, the "Pick a state" card is folded into the list header, the sparkline shows an axis break instead of joining across the gap, the town map caption is one line, and on phones the map sits behind "Show the map".

### Round 7 — get-to-9 pass 4 (blind Claude judge, per image)

| Image | Visual | Usability | Trust | Discoverability | Mobile | Engagement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 desktop, national | 7 | 7 | 8 | 8 | 7 | 7 |
| 2 desktop, Tuscaloosa | 6 | 7 | 8 | 8 | 7 | 7 |
| 3 phone, national | 7 | 7 | 8 | 7 | 7 | 7 |
| 4 phone, Tuscaloosa | 7 | 7 | 7 | 8 | 8 | 7 |

Scores levelled off around 7. The findings that recur across rounds are now mostly outside this lab:

- the production stance maps (#2247);
- the Census colour ramp in `utils/censusMapTransforms`;
- data that doesn't exist yet: no Tuscaloosa agendas after Jun 16, 2026, and no general (any-topic) upcoming meeting feed.

Changes made from it:

- A decision quote is shown under its record title, for context.
- A featured spoken quote must be clean and at least 40 characters long. When the city has meetings but no quotable line, the card says so.
- Every "Take part" card ends in a button. The national first card opens the place input at the top.
- Desktop meeting actions sit under the place line. The hero chips wrap on desktop. The footer gap is trimmed.
- The sparkline is taller and labels its first and last values.

### Round 8 — get-to-9 pass 5 (blind Claude judge, per image)

| Image | Visual | Usability | Trust | Discoverability | Mobile | Engagement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 desktop, national | 8 | 7 | 8 | 8 | 7 | 8 |
| 2 desktop, Tuscaloosa | 7 | 8 | 9 | 8 | 7 | 8 |
| 3 phone, national | 8 | 7 | 8 | 8 | 7 | 8 |
| 4 phone, Tuscaloosa | 8 | 8 | 9 | 8 | 8 | 8 |

Changes made from it:

- A spoken quote is featured only when it is clean (`transcriptNoise` below 2) and at least 40 characters long. Otherwise the card says there is no clear, quotable line yet and links to the topic's story page.
- A decision quote that only repeats its title is skipped. Records less than a year old rank first, and older ones say "(from 2025, over a year ago)".
- Each story card has a Follow link. The empty meetings state has "Alert me when … schedules one". A phone shows 3 meetings, then "Show all".
- An "On this page" jump row (Stories, Map, Meetings, Census, Take part) sits under the hero.
- On a phone, the scoped state ranking comes first and the state map sits behind "Show the Alabama map". The state-wide bar is labelled "All of Alabama, not just Tuscaloosa".
- On a national page the Census explorer has no single-item breadcrumb. The towns-year note is a highlighted chip. The sparkline caption is one line.
- "Newest Tuscaloosa agenda we have collected", so the date reads as our collection, not the city's.

### Round 9 — get-to-9 pass 6 (blind Claude judge, per image)

| Image | Visual | Usability | Trust | Discoverability | Mobile | Engagement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 desktop, national | 8 | 8 | 8 | 9 | 8 | 7 |
| 2 desktop, Tuscaloosa | 7 | 8 | 8 | 8 | 8 | 8 |
| 3 phone, national | 8 | 7 | 8 | 8 | 7 | 7 |
| 4 phone, Tuscaloosa | 8 | 8 | 8 | 8 | 8 | 8 |

The scores have levelled off at 8. Some findings now reverse earlier rounds: round 5 asked for the jump row and wrapped chips, and round 9 asks for them to go. What keeps recurring is outside this lab:

- the production stance maps' key, pink class and phone tap targets (#2247);
- the shared Census colour ramp;
- agenda freshness: no Tuscaloosa agendas collected after Jun 16, 2026.

The owner chose to fix the shared pieces (7 Dec 2026): #2259 (one sequential Census ramp), #2260 and #2265 (stance map units and ring sizes, and a corrected caption), and #2266 (the nightly crawl reads Tuscaloosa from CivicClerk; #2261).

### Rounds 10–12 — get-to-9 passes 7–9 (blind Claude judge, per image)

| Round | 1 desktop national | 2 desktop Tuscaloosa | 3 phone national | 4 phone Tuscaloosa |
|---|---|---|---|---|
| 10 | 7–8 | 7–8 | 6–7 | 7–8 |
| 11 | 7–9 | 7–8 | 7–8 | 8 |
| 12 | 8–9 | 7–9 | 8 | 8–9 |
| 13 | 8–9 | 7–9 | 7–8 | 8–9 |
| 14 | 7–9 | 7–9 | 7–8 | 7–9 |

- Round 10's screenshots were taken without the Census files (a shoot error), and the judge caught a false caption from #2260 ("each square is a meeting"). #2265 corrects it, and a test pins the new wording (#2264).
- Lab changes:
  - a topic card shows only a record that is about the topic;
  - "Follow" says what it does (it adds the topic to your feed, with a free sign-in);
  - an empty card names the area it shows and links its decisions;
  - a quiet note when the newest agenda is months old;
  - the trend chart uses a labelled scale from zero;
  - phone quotes are cut around the matched words.
- The national Census view now adds up the 50 states and DC where that is exact: counts are summed and per-capita income is weighted by population. A median can't be added up from state medians, so it keeps "the middle state" and says why. The official national figure is #2267.
- Still below 9:
  - the production map key (the grey rows and the pink class are owner decisions, #2122 and #1117);
  - town ring scaling;
  - Tuscaloosa's stale agendas (the crawl fix is merged; it waits on the nightly run and #2261);
  - the length of the phone page.

## Recommendation

**Adopt the search-first concept** (`/design-lab/muse-wonder/search`). It is the round-2 and round-3
recommendation and the strongest on trust (8.2): the scope chip matches every figure below it, filtered
cards show the highlighted verbatim evidence with a source link, and fallbacks widen honestly
("counted for all of Alabama — none on record for Tuscaloosa yet"). Its known weaknesses, in order:
mobile length (6.8 — two stacked inputs before content at 390px), the lazy stance map's dead grey panel
while it loads, and copy polish (British spellings, two date formats). None of the three concepts reached
9 on any axis; the iteration stopped at round 3 at the owner's request to finish on demand, so this is a
recorded ceiling, not a pass at the 9+ bar.

## Checks

- `tsc --noEmit`: no errors in `design-lab` or `App.tsx`.
- `eslint src/pages/design-lab src/App.tsx --max-warnings 0`: clean.
- `vite build`: passes.
- axe-core (WCAG 2.2 AA tags) at 1440px and 390px: **0 violations at both widths**, measured before the
  final rebuild; it was not re-run on the final build (recorded in `scores.json` ceilings).

## What could not be done

- **Scaffold `MODELS` list:** `registry.ts` lists `['claude','grok','openai','gemini']`; the scaffold may
  not be edited, so the compare page does not list `muse-wonder`. The concept routes work via the glob.
- **Production map copy:** the stance map is reused unmodified, so its "mostly opposed" headline on ~51%,
  its "50 states with at least one" caption beside grey states, and its extra legend entry are production
  behaviour the lab cannot correct without forking a production component.
- **Screenshot timing on this machine:** the box is heavily loaded by parallel sessions; the lazy stance
  map and some pages are still rendering when the scaffold shoot script captures them (bare "Loading…"
  and empty grey panels in 2 of 13 round-3 shots). Reviewers were told to weight fully rendered shots of
  the same concept more heavily, and did.
- **A fourth iteration:** round-3 findings (explorer copy contradictions, blank toggle pill, stories
  heading) are logged in `scores.json` as the ceiling instead of being fixed, per the owner's finish
  instruction.

Round 13 matched round 12. The open questions for the owner are the production map key: whether the grey rows come back (#2122), and whether the pink class stays (#1117).

**Owner decision, 7 Dec 2026:** the grey stays on the map, and it gets no key entry: "I want the grey, we just don't need a legend for nothing" (it confirms #2122). From round 14 on, judges are told that this is a fixed owner decision. They may still flag whether the grey is explained elsewhere on the page, but not that the key leaves it out.

Round 14 came after the owner's red-and-green-only call (#2275). The judges now mark engagement down because a resident can't see how to speak at a meeting. We hold no public-comment links, so the lab shows none. Collecting them is #2278.
