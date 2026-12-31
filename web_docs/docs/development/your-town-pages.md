---
title: Your town pages
description: The addresses, tabs and sections of a town's pages, what feeds each one, and when a section or a tab is left out.
sidebar_label: Your town pages
---

# Your town pages

A city, town or county has a front page and a page per section, laid out like a local newspaper
([#4204](https://github.com/getcommunityone/open-navigator/issues/4204)). Each tab is a link to a page with its own address,
so a page can be shared, bookmarked and reached with the Back button. The whole site's plan is the
[Site map](./site-map.md); this page covers how these pages work.

## Addresses

| Address | Page |
|---|---|
| `/your-town` | Opens the reader's saved place, or the one in `?state=&city=`. With neither, [Find your town](../guides/site-navigation.md#find-your-town-on-my-town) shows one box, Use my location and, under them, [a card that opens an example](#the-example-before-a-town-is-chosen) (#5601). A place we have no page for comes back here, says so and keeps the box. `?find=1` (Find another town, #5595) shows the box whatever town is saved, and changes nothing the reader has saved. |
| `/jurisdiction/:id` | Front Page |
| `/jurisdiction/:id/government` | Government |
| `/jurisdiction/:id/community` | Community |
| `/jurisdiction/:id/events` | Events, only when the town has upcoming ones |
| `/jurisdiction/:id/meetings` | Meetings |
| `/jurisdiction/:id/money` | Where your taxes go |
| `/this-week/:id` | Our Town Weekly, the same address as before |

`:id` is a `jurisdiction_id` or a census geoid. `/jurisdiction/:id/meetings/:eventMeetingId/compare` is unchanged. A link with
`?help=` to the Meetings page, from when "Get help here" was there, goes to Community.

A link whose words are a place's name opens its Front Page (#4324): search results, the Places list, followed places, who
governs an address. A link opens Meetings only when its words say meetings or documents.

## The frame

`TownLayout` (`web_app/src/pages/town/TownLayout.tsx`) draws the same top on every page: State / County / City, the town's
photo with its credit, the date and the name, one line under the photo with the weekly email and one button for choosing a town, then
the tabs. It looks the place up once, with `GET /api/places/lookup`, and each page reads that place from it.

- **The line under the photo** ([#5542](https://github.com/getcommunityone/open-navigator/issues/5542), `WeeklyStrip`): "One
  email a week about [town]" with **Get weekly updates**, then one button for choosing a town. It is on every tab. On a
  phone the photo is 120 pixels high and the tagline is left out, so the first story starts on the first screen
  ([#5790](https://github.com/getcommunityone/open-navigator/issues/5790)).
- **One button for choosing a town** (owner, 2026-12-30,
  [#5803](https://github.com/getcommunityone/open-navigator/issues/5803), `MakeMyTown`): **Change town** on the reader's own
  town, which opens the same town picker as the rest of the site, and **Make this my town** on any other. The links and the ⋯ menu that
  were beside it are gone: the map is **Maps** in the header, **Save** is in the picker, and followed towns and topics are
  under **Your alerts** in the account menu.
- **One subscribe action** (release review v1.0.0-rc.1, 2026-12-18): **Get weekly updates** opens the box on the Front
  Page at its next step (#5542): the email field, the question to confirm for a signed-in reader, or sign-in while the server
  can't send email. A reader who scrolls to the box finds one **Subscribe** button and no email field, since no address is
  asked for before a tap (#5385). "Alerts on a topic instead? Set up alerts" is under it. Save is a bookmark, not a subscription.
- **The header names the town** on its pages and on its weekly edition (`/jurisdiction/:id`, `/this-week/:id`), from the
  same place lookup, never the reader's saved town or "Find your town" over it.

- **The masthead is on the photo** ([#4326](https://github.com/getcommunityone/open-navigator/issues/4326)): "Our Town", the
  town's name and the date with the county at the bottom left, the photo credit at the bottom right (below the date on a
  phone). `PlacePhotoHeader` draws it.
- No photo on record, or one that fails to load: a plain dark green and navy banner with no credit. No other picture stands in.
- No spotlight follows the pointer (removed at the owner's request, #4393). The text has its own shade, so each line keeps at
  least 4.5 to 1 contrast over any photo, with the shade on or eased off. Measured over a pure white photo, the lowest was 5.9 to 1.
- Pointing at the banner brings the photo a little closer and eases the shade off, as on the story cards (#4384).
- The banner comes in once, when the page opens, not on each tab. With reduced motion nothing moves.
- "Our Town" is the one label shown in capitals, at the owner's request. Its text stays "Our Town" for screen readers.
- A city in more than one county: no county in the breadcrumb.
- A town with no weekly edition: no Our Town Weekly tab or link.
- Six tabs at most stand in the strip (#5765): Front Page, News, Meetings, Government, Events and Taxes. **More** holds Schools,
  Public Safety, Community and Our Town Weekly. Each keeps its own address, and More names the section when it is the one open.
- On a phone three stand in the strip, whole, and **More** holds the rest, with the open one's name on it (#5863).
- The front page has no floating Back button: the breadcrumb is its way up. The sections under it keep the button.
- On the front page, "How your officials voted" is first in the right column, then the news, then what's coming up. On a phone
  the votes come right after the decisions.
- A nickname shows as "Around [nickname]" under the name, linked to its Wikidata item, whenever Wikidata has
  one ([Place nicknames](../data-sources/wikidata-place-nicknames.md), #4212, #4425). Our Town Weekly's pages sit under the same
  masthead.

## What feeds each page

| Page | Section | Source | Left out when |
|---|---|---|---|
| Front Page | Just decided: two cards ([rules](#what-the-front-page-leads-with), #5542) | `GET /api/meetings?jurisdiction_id=&sort=recent`, the same list as the Meetings tab and Home's feed | The town has no recorded meeting. With meetings but no decision, the cards are its two newest, headed "Latest meetings" |
| | Counties only: Top stories, each with a picture ([Story pictures](./story-pictures.md)) | The newest weekly edition with meetings: its decisions, then its meetings | The county has no edition with meetings |
| | What a Top stories card says (#5093): a "Public meeting" or "News" tag, the title, the meeting's full name and date, the outcome on a coloured chip (approved green, on hold amber, denied red, anything else grey) with its vote, and the meeting's decisions by outcome. The title is the decision's own, without its official verb and form words, by fixed rules (`plainDecisionTitle.ts`), because "Approve…" can sit on an item that was held. Held, deferred, tabled, postponed, continued and laid over all read "On hold" (`decisionOutcome.ts`). Votes on the agenda and minutes aren't counted | `GET /api/meeting/by-video/{video_id}`, `GET /api/meeting/{id}`, `GET /api/decision/{id}` | A meeting with no decision read shows its own name as the title |
| | Week pills over Top stories, on a county's page (#4395). A town's earlier weeks are linked from the weekly email box | The newest three editions with meetings, labelled "This week", "Last week", "2 weeks ago" or by date. An edition is published after its week ends, so on a weekday the newest is usually last week | Only one such edition |
| | Coming up: public meetings and events in one list by date, each marked as one or the other (#5542) | The town's posted meetings, `GET /api/places/{id}/upcoming-meetings` (the Meetings tab's list), and its events, `GET /api/places/{id}/events` (the Events tab's list), dated today or later. A meeting shows its time ("Time not posted" when the notice gives none) and room. A county edition keeps its agenda items, each naming its place. A failed load says the meetings coming up could not be loaded, with Try again; it is not shown as none left (#4620) | None are left |
| | Other meetings: the latest ones not already on a card ("Latest meetings" on a county's page) | `GET /api/meetings?jurisdiction_id=` | None recorded, or all are on the cards |
| | In the news: the newest three headlines, linked to the Local News tab (#4219) | `GET /api/news?jurisdiction_id=` | We hold no story about the town |
| | Who decides: the first four current members of the main body, with photo or initials, office and district, all drawn alike and in the Government tab's order (#5595). "Show all" gives the number of cards on that tab. A community with no government of its own shows the government that governs it, by name. When our records name two people as the current mayor and no date settles it, both names are given and neither has a card (`unsettled_mayors`). When only a mayor is on file, the section says the other members aren't. The ⓘ says where the list comes from | `GET /api/jurisdictions/{id}/bodies` | No current member on record |
| | What the town decided, by topic ([rules](#decisions-by-topic), #5595) | `GET /api/places/{id}/decision-topics`, then `GET /api/decisions?jurisdiction_id=&topic=&sort=recent` | We have read no decision of this government |
| | Where your taxes go: the five largest shares of what this government spent, with the fiscal year and the source (#5595) | `GET /api/local-finance?state=&jurisdiction_id=`, which answers for that government only | Never. A government with no figures of its own, with none since 2020, or with a share below 0 or above 100, shows the way to the taxes tab and no figure |
| | Results of the latest meetings: approved, denied, on hold and other, in those we have read of the newest six meetings on our list, with their dates (#5595; it was a strip and a pink chart before) | `GET /api/meetings?jurisdiction_id=`, `GET /api/meeting/{id}` | No decision approved, denied or put on hold in them, or the newest is over a year old |
| | Public safety in the news: four headlines, one topic after another, without those already under In the news (#5044, #5595) | `GET /api/news?jurisdiction_id=&topics=` | None |
| | More about the town (Government, Community, Near my home, Who governs where I live), data stories | Links | Never |
| Local News | Headlines, newest first, each naming its newsroom and opening the newsroom's page. A story we hold only as a headline says "Search for this story" instead | `GET /api/news?jurisdiction_id=` | The tab isn't drawn when we hold no story; the address says so |
| Government | Who governs, Officials heard most recently | `GET /api/jurisdictions/{id}/bodies` ([Governing bodies](./governing-bodies.md)) | Says when none is on file |
| | Local laws | `GET /api/legislation?jurisdiction_id=` | None on file |
| | Money and talk: each budget category's share of the town's spending beside its share of the decisions its meetings made since 2020 (#4226) | `GET /api/money-and-talk/place?jurisdiction_id=`, from `place_money_and_talk` | The town lacks its own budget for fiscal year 2020 or later, or 20 decisions since 2020 |
| | Who represents you: the council or commission members named on the government's own page, where we hold no official phone or email for them, with a link to that page (#5794) | `members` in `GET /api/officials/contacts`, or `county-contacts` for a county ([Official pages](./official-directory-pages.md)) | We have read no council page for the place |
| | Contact your officials | `GET /api/officials/contacts`, or `county-contacts` for a county | No official contact on record |
| Community | Find local help | `GET /api/homeless-resources` | Says when none is found |
| | Places of worship: the help each one lists, A to Z, all faiths alike (#4319) | `GET /api/homeless-resources?place_of_worship=true` | None on record |
| Schools | The school districts here with their recorded board meetings, then the public schools A to Z | `GET /api/places/{id}/schools` ([Schools data](./public-schools.md)) | The tab isn't drawn when we hold no schools; the address says so |
| Public Safety | The fire and EMS stations here, then the police stations, each with its address and directions (drill-down list and map via `?kind=fire_ems|police`); public-safety news headlines (when any pass `news_gate`); upcoming public-safety events (when any match) | `GET /api/places/{id}/public-safety` (`public.public_safety_station`, USGS #4220); `GET /api/news?jurisdiction_id=&topics=` (#5009); `GET /api/places/{id}/events` | The tab isn't drawn when we hold no station; news and events sections are left out when empty |
| Events | Shows and community events, soonest first; boat and firearm licenses (when on record) | `GET /api/places/{id}/events` ([Local events](./local-events.md)); `GET /api/money-programs?jurisdiction_id=&section=entertainment` ([Resident money programs](../data-sources/resident-money-programs.md)) | The tab isn't drawn when none are coming up; the address says so |
| Meetings | Latest meetings, Disputed decisions, Minutes compared with our video summary | `GET /api/meetings` and `GET /api/lenses`, both with `jurisdiction_id` | Older recordings (`GET /api/places/{id}/recordings`) when none is recent; says so only when the town has no recording at all |
| | Agendas and minutes, one line per year | `GET /api/jurisdiction/{id}/meeting-documents` | Says when none is on file |
| Where your taxes go | Your bill, the guessing game, the grandkids | The same steps as the home page's money window, starting at this town | Says when we hold no tax and budget figures |
| | Government spending | `GET /api/money-flow?jurisdiction_id=` | Says when the town has no budget figures |
| | Incentives, deductions and licenses (rebates, public programs, short-term rental fees, boat and firearm licenses) | `GET /api/money-programs?jurisdiction_id=&section=money` ([Resident money programs](../data-sources/resident-money-programs.md)) | Left out when no checked rows are on record |

Places of worship follows [Nonprofit law and neutrality](./nonprofit-law-and-neutrality.md). It shows the neutral line, no
way to give, no worship services and no faith names. Topic events will join it when we hold some; on 17 December 2026 we
held none from a place of worship.

A county's front page draws on its roll-up edition, so its stories come from the cities and towns in it, and each one names
its government.

### What the Front Page leads with

Since 29 December 2026 ([#5542](https://github.com/getcommunityone/open-navigator/issues/5542)) a town's page opens on its newest
decisions, on the card Home's feed uses, and beside them what is coming up. The rules are in
`web_app/src/utils/townFront.ts` and tested in `web_app/src/components/place/townFrontPage.test.tsx`.

- **Which decisions** (`justDecided`): the two newest meetings whose lead decision has a result. A briefing with no result and
  a vote that only runs the meeting (the agenda, the minutes) don't lead.
- **Never a private person** (`aboutPrivatePerson`): a decision whose headline or sentence has a resident's shortened name
  ("First L.", "Mr. L.") or a removed address stays in the record and off the cards, also when the page falls back to the newest
  meetings. A few ordinary rezonings go with them, because the filter hides those addresses too.
- **Never a canceled meeting**, when the page falls back to the newest meetings.
- **The heading** (`justDecidedTitle`) is "Just decided" while the newest one is at most 31 days old, then "Latest decisions".
- **The card** (`townPost`) names the public body, not the town again, and shows what was decided in a sentence under the
  picture. The sentences are written by AI from the meeting's own record, and a line under the cards says so whenever one shows. The title drops
  the official verb, because "Approve…" can sit on an item that was held.
- **Coming up** (`nextUp`, `nextUpFirst`) opens with five rows: the soonest, but at least two meetings and two events when the
  town has both. "Show more" lists up to 15; the tabs hold the rest, and the links say how many, from the same totals. An event
  that began before today is left out.

### Decisions by topic

Since 30 December 2026 ([#5595](https://github.com/getcommunityone/open-navigator/issues/5595)) the front page says what a town
decided, by topic (`DecisionTopics.tsx`).

- **One table and one list of topics.** The counts and the list both read `public.item_interestingness` (one row per decision
  read from a recorded meeting) by the government's exact id, and both sort its themes with `api/decision_topics.py`, the
  short list Home and Meetings use. So a button's number is always the total of the list it opens; a test checks it.
- **The buttons** are the six largest topics, then All decisions, which starts pressed. The pressed topic is kept in the
  address as `?topic=<slug>`. A smaller topic named in the address gets a button of its own.
- **Fewer than five decisions:** no buttons, only the list.
- **The list** shows three, then ten more at a time, newest first. Each row opens our page for the decision. A result longer
  than 48 characters stands under the title, not on a chip. Results are cleaned of names and addresses like headlines. When a
  topic is pressed, each row also gives the decision's summary, so a reader sees why it is there.
- **`sort=recent` matters:** the default order of `GET /api/decisions` keeps only disputed decisions.
- **Behind the ⓘ:** how many recorded meetings they come from, that AI names the subjects, and how many fit no topic.
- **`GET /api/places/{id}/decisions` counts something else** (items read out of the meeting record, for the Meetings tab), so
  its total differs.
- The table is built from each recording's place. When recordings are moved to another place, rebuild it after, or the counts
  stay with the old one.

### On a phone

Below the topics, each section starts folded with its name showing (`PhoneFold`), and is always open on a wider screen. The
past weekly issues are left out, because "View previous editions" opens the same list. Tuscaloosa's page went from 8,962 to 7,483
pixels at 390 wide.

### The example before a town is chosen

Since 29 December 2026 ([#5601](https://github.com/getcommunityone/open-navigator/issues/5601)) `/your-town` with no town shows
one small card under the box (`SampleTown`): it names a real town and opens that town's page. `GET /api/editions/sample` picks
the town (Tuscaloosa today), and there is no card when it names none. The town's decisions and meetings, which were on this
page from #5542, are only on the town's own page, so they no longer read like the reader's own. `/money-and-talk`, which asks for a
town for another reason, has no example, and a town chosen there opens on its Government tab.

## Money and talk

`place_money_and_talk` (one row per government and budget category) pairs two records of the same government:

- **Money:** its own budget from the Census Bureau's Annual Survey of State and Local Government Finances, matched by id,
  fiscal year 2020 or later. Each category's share is of the government's direct spending.
- **Talk:** the decisions read from its recorded meetings since 2020, grouped by subject. The seed `budget_category_theme`
  lists which subject belongs to which budget category. Subjects with no budget line of their own (zoning, housing, the
  environment, economic development) stay out of every category, but count in the total, so the decision shares add up to
  less than 100.
- A government shows the chart only with both, and with at least 20 decisions, so no share comes from a handful of votes.

The chart compares two shares within one government; it never ranks places. The dollar figures in decisions
(`topic_money_and_talk.spend_amount`) are not used: they count denied and private projects, so they aren't what a
government spends ([#4217](https://github.com/getcommunityone/open-navigator/issues/4217)).

## One place means one government

The home page and search match a place by part of its name, which is right for a search. A page about one government can't: a
city and its county can share a name. `GET /api/meetings`, `/api/lenses` and `/api/money-flow` take `jurisdiction_id` for an
exact match (`api/place_scope.py`). `meeting_browse` has no place id of its own, so a meeting belongs to a town when its
recording does (`meeting_body_type`) or a decision read from it does (`item_interestingness`). A meeting whose place isn't known
by id is left out, not guessed.

Officials, tax rates and nonprofits are kept by place name, with no id. When a town has a city of the same name in its state
(Dunkirk, New York, has both), those records are the city's. The lookup says so (`shares_city_name`), and the town's pages
leave out its officials and nonprofits, and start Where your taxes go by asking where home is.

Government spending follows the same rule:

- **Grants** carry a state, not a town, so they are left out.
- **Nonprofit economy** shows only when the city has its own figure, never the state's.
- **Government budget** shows only when the town or county has its own budget on file, matched by id. Each category's label is what all the
  resident's governments spend on it together.
- **Public spending** shows only approved public money: denied, withdrawn, only-presented and only-discussed
  decisions are left out, private developer costs are left out, and two instruments for the same project count once
  ([#4217](https://github.com/getcommunityone/open-navigator/issues/4217)). The lens is empty when none remain.
  Since [#4485](https://github.com/getcommunityone/open-navigator/issues/4485):
  - Each decision counts the largest of its own public money items (`event_financial_item`, government money going
    out), never the decision's `net_dollar_impact`, which can mix in a private project.
  - Revenue (fees, fines, taxes, levies), a company's own investment in a tax abatement, and items described as
    proposals, scenarios, estimates, requests or hyperbole are not spending.
  - An outcome is approved only when nothing in it negates or refuses the approval ("disapproved", "not accepted",
    "failed", "tabled", "no formal vote").
    Since [#4522](https://github.com/getcommunityone/open-navigator/issues/4522) the dbt macro `civic_outcome_polarity`,
    which gives each decision's outcome a sign for the interestingness score's reversal check, reads outcomes the same
    way: a negated approval is -1, and an outcome naming both an approval and a refusal, or an approval word with no
    vote, is 0. It changed 68 of 12,532 decisions on 2026-12-18.
  - Contract lines found by a search are no longer added: they carry no approval or funding check.
  - The headline has an ⓘ that says what is added up and what is left out, and that the amounts come from AI readings
    of meetings.

## What each page ends in

Every page has one main action, and the weekly email is under the photo on all of them. Each one is a control the site already had, with the
event it already sends ([Analytics events](./analytics-events.md)).

| Page | Action |
|---|---|
| Front Page | Follow the town for Our Town Weekly, sent on Mondays |
| Local News | Open the newsroom's story, or follow the town |
| Government | Call or email an official at their official address; the reader's own phone or mail app opens it |
| Community | Call a shelter, food pantry or health center, or open its page. No ask for money: the reader may need help now (#4288) |
| Schools | Open a school's website, call its office, or follow the town |
| Public Safety | Get directions to a station, or follow the town. The page says to call 911 in an emergency |
| Events | Open the host's page or the ticket link, or follow the town |
| Meetings | Follow the town |
| Where your taxes go | Follow the town, then the $1 a year ask ([Donations](./donations.md)) |

## Tabs that wait for records

A tab is added when we hold records for it, so none opens an empty page.

| Tab | Waiting on |
|---|---|
| Public Notices | A source ([#4225](https://github.com/getcommunityone/open-navigator/issues/4225)) |

Public Safety's station source (2026-12-18, #4225) is the USGS National Structures Dataset, public domain, which we already load
for the map. It holds buildings only: no officer, call or incident, so nothing on the tab is about a person. USGS files fire
and EMS stations under one code, so the page lists them together. A city or town lists the stations that stand inside it,
and a county the stations anywhere in it. Since #5009, the tab also shows "Public safety in the news" (curated topics
`violent-crime`, `theft-and-break-ins`, `youth-crime`, `police-staffing`, `fire-and-ems`, `guns`, `license-plate-readers`)
under the existing `news_gate` privacy rules (local government actions only; individual incident reports and headlines
naming private people are withheld), and "Public safety events" filtered from the town's upcoming events.

`/money-and-talk?state=&city=` opens that town's Government tab, or the reader's own town, or asks which town
([#4226](https://github.com/getcommunityone/open-navigator/issues/4226)). While it asks, its heading is "Money and talk" and
it says what the tab shows (each subject's share of the town's spending beside its share of the decisions in its
meetings), not the generic "Find your town"; the links into it use the same words and never promise a "Budget Watch" or a
check of "rhetoric" ([#4565](https://github.com/getcommunityone/open-navigator/issues/4565)). To add a tab: add it to `townTabs` in `web_app/src/utils/townPaths.ts` in the site map's order, a route beside the
others in `App.tsx`, and a row in the tables on this page.
