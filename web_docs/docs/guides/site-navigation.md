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

| Link | Scrolls home to | Lit on |
| --- | --- | --- |
| My Town, or **My Towns** with two or more ([My towns](#my-towns)) | `/your-town` | home's town section, `/your-town`, `/jurisdiction/*`, `/this-week/*` |
| National | `/#national` | home's Data Stories tiles, `/stories*`, `/challenge*` |
| How it works | `/#how-it-works` | `/how-it-works*` (home sends the reader there) |
| Search | `/#search` | `/search` (home sends the reader there) |

- Home is one page ([#5385](https://github.com/getcommunityone/open-navigator/issues/5385)). Why:
  [Top navigation decision](../development/top-navigation-decision.md). It is short until a town is known, then opens on
  that town's decisions ([Home, decisions first](../development/home-decisions-first.md),
  [#5566](https://github.com/getcommunityone/open-navigator/issues/5566)).
- The pages `/your-town`, `/stories`, `/search` and `/how-it-works` still exist and are linked from the footer.
  Every footer link on this page is on computers only: a phone's footer has just Corrections, Privacy Policy and Terms of Service
  ([#6028](https://github.com/getcommunityone/open-navigator/issues/6028)).
- **Take action** (`/explore`) and **Our aims** are in the footer. Our aims opens `/about#impact`; the anchor keeps its old
  id so old links work (release review v1.0.0-rc.1). The footer's index links read **All topics** (`/browse-topics`) and
  **All places** (`/jurisdictions`), beside **Data stories**, the guided view.
- `/#town` (the weekly email) is on home, and so is `/#quotes` once a town is known (before that it opens
  `/what-people-say`). `/#national` opens `/maps`, `/#search` opens `/search`,
  `/#how-it-works` opens `/how-it-works` and `/#impact` opens `/about#impact`.
- **Maps** (the map explorer, named "Explore community data" before [#5510](https://github.com/getcommunityone/open-navigator/issues/5510)) also has an item in its own separated **Explore** section inside the profile/account dropdown (signed in or out, opening `/data-explorer/map/us/2024/median_household_income` and highlighting with `aria-current="page"` under `/data-explorer`), rather than in the main header nav ([#672](https://github.com/getcommunityone/open-navigator/issues/672)).
- Every link carries the place in the address (`?state=&city=`), so the destination keeps the reader's scope
  (CLAUDE.md, scope label rule).
- Which link is lit is governed by pure functions in `web_app/src/utils/navActive.ts`, tested in `navActive.test.ts`:
  `activeNavKey(pathname)` for the main nav and `isDataExplorerPath(pathname)` for Data explorer in the
  profile/account menu. The lit item has `aria-current="page"`.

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
| Maps (the map explorer) | Data Explorer, then Explore community data |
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

The header's town button (`SiteHeader.tsx`) names the town the address carries, the town a town page is about, or the
active town, and says **Change**; with none it says **Choose your town**. It opens the picker.

The picker is `LocationPickerDialog` (`web_app/src/components/LocationPickerDialog.tsx`), the same dialog as the home page's
**Find your town** button. The dialog wraps the real geocoder (`AddressLookup` → `/api/geocode/search`). (Home's first-visit box is `FindMyTown`, below.) It closes on
Escape, the ✕ or a tap outside, and gives focus back to the control that opened it.

A pick goes through `usePlacePick()` (`web_app/src/hooks/usePlacePick.ts`):

1. It saves the place (`LocationContext`, so later visits keep it).
2. On the home page it clears any carried `?state=&city=`: home's scope is the saved place. On every other page it writes
   the pick into `?state=&city=` (and drops `page`), so the page's scope label, query and results change together.
3. When the address changed, its navigation carries a pick marker in history state. `Layout` remounts the routed page
   once that navigation has committed, because most pages read their scope from the address once, on mount. In-page
   URL changes carry no marker, so they never remount.
4. It fires `open-navigator:place-picked`; the home page resets its City / State / National level to the new place's.

The dialog traps Tab and locks the page's scroll while open.

## My towns

A reader can follow many towns, and one of them is active ([#5524](https://github.com/getcommunityone/open-navigator/issues/5524)).

- **Which towns:** the town kept with the account, then the places the person follows (oldest first), then the active
  town if it is neither. Each counts once. A town here is a city, a town or a county: a followed school district or state
  isn't one (`GET /api/follows` says which kind each place is, in `place_type`). The rule is `myTowns()` in
  `web_app/src/utils/myTowns.ts`, and everything that lists or counts them uses it.
- **The menu** says **My Town**, and **My Towns** with two or more, in the tabs, the phone bar and the account menu. It
  opens the reader's own town, from every page. A reader who has chosen no town stays on the town the page is about.
- **The row** (`MyTownsRow`) is over every town page once there are two towns
  ([#5776](https://github.com/getcommunityone/open-navigator/issues/5776)). Pressing one opens it on the same tab and makes
  it the active town: the header, Home and later visits use it. The check mark is on the town the page is about, and on
  none when that town isn't one of theirs. On a phone the row scrolls sideways. The town kept with the account doesn't change, so it stays in the list.
- **Make this my town** (`MakeMyTown`) is on the page of a town that isn't the active one, beside the weekly email. It makes the
  town active and keeps it with a signed-in person's account. When the account can't keep it, the page says so. It turns on
  no email.
- **Change town** takes its place on the reader's own town and opens the picker
  ([#5803](https://github.com/getcommunityone/open-navigator/issues/5803)). The strip under a town's photo has this one button
  for choosing a town, and Get weekly updates.
- **The picker** lists the same towns first, under **My towns**. Saved places follow, without repeating them.
- **What is asked of the server:** signed out, nothing. Signed in, the header reads the person's follows
  (`GET /api/follows`) once for the visit, to know how many towns there are. Pressing a town reads that town's record
  once, for its county.
- **Two towns with one name in one state** are told apart by their record ids. The account keeps the town's name only, so
  the id stays in the browser that picked it (`account_town_id`). On another computer such a town opens by its name.

## Your town, right after sign-in

A sign-in creates the account; there is no separate register form. Right after it, a person whose account has no
town is asked for one, in the header's town picker
([#5514](https://github.com/getcommunityone/open-navigator/issues/5514)). An account made before this, with no town,
is asked the same way on its next signed-in visit:

- **No town yet:** the picker opens headed "Pick your town", with the line "You are signed in. Pick your town and your
  account opens on it, on any phone or computer. This turns on no email."
- **A town picked before the sign-in:** the picker opens headed "Keep Tuscaloosa, AL?", with a **Keep Tuscaloosa, AL**
  button and the town search under it, to pick another.
- **Not now** (or Close) is always there. The picker opens by itself once per browser (the browser remembers under
  `town_asked_after_sign_in`); after that the header's own **Choose your town** button is the way in.
- An account that already has a town isn't asked, and its town is never replaced at sign-in.

What is kept with the account:

- The state, county, city and school board of the town (`PATCH /api/auth/profile`). Never a street address, a ZIP,
  coordinates, or anything else about where a person is.
- Nothing is sent until the person answers: **Keep**, or a town picked in the picker. A signed-out visitor's town
  stays in the browser, and the ZIP box says "Nothing stored." For a signed-in person the same box says "Your town is
  kept with your account. Your ZIP is not."
- Later, a town looked up in the header's picker (**Change**) replaces the account's town, with its county and school
  board. So does **Make this my town**. Nothing else does: the home page's town box, one of [my towns](#my-towns) or a
  saved place opened from a list, and a place a page sets on its own (the money game's "where do you live") change the
  browser and leave the account's town alone.
- When the account can't keep the town (the server refuses, or the connection drops), the picker stays open and says
  "We could not keep your town with your account. It is set on this browser. Please try again.", and the next visit
  asks again.
- Reading the account, on page load or after a save, signs nobody out for a server problem or a dropped connection: only
  a 401 or 403 does (#5518). Until a read works the page looks signed out, and the next visit tries again.
- In the welcome, the keyboard starts on **Keep**, or on the ZIP box, never on Close.
- On another phone or computer, the site opens on the account's town when that browser has none of its own. A browser's
  own pick wins there. The account keeps the town's name, not its record id, so a town whose name repeats within its
  state opens by name.

Picking a town turns on no email: the weekly email is its own choice, on a town's page.

Code: `web_app/src/contexts/accountTown.ts` (the rule: `townStep`), `LocationContext.tsx`, `SiteHeader.tsx`,
`LocationPickerDialog.tsx`. Tests: `web_app/src/contexts/accountTown.test.ts`.

## Search keeps its filters

The search page's address holds every filter, and nothing else does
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
  listed the search covers all of them, and `types=none` means none is ticked. The row of result kinds (`SearchKindTabs`)
  uses the same scroll-edge fade and prev/next chevron buttons as a town's tabs (`#4568`, `#5123`).
- **Results open on All**, a few of each kind, and towns come up as the reader types
  ([#5568](https://github.com/getcommunityone/open-navigator/issues/5568),
  [rules](../development/search-towns-and-all-results.md)).
- **Dates** ([#4268](https://github.com/getcommunityone/open-navigator/issues/4268)): Any time, Past 30 days, This year, or two
  dates of the reader's own. The days themselves go in the address (`date_from`, `date_to`), so a copied link doesn't drift.
  Only meetings, decisions, meeting videos, agendas and minutes, bills and news have dates. The other kinds are left out while
  a range is set, and the page says so (`DateFilter.tsx`, `searchDates.ts`).
- **Nothing found** names the place and filters, and offers the same words in a wider place, each filter to take off, towns by
  that name, the topics, choosing a town and the meeting chat (`NothingFound.tsx`).
- **Before a search** the page offers words to try and the lookups that aren't a word search: who governs a home,
  community data and comparing communities (`SearchStart.tsx`).
- **A town's name and state open the town** ([#5806](https://github.com/getcommunityone/open-navigator/issues/5806)). Enter
  on "stockbridge, ga" opens Stockbridge's page from any search box, whatever town the reader is in (`townToOpen` in
  `townSuggestions.ts`). A name alone may be several towns or a topic, so it is searched for, and the towns with that
  exact name are offered over the results (`TownsNamed`).
- **A school's name offers the school** ([#5832](https://github.com/getcommunityone/open-navigator/issues/5832)). "Buhl
  Elementary" shows the school over the results, and its card opens the page of the district that runs it (`SchoolsNamed`,
  [Schools data](../development/public-schools.md#schools-in-the-search-5832)).
- **The header's Search** starts in the place the header names (`searchStartQuery` in `headerPlace.ts`): the reader's own town
  on home, the whole country where the page shows national data.

## Home's "Find your town" box

Since 28 December 2026 ([#5484](https://github.com/getcommunityone/open-navigator/issues/5484)) home has one box, the
search box in the band at the top, and it takes a ZIP: a ZIP typed there is looked up by the rules below, and other words
are searched. The box that asks only for a ZIP (`web_app/src/components/home/FindMyTown.tsx`, rules in
`web_app/src/utils/findMyTown.ts`) is on the not-found page. "Don't know your ZIP? Search by city or county" turns that
one into a name box. Both use the same lookup (`useTownFinder`). **My Town** has [its own box](#find-your-town-on-my-town).

- **It never asks for a street address (owner, 2026-12-17, [#4306](https://github.com/getcommunityone/open-navigator/issues/4306)).**
  The town is all we need. The town picker, Settings and the tax steps follow the same rule. A typed "123 Main St" is not
  looked up: the box asks for the ZIP, city or county instead (`looksLikeStreetAddress` in `resolvePlace.ts`).
- It looks a place up only when the button is pressed, never while the reader types. We keep the town and drop the text
  (#4258).
- A named city ("Tuscaloosa, AL") opens its page at once. A name that fits several places lists them.
- A ZIP split between places asks which one is home, with each place's real share (`/api/lookup/zip`, #2927). A ZIP
  with one town opens it. A ZIP the table doesn't hold (PO boxes only) gets the geocoder's cities that we have a page for,
  and the county. When no city is known, it says so and asks for the city's name.
- An unknown ZIP offers no places ([#5486](https://github.com/getcommunityone/open-navigator/issues/5486)). Home says "We
  couldn't find ZIP code 00000." with a button to find the town by city or county. A geocoder answer counts only when its
  own postcode is the ZIP that was typed (`resolveZipToChoices`), in every box that takes a ZIP.
- A state alone opens the list of that state's places.

A reader with a saved town sees that town's name on the weekly email, that town's photo when we hold one, and a **My
Town** card with its links. National, a whole state, or a drilled map never count as a town.

## Find your town, on My Town

Since 29 December 2026 ([#5601](https://github.com/getcommunityone/open-navigator/issues/5601)) `/your-town` with no town known
is one box for a city, a county or a ZIP code, with **Use my location** beside it
(`web_app/src/components/place/FindTown.tsx`, rules in `web_app/src/utils/findYourTown.ts`). A reader with a town still goes
straight to its page.

- **Towns come up as the reader types**, from the search the header uses (`useTownOffers`, #5568). Choosing one opens its page.
- **Enter** opens the one town the words can mean ("Tuscaloosa, AL" and "Tuscaloosa, Alabama" both do). When they fit several,
  the first is highlighted and Enter again opens it. A state alone opens the list of its places, and a row says so first
  ("All places in Texas").
- **A name we don't have** says so while the reader types, and that Enter looks further: the geocoder knows neighborhoods our
  list doesn't. Part of a ZIP asks for all five digits; it is never looked up, because the geocoder answers it with cities
  anywhere.
- **A ZIP** opens its town. The reader is asked which place is home only when the ZIP is split. A ZIP our table doesn't hold
  (PO boxes only) is looked up as soon as its five digits are typed.
- **Use my location** asks the device once and sends the point, rounded to about 11 meters, in the body of
  `POST /api/governing-body`. It is in no URL, log, analytics event or storage. Outside a city it opens the town or county.
- **When there is no town to open**, one line says why and the box stays ready: the reader said no, the device took too long or
  only knows roughly (more than 250 meters), or the point is in no city, town or county we know.
- **Looking keeps nothing.** It doesn't follow or save a town, and turns on no email, so My Town asks again next time.
  **Make this my town** on the town's page is what My Town remembers.
- **The example** is one small card that opens a real town's page
  ([rules](../development/your-town-pages.md#the-example-before-a-town-is-chosen)). "Browse all places" is now **All places** in
  the footer.

## What's near my home

`/near-home` (`web_app/src/pages/NearHomePage.tsx`, words in `web_app/src/utils/nearHome.ts`, #4216) answers "what is
going on near my home?". Each town's front page links to it. The reader presses "Use my location" or types a 5-digit ZIP, and
`POST /api/near-home` (`api/routes/near_home.py`) answers.

- **A location** gives what we hold within a mile in a straight line: local decisions (newest first), then food, shelter,
  health care, job centers and data centers (nearest first), up to five of each with the whole count. The U.S. Census
  Geocoder names the city, town or county that governs there, and the reader's Census tract and block (`tract_geoid`,
  `block_geoid`), shown with the full block code and never saved (#5562). A ZIP answer and a saved neighborhood have none.
- **A ZIP** is an area, not a point. It lists places with that ZIP in their address, under "In your ZIP code", with no
  distance and no decisions.
- **Left out, and the page says so:** meetings (they have no location), data center sites known only by town, and
  shelters that keep their location private. Feed America rows with no page of their own are left out too (#4281).
- **A kind that can't be read** says "We couldn't load …", never "none".
- **Save as My block** (was "Follow my neighborhood") comes after a location answer, not a ZIP one (`NeighborhoodFollow.tsx`, `lib/myNeighborhood.ts`). A
  signed-in reader saves the answer's Census block group, an area of about 600 to 3,000 people, with
  `PUT /api/me/neighborhood` (`api/routes/my_neighborhood.py`). The page says so before the button, and says the location
  isn't saved. A signed-out reader signs in first and shares the location again, because we don't keep it.
- **Coming back,** the page opens on "Your neighborhood" with no location shared. Distances are from the middle of the area
  (`public.census_block_group`), within a mile, or further for an area that covers more ground (10 miles at most).
  "Stop following" clears the saved area at once.
- **A decision's headline is masked** as on its own page: private names are shortened, and a home's address is said as its Census
  tract, "a home in Census tract 125.02" ([#5560](../development/meeting-mentions.md#home-addresses-from-earlier-extractions-5560)).
- **A decision about a private home** is measured from a point inside its Census tract, never from the home. It says "Approximate
  location" and gives no distance. Its block group is never given.
- **It never asks for a street address (owner, #4340), and the location is used once.** It travels in the request body, and is in no URL, log, trace, analytics event or storage.
  `tests/test_api_near_home_4216.py` and `NearHomePage.test.tsx` check this.

## Our Town Weekly on home

The weekly email is one button ([#5484](https://github.com/getcommunityone/open-navigator/issues/5484),
[#5566](https://github.com/getcommunityone/open-navigator/issues/5566)).

- With no town chosen it reads **Get weekly email**, in the band at the top, and opens the town picker. It never asks for an
  email address before a town is known. After a pick, home opens at that town's box.
- With a town it is beside the list of decisions (after the first one on a phone). Signed out, **Get weekly email** opens the
  sign-up step. Signed in, **Turn on** or **Turn off** changes it in one press, and the box says which address it goes to.
- The **Weekly email** picture tile lower down opens the town's latest edition. With no town, or a town with no edition yet,
  it opens a sample and names the place the sample is from
  ([#5489](https://github.com/getcommunityone/open-navigator/issues/5489)). With no edition to open there is no tile.
- A whole state and National show the first button. A town we hold no record of shows none.

Code: `HeroWeekly` in `web_app/src/components/home/HomeHero.tsx` and `web_app/src/components/feed/WeeklyBox.tsx`. (`HomeWeekly`
in `HomeYourTown.tsx` is the block on `/near-home`.)

## What people say at meetings, on home

Once a town is known, home shows a few things public speakers said at public meetings, in their own words, after the decisions
([#5492](https://github.com/getcommunityone/open-navigator/issues/5492),
[#5532](https://github.com/getcommunityone/open-navigator/issues/5532)).

- One card is one topic, with two speakers: one for and one against. Both are always on screen together. There are three
  topics.
- **What people are talking about**, in the list of decisions, gives one count we hold and opens the page behind it. With a town,
  the count is of that town, its county and its school boards, and the card isn't there when we have no speaker on record for
  them ([#5831](https://github.com/getcommunityone/open-navigator/issues/5831)). With no town known, home has this card alone,
  with up to six topics.
- Each quote has a picture from that meeting's recording, which side the speaker took (for example "Wants the cameras" or
  "Against the cameras"), the place and the date. The speaker is never named, and the picture isn't of the speaker.
- Press a quote to open our page for that meeting, at that moment in the recording.
- The quotes come from meetings across the country, not only the reader's town, and the row says so.
- An AI sorted the quotes by side, and captions can mishear. The recording is the record.
- Press the heading to open **What people are talking about**, a page with more quotes
  ([#5567](https://github.com/getcommunityone/open-navigator/issues/5567)). Pick a topic and a state there, or open it
  on your town. It also shows which side speakers took at each meeting and, for data centers, what they bring up. It is
  in the account menu and the footer too.

## Reels, Maps and the weekly email, on home

Three picture tiles after the quotes open **Reels**, the **map** and a **weekly email** edition
([#5532](https://github.com/getcommunityone/open-navigator/issues/5532)). With no town known, Reels and Maps are two quiet
links instead.

The Reels tile and the strip of Reels in the feed read one list, so their clips and count match
([#5637](https://github.com/getcommunityone/open-navigator/issues/5637)):

| Where | Clips | Label | "See all" opens |
| --- | --- | --- | --- |
| The reader's own feed | The selected town and followed places (not topics), taking turns | "Clips from Tuscaloosa, AL since January 2025. None yet from Mountain Brook, AL." or "Clips from your 3 towns" ("places" when one isn't a town). It names only the places that have clips and says which have none ([#5833](https://github.com/getcommunityone/open-navigator/issues/5833)) | `/reels` |
| The same, when none of those places has a clip | Everyone's | "No clips from Columbus, GA yet. These are from everywhere." | `/reels?tab=national` |
| Everyone's decisions on Home, its other national lists and a state's page, for a reader with a town | Everyone's | "Clips from public meetings · Everywhere" | `/reels?tab=national` |
| A reader with no town | National | "Clips from public meetings · National" | `/reels`, or `/reels?tab=national` when they follow a topic |

Each clip shows its headline, result and date, and its place when the strip has more than one. The four are from different
meetings when there are enough.

A reader with a town never reads "National" on the strip or on Reels, since they have no National tab. "See all N clips"
and the tile's number are that list's clips: the places' totals added up, or everyone's. No number is shown when a place
could not be loaded, and a failed load never counts as "no clips".

## Home's list of decisions

Home has this list when a town is known, or when a reader with no town picks **National**
([Home, decisions first](../development/home-decisions-first.md)).

- **A signed-in reader with a town has two tabs: My block and their town**
  ([#5624](https://github.com/getcommunityone/open-navigator/issues/5624)). Signed out, there is no My block and no tabs, only the
  town's list ([#6101](https://github.com/getcommunityone/open-navigator/issues/6101)).
  There is no National tab ([#5637](https://github.com/getcommunityone/open-navigator/issues/5637)). The town's list is the
  newest decisions of their own towns, and the topics they follow in those towns, and the heading names the towns. With two
  or more there is a button for each. **Decisions from everywhere**, at the end of the list, opens everyone's: it reads
  "Everywhere" and has **Back to Tuscaloosa** over it.
- **A reader with no town has two tabs.** **My town** (or **My topics**) opens the town picker, or the topics they follow.
  **National** lists decisions across the country.
- **Topic buttons** filter the list by a short topic, or by **Split votes** (at least one No vote on record; on a phone, under
  **More topics**). The list of everyone's decisions also has
  Latest meetings, and Minutes compared with our video summary. The heading names the filter and the place in effect.
- **A card** shows a picture with **Public meeting**, the topic, the headline, the place, public body and date, and the result with
  its vote. The place opens the town's page. Under the picture are one sentence of summary, marked as written by AI, why the
  card is there ("Because you follow Tuscaloosa", when the list has more than one town) and the source.
- **Watch at 7:26** starts the recording at the decision when we hold the moment. Otherwise the button is **Watch meeting**.
  **Details**, **Save**, **Share** and **Follow** are beside it.
- A meeting with no recording shows the town's own photo, or a drawing marked as an illustration.
- A town with no decisions on record shows its newest meetings under the heading "Latest meetings", and says so (#6009).
- Beside the list: the next public meetings (with none on record, one line and a link to the town's own schedule, under how the
  officials voted), the weekly email, the reader's towns, shortcuts, topics, and Government spending. On a
  phone the weekly email, the next meeting and a strip of Reels come after the first decision.

## Reels

Each clip fills one card ([#5520](https://github.com/getcommunityone/open-navigator/issues/5520),
[Reels](../development/reels-design.md)).

- On a phone the card has the whole screen above the bottom bar, with no search box and no town button on this page.
- The card shows the outcome and vote, the place and date, the headline and the public body. A list with a known size
  also says which clip this is ("3 of 2,242"). **Play** starts the recording at the moment the decision was discussed.
- **Prev** and **Next** change the clip. **Details** has the full meeting, the decision and its sources, more from the
  town, Share and **Not for me**.
- **Map**, **Officials**, **Topics** and **Timeline** open the Topic map
  ([#5525](https://github.com/getcommunityone/open-navigator/issues/5525)): this meeting's clips by place, by the
  offices the record names, by topic and in order, or the same for **All towns**. Pressing a moment plays it in Reels, and
  **Prev** goes back to the clip the reader was on.
- **Over the card** ([#5637](https://github.com/getcommunityone/open-navigator/issues/5637)). A reader with a town has no
  tabs: the town's name ("Tuscaloosa, AL"), or "My towns", with "and your topics" or "and your places" when those play too,
  and the search button. A reader with no town has **My town** (or **My topics**) and **National** tabs.
- **Where it opens.** `/reels` opens on the reader's own list when they have a town or follow a place or topic, else on
  everyone's. `/reels?tab=following` is the reader's own list, and `/reels?tab=national` is everyone's. Clips near the
  reader's block, asked for on [What's near my home](#whats-near-my-home), come before either; **Show all** there opens
  everyone's. When the list opened by default has no clip, the page shows everyone's and says so in one line.
  `/reels?tab=following` shows its own empty message.
- **Everyone's clips, for a reader with a town,** are reached from the search: **Clips from everywhere** at the top of the
  panel, with how many there are. The list reads **Everywhere** and has one way back (**Back to Tuscaloosa**, or
  **Back to my towns**).
- **The reader's own list** is clips from their own town and the places and topics they follow. A followed school
  district's clips play too, though it isn't counted as a town. A followed state adds none. It loads a page of each town
  and topic at a time, and says which clip this is only when it is made of places alone.
- A clip pressed on Home plays first.
- Following a town from a clip turns on its weekly email. The card says so.

## Saved decisions, from the header

A reader can save a decision from a card on Home, from a reel or from a list of decisions. **Saved**, the bookmark
beside the account button at the top, opens the list ([#5500](https://github.com/getcommunityone/open-navigator/issues/5500)).

- On Home it is there on every screen, phone included. On other pages it is there on a wide screen (1024 px and up);
  on a narrower one the search box takes that room, and **Saved decisions** is in the account menu.
- The list is kept on the device. No account is needed, and nothing about it is sent to us.

## Maps opens the map

**Maps**, at the top of every page and in the bar at the bottom of a phone, opens the map itself
([#5505](https://github.com/getcommunityone/open-navigator/issues/5505)).

- A switch over the map names its two kinds: **Local issues** (what came up in public meetings, and where the
  places are: data centers, cameras, shelters) and **Community data** (Census measures such as income and rent). The button for the kind on screen is
  filled in. Press the other one to change ([#5508](https://github.com/getcommunityone/open-navigator/issues/5508)).
- On a computer, the list beside the map holds what the chosen kind can show: each topic's places and questions
  under **Local issues**, the Census measures under **Community data**. **Hide** puts the list away. On a phone or
  tablet, the topics open from the box that names the topic on the map (**Change**), and the measures from the **Metric** picker.
- **Search an address, city, county or ZIP** on either kind. A town or an address drops a pin and opens its streets, with
  the topic's places around it ([#5639](https://github.com/getcommunityone/open-navigator/issues/5639)). We don't keep the
  address: [Search for an address or a town](./data-explorer-matrix-map.md#search-for-an-address-or-a-town).
  On a phone the search opens from the magnifying glass ([#5774](https://github.com/getcommunityone/open-navigator/issues/5774)).
- **State**, **County** and **Year** are pickers in plain sight, on a phone too
  ([#5538](https://github.com/getcommunityone/open-navigator/issues/5538)). **More map options** has the rest: the
  figure, its change from last year or how it compares with the U.S.; a filled map or bubbles; and how the colors are
  spread. **Play years** runs through the years.
- Open a state by pressing it on the map, by picking it from **State**, or from the list beside the map. The list has
  the places in order, eight at first and then all of them, in the same order as the "#46 of 52" on the card. It says
  which way it runs: highest first, or lowest first for a measure where a lower figure ranks first.
- We have fewer years for cities, towns and ZIP codes than for states and counties. When we don't have the year you
  picked, they show the nearest year we do have, and the map says which.
- The map's title says which place is highest and which is lowest. The dark bar under the map says where you are and
  what to do next, and has **Back to the United States** once a place is open. The color key is under that.
- The page is named **Maps**, like the tab that opens it: in its heading, its browser title, the account menu and the
  footer ([#5510](https://github.com/getcommunityone/open-navigator/issues/5510)).
- **Data stories**, in the row of tabs over the map, opens the page of story cards and the other national maps. Its
  browser title is "Data stories and more maps", and it opens on the heading "Data Stories".
- Back returns you to the page you came from.

**Changed 29 December 2026 ([#5597](https://github.com/getcommunityone/open-navigator/issues/5597)):**

- **Maps opens on your state** once you have saved a town, from the top of the page, from home's Maps tile and from the
  shortcuts beside the feed. With no town saved it opens the United States.
- **Picking a town at the top of the page** while a Local issues map is open turns the map to that town's state.
- **Changing the kind of map keeps the place.** The state and the county that are open stay open, both ways.
- **Under a Local issues map** is the list of what its colors count: "Meetings that mentioned data centers in
  Alabama", newest recordings first, ten at a time. Each opens our own page for the meeting. Where we hold the words that
  matched, the list shows them, for the whole country too. The number in the heading is the "mentioned it" figure beside
  the map. When the two differ, the heading has no number. Some governments post old recordings years later. When the
  recording's own title gives an earlier day, the list shows that day, so an old meeting can sit among new ones.
- **Decided** comes first when something was decided on the topic itself: up to three, each with its result. An update,
  a discussion or a delay is not listed there, and a meeting that only mentioned the topic never is.
- **Open a county** by pressing it, from the **County** picker, or from the list of places in order. It is outlined, and
  the map's title, the panel and the lists all name it. **Show all of Alabama**, or Back, returns to the state.
- **States, highest first** (or a state's counties) lists places by their share of recorded meetings, as the map colors
  them. A place needs 20 recorded meetings and 3 on the topic. The list says how many are left out.
- **Pointing at a place** shows its figures under "Pointed at". The panel still names the place that is open.

## The feed's filters on a phone

On a phone National's four filters are one line. Swipe the line sideways to reach the rest
([#5500](https://github.com/getcommunityone/open-navigator/issues/5500)).

## Our mission, under the header on Home

On Home, a pale strip under the header reads "A nonprofit, nonpartisan navigator for your local government." and ends
with an **Our mission** link ([#5516](https://github.com/getcommunityone/open-navigator/issues/5516)). It scrolls away
with the page; the header stays. A signed-in reader with a town has an **Our mission** link beside the feed instead (#5532). The link opens the About page at what we aim to do, the same place as **Our mission** in
the footer. On computers, the footer carries the same line and link on every page.

## Back returns you to your place

Press Back, and you are where you were on the page you left, not at its top (#5496). Open the fourth card in Home's feed,
read the meeting, press Back, and the fourth card is in front of you again. Forward works the same way, and so does a
reload.

- **A link opens a page at its start.** A change within a page (a feed pill, a filter) leaves you where you are.
- **"Show more" is remembered for that visit.** If you loaded 30 cards on Home, Back or a reload shows 30, so the card
  you opened is still there. A new visit to Home starts with the first 10.
- **Search results too.** Open a result from the search on Home, press Back, and you are at that result, not at the top
  of the search.
- **The page lets go as soon as you move.** A page that is still loading is too short to scroll back to your place, so
  the app waits for it, for up to 6 seconds. If you scroll, touch, click, press a key or drag the scrollbar first, it
  stops and leaves you where you put yourself. A page that never grows long enough is left at the top, or at the
  section its address names.
- **A data story places itself** on its own screen and is left alone. A link to a section of a page (an address ending
  in `#search`, say) goes to that section.

How it works: `web_app/src/components/ScrollToTop.tsx` is mounted once and hands each change of address to
`scrollKeeper` (`web_app/src/utils/scrollMemory.ts`), which decides with `scrollPlan`. `history.scrollRestoration` is
`manual`, because the browser's own attempt ran while the page was still short: a reader who left Home 3,480 pixels down
came back to it 283 pixels down, on a phone-sized screen.

What is kept, and where: for each history entry, how far down the reader was (`c1:scroll`, the newest 50) and the
feed's count (`c1:entry-state`, through `useEntryState` in `web_app/src/hooks/useEntryState.ts`). Both are in the
browser tab's `sessionStorage`, gone when the tab closes, and never sent to the server. An entry is named by the
router's key and the page's path only. The rest of the address is never stored: it can hold a sign-in token or the
reader's search words.

## Phone layout (no menu)

There is no ☰ menu at any width ([#1566](https://github.com/getcommunityone/open-navigator/issues/1566); owner, 29 Nov
2026: *"we don't want the left hand hamburger menu ever even on mobile put those menu items on the right hand like it
used to be and make sure the local national toggle display on mobile"*). Everything stays in the header and, on a
phone, a bar at the bottom. The menu is **Home, Reels, My Town, Maps** at every width (final design of 27 December
2026, [top navigation decision](../development/top-navigation-decision.md)). This section was checked in a local
browser at 320, 390, 768, 1200 and 1440 px on 29 December 2026
([#5532](https://github.com/getcommunityone/open-navigator/issues/5532)).

From the top of the page, at every width:

1. **The top row:** the C1 mark, the search box, and the account button.
   - Home's search box is in the picture card below the header (#5484), so Home's top row has the site's name beside the mark
     and no search box. A signed-in reader with a town has no picture card: their Home keeps the search box in the header
     (#5532).
   - **Saved** (#5500) is beside the account button on Home's picture-card page at every width, and elsewhere from 1024 px.
   - The account button reads "Sign in" on Home on a phone, and "Sign in / Register" from 640 px.
2. **The location button** ("Choose your town", or the reader's place). On a phone, Home with the picture card leaves it
   out, so its header is one row. The town is changed with **Change town** over the feed, in the **My Town** card or in the account menu.

From 1360 px wide all of it is one row: the name, the four tabs, the search box, the location button, Saved and the account.

On Home the tag line strip, with the **Our mission** link, comes next, under the header (#5516). On a phone the tag line
takes two lines.

Where the menu is:

- **Below 768 px:** a bar fixed to the bottom of the screen (`PhoneNav.tsx`, #4138, #5385). Its height is
  `--phone-nav-height` on `<html>` (`0px` on wider screens): anything else pinned to the bottom sits above it with
  `bottom: var(--phone-nav-height)`. The location button has its own row under the top row. A story hides the bar,
  because it has its own. Reels hides the top row and the location button's row instead (#5520).
- **From 768 px:** the same four are tabs in a second row of the header, with the location button at the right end of
  that row. **From 1360 px** they are in the first row and there is no second (#5532).

Also:

- The header publishes its real height as `--site-header-h` on `<html>`. In-page jumps use it for
  `scroll-margin-top`, so a section lands just under the header whatever its height. Measured on Home on
  29 December 2026: with the picture card 61 px at 320 and 390 px wide, 97 px at 768 and 1200 px, 65 px at 1440 px; on a
  signed-in reader's feed, which has the search box, 102 px, 104 px and 65 px.
- On a desktop, what follows a story screen's map or chart waits behind **More on this screen**, so the screen has one scrollbar (#5281).
- On a story, the account dropdown has a **Story sound: On/Off** switch at every width, signed in or out. It used to be in the phone menu. Settings has the same switch.
- The account menu leads with six page links, in two columns: Home and Reels, My Town and Maps, How it works and
  Search. Each name stays on one line. They used to break in the middle ("Your" over "Town", its name then), because the style rule
  for them was lost in #5451 ([#5512](https://github.com/getcommunityone/open-navigator/issues/5512)).
- The account menu never runs past the screen. The header stays put when the page scrolls, so on a short phone
  (667 px tall) the menu's last items, the sign-in choices, sat under the bottom bar and could not be reached. The
  menu now stops above the bar and scrolls inside itself
  ([#5512](https://github.com/getcommunityone/open-navigator/issues/5512)). Measured, signed out: 662 px of menu; on
  an 844 px phone it all shows, and on a 667 px phone it shows 506 px and scrolls to the rest.

Check it with `node web_app/e2e/home-link.check.mjs` (360, 412 and 1440px).

## Sign-in recovery

If Google sign-in takes too long or the browser opens a used sign-in link, CommunityOne shows a retry message. It returns to the original page and keeps its place filter when the sign-in request included a return page and is still available. Otherwise, it returns to the homepage. An existing sign-in session is still loaded.

## Page titles

`useDocumentTitle(page)` (`web_app/src/utils/useDocumentTitle.ts`) sets `document.title` to `"<page> | CommunityOne Navigator"`
and puts the default title back when the page unmounts. Home keeps the default title.

| Page | Title |
| --- | --- |
| `/` | `CommunityOne Navigator \| Local government decisions` |
| `/stories` | `Data stories \| CommunityOne Navigator` (or `Data stories · Tuscaloosa, AL \| …` with a place) |
| `/stories/:id` | `<Topic> — Data story \| CommunityOne Navigator`, e.g. `Guns — Data story \| CommunityOne Navigator` |
| `/search?q=fluoride` | `Search: fluoride \| CommunityOne Navigator` |
| `/jurisdictions` | `All places \| CommunityOne Navigator` |
| `/jurisdiction/:id` | `Our Town: <Place, State> \| CommunityOne` |
| `/jurisdiction/:id/meetings` (and `government`, `money`, `community`) | `Meetings: <Place, State> \| CommunityOne` |

The story route takes the topic's name from the story registry or the topic catalog. It does not use the story's
conclusion headline, because that is computed inside the story page.

## Old addresses that redirect (#4211)

These addresses no longer have a page. Each redirects and keeps the old link's `state`, `city`, `q` and other query
parameters. The table is `web_app/src/data/oldPageRedirects.ts`, and `oldPageRedirects.test.tsx` checks every row.

| Old address | Opens |
|-------------|-------|
| `/documents` | `/search?types=meeting_documents` (old `search=` becomes `q=`) |
| `/services` | `/explore#explore-find-help` (Find local help needs a place id, so there is no place-free address) |
| `/nonprofits-hf` | `/nonprofits` |
| `/support` | `/chat` |
| `/home-original`, `/design-lab` and its sub-routes | `/` |
| `/dashboard`, `/analytics`, `/heatmap` | `/data-explorer` |
| `/opportunities` | `/policy-map` (State bills) |
| `/fact-checking`, `/debate-grader` | `/explore` |
| `/topics/<id>` | The topic's decision page, or its meeting page when we don't hold the decision (#4282). It asks `GET /api/event-topic/<id>`, so it has its own page (`TopicLinkRedirect.tsx`) and isn't in the table. An unknown id shows Page Not Found. |
