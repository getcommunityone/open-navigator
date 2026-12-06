---
sidebar_position: 60
title: CommunityOne design system (DESIGN.md)
description: Tokens, type, components, layouts and accessibility rules for the CommunityOne homepage concepts and the redesign that follows.
---

# CommunityOne design system

**Issue:** [#2034](https://github.com/getcommunityone/open-navigator/issues/2034)
**Status:** proposal (2026-12-06). It governs the `/design-preview/*` concepts now, and the site-wide redesign once the owner picks a direction.
**Code:** `web_app/src/pages/design-preview/` (tokens in `designPreview.css`, all scoped under `.c1`).

This is the project's `DESIGN.md`. It lives here rather than at the repository root because every doc goes under
`web_docs/docs/` (CLAUDE.md, "Documentation Rules").

## Character

CommunityOne is a **civic ledger**: calm, warm and exact. It reads like a good local newspaper that shows its sources.
Three rules shape every screen:

1. **Every figure has a source one click away.** A count is never shown without a label that says what it counts and
   where. A quote is never shown without the meeting or record it came from.
2. **Place is the main filter.** An address, city or state scopes the whole page. The label always shows the scope in
   effect and offers one click to broaden it (`web_app/CLAUDE.md`, scope rule).
3. **Editorial headlines, utility controls.** Headlines use the serif. Everything you click uses the sans and stays
   compact.

## Where the patterns come from

We read the five reference files in [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md)
(`design-md/<name>/DESIGN.md`, cloned 2026-12-06). We borrowed **patterns**, never a palette, typeface or wording that
signals another brand.

| Reference | What we took | What we left out on purpose |
|---|---|---|
| Perplexity | A centred single-question search box with its action inside it; a pill row whose active pill is a solid fill rather than a new hue; a feed column beside a narrower side column; a sources row on every answer; muted text and hairlines derived from one ink hue. | Its teal-navy and graphite palette, its typefaces, the "Ask anything" wording, the mode toggle, the radial glow. |
| Ghost | Kicker → headline → lead hierarchy; story cards in a three-up grid; a serif kept for reading, sans for controls; compact 6px-corner buttons. | Lime/pink accents, dark band alternation, 96px marketing type. |
| Linear | The compact 56px top bar; list rows separated only by a 1px hairline; small pill status badges; mono for labels and codes; a two-tone focus ring. | Its dark-only canvas, lavender accent and "no light mode" stance. |
| Airbnb | The search pill with the action button inside it, which stacks into a full-width button on phones; one soft shadow, no elevation tiers; "reduce columns, never reflow rows" at breakpoints; 44–48px touch targets. | Rausch coral, the Cereal typeface, photo-led listing cards (we have no photos we may use). |
| NerdWallet | The label is printed with every figure; comparison rows split by hairlines with no vertical rules; trust marks that state the source rather than claim authority. | Spruce green and mint washes, award ribbons, square corners everywhere. |

**About access:** the README links the Airbnb, NerdWallet and Linear entries to getdesign.md, which this environment
could not reach. Their full `DESIGN.md` files are in the public GitHub repository, so we read those directly and
scraped nothing. Two gaps those files state themselves: Airbnb has no map or map-and-cards spec, and Linear has no
dense in-product list spec. For those we used established public patterns (a split map and list, and a tile-grid
cartogram for states), not invented "Airbnb" or "Linear" specs.

## Color tokens

The tokens are CSS custom properties on `.c1` and reuse Tailwind's existing values. **`tailwind.config.js` is
unchanged.** When the redesign ships, the Tailwind column shows where each token maps.

| Token | Value | Role | Tailwind today | Contrast |
|---|---|---|---|---|
| `--c1-canvas` | `#faf9f6` | Page background (warm paper) | — | — |
| `--c1-surface` | `#ffffff` | Cards, panels, inputs | `white` | — |
| `--c1-sunken` | `#f3f1ec` | Bands, skeletons, image wells | — | — |
| `--c1-hairline` | `#e4e1da` | Row dividers, card borders | — | decorative |
| `--c1-hairline-strong` | `#928c80` | Input, pill and secondary-button borders | — | 3.3:1 on white (1.4.11) |
| `--c1-ink` | `#14302e` | Headlines, figures | — | 13.4:1 on canvas |
| `--c1-body` | `#36474a` | Body text | — | 9.3:1 |
| `--c1-muted` | `#586868` | Captions, metadata | — | 5.6:1 on canvas |
| `--c1-primary` | `#0f766e` | Primary action, links, kickers | `primary-500/600` | 5.5:1 white on it |
| `--c1-primary-strong` | `#115e59` | Hover, link text | `primary-700` | 7.6:1 on white |
| `--c1-primary-wash` | `#ecf7f5` | Scope chip, selected rows | `primary-50` (close) | — |
| `--c1-civic` | `#9a4a07` | Money and contested items, dates | — | 6.3:1 on white |
| `--c1-civic-wash` | `#fdf4e7` | Background for money items | — | — |
| `--c1-evidence` | `#fde68a` | `<mark>` behind matched words | (`yellow-200` today) | ink on it 11.3:1 |
| `--c1-sample-ink` / `-wash` | `#7c2d12` / `#ffedd5` | The "Sample, not real data" badge | — | 8.2:1 |
| `--c1-map-0` … `--c1-map-5` | `#ece9e2` → `#0b5a53` | Sequential map scale; 0 = none | — | white labels from step 4 (5.2:1) |

Rules:

- **One brand hue.** Teal is the only brand color. Amber (`--c1-civic`) marks money and dates. It is never a second
  brand color, and never a background behind long text.
- **Color never carries meaning alone.** Every map state names its value, a ranked list or picker repeats the numbers, and badges print their word.
- Topic tints on card image wells (teal, slate, amber, rose) are decoration. Their text and icon still pass 3:1.

## Typography

The site's existing three families (#975), so nothing new loads:

| Role | Family | Size / weight / line height |
|---|---|---|
| Display XL (hero question) | Playfair Display | `clamp(34px, 5vw, 60px)` / 700 / 1.05, −0.015em |
| Display L (lead story, page title) | Playfair Display | `clamp(28px, 3.4vw, 42px)` / 700 / 1.1 |
| H2 (section) | Playfair Display | `clamp(22px, 2.2vw, 28px)` / 700 / 1.2 |
| H3 (card title) | Source Sans 3 | 18px / 700 / 1.3 |
| Lead | Source Sans 3 | `clamp(17px, 1.6vw, 20px)` / 400 / 1.5 |
| Body | Source Sans 3 | 16px / 400 / 1.5 (never below 15px for reading text) |
| Caption | Source Sans 3 | 13px / 400, `--c1-muted` |
| Kicker, label, date month | IBM Plex Mono | 12px / 600, uppercase, +0.1em |
| Figure | Source Sans 3 | 30px / 700 / 1.1, tabular numbers |

Pull quotes on the lead story may use the serif at 18px. Other quotes use the body face.

## Spacing, shape, elevation

- **4px base.** Use 4, 8, 12, 16, 20, 24, 32, 40, 48, 72. Sections are 48px apart on desktop and 32px on phones.
- **Content width** is 1200px with 24px gutters (16px on phones). A reading measure is at most 680–720px.
- **Radius:** `--c1-r-sm` 6px (buttons, tiles), `--c1-r-md` 10px (cards, panels), `--c1-r-lg` 16px (search box, lead
  image), `--c1-r-pill` (pills, badges, scope chip).
- **One shadow** (`--c1-shadow`), used for the search box at rest and cards on hover. There are no elevation tiers.

## Components

### Navigation

A 56px sticky white bar with a bottom hairline. The logo and wordmark sit left, with up to four task links: Stories,
Meetings, Topics, Data explorer. One secondary action sits right. Below 860px the links and the action collapse into a
**Menu** button (a native `<details>` disclosure, so it works without script) and the logo stays.

### Address search

- A white box, 1px strong hairline, 16px radius, one shadow. A map-pin icon, then the input, then the primary button
  **inside** the box.
- Hero size: 52px button and 19px input text. Bar size: 44px. Below 520px the hero button drops to a full-width row.
- Address, city and ZIP go through the existing geocoder (`/api/geocode/search`) to `?state=&city=`. A miss offers
  "Search the records for it instead", which goes to `/search?q=`.
- Privacy line under the hero box (A and C): "We use your address once to find your area, and don't store it."
  (AGENTS.md, "Our users' data").

### Scope chip

A wash-filled pill with a pin icon that names the scope in effect ("National", "Alabama", "Tuscaloosa, AL"), followed
by text buttons that broaden it ("All of AL", "National"), kept together on one line so "National" never wraps alone.
When some cards under a city scope had to widen to the state, one summary line above the stories says so ("Tuscaloosa
has few records on some topics yet, so 3 of 4 counts cover all of Alabama. Each card says which."). Every count label repeats the scope in words
("meetings in Alabama discussed this").

### Topic pills

- Below 900px, a single row that scrolls sideways and fades out at the right edge. From 900px up the row wraps, so no
  topic is hidden on desktop. A mono uppercase label sits in front.
- 36px pills, a 1px strong hairline, an icon plus a name. Selected is an ink fill with white text (`aria-pressed`).
  Hover darkens the border.
- They are **links** where a pill opens a story (`/stories/<slug>`), and **toggle buttons** where they filter the
  page (the map concept).
- Only call the row **"Trending"** when a real ranking backs the order (views, recent meeting counts). Until then it is
  labelled "Browse topics" (A and C) or "Topics" (B) (No Fabricated Data).
- One pill row per page. Concept C keeps it in the masthead, under the address search, not between stories.

### Story card

Image well (16:9), then kicker, title, **figure with its label beside it**, the verbatim passage, the citation chip,
then "Explore the story →".

- The whole card is one link, from the title (stretched link). The citation chip sits above that link and opens its own
  source.
- Image well: the meeting's YouTube thumbnail when there is one, else a topic icon on its tint. We use no stock photos.
- The passage is a `<blockquote>` with a 3px teal left rule, clamped to 4 lines. Matched words come from the server's
  `<mark>` and render through `highlightSnippet()` (match-evidence rule).
- Variants: **lead** (image left, a 24–32px headline that names the scope it counts, primary and secondary buttons),
  **row** (text left, image right, split by hairlines, Perplexity feed), **compact** (no image, map side column, and
  every card after the first on phones).
- **One scope per figure.** When a card can't be counted at the page's scope it widens and says so in a scope note
  under the figure ("Counted for all of Alabama", "Nothing in Tuscaloosa yet, so this shows Alabama"). A headline
  never names a narrower place than its figure.
- **Small counts** (under 5) print at a smaller size, so a "1" reads as a real count rather than an error.
- **Clean excerpts.** Transcript passages drop filler ("um", "uh", `>>` speaker marks, repeated words), start at a
  sentence edge or open with "…", and a match must be a whole word ("hospital" never matches "Hospitality").

### Citation chip and trust indicators

- **Citation chip:** a 28px pill with a small source icon (recording, document, official notice), the source type,
  then plain text for the place and date. It links to the recording, decision page or official agenda.
- **Upcoming meeting source:** a shield-check icon plus the publisher's own label ("Agenda", "Official notice",
  "Livestream").
- **Layout:** the source type, place and date are separate spans with gaps, never "·"-joined, so they wrap whole.
- **Freshness:** the footer says when upcoming meetings were last checked (`as_of` from the API).
- We do not use "verified" seals, star ratings or authority badges. Trust comes from showing the record.

### Meeting list

Rows split by hairlines. A 56px date block (amber mono month, 22px day), then a topic badge, the title (2 lines), body,
place and time, the matched agenda or transcript passage (2 lines, `<mark>`), and the source chip. Titles drop a date
the date block already shows. The heading reads "Upcoming meetings · {scope}" and a caption names the topics it is
filtered to. When the city has none it widens to the state and prints "Nothing scheduled in Tuscaloosa on these topics
yet, so this shows Alabama." Two columns at desktop width in concept C, one elsewhere.

### Data visualization: stance map (#2045)

The topic map in concept B is the live site's own stance map, reused unchanged: `StoryStatesMap` for the nation and the
county map for a chosen state. The owner pointed at the home page's dot-matrix map ("I meant like this"), so the preview
no longer draws its own. The wrapper is `design-preview/StanceDotMap.tsx`.

- **Same data as the home page.** Data centers reads its own feeds, as `HomeDataStories` does: meeting mentions for the
  counts and speakers' recorded sides for the colours, then `StoryCountyMap` for a state. Every other topic reads
  `/api/topics/{id}/states` and `/state-map`, as `HomeTopicStoryCard` does, then `TopicCountyMap` for a state.
- **Colours are the app's stance colours** (`components/home/storyColors.ts`):

  | Meaning | Colour |
  | --- | --- |
  | Spoke against | `#B4443F` |
  | Spoke for | `#0F766E` |
  | Spoke, no side | `#8E6C9E` |
  | The public was mostly against at a meeting (AI reading) | lighter red tint |
  | Came up at meetings, no side known | greys, darker = more meetings |
  | Not in the meetings we have recorded | pale grey |

  The map's own legend, title sentence and "How to read this map · data table" come with it.
- **Red, green and purple mean stance only** across the preview. The Census place explorer's scale moved from teal to
  blue (`--c1-map-1…5`, and the rank bars) so green never reads as "more".
- **Scope stays in the preview.** The production map links a state to its story. Here the links go to the same preview
  URL with `?state=` set (other parameters kept, `city` dropped), so the scope chip, the cards and the map move together.
- Upcoming meetings stay in the list under the map. Placing them on the map needs a jurisdiction id on `/upcoming`
  (#2046).

### Place explorer (Census numbers)

The best parts of the data explorer (`/data-explorer/map/us/{year}/{metric}`), rebuilt for the homepage from the same
static files (`/data/census-map/*`). Code: `web_app/src/pages/design-preview/PlaceExplorer.tsx`.

- **One control per job.** A measure `<select>` grouped by theme (`groupMetricsForBrowser`) and a year `<select>`. No
  duplicate quick-pick pills.
- **Three levels:** United States (stance map in B, Census state map in the explorer) → state (county choropleth) → county (its cities and towns, found by shape
  centroid). Breadcrumbs step back up. The URL carries everything: `?state=&city=&county=&metric=&year=`.
- **Instruction in the map header:** "Choose a state to see its counties", then counties, then towns. At county level
  the map zooms to the towns' bounds, not the county outline, so small places stay tappable.
- **Phones:** at the national level the state map stays, with a state `<select>` under it; at town level the map card is hidden and the
  ranked list leads. Breadcrumbs shorten (`US › AL › Tuscaloosa Co. › Tuscaloosa`), each chevron stays with its crumb,
  and crumbs are 44px targets.
- **County map:** framed on the towns with a margin of county around them; the chosen town gets a 1.8px amber outline.
- **Numbers:** the map, legend and ranked list share one precision (`$47.3K`, `$1.2M`, `5.1M`); one decimal keeps
  near-ties apart. The details panel prints whole dollars (`$47,257`). Five equal-count bins.
- **Ranks:** list rows are numbered with their true rank. On phones the list shows the top five, then a gap marker and
  the chosen place at its real rank, so the row always agrees with "8th of 9" in the panel.
- **Comparison year:** the parent row names its year ("Tuscaloosa County (2022)").
- **Years:** city estimates exist only for some years (2009–2012 and 2022). The explorer shows the closest year, says
  so inside the year picker ("2024 (cities: 2022)"), and adds one line in the panel: "City figures exist for 2009–2012
  and 2022, so this shows 2022."
- **Details panel:** value, rank among peers, the parent area's value, change "Since {first year}" (with "not adjusted
  for inflation" on dollars), and a trend chart over exactly the same span, with a legend. At national level, when the
  national figure isn't published for the year, it shows the middle of the states, labelled as such.
- A link to meetings in the chosen place, a link to the full data explorer, and the source line (American Community
  Survey 5-year estimates, with the year).
- **Layout:** desktop puts the details panel on the right and the ranked list (two columns) under the map; tablet and
  phone stack map, details, list. Lists of ten or fewer show in full; the selected row prints the exact figure.
- **Trend gaps:** consecutive survey years are joined by a solid line; a gap (2012 → 2022 for cities) is dotted, every
  real year gets a dot, and the legend says "Dotted: no survey figures in those years".
- A ranked list beside the map does the same job as the map, for keyboard, screen-reader and phone users.

### Geographic drill-down

National → state (stance map, scope chip) → city (address search). Each level keeps the URL as the source of truth
(`?state=AL&city=Tuscaloosa`), so back, refresh and share all work. Counts that exist only at state grain say so
("meetings in Alabama") even when a city is chosen, rather than implying city-level data.

### Empty, loading and sample states

- **Loading:** skeleton blocks that match the final layout, with a shimmer that stops under `prefers-reduced-motion`.
- **Empty:** a dashed panel that names the scope ("No upcoming meetings on these topics in Tuscaloosa, AL yet").
- **Sample (design preview only):** when the API fails or returns nothing, the preview shows fictional sample content
  so the layout can still be judged. Every such card wears a dashed **"Sample, not real data"** badge. Sample places
  are fictional ("Sample County"), with no dollar amounts or votes, and a caption says why samples are showing.
  `?sample=1` forces them and `?sample=0` turns them off. This exists only in `design-preview/sampleData.ts`. **The
  shipped redesign drops it** and shows the empty state (CLAUDE.md, No Fabricated Data).

## Layouts

| Breakpoint | Width | Behavior |
|---|---|---|
| Desktop | ≥1100px | 1200px container. Story grids at 3–4 across; feed plus 360px side column (A); map 1.5fr / cards 1fr (B). |
| Tablet | 640–1099px | Drop columns, not rows: grids at 2 across; side columns move below the feed as a 2-up grid. |
| Phone | <640px | One column, 16px gutters. The hero search button goes full width. Pills scroll sideways under their label, with a fade. Tile maps become a state picker. Secondary stories become a swipeable row (C) or compact rows (A). |

## Accessibility (WCAG 2.2 AA)

- **Contrast:** text pairs are 4.5:1 or better (see the token table). Borders and icons that carry meaning are 3:1 or
  better.
- **Focus:** a two-tone ring (`0 0 0 2px #fff, 0 0 0 4px #0f766e`) on every focusable element. It is never removed,
  and never hidden under the sticky bar (sections leave room for it) (2.4.11).
- **Targets:** buttons and inputs are at least 44px high. Pills are 36px with space between them. Map tiles are at
  least 24px at a 390px viewport (2.5.8).
- **Names:** visible text starts every accessible name (2.5.3). The search has a real `<label>` and `role="search"`.
  Links that open in a new tab say so to screen readers.
- **Structure:** one `<h1>` per page, sections labelled by their headings, quotes in `<figure>` / `<blockquote>`
  with `<figcaption>`, and the skip link targets `#main-content`.
- **Motion:** shimmer and smooth scrolling stop under `prefers-reduced-motion`.
- **Status:** search results and geocoder misses announce through `role="status"` / `aria-live="polite"`.
- **Checked:** axe-core (wcag2a/aa, 2.1, 2.2) on all three concepts and the comparison page at 1440 and 390 widths,
  Tuscaloosa scope: no violations. Fixed along the way: tile names now start with their visible text, the footer link
  is underlined, the compare frame keeps a 390px minimum width and is a focusable, labelled scroll region.

## The three concepts

| Route | Concept | Main patterns |
|---|---|---|
| `/design-preview` | Comparison page: switch concept and device width (1440 / 768 / 390) in place | — |
| `/design-preview/search` | **A · Search first**: hero question and address box, then feed rows with sources beside a side column of upcoming meetings and "Take part" links; place explorer below | Perplexity, Linear |
| `/design-preview/map` | **B · Map first**: a "What's being decided / Facts about my place" switch; topic pills drive the live site's stance map (dot matrix, coloured by public comment) with upcoming meetings under it, and the side column shows the place's cards | Airbnb split search, NerdWallet figures |
| `/design-preview/stories` | **C · Story first** (recommended): one H1 over the address search and topic pills, a lead story, three more cards, the place explorer, then upcoming meetings | Ghost, Perplexity sources row |

All three read `?state=&city=` (and `?sample=`). They are `noindex`, unlinked from site navigation, and lazy-loaded in
their own chunks. `/` (`HomeV9`) and every existing route are unchanged.

**Live data used:** `/api/topics/{100001,100004}/states` (counts and newest passage for data centers and license plate
readers), `/api/search/?q=property tax|hospital&types=decisions` (count and `ts_headline` snippet for taxes and
healthcare), `/api/topics/{data-centers,license-plate-readers}/upcoming` (upcoming meetings), and
`/api/geocode/search` (address to place).

**Known limits:** taxes and healthcare have no curated per-state story yet, so they use a free-text decision search
(word stemming lets "hospital" match "Hospitality"), and the map offers only data centers and license plate readers.
Upcoming meetings come only from the two topics that publish them.
