---
title: Site navigation
description: The shared header on every page — its links, the place control, the phone layout and per-page titles (#1191, #1566).
---

# Site navigation

Every page, home included, renders one header: `web_app/src/components/SiteHeader.tsx`. Change it there and it changes
everywhere. Issue: [#1191](https://github.com/getcommunityone/open-navigator/issues/1191). The look of
the site: [Site look and navigation](../development/site-look-and-navigation.md). The whole proposed site, page by page:
[Site map](../development/site-map.md).

## Links

| Link | Goes to | Lit on |
| --- | --- | --- |
| Your Town (left half of the switch) | the named town's page, or `/your-town` to ask which one | a city in the address, `/your-town`, `/jurisdiction/*`, `/this-week/*` |
| National (right half of the switch) | `/stories` | topics, search and home at state or national scope |
| Search | the search section of this page (home, town front page, `/stories`), else `/stories#search` | none: it is a section, not a page (#5277) |

- Each link opens its own page, from home too ([#4138](https://github.com/getcommunityone/open-navigator/issues/4138), [#5104](https://github.com/getcommunityone/open-navigator/issues/5104), [#5143](https://github.com/getcommunityone/open-navigator/issues/5143)). Why:
  [Top navigation decision](../development/top-navigation-decision.md).
- The switch and Search are the whole menu (owner, 2026-12-23, #5205). `▾` beside the town changes it. A page with no place (chat, settings) lights neither half. The rule is `headerModes` in `web_app/src/utils/headerPlace.ts`.
- The map has no header link (owner, 2026-12-23, #5174): it opens from **Explore the map** on `/stories` and from the footer.
- **Sign in** holds authentication only when signed out (and signed-in account controls — profile, settings, alerts, newsletters, sign out — when signed in).
- **Newsletters**, **Your alerts**, **Chat & Contact**, **How it works**, **Take action** (`/explore`) and **Our aims** are in the footer. Our aims opens `/about#impact`; the
  anchor keeps its old id so old links work (release review v1.0.0-rc.1). The footer's index links read **Data Stories** (`/stories`), **Maps / Explore** (`/data-explorer/map/us/2024/median_household_income`), and **All places** (`/jurisdictions`) so footer labels match the top navigation (#5166).
- Old links to sections that left home still work: `/#search`, `/#how-it-works` and `/#impact` open the new pages
  (`movedHomeSection` in `web_app/src/utils/homeSections.ts`). `/#data-stories` and `/#places` are still on home.
- Every internal header and footer link carries the place in the address (`?state=&city=`) — including from `/jurisdiction/*` and `/this-week/*` pages via `pagePlace` (#5166) — so the destination keeps the reader's scope
  (CLAUDE.md, scope label rule). The footer works the place out the same way the header does (a story's path URL and town page place count), and
  its **Newsletters** link follows the header's place, saved town included. **Maps / Explore** is the exception: the Data
  Explorer sets its own geography in its path, so its link carries no `?state=&city=`.
- Which link is lit is governed by pure functions in `web_app/src/utils/navActive.ts`, tested in `navActive.test.ts`:
  `activeNavKey(pathname)` marks the brand home link current on `/` (the `C1` mark looks the same on every page, #5278; phones colour its `Home` caption) and lights the matching nav link (`places`, `stories`, `search`) with `aria-current="page"`. Every inner page family (`/jurisdiction/*`, `/stories`, `/how-it-works*`) opens with the shared `PageBreadcrumb` (`Home › …`, #5177) so the way up and back home is consistent everywhere.

## Section names

Every section has one plain name, kept in `web_app/src/utils/plainNames.ts`
([#4257](https://github.com/getcommunityone/open-navigator/issues/4257)). A page, its links and its title read the name from
there. Addresses, API fields, lens ids and analytics event names keep the old words, so old links still work.

| Name now | Name before |
| --- | --- |
| Government spending | Money Moves |
| Where your taxes go | Show me my money |
| Meetings worth a closer look | Raised Eyebrows |
| Disputed decisions | Contested |
| Latest meetings | What's New |
| Compare communities | Where towns stand |
| Public comments | Who spoke up |
| Issues being decided | Policy questions |
| Find local help | Get help here |
| Explore community data | Data Explorer |
| License plate cameras (tile and story titles) | Flock and license plate readers |
| Find your town (button) | Find my town |
| All places | Places |
| All topics (footer) | Topics |

On `/explore`, the plan paths read **Get help for me**, **Change something in my community** and **Tools for my work**
(were Personal, Macro and Professional Path), and its next two steps **Find people working on it** and **Set a goal and
follow it** (were Identify Allies and Define Success). Release review v1.0.0-rc.1 (2026-12-18).

A name never suggests wrongdoing. "Meetings worth a closer look" lists unusual records, such as sole-source contracts, and
says a person should check them.

## Place control

The place control sits in the header at every width: beside the brand on desktop and phones, and on its own row on tablets (640–1023px; see below). On a page whose data follows
`?state=&city=`, it names that page's **actual scope**
([#1205](https://github.com/getcommunityone/open-navigator/issues/1205), CLAUDE.md scope label rule). The scope-aware
pages are `/stories*`, `/jurisdictions`, `/browse-topics`, `/browse-causes`, `/decisions-map`,
`/policy-questions`, `/data-centers` and `/advocacy-topics` (`SCOPED_ROUTE_PREFIXES`).

| Page state | Control |
| --- | --- |
| No town saved or in the URL | `All U.S. ▾`, naming the active national scope and opening `LocationPickerDialog` (#5189) |
| `?state=&city=` in the URL (or town page) | `[📍 Tuscaloosa, AL ▾ \| National]`: the town half opens `LocationPickerDialog` (which also offers one-click `Show all of <State>` broadening when a city is selected); `National` switches to national scope in one tap |
| National chosen while a town is saved | `[📍 Tuscaloosa, AL \| National]`: `National` is active, and the town half returns to the town in one tap |

The picker is `LocationPickerDialog` (`web_app/src/components/LocationPickerDialog.tsx`), opened from the header's place switcher and from the place in Home's headline (its inline town finder, target sitemap item C, #5104). The dialog wraps the real geocoder (`AddressLookup` → `/api/geocode/search`), offers one-click `Show all of <State>` broadening when scoped to a city, closes on Escape, the ✕ or a tap outside, and gives focus back to the control that opened it. Nothing is hard-coded. The rules are `headerPlaceState()` and `phonePlaceState()` in `web_app/src/utils/headerPlace.ts`.

A pick goes through `usePlacePick()` (`web_app/src/hooks/usePlacePick.ts`):

1. It saves the place (`LocationContext`, so later visits keep it).
2. On the home page it clears any carried `?state=&city=`: home's scope is the saved place. On every other page it writes
   the pick into `?state=&city=` (and drops `page`), so the page's scope label, query and results change together.
3. When the address changed, its navigation carries a pick marker in history state. `Layout` remounts the routed page
   once that navigation has committed, because most pages read their scope from the address once, on mount. In-page
   URL changes carry no marker, so they never remount.
4. It fires `open-navigator:place-picked`; the home page resets its City / State / National level to the new place's.

The dialog traps Tab and locks the page's scroll while open.

## Search is the end of a page

Search has no page of its own (owner, 2026-12-24, [#5277](https://github.com/getcommunityone/open-navigator/issues/5277)). A
town's front page (`/jurisdiction/:id`), the National page (`/stories`) and home (`/`) each end with a search section, `#search`
(`web_app/src/components/search/SearchSection.tsx`, which holds `pages/UnifiedSearch.tsx`). Its code and data load only
when the reader is near it, or the address has `#search` or a search in it.

- The header's and the phone bar's **Search** glide to the section (at once under reduced motion). The section stays in
  view while content above it is still loading, until the reader scrolls, clicks or types. From any other page they open
  `/stories#search` with the header's place (`sectionSearchHref` in `web_app/src/utils/searchSection.ts`).
- A town page's search is held to that town, and its heading says so. State bills, policy questions, causes and grant
  opportunities are left out (`TOWN_LEFT_OUT`). **Search all of [state]** opens the National page's search for the state.
- The API can narrow a search to a city or town only. A county's or school district's front page searches the whole
  state, is headed with the state, and says it can't yet be narrowed to that county or district (`townSearchPlace`).
- The browse tiles count whole states, so a town page's search leaves them out. On `/stories` with a city they say the
  counts are for the whole state.
- **Back** after searching, or after the header's Search, returns the reader to where they were on the page.
- The footer's **Search** goes where the header's does.
- `/search?...` redirects to `/stories?...#search`.

## Search keeps its filters

The search's address holds every filter, and nothing else does
([#4267](https://github.com/getcommunityone/open-navigator/issues/4267)). Each control changes it through `patchSearch` in
`web_app/src/utils/searchUrl.ts`, which starts from the current address, so a filter it isn't told about stays. A copied
address opens the same view, and Back and Forward step through tabs, pages and filters. Any change but a page change goes
back to page 1.

- **Chips.** Non-place filters in force (dates, body, document type, result types, topic, cause, county broaden, sort,
  and so on) appear as removable buttons under the search box with **Clear all**, and increment the **Filters** badge
  ([#5123](https://github.com/getcommunityone/open-navigator/issues/5123)). Active state/city scope stays in the shared
  header place toggle (`[Town ▾ | National]`), the results summary line, and the **Filters** drawer (its State list, and
  a City row whose **Search all of [state]** button widens the town to its state) so the town is not repeated three times. The words searched for stay.
- **Result types** sit under plain headings (`web_app/src/utils/resultGroups.ts`). `types=` lists the ones picked; with none
  listed the search covers all of them, and `types=none` means none is ticked. On phones, the result-type tabs
  (`SearchResultTabsMobile`, `#5189`) wrap compactly so every category (including Meetings and Bills) is visible without
  mid-word clipping, `Filters` sits inline beside `Sort` once results are showing, and redundant per-tab count headings
  above the result cards are omitted.
- **Dates** ([#4268](https://github.com/getcommunityone/open-navigator/issues/4268)): Any time, Past 30 days, This year, or two
  dates of the reader's own. The days themselves go in the address (`date_from`, `date_to`), so a copied link doesn't drift.
  Only meetings, decisions, meeting videos, agendas and minutes, bills and news have dates. The other kinds are left out while
  a range is set, and the page says so (`DateFilter.tsx`, `searchDates.ts`).
- **Nothing found** names the place and filters, and offers a wider place, each filter to take off, the town's page, topics
  and the meeting chat (`NothingFound.tsx`).
- **Before a search** the page offers words to try (`SearchStart.tsx`) and four lists to browse: questions, topics, causes
  and places (`SearchBrowse.tsx`).
- **The header's Search** starts in the place the header names (`searchStartQuery` in `headerPlace.ts`): the reader's own town
  on home, the whole country where the page shows national data.

## Home's front door

With no town, Home opens on the search-first front door (#5138, `web_app/src/components/home/HomeHero.tsx`): "What is your
local government deciding?", a search bar that opens `/search?q=…`, **Try** chips from the live topics and **Explore data
stories** (`/stories`), with the map below. The search, the chips and the link keep the page's `?state=&city=`.

A reader with a saved town sees "What's happening in [town]" instead: the top stories and what is coming up, from the
same records as the town's front page (`HomeYourTown.tsx`). National, a whole state, or a drilled map never count as a town.
The hero holds the page's one `h1`.

## The "Find your town" box

`/your-town` and the page-not-found page have one box for a ZIP code (`web_app/src/components/home/FindMyTown.tsx`,
rules in `web_app/src/utils/findMyTown.ts`). "Don't know your ZIP? Search by city or county" turns it into a name box.

- **It never asks for a street address (owner, 2026-12-17, [#4306](https://github.com/getcommunityone/open-navigator/issues/4306)).**
  The town is all we need. The town picker, Settings and the tax steps follow the same rule. A typed "123 Main St" is not
  looked up: the box asks for the ZIP, city or county instead (`looksLikeStreetAddress` in `resolvePlace.ts`).
- It looks a place up only when the button is pressed, never while the reader types. We keep the town and drop the text
  (#4258).
- A named city ("Tuscaloosa, AL") opens its page at once. A name that fits several places lists them.
- A ZIP split between places asks which one is home, with each place's real share (`/api/lookup/zip`, #2927). A ZIP
  with one town opens it. A ZIP the table doesn't hold (PO boxes only) gets the geocoder's cities that we have a page for,
  and the county. When no city is known, it says so and asks for the city's name.
- A state alone opens the list of that state's places.

## What's near my home

`/near-home` (`web_app/src/pages/NearHomePage.tsx`, words in `web_app/src/utils/nearHome.ts`, #4216) answers "what is
going on near my home?". Each town's front page links to it. The reader presses "Use my location" or types a 5-digit ZIP, and
`POST /api/near-home` (`api/routes/near_home.py`) answers.

- **A location** gives what we hold within a mile in a straight line: local decisions (newest first), then food, shelter,
  health care, job centers and data centers (nearest first), up to five of each with the whole count. The U.S. Census
  Geocoder names the city, town or county that governs there.
- **A ZIP** is an area, not a point. It lists places with that ZIP in their address, under "In your ZIP code", with no
  distance and no decisions.
- **Left out, and the page says so:** meetings (they have no location), data center sites known only by town, and
  shelters that keep their location private. Feed America rows with no page of their own are left out too (#4281).
- **A kind that can't be read** says "We couldn't load …", never "none".
- **Follow my neighborhood** comes after a location answer, not a ZIP one (`NeighborhoodFollow.tsx`, `lib/myNeighborhood.ts`). A
  signed-in reader saves the answer's Census block group, an area of about 600 to 3,000 people, with
  `PUT /api/me/neighborhood` (`api/routes/my_neighborhood.py`). The page says so before the button, and says the location
  isn't saved. A signed-out reader signs in first and shares the location again, because we don't keep it.
- **Coming back,** the page opens on "Your neighborhood" with no location shared. Distances are from the middle of the area
  (`public.census_block_group`), within a mile, or further for an area that covers more ground (10 miles at most).
  "Stop following" clears the saved area at once.
- **A decision's headline is masked** as on its own page: private names shortened, street addresses shown as `[address]`.
- **It never asks for a street address (owner, #4340), and the location is used once.** It travels in the request body, and is in no URL, log, trace, analytics event or storage.
  `tests/test_api_near_home_4216.py` and `NearHomePage.test.tsx` check this.

## Our Town Weekly on home

When home knows the reader's town and that town has a weekly edition, the town block ends with the weekly email's sign-up
([#4278](https://github.com/getcommunityone/open-navigator/issues/4278)): one email field and one button, or the one-press
follow for a signed-in reader. A town with no edition, a whole state, National and a first visit don't show it. Code:
`HomeWeekly` in `web_app/src/components/home/HomeYourTown.tsx`, using the same `NewsletterSignup` as the town page.

## Phone header place selector

Below 640px the place selector sits in the header row beside the C1 mark; from 640 to 1023px it takes its own row under the brand, links and account controls, on every page
([#1566](https://github.com/getcommunityone/open-navigator/issues/1566); first asked in [#1301](https://github.com/getcommunityone/open-navigator/issues/1301); owner, 27 Nov 2026: *"the location
selector should always be in the header on mobile … the simple pin + ZIP version … a way to quickly toggle national"*).
On a phone narrower than 520px the "CommunityOne Navigator" name is hidden; the C1 mark stays.

| State | Selector |
| --- | --- |
| No town saved or in the URL | `📍 [ZIP] Go`: a 5-digit field (numeric keyboard). The ZIP resolves through the same `resolveZipToChoices` as the picker; a ZIP that spans places lists its real choices; an unknown ZIP says so |
| A town, scope-aware page | `[📍 Tuscaloosa, AL \| National]`. The pressed side is the page's scope: the town writes `?state=&city=`, National clears them |
| A town, Home | The same toggle. National sets `?scope=national` (#1285), and the town side removes it |
| A town, town page (`/jurisdiction/*`, `/this-week/*`) | The same `[📍 Tuscaloosa, AL \| National]` toggle (#5131). Clicking National opens Home at `/?state=…&city=…&scope=national` so one tap returns to that town |
| A town, a page with no place scope | `📍 Tuscaloosa, AL` only (nothing to toggle) |

One tap switches sides and the saved town is kept, so going back needs no retyping. Going to National remembers the place just left for the rest of the visit (not saved), so a deep link like `/search?state=GA` with no saved town still has a one-tap way back, and the way back is the place the page had, not a different saved town. Tapping the pressed town side opens
the ZIP field to change it (✕ keeps the current place). The toggle replaces #1285's phone-bar "× National"; desktop keeps
"× National" beside its place control. The rules are `phonePlaceState()` and `searchForScope()` in
`web_app/src/utils/headerPlace.ts` (tested in `headerPlacePhone.test.ts`). The component is
`web_app/src/components/HeaderPlaceScope.tsx` (wrapping `PlaceScopeToggle.tsx`). Check it in a browser with `node web_app/e2e/phone-place-header.check.mjs`.

## Phone layout (no menu)

There is no ☰ menu at any width ([#1566](https://github.com/getcommunityone/open-navigator/issues/1566); owner, 29 Nov
2026: *"we don't want the left hand hamburger menu ever even on mobile put those menu items on the right hand like it
used to be and make sure the local national toggle display on mobile"*). Everything stays in the header:

- **Phones (below 640px):** one row at the top: the C1 `Home` mark, the Your Town / National switch, and the `Sign in` / profile button on the right.
  **Your Town, National and Search** sit in a bar at the bottom of the screen (`PhoneNav.tsx`, #4138, #5143), matching the desktop header in label and order. The bar's height is `--phone-nav-height` on `<html>` (`0px` on wider
  screens): anything else pinned to the bottom sits above it with `bottom: var(--phone-nav-height)`. A story hides the bar,
  because it has its own.
- **Tablets (640–1023px):** the top row has the brand, Search and the `Sign in` / account control on
  the right. The place toggle takes a second row under it.
- **Desktop (1024px and up):** a single row: brand, Your Town / National switch, Search, `Sign in` / account.
- The header publishes its real height as `--site-header-h` on `<html>`. The home page's in-page jumps (the story map and the
  meetings) use it for `scroll-margin-top`, so a section lands just under the header whatever its height (the tablet header has two rows).
- Story sound is controlled in Settings (`/settings`). A story's top bar has no sound switch or screen word (#5281).
- **Search** sits at the bottom of both a town's front page and `/stories` (`#search`). Clicking Search in the header or phone bar smoothly scrolls to it (no animation with reduced motion); from any other page it opens `/stories#search`. Old `/search?...` links redirect to `/stories?...#search` with the same query and filters (#5277).
- On a desktop, what follows a story screen's map or chart waits behind **More on this screen**, so the screen has one scrollbar (#5281).

Check it with `node web_app/e2e/home-link.check.mjs` (360, 412 and 1440px; `--width 360` runs one of them) and
`node web_app/e2e/phone-place-header.check.mjs`.

## Sign-in recovery

If Google sign-in takes too long or the browser opens a used sign-in link, CommunityOne shows a retry message. It returns to the original page and keeps its place filter when the sign-in request included a return page and is still available. Otherwise, it returns to the homepage. An existing sign-in session is still loaded.

## Page titles

`useDocumentTitle(page)` (`web_app/src/utils/useDocumentTitle.ts`) sets `document.title` to `"<page> | CommunityOne Navigator"`
and puts the default title back when the page unmounts. Home keeps the default title.

| Page | Title |
| --- | --- |
| `/` | `CommunityOne Navigator \| Local government decisions` |
| `/stories` | `Data Stories \| CommunityOne` (or `Data Stories · Tuscaloosa, AL \| …` with a place) |
| `/stories/:id` | `<Topic> — Data story \| CommunityOne Navigator`, e.g. `Guns — Data story \| CommunityOne Navigator` |
| `/jurisdictions` | `All places \| CommunityOne Navigator` |
| `/jurisdiction/:id` | `Your Town: <Place, State> \| CommunityOne` |
| `/jurisdiction/:id/meetings` (and `government`, `money`, `community`) | `Meetings: <Place, State> \| CommunityOne` |

The story route takes the topic's name from the story registry or the topic catalog. It does not use the story's
conclusion headline, because that is computed inside the story page.

## Old addresses that redirect (#4211)

These addresses no longer have a page. Each redirects and keeps the old link's `state`, `city`, `q` and other query
parameters. The table is `web_app/src/data/oldPageRedirects.ts`, and `oldPageRedirects.test.tsx` checks every row.

| Old address | Opens |
|-------------|-------|
| `/search` | `/stories#search` (#5277) |
| `/documents` | `/stories?types=meeting_documents#search` (old `search=` becomes `q=`) |
| `/services` | `/explore#explore-find-help` (Find local help needs a place id, so there is no place-free address) |
| `/nonprofits-hf` | `/nonprofits` |
| `/support` | `/chat` |
| `/home-original`, `/design-lab` and its sub-routes | `/` |
| `/dashboard`, `/analytics`, `/heatmap` | `/data-explorer` |
| `/opportunities` | `/policy-map` (State bills) |
| `/fact-checking`, `/debate-grader` | `/explore` |
| `/topics/<id>` | The topic's decision page, or its meeting page when we don't hold the decision (#4282). It asks `GET /api/event-topic/<id>`, so it has its own page (`TopicLinkRedirect.tsx`) and isn't in the table. An unknown id shows Page Not Found. |
