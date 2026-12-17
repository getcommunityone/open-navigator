---
title: "Design system — Muse Wonder design lab"
sidebar_label: "Muse Wonder design system"
description: "Tokens, components, layouts, accessibility and stance-colour rule for the Muse Wonder homepage concepts (#2116)."
---

:::caution Retired
The design lab at `/design-lab` was retired in #4211; the old address goes to the home page. Kept for the record.
:::

# Muse Wonder design system

One system behind all three concepts (`search`, `map`, `stories` at `/design-lab/muse-wonder/…`). A warm-paper
editorial system: the record is the hero, so colour is spent only where it means something.

## Tokens

### Colour (semantic → existing Tailwind values)

| Token | Value | Source / use |
|---|---|---|
| `--mw-teal` | `#0f766e` | Tailwind `primary-600` — primary action, links' accent, "Spoke for" (stance only on maps) |
| `--mw-teal-dark` | `#115e59` | Tailwind `primary-700` — hover, eyebrows |
| `--mw-teal-soft` | `#ecfdf5` | Take-part band, scope chip wash |
| `--mw-paper` | `#fbf9f5` | Page canvas (warm paper, not a brand palette copy) |
| `--mw-card` | `#ffffff` | Cards |
| `--mw-ink` | `#1c1917` | `stone-900` body/headings |
| `--mw-muted` | `#57534e` | `stone-600` secondary text — 7.5:1 on paper |
| `--mw-line` | `#e7e0d4` | Hairlines |
| Census blue | `#2563eb` → `#1d4ed8` | Choropleth/sparkline only; blue never means a side |
| Match highlight | `#fef08a` | `<mark>` evidence highlight |

### Type

Playfair Display (`font-display`) for headlines, Source Sans 3 (`font-sans`) for UI/body, IBM Plex Mono
(`font-mono`) for eyebrows, dates and data labels — the site's existing trio from `tailwind.config.js`, unchanged.

Scale: hero `clamp(34px, 6vw, 56–62px)`, section `30px`, card title `18–20px`, body `15–17px`, small `13–14px`.

### Spacing, radius, elevation

4px base; card padding 16–20px; section rhythm 24–32px; page gutter 20px (16px phone). Radius: cards 16px,
controls 12px, pills/buttons full. Elevation: one soft shadow (`0 1px 2px` + `0 8px 24px` at 4% ink) — hairlines
do most separation (NerdWallet pattern, see Sources).

## Components

- **Navigation:** sticky header — CommunityOne wordmark, three concept links, scope bar beneath; on phone the
  links collapse behind a labelled "Menu" button (44px target). Skip link first.
- **Address search:** one search input + "Find my place"; the not-stored note sits directly under it ("used once
  to find your area and is not stored"); results are a plain list of real geocode matches.
- **Scope chip:** `📍 Showing: {label}` chip in the header bar, `aria-live`; one-click broaden buttons
  (city → state, state → National) appear only when that level exists; chip and data always move together because
  both read `?state=&city=`.
- **Topic pills:** one compact horizontally scrolling row (Data centers, Flock cameras, Local taxes, Healthcare,
  Water fluoridation, Short-term rentals, More topics); `aria-pressed` marks the active topic.
- **Story cards:** eyebrow topic, plain-language lede, one real count with a plain label naming its scope
  ("Counted for all of Alabama" when widened), one cleaned verbatim quote with `<mark>` evidence rendered as React
  elements, "First L." speaker where the record names one, and a source link.
- **Citation chips / trust indicators:** "Source N · Decision record" eyebrows, official-source labels on meeting
  rows, a footer method note, and per-card scope labels. No figure appears without its scope.
- **Meeting rows:** mono date, title, government, topic, and the official source link (`target=_blank`).
- **Maps & place explorer:** production `StoryStatesMap` (nation) and `TopicCountyMap` (state) reused unmodified;
  explorer = grouped measure picker (`groupMetricsForBrowser` optgroups), year picker, breadcrumbs, SVG choropleth
  (blue), region detail (value, true rank, parent comparison, change, sparkline with gaps), and a ranked list that
  does the map's job for keyboard/screen-reader/phone users (top 5 + chosen place pinned on phone).
- **Empty, loading, sample states:** skeleton blocks while loading; explicit "No data available / Nothing on
  record for this scope — broaden above" empty states. No sample fallback was needed: every section has a live or
  honestly-empty path, so no fictional data is shown anywhere.

## Layouts

- **Desktop (1440):** 1240px wrap; hero grids 2 columns (text/map, detail/list); story grid 2 columns.
- **Tablet (768):** grids stack to one column under 860px; pills scroll in one row; header nav stays visible to 768px.
- **Phone (390):** single column, mobile menu, ranked list capped to top 5 + pinned place, map pickers are real
  `<select>`s (44px), phone state row from the production map.

## Accessibility (WCAG 2.2 AA)

Measured contrasts: ink `#1c1917` on paper 16.9:1; muted `#57534e` on paper 7.3:1 (7.5:1 computed on `#fbf9f5`);
white on teal `#0f766e` 5.5:1 (the config's own AA note); teal-dark `#115e59` on white 7.0:1; stance red `#B4443F`
on white 4.6:1 (text use is bold labels beside the map, never sole encoding — the map's legend names each side).
The stance plum `#8E6C9E` is 4.17:1 on the paper canvas, so plum *text* labels use the darker shade of the same
hue, `#6B4E75` (≥4.5:1); the map's own swatches keep the served `#8E6C9E`, unmodified.
Focus: 3px amber outline on every interactive element; all controls labelled; maps have a list/select equivalent;
`aria-live` on scope chip and region detail; reduced-motion disables the skeleton shimmer. Verified with axe-core
(WCAG 2.2 AA tags) at 1440 and 390 — see the report for counts.

## Stance colour rule

Red, green (teal) and purple mean stance only, exactly as served by `storyColors`:

| Meaning | Colour |
|---|---|
| Spoke against | `#B4443F` |
| Spoke for | `#0F766E` |
| Spoke, no side | `#8E6C9E` |
| No side known | greys, darker = more meetings |

Any non-stance scale (Census values) uses blue, so green never reads as "more". The production maps are not
restyled, so this rule holds by construction.

## Sources

| Reference (`VoltAgent/awesome-design-md`) | Pattern borrowed | Not copied |
|---|---|---|
| Perplexity `DESIGN.md` | Answer-first search: question, answer card, numbered sources with evidence | Its palette, serif, left rail |
| Ghost `DESIGN.md` | Editorial hierarchy: big display headline, lede, story cards | Its accent colours, Inter, bands |
| Linear `DESIGN.md` | File unreachable (404 on 2026-12-06); used established public patterns instead: compact nav, dense lists, one-row controls | — (nothing invented about the file) |
| Airbnb `DESIGN.md` | Map + location cards, category pill row, generous targets | Rausch pink, Cereal, photography-led cards |
| NerdWallet `DESIGN.md` | Complex numbers made plain: hairlines over shadows, labelled comparisons, rank in words | Its greens (would collide with stance teal), square corners |

Every figure traces to a live CommunityOne API value; see `muse-wonder-report.md` for the data contract per section.
