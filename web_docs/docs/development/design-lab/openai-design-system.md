---
title: Design lab — openai design system
description: Tokens, components, layouts, accessibility and sources for the GPT 6.2 Sol (openai) homepage concepts in the design lab (#2115, refs #2034).
---

# Design lab: the openai design system

Issue: [#2115](https://github.com/getcommunityone/open-navigator/issues/2115), part of the design lab
[#2034](https://github.com/getcommunityone/open-navigator/issues/2034). Code: `web_app/src/pages/design-lab/openai/`.
Every rule lives in `lab.css` under `.lab-openai`, so nothing leaks into the rest of the site and
`tailwind.config.js` is unchanged. Report: [openai report](./openai-report.md).

The idea in one line: **an editorial record, not a dashboard.** Warm stone neutrals and hairlines carry the page; a
serif headline sets the tone; counts sit in a monospace face so they read as records; colour is kept for meaning
(brand teal for actions, stance colours on the stance map, blue for Census numbers, yellow for matched words).

## Tokens

### Colour

| Token | Value | Tailwind equivalent | Use |
| --- | --- | --- | --- |
| `--lo-ink` | `#1c1917` | `stone-900` | Body text, headings, selected pill and scope chip |
| `--lo-ink-2` | `#44403c` | `stone-700` | Secondary text, pill text |
| `--lo-muted` | `#57534e` | `stone-600` | Captions, attributions, eyebrows |
| `--lo-hair` | `#e7e5e4` | `stone-200` | Card borders, dividers (decorative, not a boundary that conveys meaning) |
| `--lo-hair-strong` | `#d6d3d1` | `stone-300` | Control borders |
| `--lo-canvas` | `#fafaf9` | `stone-50` | Page background |
| `--lo-surface` | `#ffffff` | `white` | Cards, controls |
| `--lo-action` | `#115e59` | `primary-700` | Primary buttons, links, the brand mark |
| `--lo-action-hover` | `#0f4c47` | — | Primary hover (darker than `primary-700`) |
| `--lo-focus` | `#1d4ed8` | `blue-700` | Focus ring (3 px outline, 2 px offset) |
| `--lo-mark` | `#fde68a` | `amber-200` | Matched words in quotes (`<mark class="lo-hit">`) |
| `--lo-data-1…6` | `#e8f0fa` `#c4d7ee` `#8fb4dd` `#5a8bc6` `#2f62a6` `#173f7a` | — | Census choropleth, low to high; a region with no figure is flat `#e7e5e4` with its own legend chip |
| widened note | `#7c2d12` on `#fff7ed`, border `#fed7aa` | `orange-900` / `orange-50` / `orange-200` | "Too few to count alone, so this shows all of Alabama" |

`primary-600` (`#0f766e`) is the brand teal of the live site. Here it appears only as the stance colour "Spoke
for", inside the reused production stance maps. Controls use `primary-700` (`#115e59`) instead, so a teal button
never reads as a stance.

### Stance colours (the stance map only)

These come from the production `storyColors.ts` through the reused `StoryStatesMap`, `StoryCountyMap` and
`TopicCountyMap`; the lab does not restyle them.

| Meaning | Colour |
| --- | --- |
| Spoke against | `#B4443F` |
| Spoke for | `#0F766E` |
| Took no side | `#8E6C9E` |
| No side known | production greys |

Rule: stance colours are never used for anything else. The Census map, rank bars and sparklines use the blue ramp,
so "darker" on the numbers view never looks like "more against".

### Type

| Role | Face | Size / weight |
| --- | --- | --- |
| Display (h1, h2, lead headline) | Playfair Display (`.lo-display`) | 40–56 px h1 desktop, 32–36 px phone; 28–32 px h2; 600–700 |
| Body and UI | Source Sans 3 | 16 px body, 15 px buttons, 14 px pills and chips, 13 px notes |
| Counts, eyebrows, dates | IBM Plex Mono (`.lo-mono`, `.lo-count`, `.lo-eyebrow`) | Eyebrow 12 px uppercase +0.06 em; counts 28–40 px 600 with tabular numerals |
| Pull quotes | Playfair Display roman, 18 px (24 px lead) | 1.45 line height |

All three faces are already loaded by the site; no new font files.

### Space, radius, elevation

- Spacing follows Tailwind's 4 px scale. Sections are 64 px apart on desktop, 40 px on phone; card padding 20–24 px
  (16 px phone); page gutter 24 px (16 px phone); content width 1200 px.
- Radius: `--lo-radius-sm` 6 px (buttons, notes), `--lo-radius` 10 px (cards, map frame), `--lo-radius-lg` 16 px
  (hero composer panel), 999 px for pills, chips and the search composer.
- Elevation: two levels only. `--lo-shadow-1` (1 px hairline plus a 1–2 px soft shadow) for cards, the search
  composer and the view switch; `--lo-shadow-2` is reserved for overlays (none ship in these concepts yet).
  Everything else is flat with hairlines.

## Components

| Component | Where | Notes |
| --- | --- | --- |
| Lab ribbon | `Shell.tsx` | Black strip: "Design lab, GPT 6.2 Sol entry. A concept, not the live homepage." with links to the other two concepts, keeping the scope |
| Header | `Shell.tsx` | Sticky, C1 mark + CommunityOne wordmark, nav (Search, Map, Stories, Data, About), "Take part" primary button; phone: Menu button (`aria-expanded`, `aria-controls`) opens the same links |
| Address search | `parts.tsx` `AddressSearch` | Pill composer, 44 px input, "Find my area" button; always followed by "We use your address once to find your area. It isn't stored."; errors in a polite live region |
| Scope chip | `parts.tsx` `ScopeChip` | Dark chip = place in view; one button per wider scope ("All of Alabama", "National") so broadening is one click |
| Topic pills | `parts.tsx` `TopicPills` | One horizontally scrolling row; buttons (`aria-pressed`) when they filter in place, links (`aria-current`) when they navigate |
| Story card | `sections.tsx` `StoryCard` | Eyebrow topic, mono count + plain label ("93 public meetings discussed data centers"), "Counted for all of Alabama" line, widened note when the city had too few, verbatim quote with highlights, attribution and source chip |
| Evidence | `sections.tsx` `Evidence` | `<figure>` + `<blockquote>`; matches rendered by `Marked` as React `<mark>` elements, never raw HTML; source chip opens the official record in a new tab with screen-reader text saying so |
| Upcoming meeting row | `sections.tsx` `UpcomingMeetings` | Date block (month, day, weekday), title, place, time, topic, "Last time" quote, official agenda/livestream link, link to the last discussion; soonest first |
| Take part | `sections.tsx` `TakePart` | Three numbered cards: attend a meeting, follow a topic, see the numbers |
| Citation list | `search.tsx` | Numbered `lo-cite-n` badges in answers link to a sticky Sources list |
| Stance map frame | `StanceMap.tsx` | Production maps fed exactly as the live homepage feeds them, inside a lab card; links point back at the lab route with `?state=` |
| Place explorer | `PlaceExplorer.tsx` | Grouped measure select, year select, "Go to a county/city" select, breadcrumbs, blue choropleth with legend, region card (value, true rank, parent comparison, change since first year, sparkline with gaps, source table), ranked list (phone: top 5 + chosen row pinned) |
| Place facts | `PlaceFacts.tsx` | Four NerdWallet-style label-above-value cells (income, home value, rent, population), each with its comparison and its Census table |
| Empty and loading | `lo-empty`, `lo-skel` | Plain sentences ("No passage on record to quote for … yet"); skeletons stop shimmering under `prefers-reduced-motion` |

## Layouts

- **Search first** (`/design-lab/openai/search`): centred composer hero, scope chip, topic pills; below, an answer
  column of four topics with numbered citations beside a sticky Sources list (collapses under the answers on
  phone); then meetings, place facts, Take part.
- **Map first** (`/design-lab/openai/map`): headline with the place name, scope chip and address search; a
  two-view switch, "What's being decided" (topic pills, stance map, towns or states ranked by meetings) and
  "Facts about my place" (the place explorer); then stories, meetings, Take part.
- **Story first** (`/design-lab/openai/stories`): a personalise bar (search, scope, topics), a lead article for the
  topic with the most records in scope beside its stance map, three more stories, place facts, meetings, Take part.

Breakpoints: phone under 640 px (one column, 16 px gutters, menu sheet), tablet 640–1023 px (two-column cards,
explorer list under the map), desktop 1024 px and up (explorer list beside the map, sticky Sources).

## Accessibility (WCAG 2.2 AA)

Measured contrast (WCAG relative luminance):

| Pair | Ratio | Needs |
| --- | --- | --- |
| Ink `#1c1917` on white | 17.49:1 | 4.5:1 |
| Ink on canvas `#fafaf9` | 16.74:1 | 4.5:1 |
| Muted `#57534e` on white | 7.63:1 | 4.5:1 |
| Muted on canvas | 7.30:1 | 4.5:1 |
| White on action `#115e59` (buttons) | 7.58:1 | 4.5:1 |
| Action `#115e59` links on white | 7.58:1 | 4.5:1 |
| Ink on mark `#fde68a` | 14.04:1 | 4.5:1 |
| Widened note `#7c2d12` on `#fff7ed` | 8.83:1 | 4.5:1 |
| Search placeholder `#6b6560` on white | 5.74:1 | 4.5:1 |
| Focus ring `#1d4ed8` against white | 6.70:1 | 3:1 (non-text) |
| White ribbon text on ink | 17.49:1 | 4.5:1 |
| Darkest data blue `#173f7a` on white | 10.35:1 | 3:1 (graphics) |
| Stance "against" / "for" on white | 5.47:1 each | 3:1 (graphics) |
| Stance "no side" `#8E6C9E` on white | 4.39:1 | 3:1 (graphics) |

The lightest data blues (`#e8f0fa`, 1.15:1) are below 3:1 against white on purpose: each region has a white
outline against its neighbours, a `<title>` with its name and value, and the ranked list beside the map (buttons,
reachable by keyboard) carries the same numbers as text, so colour is never the only way to read a value.

Other rules: a skip link to the main content; one `h1` per page; every control at least 36 px high and 44 px for
primary actions (WCAG 2.2 target size minimum is 24 px); visible focus on every interactive element; state on
toggles through `aria-pressed` / `aria-current`, not colour alone; maps are `role="img"` with a text summary and
a keyboard-reachable list of the same places; reduced motion respected. The axe-core results are in the report.

## Sources: what was learned and what wasn't copied

Reference sites were studied for structure only. No palettes, typefaces, icons, illustrations or wording were copied.

| Reference | Learned | Not copied |
| --- | --- | --- |
| Perplexity | A centred question composer as the hero; numbered citations tied to a sources list; hairline separation | Its dark theme, its typeface, its "answer engine" wording |
| Ghost | Editorial hierarchy: one bold serif headline, a dek, a pull quote set large | Its themes and colours |
| Linear | Compact header, dense list rows with small status badges | Its gradients, dark palette, product language |
| Airbnb | The pill search composer, the scrolling category strip, location cards, a phone menu sheet, generous touch targets | Its coral palette, Cereal typeface, imagery |
| NerdWallet | Label-above-value stat cells, hairline comparison rows, a visible "how we got this number" line | Its green palette and its rating badges |

Inside the repository the lab reads, without changing: `web_app/CLAUDE.md` (scope label and match evidence rules),
`HomeDataStories.tsx` and `HomeTopicStoryCard.tsx` (how the live homepage feeds the stance maps),
`StoryStatesMap.tsx`, `StoryCountyMap.tsx`, `TopicCountyMap.tsx`, `storyColors.ts`, `api/topics.ts`,
`useTopicReading.tsx`, `useStoryScope.ts`, `lib/highlight.tsx`, `censusMetricGroups.ts`,
`censusMapTransforms.ts`, `CensusDrilldownMapPage.tsx`, `stateFips.ts`, `stateMapping.ts` and the site header's
brand mark. Nothing in `web_app/src/pages/design-preview/` or any other model's design-lab folder was read.
