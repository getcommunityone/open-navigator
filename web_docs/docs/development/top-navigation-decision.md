---
title: Top navigation decision
description: Home is a short page until a town is known, then opens on decisions (see Home, decisions first); the map and Data Stories are on Maps; the tabs are Home, Reels, My Town and Maps.
---

# Top navigation decision

Issue [#1880](https://github.com/getcommunityone/open-navigator/issues/1880), from the outside usability review in #1689.
Decided 2026-12-08 on the owner's instruction to take the recommended option.
The whole proposed site is on the [site map](./site-map.md).

**Home changed on 29 December 2026:** what it shows, and to whom, is now in [Home, decisions first](./home-decisions-first.md)
([#5566](https://github.com/getcommunityone/open-navigator/issues/5566)). Where a section below says something else about
Home's parts or their order, that page stands.

## Google sign-in is first in the account menu: 2 January 2027 (#6100)

The owner asked for this many times, and each redesign of the header put sign-in back at the bottom
([#6100](https://github.com/getcommunityone/open-navigator/issues/6100)). This section stands over every other one on this page.

- **Signed out**, the first thing in the menu is **Continue with Google**. Facebook, GitHub and Hugging Face are in one row under it.
  Only the ways set up on the site are shown.
- **No scroll bar.** The whole menu fits on a small laptop and on a phone, for an admin too. Short items sit two to a row. It can
  scroll only when the page is zoomed in, so that no item is out of reach.
- **Nothing twice.** Home, Reels, My Town, Maps and Search are in the header or the phone's bar, so they aren't in the menu. This
  replaces the menu's site links of #5385 and #5512, and its second link to Maps (#672).
- **What it has:** Change town, Your alerts, Saved, Newsletter and alerts, Past newsletters, What people are talking about, Our
  mission, Chat & Contact, and the sound switch on a story. Signed in, also My Profile, Settings, Documentation and Sign out, and the
  Databricks links for an admin.
- **It stays this way.** `web_app/CLAUDE.md` has the rule, and `AccountMenu.test.tsx` fails if anything is put before Google, if a
  header link comes back, or if the menu grows too tall.

## The phone footer is nearly empty: 1 January 2027 (#6028)

The owner asked for this many times, and each redesign of the footer undid it
([#6028](https://github.com/getcommunityone/open-navigator/issues/6028)). This section stands over every other one on this page.

- **On a phone** (under 768 px) the footer has Corrections, Privacy Policy, Terms of Service and the nonprofit line. The section
  links, the social icons and every other link are gone. The bar at the bottom of the screen already has the four tabs.
- **While a whole page is loading** (its one large placeholder, `PageSkeleton`), a phone shows no footer. Before, scrolling down on a slow page left only a blank box and the footer.
- **On a computer** the footer is as described below.
- **It stays this way.** `web_app/CLAUDE.md` has the rule, and `SiteFooter.test.tsx` fails if anything else shows on a phone.

## Only the four tabs and the account in the header: 29 December 2026 (#5628)

The owner compared the header with the mockups and asked for what they show and no more
([#5628](https://github.com/getcommunityone/open-navigator/issues/5628)). Where this section and one below it differ, this one stands.

- **The header** has the name, **Home**, **Reels**, **My Town** and **Maps**, the search box, and the account button. A signed-in
  reader also has the alert bell. The town button, **Saved** and **Donate** are gone from it.
- **The account menu**, signed in or out, has **Change town** with the town's name (or **Choose your town**), **Saved decisions** with
  how many are kept, and **Mission**. The town can also be changed in the follow card on Home.
- **Donate** is at the bottom of the About page, which **Our mission** opens, and in the footer.
- **One town at a time** is My Town, so the tab never says My Towns. The feed and Reels still play every place a reader follows.
  A reader with two or more towns moves between them from the row at the top of a town's page (owner, 30 December 2026, #5776).
- **My Town opens** the town a reader has selected, else their account's, else the only town they follow (`readerPlace` in
  `web_app/src/utils/myTowns.ts`). A whole state saved as a place hides none of them. A reader who follows two or more towns and has
  selected none picks one on `/your-town`. Home, Reels and the account menu use the same answer.
- **One width**: the header, Home, a town's page and the footer are 1240 px with 24 px at the sides, so they start at one edge. The
  header is one row from 1080 px, now that the town button is gone (it was 1360 px).
- **The footer** is a row of the main sections with the social links at its right, a quieter row of the rest, then the small print.
- **Home's side column has one follow card**: the town, the topics followed, then topics to follow. **Explore** is under it.
- **A town's front page** has the news at the top of its side column and a **News** tab, when we hold a story. **Laws and bills** is
  under the latest decisions: the town's three newest laws and the state's three newest bills.
- **A date tile** is light, with the month on a teal strip. A canceled meeting's is grey.

## The header's right side follows the three mockups: 29 December 2026 (#5564)

The owner said on 29 December 2026 that the site lacked most of what the newest mockups have. The header was compared with
ChatGPT's v16, Claude's version 59 and Gemini's v2.6, which agree on these three things:

- **Sign in is plain words**, not a dark button. The menu it opens is the same. Beside a search box it says "Sign in", without
  "Register", so the box keeps its width.
- **Saved shows how many decisions are kept** on this device, on screen and in the link's spoken name. None shows no number.
  Beside a search box it is the bookmark and the number.
- **Donate** is in the header, the account menu and the footer for every reader, and opens in a new tab. In a state where we
  may ask for a gift (`ASK_STATES`) it opens our own form. In any other state, and with no town known, it opens our PayPal
  Giving Fund page (owner, 29 December 2026, #5572; `useGiveHref`, see
  [Nonprofit law and neutrality](./nonprofit-law-and-neutrality.md#does-paypal-handle-this-for-us)). A phone narrower than
  375 px, and a page with a search box narrower than 1024 px, has it in the menu and the footer only.

## Home follows the ChatGPT prototype: 29 December 2026 (#5532)

The owner said on 28 December 2026 that the quotes row on Home "looks bad" on a computer and that the site is "still far off
from prototypes". Home was compared with the three prototypes side by side, at 390 and 1440 px, and rebuilt on the ChatGPT
prototype's Home ([#5532](https://github.com/getcommunityone/open-navigator/issues/5532)). Where this section
and one below it differ, this one stands.

- **Two first screens over one feed** (`web_app/src/hooks/useHomeOpensOnFeed.ts`). Signed out, or with no town: the picture card,
  the quotes, the tiles, then the feed. Signed in with a town: the feed first, then the quotes and the tiles. The header
  and the page read the same answer, so the page always has exactly one search box: in the card, or in the header.
- **The header is one row from 1360 px**: name, tabs, search, town, Saved, account. The issue asked for one row from 1200 px. At
  1200 px the search box had no room for its words, so the row breaks in two below 1360. On a phone, Home with the picture card
  is one row too: it leaves the town button out.
- **The picture card** is rounded and inside the page's width. It shows the reader's own town when we hold a photo of it, with that
  photo's credit, and our city hall illustration with its credit otherwise. While the photo is looked up it shows neither, so
  one picture never replaces another. The weekly email is one bright button; its form opens on white.
- **Quotes:** one card is one topic with both of its speakers in it (`quotePairs`). Four text-only cards in a sideways-scrolling
  box could show one side with the other cut off; this can't. A quote's picture is from the meeting's recording, and the line
  under the cards says it isn't of the speaker. The whole quote is the link. "A public speaker" is said once, in the heading.
- **Three picture tiles** (`HomeTiles.tsx`): Reels, Maps and the weekly email. They replace **Watch Reels (N)**, the Reels and Maps
  cards, **See this week's edition** and **See a sample**. The Maps picture is the outline of the states in one colour. It
  shows no figure, so it has no legend.
- **The feed has two tabs**, My town and National, in place of the four buttons.
  - My town lists what the My town tab on Reels plays: the active town, the account's town, and every place and topic the reader follows.
    A saved town is enough; following it is no longer needed. This replaces "a town that is saved but not followed doesn't
    filter the feed". Both tabs go by the same words (`reelsTabLabel`).
  - National has the other lists. "Meetings with decisions" is a filter with its own address (`?feed=decided`), because the
    reader's own tab now has the page's plain address. `latest`, `contested` and `flags` are unchanged, so old links work.
  - A place in the address is on neither tab.
- **A card** is a picture with the headline, the place and date and the outcome with its vote over it, then a row of Details, Save,
  Share, Summary and Follow. A meeting with no recording is the same card on plain teal, and shorter. The reason a card
  is there (the passage of a followed topic) is always in sight; only the AI summary opens. A headline never opens the
  source's site (#4912): the button does, and says **View the source**.
- **The Reels strip** is in the feed after the third card, at every width. It asks for 40 clips and shows four from different
  places, because one long meeting can fill the newest page by itself (`variedClips`).
- **One side column**, on the right. The left column is gone, so the pictures have the room.

## Home opens with the headline, one search box and the weekly email: 28 December 2026 (#5484)

The owner asked on 2026-12-28 to move the site to the latest versions of the three prototypes
([New layout, step by step](./new-layout-plan.md)). All three open Home the same way, so Home now does too. The feed, the
side cards, How it works and the search section below are unchanged.

- **A picture band is the first thing under the header, on every screen.** It holds the headline "What is your local
  government deciding?", one line saying who runs the site, the search box and the weekly email. The picture is our own
  `city-hall` story picture with its credit ([brand kit](./brand-kit.md)).
- **Home has one search box.** It is the header's own box (types, suggestions and recent searches), drawn in the
  band with the words "Town, ZIP, topic or decision". The header draws no box on `/`, so a phone has room there for the
  site's name. Every other page keeps the box in the header. This replaces "the header search … on every page" in the
  final design of 27 December for Home only.
- **The box takes a ZIP.** A ZIP is looked up the way **Find your town** does (`useTownFinder` in
  `web_app/src/components/home/FindMyTown.tsx`): one town opens that town's page, a ZIP split between places asks which
  side is home, and an unknown ZIP says so. A ZIP typed under a type other than All or Towns stays a search.
  - A name typed in the box is searched for, not looked up as a town. So every ZIP answer has a **Find your town by city
    or county** button under it, which opens the town picker.
  - Editing the words clears the last ZIP answer. An answer that arrives after the reader has left the page, or asked
    again, is dropped: it never moves them to a town (`runTownLookup`).
  - With no town chosen, the box searches the state the address or the saved place names, as the header's box did, and
    the whole country for National or a first visit (`heroSearchPlace`).
  - The box starts with the words, with no type list in front of them (30 December 2026, #5817). The types are in the panel
    under the box. Tab goes from the words into it, and Escape closes it and returns to the words.
- **The weekly email is in the band.** This replaces the line of 25 December below that kept it out of the top.
  - No town chosen: one button, **Get your town's weekly email**, which opens the town picker. No email address is asked
    for before a town is known.
  - Town chosen: **Get [town]'s weekly email** is the site's own sign-up (`NewsletterSignup`): no address field until it
    is pressed, and a signed-in reader only confirms. A reader who already gets it sees one line instead. **See this
    week's edition** opens `/this-week/<id>`, and shows only for a town that has an edition.
  - A town the address names without an id is offered the email only when its record is a city or a town, the rule
    `NewsletterSignupByName` already uses. A town we hold no record of is offered none.
- **The place card no longer comes first on a phone, and repeats neither the ZIP box nor a Follow button** (this replaces
  #5474). With a town it shows the town's name and its three links; the places a reader follows stay listed. A reader
  with no town who follows no place sees no card. For a signed-in reader, pressing the band's button follows the town
  with its email on, so it is the town's one action on Home.
- **The topic chips under the old search box are gone from the top.** The box's drop-down suggests topics to search
  for (the first five in our catalogue), and **Suggested topics to follow** is still in the right column.
- **`/#town`** opens the band's weekly email block.

### The tag line moves under the header, on Home (#5516)

The owner said on 28 December 2026 that the dark strip above the logo "is not in the right location". All three
prototypes draw the line in a pale strip **under** the header, and it scrolls away with the page. Home now does the same
([#5516](https://github.com/getcommunityone/open-navigator/issues/5516)). This replaces "a strip at the top of every
page" in the final design of 27 December and the strip described under #5498 below.

- **The strip:** #f0fdfa with #115e59 words, bold, 15 px (14 px on a phone), and a thin rule before **Our mission →**. The
  link is a 44 px target and opens `/about#impact`, as before. The words are unchanged.
- **Home only.** Two of the three prototypes show it on Home alone. Other pages have the same line and link in the footer.
- **The header is shorter on every page**, because nothing sits above the logo and the header is the part that stays on
  screen. The top row has at least 8 px of room from the edge of the screen. On Home the header is 97 px at 1440 and at
  390 px wide.
- The account menu opens higher, so it may be 36 px taller before it scrolls inside itself (`68px` in its height rule,
  which was `104px`, #5512).

Code: `web_app/src/components/MissionStrip.tsx`, drawn by `web_app/src/pages/HomeV9.tsx` under the header.

### Saved in the header, and the feed's filters on one line on a phone (#5500)

Two more differences from the prototypes as updated on 28 December 2026
([#5500](https://github.com/getcommunityone/open-navigator/issues/5500)):

- **Saved is one tap away.** Every feed card and reel has a Save button, but the saved list was only inside the account
  menu. The header now has a **Saved** link beside the account button, as two of the three prototypes do. It opens the
  saved list (`/settings?section=saved`, `SAVED_PATH`) in the same tab, signed in or out: the list is kept on the
  device.
  - **On Home** it is at every width, because Home's header has no search box. From 640 px it is a bookmark and the
    word "Saved". Below 640 px it is the bookmark alone, a 44 px target named "Saved decisions".
  - **On every other page** the header has a search box, and the link shows from 1024 px. Narrower than that the box
    needs the room: at 640 px the link left 73 px to type in, where there had been 169. **Saved decisions** is still in
    the account menu at every width.
  - On the saved list itself the link is marked as the current page.
  - On a phone's Home the account button is 44 px too, and the row has 2 px of padding where it had 5 px, so the
    header is 1 px taller, not 7 px.
  - A signed-in reader on a phone narrower than 400 px has the bell, Saved and the profile button; the site's name
    beside the logo gives way there so nothing overlaps.
- **Changed on 31 December 2026 (#5863):** a phone shows All and **More topics**, whole (Split votes moved under it the same day, #5960). The next point is how it was.
- **The feed's filters are one line on a phone.** Below 640 px the four buttons are one line that scrolls sideways
  inside itself; they took three lines (148 px). On a 390 px phone the first card starts 103 px sooner (1,252 px down,
  from 1,355). The page itself never scrolls sideways. From 640 px the buttons wrap as before.
  - A button is never squeezed or broken over two lines, and each stays a 44 px target.
  - When the page opens on a filter that is cut off by the edge of the row (the last one, from its link), the row is
    scrolled to it. A filter already in view leaves the row where the reader left it. Only the row moves, never the
    page.
  - A button wider than the row starts at the row's start. That is the last one on a 320 px phone: it is 312 px wide
    and the row is 296 px, so its last 16 px stay past the edge.

Code: `web_app/src/components/SiteHeader.tsx` (`.sh-saved`, `data-testid="header-saved-link"`),
`web_app/src/components/feed/Feed.tsx` (`TopicRow`, since #5863).

### The Maps tab opens the map (#5505)

On 26 December 2026 the owner asked for "the map data explorer kept and called **Maps**". The first build gave Maps a
page of cards (`/maps`), with the map one more press away. All three prototypes, as updated on 28 December 2026, open
Maps straight on a map with a switch between local government and community data. Our map explorer already does what
those pages do: meeting topics and Census measures in one list, a shaded map, a state drill-down, what speakers said
and how votes went. So nothing was rebuilt; the tab now points at it
([#5505](https://github.com/getcommunityone/open-navigator/issues/5505)).

- **Changed 29 December 2026 ([#5597](https://github.com/getcommunityone/open-navigator/issues/5597)):** with a saved
  town, Maps opens the same page on that town's state (`?state=AL`), from `mapsEntryHref` in
  `web_app/src/utils/dataExplorerPaths.ts`.
- **Changed 30 December 2026 ([#5633](https://github.com/getcommunityone/open-navigator/issues/5633)):** Maps opens on
  **Local issues**, not on household income: feedback on the prototypes asked for local decisions first, and the ChatGPT
  prototype opens its map the same way. The address is `?meeting=data-centers&map_state=AL` for a saved town, and
  `?meeting=data-centers` with none. Data centers is the first topic of the list, the one the **Local issues** button
  already opened. **Community data** is one press away, on the same state. The header, the phone bar, the account menu, the
  shortcuts and Home's tile all use `mapsEntryHref`. The next two lines say what came before.
- **Changed 31 December 2026 ([#5858](https://github.com/getcommunityone/open-navigator/issues/5858)):** one row stands over
  the map: the **Local issues / Community data** switch, the address search on a computer, and **More**, which opens
  Analysis, Scorecard and Data stories. Those pages keep their own row of tabs. The word "Maps" over the map is for screen
  readers, since the menu already says it. The map starts about 80 px higher.
  On the map of the reader's own state, their county has an outline, a line in the key and its own count in the dark bar,
  with a button that opens it. It comes from the saved town's county, and is never put in the address. The title still
  speaks for the whole state. Outside that state, or with another county open, nothing is marked.
- **Maps**, in the header and in the phone's bottom bar, opens the map explorer at `DATA_EXPLORER_ENTRY`
  (`/data-explorer/map/us/2024/median_household_income`), the page every other "explore the map" link opens. The tab
  is marked as the current page on the explorer and on `/maps`.
- **Home's Maps card** ("Open Maps") opens the same page.
- **Data stories**, a link in the explorer's row of tabs (`data-testid="explorer-stories-link"`), opens `/maps`
  (named "Data stories and more maps" since #5510). That page keeps its address and everything on it: the story cards, and the links to Compare communities, the decisions
  map, State bills by topic and All places. `/#national`, `/#data-stories` and `/?story=` still open it.
- On a 390 px phone the map starts 354 px down the first screen, and the four tabs fit on one line.
- The prototypes' two-way switch came next, in
  [#5508](https://github.com/getcommunityone/open-navigator/issues/5508): see the section below.

Code: `web_app/src/components/SiteHeader.tsx` (`sectionHref`), `web_app/src/components/feed/FeedRails.tsx`
(`MapsCard`), `web_app/src/components/DataExplorerLayout.tsx`.

### A switch names the two kinds of map (#5508)

The map page draws two kinds of map: what local governments talked about in their meetings (the meeting topics and
the camera locations) and Census measures about the community. Before this, nothing on the page said so. On a phone
the way into the meeting maps was a closed list named "Meeting topics and camera locations", and the way back was a
lone link, "Census measures". All three prototypes put a two-way switch at the top of Maps, so ours now has one
([#5508](https://github.com/getcommunityone/open-navigator/issues/5508)).

- **One switch, two buttons: "Local government" and "Community data".** It is the first row of the map view, in the
  same place for both kinds and at every width. The button for the kind on screen is marked pressed.
- **It adds no new address.** The kind is read from the address the page already uses: `meeting=<topic>` or
  `cameras=1` means local government, and neither means community data (`mapKindOf`).
- **It uses the page's two existing moves.** "Local government" opens the first meeting topic, Data centers.
  "Community data" goes back to the Census measure, as the "Census measures" link did. Pressing the pressed button
  does nothing.
- **Below 1280 px** the "Census measures" link is gone, and the list of topics shows under "Local government" only,
  where its topics belong. Every topic, every question and the camera locations still open from it. On a computer the
  list beside the map is unchanged and still holds both kinds.
- **"Local issues" since 29 December 2026 (#5631).** The owner: "data centers are affected by local government but they are in
  no way local government". The first button now says "Local issues", the closed list on a phone says "Choose a topic", and
  `places=<kind>` (a map of real places, `cameras=1` included) counts as local issues too. What this section calls "Local
  government" is that button.
- **What it costs.** The buttons are 44 px tall below 1280 px (phones and tablets) and 36 px from 1280 px, where
  the list sits beside the map. On a 390 px phone the map starts 360 px down on a Census map (354 before) and 353 px
  down on a topic map (331 before).
- **Keyboard.** Nothing clips the switch, so the site's focus outline shows whole around the button in focus.
- **The state and county are carried across (29 December 2026,
  [#5597](https://github.com/getcommunityone/open-navigator/issues/5597)).** The two kinds keep the state under two names
  in the address: `state` on the Census map, `map_state` on a topic map, each with `county`. The switch moves them from
  one to the other (`communityToGovernment` and `governmentToCommunity` in `web_app/src/utils/mapDrill.ts`), and the
  Census map now follows an address it didn't write. When #5508 shipped, the switch did not carry them.

Code: `web_app/src/components/explorer/MapKindSwitch.tsx`, `web_app/src/pages/CensusDrilldownMapPage.tsx`
(`onPickKind`).

### The page the Maps tab opens is named Maps (#5510)

After #5505 the Maps tab opened a page headed "Explore community data", and the "Data stories" link on that page
opened a page headed "Maps". `web_app/src/utils/plainNames.ts` has the rule this broke: a page, its link and its
title can't disagree ([#5510](https://github.com/getcommunityone/open-navigator/issues/5510)).

- **The map explorer is named "Maps"** (`PLAIN_NAMES.explore`): its heading, its browser title, the account menu item,
  the footer link and the Page not found card.
- **The page at `/maps` is named "Data stories and more maps"**, for what it holds: the story cards, and the links to
  Compare communities, the decisions map, State bills by topic and All places. No two pages share the title "Maps".
  The name is the browser title and a heading for screen readers. On screen the page leads with its first section's
  own heading, "Data Stories", the words on the link that opens it: two headings stacked there said nearly the same
  thing.
- **No address changed.** `/maps`, `/stories` and `/data-explorer/…` open what they opened before.
- The link list for search engines in `web_app/index.html` is typed by hand. A test now checks that it names the
  explorer as `routes.json` and `PLAIN_NAMES.explore` do.
- **Not done here:** `/maps` and `/stories` ("All data stories") both list the stories. Folding one into the other is
  a larger change to the site's pages, and two other pull requests are open on those pages (#5378, #5427).

Code: `web_app/src/utils/plainNames.ts`, `web_app/src/data/seo/routes.json`, `web_app/index.html`,
`web_app/src/pages/MapsPage.tsx`.

### The Maps page in the new design, with the places listed in order (#5538)

The third whole screen rebuilt to one prototype (after Reels and Home), this time Claude's Maps. Our maps held more
than the prototype did, so every feature was kept and the page round them was laid out again
([#5538](https://github.com/getcommunityone/open-navigator/issues/5538)).

- **State, County and Year are labelled pickers at every width.** They were icon buttons in a strip that showed only
  from 1280 px, so a phone or tablet couldn't change the year. **More map options** opens the rest in words (Numbers,
  View, Color). The strip and the panel that slid over the map are gone.
- **The places are listed in order beside the map** (`RankedPlaces`), as the prototype does: states, then the open
  state's counties, then a county's cities and towns or ZIP codes. Eight show, then all. Pressing one opens it. A reader
  who can't find a state on a map, or can't use one, reads the same figures there.
- **The list and the rank are one sum** (`ranksOf` and `rankedPlaces` in `utils/rankedPlaces.ts`), so the fifth row is
  always "#5". The rank was worked out four times on the page before. A county's towns and ZIP codes are ranked among
  themselves; they were ranked in the whole state, which no list on the page showed. The title says which way the list
  runs.
- **Town and ZIP code figures say the year they are from** (`utils/censusFigureYear.ts`). We hold town figures for 2009
  to 2012 and 2022 only (Minnesota also has 2014 to 2021), and ZIP code figures from 2019. The page used to fill a gap with each town's own newest figure,
  so a "2024" map mixed 2022 and 2012. Now every place shows one year, the newest we hold up to the one picked (else the
  first after it), and the title, list and card name that year, with a line under
  the map. The missing years are
  [#5541](https://github.com/getcommunityone/open-navigator/issues/5541).
- **"Change from last year" is off where we have no year before**, with the reason next to it. ZIP code figures can
  be compared too now; before, that view printed their dollars as percents.
- **"Compared with the average of the states" says what it is.** The page used to call it the national benchmark, but it is
  an average of the states weighted by population, not the published U.S. figure: for 2022 home values the two are
  $324,967 and $281,900. It is off for counts, where an average of the states means nothing.
- **The bar tells loading, failed and missing outlines apart.** It used to say "we don't have" the outlines while they
  were still loading.
- **Connecticut and Alaska.** Since 2022 the Census gives Connecticut by planning region, which our county outlines don't
  have. The list has the nine regions and the bar says so. Alaska's two newest census areas are listed the same way.
- **Two counties with one name** ("Baltimore city", "Baltimore County") go by the Census's full names.
- **Puerto Rico is in the list and can't be pressed.** It counts in "of 52", but the map has no shape for it. The note
  under the list says so, and the State picker leaves it out.
- **Figures in the list are written in full** ("$104,828"), since the short form gives many places the same number. A
  figure the Census caps is shown as "$250,000+", not as the $250,001 in the file.
- **One title, one key, one bar.** The title names the highest and the lowest place. The key is one teal scale that
  says what darker means and which color is "no figure". The dark bar says where the reader is and what to do next.
  Both kinds of map use the same three, through the same components.
- **Each kind of map has its own list.** Topics and camera locations show under Local government, Census measures under
  Community data. This replaces the last line under #5508 ("still holds both kinds"): the switch already says which
  kind is on screen, and the mixed list put the other kind's choices in the reader's way.
- **With a state open, the states round it are plain.** They were colored on the national scale while the key described
  the open state's counties.
- **"In 2015 dollars" no longer shows over a 2024 figure.** Our price index stops at 2015
  ([#5540](https://github.com/getcommunityone/open-navigator/issues/5540)), so real dollars can be picked only for the
  years it covers. The card starts on published dollars, the ones the map and the list show.
- On a 360 px phone the map starts 430 px down and the whole country is on the first screen. The pickers sit under the
  map there, so they don't push it down.

Code: `web_app/src/pages/CensusDrilldownMapPage.tsx`, `web_app/src/components/explorer/` (`MapPickers`, `MapStatusBar`,
`RankedPlaces`, `ExplorerMapLayout`), `web_app/src/components/CensusMapLegends.tsx`, `web_app/src/utils/rankedPlaces.ts`.

### Reels has the whole phone screen, with My town and National (#5520)

Owner, 28 December 2026: "reels is missing tons of features - still far off from prototypes". We now rebuild one whole
screen at a time to one prototype, with our real data and the old features kept. Reels follows the ChatGPT prototype.

- Below 768 px, `/reels` hides the header's top row and the location button's row. No prototype shows them there, and
  they took the top 100 px of the card. The bottom bar stays. The account menu is one tap away, on Home.
- The tabs read **My town** (**My towns** with two or more) and **National**, in place of "Following" and "For you". The
  words say where the clips come from. The addresses haven't changed.
- **My town** starts with the reader's own town, followed or not: choosing a town is enough to fill it.
- Next, Previous and Details are buttons, because a swipe can't be seen. Skip moved into Details as **Not for me**.

The card: [Reels](reels-design.md).

### A link to Reels replaces the row of clips, and Our mission joins the tag line (#5498)

**The link and the right column's card were replaced by the Reels tile and the strip in the feed on 29 December 2026 (#5532, the
first section on this page).** The Our mission link stands.

The three prototypes were updated again on 28 December 2026. None of them shows a row of clips on Home any more: one
shows a single link, "Watch Reels (13) →", in the heading of the quotes row, and the other two show one Reels card. All
three show an **Our mission** link beside the tag line. Home follows them
([#5498](https://github.com/getcommunityone/open-navigator/issues/5498)):

- **No row of clips under the band.** With the quotes row and the clips row, a phone reader scrolled two screens before
  the first decision. On a 390 px phone the first card of the feed now starts 267 px sooner (1,355 px down, from 1,622).
- **Watch Reels (N) →** is in the heading of **What people say at meetings**, at every width, and opens `/reels`. Below
  480 px, where the heading has no room beside it, the link has a line of its own under the heading, on the right. The
  width decides, not the label, so a count that arrives after the quotes can't move the cards.
- The link is part of the quotes row. With no quotes to show, or while they load, there is no link either.
- N is `total` from `GET /api/reels`, the same request and the same number as **See all (N)** on the Reels card, so the
  two can't differ. While the number loads the link reads "Watch Reels" with no number. With no clip, or a failed load,
  there is no link.
- **From 1200 px the Reels card stays in the right column**, with three clips. The request now asks for those three
  (`limit=3`); it asked for eight when the row showed them.
- A phone still reaches Reels from the bottom bar, and a wider screen from the tabs at the top.
- (Replaced by #5516: the strip is now under the header, on Home.) **Our mission** is a link at the end of the tag line strip, on every page. It opens `/about#impact`, the section the
  footer's **Our mission** link opens. The tag line's words are unchanged.
  - On a wide screen the strip is as slim as it was (25 px). On a phone the tag line wraps to two lines with the link
    on its right, so the strip is 42 px: 17 px more at the top of every page on a phone.
  - The link is a 24 px target, underlined, white on the strip's teal. Its focus ring is drawn inside it, so the ring
    stays on the teal.
  - The strip's link is now the first link in the header. Code that wants the home link asks for it by name
    (`[data-testid="header-home-link"]`), as "Back to the top" on the state comparison page does.

Code: `web_app/src/components/reels/ReelsStrip.tsx` (`WatchReelsLink`, `WatchReelsLinkView`, `reelsWatchLabel`,
`stripState`, `stripQuery`), `web_app/src/components/home/HomeQuotes.tsx` (the `reels` slot of `HomeQuotesView`),
`web_app/src/pages/DataExplorerMatrixPage.tsx` (`TOP_FOCUS`).

### Meeting clips under the band (#5487)

**Replaced for screens below 1200 px by the link in the section before this one (#5498).** What follows is kept as the
record of what was built; the card "from 1200 px" still stands.

All three prototypes show a row of meeting clips right under the headline on a phone. Home does too
([#5487](https://github.com/getcommunityone/open-navigator/issues/5487)):

- **Below 1200 px** the clips are one row directly under the band and before the feed: the heading **Watch Reels**, a
  **See all (N)** link to `/reels`, and up to eight clips that scroll sideways inside the row. The page itself never
  scrolls sideways.
- **From 1200 px** they stay in the right column, three clips, with the same **See all (N)** link and the same
  scope line.
- N is `total` from `GET /api/reels`, a plain count. Both drawings read one request (`limit=8`).
- A clip is one link to `/reels?reel=<id>`, with the video's still picture, the outcome and vote when the record has
  them, the place when the record has one, and the headline. The row says the headlines are AI summaries.
- Neither drawing is filtered by the reader's town, and both say so: "Clips from local meetings · National".
- While the clips load, the row holds its room so the feed under it doesn't jump. No clip, or a failed load: no row
  and no empty box.
- A clip opened by its link plays first on Reels even if the reader skipped it earlier in the visit (`shownReels` in
  `web_app/src/utils/reels.ts`).
- This replaces "wide screens only, so a phone's home asks for no clips" in `ReelsStrip`. The pictures load only when
  they come into view.

Code: `web_app/src/components/reels/ReelsStrip.tsx` (`ReelsStripView`, `stripQuery`, `reelsAllLabel`, `clipOutcome`).

### See a sample (#5489)

**The sample is the weekly email tile since 29 December 2026 (#5532).** The rule that chooses it stands.

A reader with no town can see what the weekly email is before choosing one
([#5489](https://github.com/getcommunityone/open-navigator/issues/5489)). Beside **Get your town's weekly email** the band
shows **See a sample: [place]**, which opens one real edition's own page (`/this-week/<id>/<week>`).

- The API names the edition (`GET /api/editions/sample`) by a fixed rule, not a recommendation: among city and town editions
  of the four newest weeks that recorded a meeting, the one with the most decisions; a tie goes to the newer week, then the
  most meetings, then the place id. The link names the place, so the reader knows whose edition it is.
- No link while the answer loads (its room is held, so nothing jumps), when the load fails, or when we hold no edition.
- The note under the button reads "To get the email, choose your town first. One a week, on Mondays.", so it isn't
  read as being about the sample.
- A reader with a town keeps **See this week's edition** for that town.

### What people say at meetings (#5492)

**The cards were redrawn on 29 December 2026 (#5532, the first section on this page).** The rules for which quotes are shown stand.

All three prototypes, after their update on 28 December 2026, show a row of quotes under the headline. Home now has it
([#5492](https://github.com/getcommunityone/open-navigator/issues/5492)): **What people say at meetings**, under the
band and before the feed, at every width. Up to six cards scroll sideways inside the row. Its heading links to Reels
(#5498, the first section under this heading).

A card shows the topic, which side the speaker took in the question's own words ("Wants the cameras", "Against the
cameras"), the quote in quotation marks, "A public speaker", the place, the meeting date and one link, **Hear it at
m:ss**, which opens our own meeting page at that second.

What was decided, and why:

- **The speaker is never named.** A card says "A public speaker" and nothing more. The API answer carries no name and no
  speaker label. This is stricter than the rule for residents ("First L."): Home is the first page a visitor sees, and a
  name adds nothing to the quote there.
- **Public speakers only, under the strictest name filter.** The quotes come from `meeting_reading_side.quote_served`.
  dbt has already dropped a turn flagged for a possible minor or student, an illness or a personal case. Home takes only
  a public speaker's quote that passed the resident allowlist with nothing cut (`quote_name_filter = 'kept'`): every
  capitalised word in it is provably a place, a body or a plain word. The row says "Speakers aren't named", not "no one
  is named", because a quote may still hold the name of a place or a body.
- **No officials' quotes yet.** An official's quote goes through a looser filter: it keeps officials' names and a
  resident's shortened name ("First L."), and no served column says which official quotes hold none. An independent
  review of this change caught that. Until dbt serves such a column, Home quotes public speakers only.
- **The reader's state first (30 December 2026, #5633).** With a town known, the row holds that state's own speakers, and
  says so. See [Home, decisions first](./home-decisions-first.md#local-first-30-december-2026-5633).
- **Balanced by rule, not by hand.** For each question, the newest quote from a speaker for and the newest from a
  speaker against make a pair. A question with one side on record is not shown. Each topic gives its newest pair, and
  the three newest topics are shown. Inside a pair the newer quote comes first, so neither side leads by rule. If a
  quote fails a check in Python, its pair goes with it.
- **Each card says which side, in the question's own words.** The labels are `topic_question.for_label` and
  `against_label`, the ones the topic pages use, so "for" and "against" are never shown without what they are for or
  against. Both sides get the same plain chip, with no colour. A question without both labels is not shown.
- **Public meetings of cities, towns and counties only**, never a school district.
- **A recording that opens at the quote.** Only a YouTube recording with a start second. Open Publica and Facebook
  copies are left out: their pages can't open at a second, and Open Publica's dates are not trusted.
- **A meeting date we hold**, from `event_meeting` (meetings read by AI) or `place_transcribed_meeting` (not yet read).
- **Content safety.** A quote with an unsafe word is left out in the query and again in Python. Spoken quotes get a
  longer word list than listings do (`_SPEECH_TERMS` in `api/content_safety.py`): strong language, slurs, threats and
  the hardest subjects. Some of those words come up in ordinary civic talk; the quote is still left out, because Home
  needs only a few quotes.
- **Quotes of 40 to 160 characters**, so a card holds the whole quote. Nothing is cut short.
- **One count, in the heading's link (29 December 2026, #5567).** The heading opens
  [What people are talking about](what-people-say-page.md) and gives the number of speakers, meetings and local governments
  on data centers. It is the same answer that page prints, so the two can't differ. While it loads, or if it fails, the
  link shows no number. Until then the row had no count.
- The line under the cards reads "For each topic, one speaker for and one against, sorted by AI. Speakers aren't named.
  Captions can mishear, so check the recording."
- With no quotes or a failed load, nothing is drawn. While the answer loads, the row's room is held.

Code: `api/routes/meeting_quotes.py` (`GET /api/meeting-quotes/home?state=`, `HOME_SQL`, `servable`, `balanced`),
`web_app/src/components/home/HomeQuotes.tsx` (`HomeQuotesView`, `quotesQuery`). Tests:
`tests/test_api_meeting_quotes_5492.py`, `web_app/src/components/home/HomeQuotes.test.tsx`,
`web_app/src/api/meetingQuotes.test.ts`.

Not built yet: officials' quotes (see above). The page that lists more quotes was added on 29 December 2026:
[What people are talking about](what-people-say-page.md) (#5567).

## Home is a feed, and Maps is its own page: owner's request of 26 December 2026 (#5429)

The owner asked for home to work "more like Facebook or LinkedIn, where you have a feed and subscribe to topics", with the
map data explorer kept and called **Maps**. This replaces the one-page Home of #5385 below. It is **held for the owner's
review** and isn't merged until he says so.

- **Header and phone bar:** **Feed**, **Your Town**, **Maps**, **How it works**, **Search**. The first three open pages
  (`/`, `/your-town`, `/maps`); the last two are still sections under the feed.
- **Feed pills** (`?feed=`): **For you** (no parameter), **Latest meetings** (`latest`), **Disputed decisions**
  (`contested`), **Minutes compared with our video summary** (`flags`).
- **What "For you" lists.** A place or National in the address (`?state=&city=`, `?scope=national`) wins. Else the topics and
  places the reader follows, newest first. A reader who follows nothing, or is signed out, sees the country's meetings with
  decisions (#5343). A town that is saved but not followed doesn't filter the feed; **Show its meetings here** does.
- **A followed topic's card** quotes the passage that matched and opens the recording at that moment. A record with no
  passage isn't listed.
- **A card's row above the picture** holds the outcome with its vote, **Save** (kept on the device:
  [Saved decisions](./saved-decisions.md), #5475) and **Follow [town]** when the meeting's record names the town's id
  and that id's place agrees with the card's own state and name (#5479).
- **Columns.** Left: your place and the topics you follow. Right: topics to follow, Where your taxes go, Government
  spending and Maps. A phone shows them in that order under the band: your place, the topics you follow, the feed, then
  the right column. (From 26 to 28 December a phone showed the place card first, with the ZIP box or a Follow button,
  #5474; the section above replaces that.)
- **`/maps`** holds the data map, the Data Stories tiles, the decisions and state-bill maps, moved from home unchanged.
  `/#national`, `/#data-stories`, `/?map_state=` and `/?story=` open `/maps` with the same parameters. A story's Close goes
  to `/maps`. (From 28 December 2026 the Maps tab opens the map itself and `/maps` is one press from it:
  "The Maps tab opens the map", #5505.)
- **No longer on home:** the town's story block (`HomeYourTown`); it is on the town's page.

## One page with no map: owner's decision of 25 December 2026 (#5385)

Later the same day the owner reviewed a local copy and asked for this. It changes the home page and the header described
in the section below; the other screens of the saved version stay.

- **The top of home** is the search-first front door, "What is your local government deciding?", with topic chips and
  Explore data stories. The owner compared it with the ZIP-box top on 25 December and chose it. A reader with a town sees
  that town's stories there instead.
- **Weekly email** is offered in Your Town and on the town page, never in the top or under National. It is one Subscribe
  button: no email field until the reader taps it, and a signed-in reader only confirms (owner, 25 December). Since
  28 December it is also the button in the band at the top of Home (#5484, above); the one-button rule is unchanged.
- **Home** has no map and scrolls through four sections: the reader's town or the town finder (`#town`), **National**, the
  Data Stories picture tiles (`#national`), **How it works** with Our Impact and Our Mission (`#how-it-works`), and Search
  (`#search`). The place's meetings, Where your taxes go and Government spending stay: under the town, or under National
  when no town is known. The "How we know" block and its links are gone from home; the nonprofit line is small print.
- **Header:** the C1 mark, **Your Town** (named after the town once known, with ▾ to change it), **National**, **How it
  works**, **Search** and the account button, the same four on the phone's bottom bar. Each scrolls home to its section,
  from any page. The underline, nearly the width of the word, follows the section being read. Home has no header topic row.
- **Pages kept:** `/stories`, `/search`, `/your-town`, `/how-it-works` and the footer are as in the saved version.
- **A story's Close** goes to `/#national`.

## The saved version is back: owner's decision of 25 December 2026 (#5360)

The owner compared versions of the site and chose the one saved on 24 December 2026 (branch `save/5206-2026-12-24`), with
its screens "winning wherever they clash with main". So the header is the one in the
[16 December decision](#decision-of-16-december-2026-4138) again:

- **Header:** the C1 mark, the place switch, **Your Town**, **Data Stories**, **Search** and the account button. Each link
  opens its own page. A phone has the same three links plus Home in a bar at the bottom.
- **Home** opens with "Know what's happening where you live." and the town finder, or with the reader's town, then the three
  doors, the map and How we know. It isn't one scrolling page with a section menu any more (#5340).
- **Search** is a page at `/search` again. The search sections at the end of the town and National pages are gone (#5277).
- **`/stories`** lists every topic as a headline card, not picture tiles (#5250).
- **The footer** has its row of links to the sections again.

Kept from after the saved version: data, API, privacy and safety changes, and the fixes listed in
[pull requests for #5360](https://github.com/getcommunityone/open-navigator/issues/5360). The sections from 23 and 24 December below
are kept as a record; they no longer describe the site.

## The header's Search is a box (owner, December 26, 2026)

On wider screens the header's **Search** link is a search box, "I'm looking for…". It searches what is being read: the
whole country from National, the reader's place from Your Town and other pages, and the town from a town page. The box
says which. The `/search` page keeps only its own box, and a phone keeps **Search** in the bottom bar.

Both boxes share one drop-down (`useSearchSuggestions`, `SearchPanel`):

- **Empty:** **Recent** (records opened and words searched, kept in this browser only, with **Clear**), then
  **Try searching for**, the most discussed questions. In a town they are the **state's**, and the heading names the
  state, because questions have no town ranking.
- **Typing:** "Search all results for…", **Recommended questions**, then matching records.

Results wait for Enter or a pick, so the drop-down never covers results that change under it. This replaces
search-as-you-type (#5277) and the rows of suggestion buttons before a search. The browser tab and phone icons are the
header's C1 ring; the picture for shared links is unchanged.

## Search on home, and the underline (owner, December 24, 2026)

Home also ends with the search section, held to the reader's town when home leads with it. The header's **Search** link is
underlined while the reader is in that section (`useSectionReached`).

## Search is the end of a page, not a page: owner's decision of 24 December 2026 (#5277)

The owner asked for search "at the bottom of both your town and national" with the single-page scroll the home page had
before #4260, "so search is not its own separate page". This supersedes the separate Search page at `/search`, and the
`/search` rows and the Search breadcrumb in the sections below, which are kept as a record.

- **Where it is.** A town's front page (`/jurisdiction/:id`) and the National page (`/stories`) each end with a search
  section (`#search`). Results show in place. It is the same search as before, loaded only when the reader gets near it
  or the address asks for it.
- **The header's and phone bar's Search** glide down to the section (no animation when the reader asks for reduced
  motion). From any other page, including a town's section pages, they open `/stories#search` with the header's place.
- **Scope.** A town page's search is held to that town and its heading names it. State bills, policy questions, causes
  and grant opportunities are left out there, because they can't be held to one town. **Search all of [state]** opens the
  National page's section for the state. On `/stories` the search follows the page's place.
- **Old links.** `/search?...` opens `/stories?...#search` with the same words, type and filters.
- **The lit header item** is the page's own (Your Town or National). Search is not lit, since it is not a page.

## One switch and Search: owner's decision of 23 December 2026 (#5205)

The header is the C1 mark, one switch **town ▾ | National** (the left half reads **Your Town** until a town is known;
before December 24, 2026 it read "Your Town · town", #5275), then **Search** and **Sign in**. The owner approved
it on a mockup ("this top nav looks correct yes") because Data Stories as a top menu item "was a problem", and chose the
words "Your Town" over "Place".

- **Each half opens its own front page.** Your Town opens the reader's town, or asks which one. National opens `/stories`,
  every topic nationwide. `▾` changes the town. Before, National changed the place of the page the reader was on.
- **A state is part of National.** The reader reaches a state by drilling into the country, so a state page lights National,
  and its title and breadcrumb name the state. This replaces the header naming a drilled state (#2719). The links and
  searches the header carries still keep that state.
- **A page about no place lights neither half** (chat, settings).
- **Widening a page in place** is done on the page: the breadcrumb on `/stories` and `/search`, and **← United States map**
  on a place-scoped Home, which is back (#5166 had removed it because the National half did that job).
- **The page itself is still called Data Stories** in its heading, breadcrumb and footer link. Only the menu item is gone.
- The phone bar is Your Town, National, Search.

This replaces the three links below, which are kept as a record.

## Earlier on 23 December 2026: three links (#5174)

The header and the phone bar are **Your Town · Data Stories · Search**, plus the place switch and Sign in. This replaces
the four links set earlier the same day, which are kept lower down as a record.

- **"Data Stories", not "Topics / Stories".** The owner prefers the name. The page heading, breadcrumb, footer and guides
  use it too.
- **No map link in the header.** The owner likes the map but found a fourth link made the header too busy. The map opens
  from **Explore the map** near the top of `/stories`, and from **Maps / Explore** in the footer.
- Nothing in the header lights up on `/data-explorer*`.

`SiteHeader.test.tsx`, `SiteHeader.profileMenu.test.ts` and `web_app/e2e/home-link.check.mjs` hold the three links in place.

## Earlier on 23 December 2026 (approved target sitemap A & E, #5104, #5143)

On 2026-12-23 the owner approved the updated target sitemap (items A–G, [#5104](https://github.com/getcommunityone/open-navigator/issues/5104)),
which superseded the 16 December three-item bar and the 8 December "No Open data item" rule (#672):

| Header item | Opens | Lit on |
|---|---|---|
| **Your Town** | `/your-town`, then the town's page | `/your-town`, `/jurisdiction/*`, `/this-week/*` |
| **Topics / Stories** | `/stories` | `/stories*`, `/challenge*` |
| **Maps / Explore** | `/data-explorer/map/us/2024/median_household_income` | `/data-explorer*` |
| **Search** | `/search` | `/search` |
| **Sign in** | Account dropdown (authentication and signed-in controls only) | — |

- **Desktop and phone match.** `PhoneNav` shows the exact same four destinations (`Your Town`, `Topics / Stories`, `Maps / Explore`, `Search`) in the same order as the desktop top bar. The `C1 CommunityOne Navigator` brand link in the header goes home on every width, carries `aria-current="page"` on `/` with a solid teal active `C1` badge and bottom indicator, and shows a compact `Home` label under `C1` on phones (`< 640px`) (#5143, #5166).
- **Section titles and footer links match the top nav (#5166).** `/stories` is headed `Topics / Stories · <scope>`, `/how-it-works` titles its guides `How to use Topics / Stories` and `How to use Your Town`, and the footer's explore links use `Topics / Stories` and `Maps / Explore`. On Home, the main story headline renders as a real `<h1>`.
- **Uniform inner-page breadcrumbs (#5177, #5189).** Every inner page family (`/jurisdiction/*`, `/stories`, `/search`, `/how-it-works*`) opens with the same shared `PageBreadcrumb` (`Home › <Section> › …`), carrying `?state=&city=` back to Home. The separator is `›`, not `/`, so `Topics / Stories` doesn't read as two levels. On `/stories` and `/search`, the breadcrumb carries the active place hierarchy (`Home › Topics / Stories › Alabama › Tuscaloosa`, `Home › Search › Alabama › Tuscaloosa`), so clicking the state widens a city scope to the state in one click (`web_app/CLAUDE.md`, one-click broaden). Town pages read `Home › Your Town › Alabama › Tuscaloosa County › Tuscaloosa` (and `… › Tuscaloosa › <Section>` on town sub-pages), so the state's places and the county's page stay one click up.
- **Single place switcher and no competing duplicate controls (#5166, #5177, #5189).** The header place control is the place switcher on every page (Home also keeps its inline headline town finder, item C): when no town is set it reads `All U.S. ▾` (opening `LocationPickerDialog`, without duplicating the `Your Town` pin icon), and when a town is active it keeps the one-tap `[📍 Town, ST ▾ | National]` toggle (#1301) with a one-click `Show all of <State>` broaden control inside the dialog. Home story headlines keep the place in the headline as its inline town finder (`[America ▾] has …`, #1206; target sitemap item C, #5104) and show the same real meeting count on desktop and phone alike (AGENTS.md #5103). On place-scoped Home (`/?state=&city=`, not a `map_state` drill), `MapDrillBar` omits the duplicate `← United States map` button and relies on the header's `National` toggle (`← United States map` still appears during `map_state` drills per #2719). On `/your-town`, the duplicate `Our Town Weekly` tab is removed from the tab bar because the primary `Get Our Town Weekly` action sits directly below it (the edition stays one click away as `Read the latest edition` beside that action on every town page, and in the footer and `TownFollow`), and town section tabs wrap cleanly as compact underlined tabs on phones to match desktop without clipping or clashing with the week pills below. On `/search`, duplicate per-tab count headings above result cards are removed, the mobile `Filters` button sits inline beside `Sort`, and phone result-type tabs wrap compactly so every category is visible without mid-word clipping.
- **Account button holds authentication and signed-in controls only (items A & E).** The guest button reads `Sign in` and lists sign-in providers only. `Maps / Explore` moves to the top nav; `Newsletters`, `Your alerts`, and `Chat & Contact` live in the footer (with alerts and newsletters also under the signed-in account menu and Settings).
- **Topic pill row omitted on `/` and `/stories`.** Home opens on the national map (#5116) and `/stories` already lists every topic as a card, so `.sh-trend` does not repeat the cards above them on desktop while hidden on phone (#5143). On topic drill-down pages (`/browse-topics`, `/challenge/*`, and `/stories/:id` when no story bar is present), every topic pill navigates directly to `/stories/:id` (item B).

"Your town, not Our town" (#4213) and keeping **How it works** in the footer still hold. The earlier decisions below are kept as a record.

## Decision of 16 December 2026 (#4138)

The owner's usability brief replaces the three items below. The header is now:

| Header item | Opens | Was |
|---|---|---|
| **Your Town** | `/your-town`, then the town's page | a section of home |
| **Data Stories** | `/stories` | a section of home |
| **Search** | `/search` | a magnifying glass that scrolled home |

- **How it works moves to the footer** and to "How we know" at the foot of home. It answers a question a reader has later,
  not one they arrive with.
- **The header's filters button is gone.** Search has its own Filters button beside its box, so the header had two ways to
  open one drawer.
- **The row of topics shows on home, story and topic pages only** (`showsTopicRow`), and not on a phone's home page, where
  it had room for one topic.
- **A phone has the same items, plus Home, in a bar at the bottom of the screen** (`PhoneNav`). A story hides it, because it
  has its own bar there.

The rest of this page is the earlier decision, kept as a record. "No Open data item" and "Your town, not Our town" still hold.

## The header on 8 December 2026

`web_app/src/components/SiteHeader.tsx` shows three items named by task: **Data stories** (`/stories`),
**Your town** (`/#places`) and **How it works** (`/#how-it-works`). The Data explorer is in a separate section of
the profile menu, by the owner's decision in #672.

Rename shipped in [#2651](https://github.com/getcommunityone/open-navigator/issues/2651) (2026-12-14).

## Decision of 8 December 2026

Keep three items, named by the reader's task:

| Header item | Goes to | Change |
|---|---|---|
| **Your town** | `/#places` | Rename from "Places" |
| **Data stories** | `/stories` | None (sentence case) |
| **How it works** | `/#how-it-works` | None (sentence case) |

- **No "Open data" item.** The Data explorer and developer pages stay in the profile menu (#672).
- **No "My money and help" item.** The tax estimate and help tools are reached from a town's page, where they are about
  that town. They get a header item only once they serve every town.

- **"Your town", not "Our town" (owner, 2026-12-16, #4213).** The weekly newsletter is named Our Town Weekly, but the header
  speaks to the reader and matches the "Find your town" button. "Our town" there could mean CommunityOne's own town.
  - 2026-12-23, #5131 (applied by an agent, not a new owner decision): the town masthead eyebrow, document title and
    Home's town link now say `Your Town` like the header, and the newsletter button on Home and on town pages says
    `Get Our Town Weekly`. Town front pages follow the target sitemap (item D, #5104): `Top stories` + `Coming up`, with
    date tiles instead of the same chamber placeholder photo on each `Coming up` card.

## Why

The review suggested four areas. The header already has three, and the two areas it would add either undo an owner
decision (#672) or point at tools that don't yet work everywhere. A rename makes the existing items read as tasks
without adding a control (`AGENTS.md`, UX: simple first).

The rename is [#2651](https://github.com/getcommunityone/open-navigator/issues/2651).

### Header search (owner, 2026-12-26, #5429)

At 1200px and wider the header has a search box with an "I'm looking for" choice: Meetings, Decisions, Officials, Towns, Topics
or Nonprofits. It opens `/search` with that filter and the header's place (Towns searches everywhere). Narrower screens keep
the Search link.
Officials searches government officials only (`types=leaders`), never private people. It doesn't show their votes yet.

### One bottom bar (owner, 2026-12-26)

On desktop and phone, navigation is a bar fixed to the bottom: **Feed**, **Reels**, **Your Town**, **Maps**. The top header
holds the logo, the "I'm looking for" search and the account button. How it works, Search and Change town are in the
account menu. This replaces the header links and the Search item of the phone bar described above. A story still hides
the bar behind its own controls. The topic chip row on story pages is unchanged.

## Final design, 2026-12-27 (owner)

- The tag line "A nonprofit, nonpartisan navigator for your local government." is a strip at the top of every page.
  Since 28 December 2026 it ends with an **Our mission** link (#5498), and it sits in a pale strip under the header, on
  Home only (#5516).
- Home, Reels, Your Town and Maps are tabs at the top from 768px wide, and a bottom bar on a phone. "Feed" is now
  "Home".
- The header search has a type on the left and a drop-down of types and suggested topics. It replaces both the "I'm
  looking for" picker and the plain search box.
- A location button ("Tuscaloosa, AL | Change" or "Choose your town") is in the header of every page.
- Reels has a dark footer on a phone, and no header there (#5520).

The values are in the [brand kit](brand-kit.md).
