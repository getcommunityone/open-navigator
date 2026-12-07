---
title: Design lab, Claude design system
description: Tokens, components, layouts, accessibility and the stance colour rule behind the Claude design-lab homepage concepts (#2114).
---

# Design lab: Claude design system

This is the system behind the three homepage concepts at `/design-lab/claude/search`, `/design-lab/claude/map` and
`/design-lab/claude/stories` ([#2114](https://github.com/getcommunityone/open-navigator/issues/2114)). The code
is in `web_app/src/pages/design-lab/claude/`. Every style lives in `lab.css`, scoped under `.lab-claude` with a
`c1-` class prefix, so nothing reaches the live site. `tailwind.config.js` is unchanged.

## Sources

The concepts borrow patterns from the [awesome-design-md](https://github.com/VoltAgent/awesome-design-md) reference
files. Each concept's source file names its references at the top.

| Reference | Taken | Not taken |
|---|---|---|
| Perplexity | One question with a composer-style search box, filter pills, an answer with numbered source chips and a sources list beside it | Its colours and dark theme. The file doesn't document how citations look inside an answer, so that pattern is our own. |
| Ghost | The kicker, headline and pull-quote hierarchy, story cards, and a closing band | Membership and subscription patterns |
| Linear | Dense, one-line meeting rows with a date block | The dark UI and command palette |
| Airbnb | The pill-shaped search, a category row, and location cards beside a map | Map styling, which the file says it doesn't capture. The map is the production stance map, reused unchanged. |
| NerdWallet | The label above each figure, ranked comparison rows, and hairline tables | Ratings stars and affiliate layouts |

## Tokens

| Token | Value | Use |
|---|---|---|
| `--c1-ink` | `#1c1917` | Text, the selected pill, the scope chip, the Take part band |
| `--c1-ink-2` | `#44403c` | Secondary text |
| `--c1-muted` | `#57534e` | Labels, notes, captions |
| `--c1-line` / `--c1-line-2` | `#e7e5e4` / `#d6d3d1` | Hairlines, card and input borders |
| `--c1-canvas` / `--c1-paper` | `#faf9f7` / `#ffffff` | Page background / cards |
| `--c1-brand` / `--c1-brand-ink` | `#0f766e` / `#115e59` | CommunityOne buttons / links |
| `--c1-mark` | `#fde68a` | Background of the matched words in a quote |
| `--c1-wider` / `--c1-wider-wash` | `#92400e` / `#fffbeb` | The note that a figure covers a wider place than the page |
| `--c1-focus` | `#1d4ed8` | 3 px focus ring |
| `--c1-serif` | Playfair Display | Display type, headlines, big figures |
| `--c1-sans` | Source Sans 3 | Body text and controls |
| `--c1-mono` | IBM Plex Mono | Eyebrows, kickers, citation numbers, dates |

The type scale runs: display 34 to 56 px (clamped); h1 26 to 34 px; h2 23 to 28 px; body 17 px (16.5 px on a phone);
notes 14 to 15 px. Big figures are 40 px serif with tabular numbers. Corners are 10 px on controls and 16 px on
cards. Pills and buttons are fully rounded, at least 40 px tall, and 44 px where they are the main tap target.

## Components

All components are in `ui.tsx` unless named otherwise.

- **`AddressSearch`**: the address goes once to the site's geocoder and becomes `?state=&city=`. The note under the
  box says "Used once to find your area, then discarded. Not stored, and not put in the link."
- **`ScopeBar`**: a dark chip names the scope in effect ("Tuscaloosa, Alabama"). Buttons beside it broaden it in one
  click: "All of Alabama", then "National".
- **`TopicPills`**: one row with the same four pills on every view (Data centers, Flock cameras, Local taxes,
  Healthcare), then a "More topics" link. On a phone the row scrolls sideways.
- **`StoryCard`**: an eyebrow, the count with a plain label ("At least" when the source returned fewer records than
  it matched), and the figure's own scope. Then a quote with its marks, the speaker in "First L." form or unnamed,
  the place and date, and a source link.
- **`FigureScope`**: when a figure covers a wider place than the page, it says so in the amber note ("Showing
  Alabama", "No Tuscaloosa decisions mention 'property tax' yet, so this counts all of Alabama").
- **`Marked`**: the API sends `<mark>` around matched words. This splits the string into React elements; nothing
  uses `dangerouslySetInnerHTML`.
- **`MeetingRows`**: upcoming meetings, soonest first. A meeting listed under both topics appears once, with both
  tags. Each row carries its official source link.
- **`TakePart`**: three steps (attend, follow, see the numbers). When the next meeting is outside the scope, it says
  so.
- **`StatePicker`**: every state in a list, under each stance map, because the map's targets are small on a phone.
- **`PlaceExplorer`** (`PlaceExplorer.tsx`):
  - A measure picker grouped by theme, a year picker, a place picker and an address box.
  - Breadcrumbs from United States to state, county and city.
  - A choropleth and a ranked list, which on a phone shows the top 5 plus the chosen place pinned with its true rank.
  - A region card with the value, rank, parent comparison, change ("not adjusted for inflation"), a sparkline that
    breaks across missing years, and the source line.
- **`PlaceFacts`** (`PlaceFacts.tsx`): three Census figures for the scope, each with its year, rank and parent
  comparison.

Quotes are cleaned in `text.ts`:

- Filler words, `>>`, bracketed notes, stutters and repeated ellipses are removed.
- A quote starts at a sentence start and ends at a sentence end, or with one ellipsis where the record is cut.
- Marks inside a longer word, or on part of a name ("Healthcare Authority"), don't count as matches.
- A passage is not shown when it is mostly capitals, looks like a caption error, or mentions a sensitive personal
  trait. Ethnicity, religion, health, immigration, family and arrest are covered.

## Layouts

| Width | Layout |
|---|---|
| 1440 | 1200 px content column. Search first puts the answer beside a 340 px sources column. Map first puts the map beside a 380 px side column. Story first runs the lead text beside the lead map. Lower sections use two columns. |
| 768 | Single column, plus the menu button. Story grids keep two columns. The explorer's controls wrap to three columns with the address box on its own row. |
| 390 | One column with 16 px gutters. The header folds into a Menu button (`aria-expanded`, closes on Escape). Pills scroll sideways. Meeting rows drop their link under the title. The ranked list shows the top 5 plus the chosen place. |

## Accessibility

- axe-core (`@axe-core/playwright`, WCAG 2.0, 2.1 and 2.2 A and AA tags) reports no violations on any of the three
  concepts, or the explorer's city level, at 1440 and 390.
- Each page has a skip link, one `main` landmark, labelled `nav` regions, `role="search"` forms, labelled selects,
  `aria-pressed` pills and segments, and `aria-current` on breadcrumbs and chosen places. Polite live regions
  announce scope changes and the region card.
- The choropleth has a text label and its ranked list holds every figure. The sparkline has an `aria-label` with the
  first and last values and its gaps.

Contrast ratios (WCAG 2.2 AA needs 4.5:1 for body text):

| Pair | Ratio |
|---|---|
| Ink `#1c1917` on canvas `#faf9f7` | 16.62 |
| Muted `#57534e` on canvas | 7.25 |
| Muted on paper `#ffffff` | 7.63 |
| Ink-2 `#44403c` on paper | 10.27 |
| Link `#115e59` on paper | 7.58 |
| White on brand button `#0f766e` | 5.47 |
| Wider-scope note `#92400e` on `#fffbeb` | 6.84 |
| Ink on mark `#fde68a` | 14.04 |
| Take part body `#d6d3d1` on ink | 11.74 |
| Placeholder `#78716c` on paper | 4.80 |
| Citation chip `#115e59` on `#e7f1f0` | 6.59 |
| White on the scope chip (ink) | 17.49 |

## Stance colour rule

The stance maps are the production `StoryStatesMap`, `StoryCountyMap` and `TopicCountyMap`, reused unchanged. They
are fed exactly as the home cards feed them, with `href` pointed at the lab route. Their colours come from
`components/home/storyColors.ts`:

- against: `#B4443F`;
- for: `#0F766E`;
- no side: `#8E6C9E`;
- meetings where no side is known: greys, darker for more meetings.

Every scale that isn't about stance uses blue. That covers the Census choropleth ramp (`#e3eef9` to `#1d4f91`),
the ranked-list bars and the sparkline. Grey `#ecebe8` marks "no figure". Green is never used to mean "more".
The brand teal matches the "for" colour, so the lab uses it only on buttons and links, never as a data fill.
