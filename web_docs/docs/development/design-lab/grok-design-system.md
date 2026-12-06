---
title: Grok 4.7 design system
description: Tokens, components, layout, and accessibility for the Grok design-lab homepage concepts.
sidebar_position: 90
---

# Grok 4.7 design system

Issue [#2118](https://github.com/getcommunityone/open-navigator/issues/2118). The concepts live at `/design-lab/grok/search`, `/design-lab/grok/map`, and `/design-lab/grok/stories`. The folder slug is `grok` so it matches `MODELS` in the shared registry. The model version is Grok 4.7.

Patterns are borrowed from the VoltAgent `awesome-design-md` files read on 6 December 2026. Palettes, typefaces, and wording from those brands are not used.

## Tokens

### Colour

Semantic colours use the existing Tailwind theme. Stance colours are used only for what people said.

| Role | Token | Hex | Use |
|---|---|---|---|
| Action | `primary-700` | `#115e59` | Primary buttons, scope chip, links |
| Action, large | `primary-600` | `#0f766e` | Same hue as 700; not used for small text on white |
| Canvas | stone-50 | `#fafaf9` | Page background |
| Surface | white | `#ffffff` | Cards, header |
| Ink | stone-900 | `#1c1917` | Body and headings |
| Muted | stone-700 | `#44403c` | Secondary text |
| Hairline | stone-200 | `#e7e5e4` | Borders |
| Match | amber-200 | `#fde68a` | `<mark>` highlight, ink text |
| Census low to high | `colorFromT` | blue ramp ending `#172554` | Higher figure is darker blue |
| Missing census | stone-200 | `#e7e5e4` | No figure for that year |
| Spoke against | stance | `#B4443F` | Stance only |
| Spoke for | stance | `#0F766E` | Stance only |
| Spoke, no side | stance | `#8E6C9E` | Stance only |
| No side known | greys | `#D2D8DA` to `#6B777D` | Darker means more meetings |

Green is never used to mean “more” on a Census scale. A change over time is written as “higher” or “lower” in ink, not coloured red or green.

### Type

| Role | Family | Tailwind |
|---|---|---|
| Headlines | Playfair Display | `font-display` |
| Body | Source Sans 3 | `font-sans` |
| Labels, counts, years | IBM Plex Mono | `font-mono` |

Headlines use `text-wrap: balance`. Body size is at least 16px in fields and 14px in secondary lines.

### Space, radius, elevation

| Token | Value |
|---|---|
| Page gutter | 16px |
| Section gap | 56px |
| Card padding | 20px, 32px on a lead story |
| Control height | 44–48px |
| Radius | 9999px pills, 16px cards, 8px fields inside a pill search |
| Elevation | `shadow-sm` on cards only. The header is a hairline, not a shadow |

Content width is 72rem. The map concept widens to the same measure so the map and the ranked list sit side by side.

## Components

### Navigation

A 56px white bar: CommunityOne mark, in-page links, the scope chip, and a Menu button below 768px. The menu is a list of the same links, closed with the `hidden` attribute. This is the compact bar from `design-md/linear.app/DESIGN.md` (`top-nav`, 56px, wordmark and a short link row). The near-black canvas, lavender accent, and charcoal buttons were not copied.

### Address search

One field and a Find button. Suggestions are a listbox. The line under the field says the address is used once to find the area and is not stored. The submitted lookup calls `GET /api/geocode/search?limit=1`. The county is resolved from the city shape, then discarded with the street. This follows the single composer in `design-md/perplexity/DESIGN.md` (`composer`, `search-field`) and the pill search in `design-md/airbnb/DESIGN.md` (`search-bar-pill`). The Rausch orb, segmented Where/When/Who bar, and Perplexity’s graphite buttons were not copied.

### Scope chip

The chip names the place in the URL: National, a state, or `City, State`. One button broadens a single step: city to state (“All of Alabama”), then state to National. A section that counts a wider area says so in its own sentence (“Counted for all of Alabama”) and does not reuse the city chip as the figure’s scope.

### Topic pills

One scrolling row: Data centers, Flock cameras, Taxes, Healthcare, and More. The pressed pill sets `?topic=`. More opens topics from `GET /api/topics` and links to the existing story. Pill geometry follows Perplexity `filter-pill` / `topic-chip`. Sample questions and the teal “NEW” badge were not copied.

### Story cards

Eyebrow, one count with a plain noun (“meetings that mention this topic”), one scope line, a widen note when the count stepped up, a verbatim quote with `<mark>` rendered by `highlightSnippet`, and a source link. The lead story uses a larger Playfair headline. Hierarchy follows Ghost `testimonial-quote` and `publisher-card` in `design-md/ghost/DESIGN.md` (a quote with an underlined source). Inter, the lime and pink accents, and the 96px black closer were not copied.

### Citation chips and trust

The quote footer is the speaker as the record already shortens them (“First L.”), the role, the place, and the date. The source link is “Meeting recording” or “Decision record”. Dollar changes say “not adjusted for inflation”. The stance map’s caption says red, green, and purple are only for what people said.

### Meeting rows

Soonest first. Date, topic, title, place, a cleaned passage, and the government’s own link (`source_url`, new tab). An empty city says so and then lists the state, with that wider scope named. Row rhythm follows Linear `changelog-row` (a hairline between rows, no card-in-card). The dark surface ladder was not copied.

### Maps and the place explorer

The stance map is the production `StoryStatesMap` nationally and `TopicCountyMap` (which draws `StoryCountyMap`) for a state. Their `href` and `onPickState` stay on `/design-lab/grok/…?state=`. Colours for data centers come from the same reading hook the live home uses. Below `lg`, a state `<select>` sits above the map because the squares are small.

The place explorer (map concept, `?view=numbers`) has:

- a measure `<select>` grouped by Income, Housing, Population, Poverty, Education, Work, and Health insurance
- a year `<select>`
- United States, then a state’s counties, then a county’s cities
- breadcrumbs back up
- the value, true rank (“8th of 9”), comparison with the parent, change over time, a sparkline whose axis matches its label and breaks on missing years, and the Census source line
- a ranked list. On a phone: the top 5, the chosen place pinned with its real rank, and a select of every place

There is no national median. A computed middle is “middle of all states, counting DC”. Census colour is the existing blue `colorFromT` ramp. The list-beside-map and category control follow Airbnb `property-card` and `product-tab` in `design-md/airbnb/DESIGN.md`, without photography or the Rausch palette. The label-above-value and plain comparison follow NerdWallet `spec-cell` and `comparison-row` in `design-md/nerdwallet/DESIGN.md`. The green hero, lime ribbon, and Gotham were not copied.

### Empty, loading, and sample states

Loading copy is a sentence (“Loading the count…”). An empty scope says there is no passage or no upcoming meeting. This lab does not show a labelled sample. A failed request says the record could not be loaded.

## Layouts

| Width | Behavior |
|---|---|
| 1440 | Answers in a 48rem column. Map: explorer or stance map, with place cards in two columns. Stories: headline and search on one row, then three story cards. |
| 768 | The in-page links remain. The explorer stacks the list under the map. Story cards become one column below the lead. |
| 390 | Menu button. Search is full width. State and place pickers are 48px selects. Ranked list is the top 5 plus the chosen place. |

## Accessibility

Target: WCAG 2.2 AA.

| Pair | Contrast |
|---|---|
| White on `#115e59` | 7.58:1 |
| `#115e59` on white | 7.58:1 |
| `#1c1917` on `#fafaf9` | 16.74:1 |
| `#44403c` on white | 10.27:1 |
| `#57534e` on white | 7.63:1 |
| `#1c1917` on `#fde68a` | 14.04:1 |
| `#f0fdfa` on `#115e59` | 7.27:1 |
| `#1d4ed8` on white | 6.70:1 |

Controls are at least 44px tall. The search box is a combobox with a listbox. The map view switch is a tablist. The Census map is an image with a label; the ranked list is the keyboard and screen-reader path for the same places. Focus uses a 3px `#115e59` outline. The page has one `main` (`#main-content`) and a skip link.

## Sources

| Pattern | File | Not copied |
|---|---|---|
| Answer, source row, search field, topic chips | `design-md/perplexity/DESIGN.md` | pplxSerif, graphite buttons, teal radial glow, market sparklines in green and red |
| Quote hierarchy and story cards | `design-md/ghost/DESIGN.md` | Inter, lime and pink, 96px display, black closer |
| 56px nav and hairline rows | `design-md/linear.app/DESIGN.md` | `#010102` canvas, lavender `#5e6ad2` |
| Map with place cards and two view tabs | `design-md/airbnb/DESIGN.md` | Rausch `#ff385c`, photography, Cereal |
| Plain figures, rank, and comparison | `design-md/nerdwallet/DESIGN.md` | Green gradient hero, lime ribbon, Gotham |
