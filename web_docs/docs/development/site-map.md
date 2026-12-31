---
title: Site map
description: The proposed future site map, with every page, section, filter and drill-down marked as on the site today, partly built or new.
---

# Site map

The proposed future site, checked against the code on December 17, 2026. Issue:
[#4208](https://github.com/getcommunityone/open-navigator/issues/4208).

| Mark | Meaning | Items |
|---|---|---|
| ✅ | On the site: built, in the current code | 254 |
| 🟡 | Partly there: some of it is built | 31 |
| ⬜ | New: not built | 22 |

*(added)* marks 109 items that were missing from the original proposal. "On the site" was read from the code; each page was
not clicked through. communityone.com runs an older build than the code: see [Which site has what](#which-site-has-what).

How the header works today: [Site navigation](../guides/site-navigation.md). Why it has three items:
[Top navigation decision](./top-navigation-decision.md).

## The goal: conversions

Decided December 16, 2026: the site succeeds when people act, so every path should end in one of these. Google Analytics is
set up to count each one: [Analytics events and conversions](./analytics-events.md).

| Conversion | What the reader does | Counted as | Kind |
|---|---|---|---|
| **Subscribe** | Turn on a town's weekly newsletter | `subscribe_town_newsletter` | Main |
| **Donate** | Give through Every.org, to a nonprofit or to CommunityOne | `donation_completed` | Main |
| **Interact with a leader** | Call or email an official at their office contact, or ask the city a question | `take_action` | Main |
| **Follow or set an alert** | Follow a place, leader or topic, or get its alerts | `follow`, `set_alert` | Main |
| **Show up** | Add a meeting, hearing or comment deadline to a calendar | `take_action` | Supporting |
| **Send it to someone** | Text, copy or share an action | `share_action` | Supporting |
| **Create an account** | Sign in for the first time | `sign_up` | Supporting |

### The 30 actions behind them

| Who it's for | How many | Actions |
|---|---|---|
| **For the reader** | 15 | Add to a calendar: a local meeting, shelter meeting, public hearing, comment deadline, state bill action, nonprofit event or conference; call an official; email an official; contact a shelter; call a health center; add the site to a phone; add our AI assistant; ask the city a question; send us the city's reply |
| **For someone else** | 10 | Send any of those seven calendar items, an official's contact, a shelter or a health center |
| **Joining and giving** | 5 | Donate, subscribe to the town newsletter, set an alert, follow, sign up |

Last, after the reader gets something useful: ⬜ ask for a yearly gift.

## Build order

| Step | Work | Starting point |
|---|---|---|
| **1. Clean up** | Quality reports admin only, made-up events removed, every state in search, working Places filters | Done in the code December 16, 2026; not on communityone.com yet |
| **Next. An action on every path** | Subscribe, donate, contact a leader or follow on every record page, and each one counted | Done in the code December 17, 2026: each record page ends in one main action where the record has what it needs (#4252), and the sign-up needs no account (#4251); not on communityone.com yet |
| **2. Three doors** | Data stories opens /stories; Your town gets its own page; home introduces all three | Done in the code December 17, 2026 (#4138); not on communityone.com yet |
| **3. Your town front page** | Photo banner, masthead, place paper, meetings, government and Find local help on one page | Done in the code December 17, 2026: photo, masthead, tabs and front page (#4204, #4326); not on communityone.com yet |
| **4. Money and meetings move in** | Where your taxes go and Government spending get addresses under Your town | Both work today |
| **5. Newsletters and alerts** | Weekly newsletter with signup and an archive page, alert settings, and Profile menu links. No newsletter customization yet | Done in the code December 17, 2026: signup, archive and menu links (#4130, #4251); customization is later, by design |
| **6. Publish five more stories** | Traffic safety, homelessness, entertainment, jobs, health care | Built; needs a data check and release |
| **7. How it works** | Guides, editorial standards and FAQ | Done in the code December 17, 2026: nine guides, editorial standards and FAQ (#4239) |
| **8. News, events, notices** | Collect the records, then add sections, filters and result types | News and Events have town tabs (#4219, #4223); few calendars are read; notices has nothing |
| **9. Admin** | Newsletter, editorial and geographic management | New, mostly in agile-navigator |
| **10. Old pages** | Redirect or retire | See the list of old pages |

## Pages and sections

### Data stories

Explore the issues shaping communities.

- ✅ **All data stories** `/stories`: one card per topic, for the chosen place
  - ✅ All topics `/browse-topics`, linked at the foot of the page for the same place. Topics fold into Data stories: the footer and the site menus name only Data stories (owner, 2026-12-18, #4588)
- 🟡 **Topics**: 3 on staging; all 8 are active in the local database
  - ✅ Data centers
  - ✅ Short-term rentals
  - ✅ Flock and license plate readers
  - 🟡 Traffic safety: built, not on staging
  - 🟡 Homelessness and shelters: built, not on staging
  - 🟡 Entertainment: built, not on staging
  - 🟡 Jobs and workforce: built, not on staging
  - 🟡 Access to health care: built, not on staging
- ✅ **Story controls**
  - ✅ Headline that changes with the place
  - ✅ Place and topic pickers, in the headline
  - ✅ Screen-by-screen navigation
  - ✅ Follow and alerts
  - ✅ Share
  - ✅ How we counted
  - ✅ Story sound, on or off *(added)*
  - ✅ Next story, and Close back to home *(added)*
- 🟡 **Data centers topic site** `/stories/data-centers`, behind a switch, off by default ([Topic sites](topic-sites.md)) *(added)*
- 🟡 **License plate cameras topic site** `/stories/license-plate-readers`, behind a switch, off by default ([Topic sites](topic-sites.md)) *(added)*
- 🟡 **Short-term rentals topic site** `/stories/short-term-rentals`, behind a switch, off by default ([Topic sites](topic-sites.md)) *(added)*
- 🟡 **Traffic safety topic site** `/stories/traffic-safety`, behind a switch, off by default ([Topic sites](topic-sites.md)) *(added)*
- 🟡 **Homelessness topic site** `/stories/homelessness-and-shelters`, behind a switch, off by default ([Topic sites](topic-sites.md)) *(added)*
- 🟡 **Entertainment topic site** `/stories/entertainment`, behind a switch, off by default ([Topic sites](topic-sites.md)) *(added)*
- 🟡 **Health care topic site** `/stories/access-to-health-care`, behind a switch, off by default ([Topic sites](topic-sites.md)) *(added)*
- 🟡 **Jobs topic site** `/stories/jobs-and-workforce`, behind a switch, off by default ([Topic sites](topic-sites.md)) *(added)*
- ✅ **Data centers: 16 screens** `/stories/data-centers`
  - ✅ Overview
  - ✅ Coming up
  - ✅ Nonprofits
  - ✅ What happened
  - ✅ Public comments
  - ✅ Sites
  - ✅ Over time
  - ✅ Projects
  - ✅ Jobs promised
  - ✅ Concerns
  - ✅ Said in meetings
  - ✅ On the agenda
  - ✅ Decisions
  - ✅ Company meetings
  - ✅ What you can do
  - ✅ Your answer
- ✅ **Other topics: their own 17 screens** `/stories/short-term-rentals` *(added)*: a screen with no data drops out
  - ✅ Overview *(added)*
  - ✅ Where it's moving *(added)*
  - ✅ Coming up *(added)*
  - ✅ Conferences *(added)*
  - ✅ Nonprofits *(added)*
  - ✅ Local groups *(added)*: license plate readers only
  - ✅ What happened *(added)*
  - ✅ Over time *(added)*
  - ✅ Who spoke *(added)*
  - ✅ State bills *(added)*
  - ✅ Voters decided *(added)*
  - ✅ Votes *(added)*
  - ✅ Companies *(added)*
  - ✅ What was said *(added)*
  - ✅ Decisions *(added)*
  - ✅ What you can do *(added)*
  - ✅ Recap *(added)*
- ✅ **Geography**
  - ✅ National story
  - ✅ State story `/stories/data-centers/alabama`
  - ✅ City story `?city=Tuscaloosa` *(added)*: a filter on the state story
  - ✅ County map and local activity: on the map, with no address of its own
  - ✅ Meetings, decisions and records
- ✅ **What you can do, in detail** *(added)*
  - ✅ Add a meeting to your calendar *(added)*
  - ✅ Send it to someone, or get a call script *(added)*
  - ✅ Contact an official *(added)*
  - ✅ Ask your city a question *(added)*
- ✅ **Data center jobs and records** `/data-centers` *(added)*

#### Filters in Data stories

**Map**

| Filter | Choices | Status |
|---|---|---|
| **Question** | All questions, or one of the topic's questions | ✅ Follow the topic, when it is a curated one. Its meetings and decisions lead with "Contact your officials" |
| **Compare** | Public comments, official votes, officials vs. public, survey | ✅ |
| **Neutral comments** | Leave out or include | ✅ |
| **Map layer** | Comments, or the topic's one place layer: data centers, cameras, shelters, job centers, health centers, deadly crashes, venues and parks, where it's allowed | ✅ |

**Story**

| Filter | Choices | Status |
|---|---|---|
| **Story screen** | Any screen in the story | ✅ |

### Your town

Local news, government and community.

- 🟡 **Place page** `/jurisdiction/…`: the town's front page, with its tabs (#4204)
  - ✅ State / County / City breadcrumbs
  - ✅ Wikimedia city banner: the town's photo behind the masthead, with its credit (#4326)
  - ⬜ Open-license photo search, for places with no photo: before any image is created
  - ✅ Our Town masthead: "Our Town", the place name and the date
  - 🟡 Nickname, such as Around T-Town: from Wikidata (nicknames and "also known as" names, the most said in the town's meetings first), shown with no approval, and search finds a town by it (#4212, #4425, #4496). Wikidata has answered for 200 of 1,698 places so far
  - 🟡 Date and weather: the date is in the masthead; no weather yet
  - ✅ Follow this community
  - ✅ Save this place *(added)*
- 🟡 **Front page**
  - ✅ Just decided: the town's two newest decisions, each with a sentence on what was decided (#5542). A county keeps Top stories, with pills for earlier weeks (#4396)
  - ✅ Latest local news: the newest three headlines, under what is coming up, when we hold some (#4219)
  - ✅ Latest meetings
  - ⬜ Around T-Town
  - 🟡 Upcoming events: a tab and a front page block, shown when a town has some (#4223); few calendars are read so far (#4329)
  - ✅ Upcoming public meetings: "Coming up" first on the Meetings tab, with Add to calendar (#4400); the front page lists meetings and events together, by date (#5542)
  - ✅ Where your taxes go: on the home page today
  - ✅ Related data stories: on the town's front page, each opened on the town's state and city
  - ✅ Our Town Weekly signup: an email address and one press, no account (#4251). It shows once email is set up on the server; until then it comes with following the place
- ✅ **Local news** `/jurisdiction/…/news`: headlines and links, not our own reporting; the tab shows only where we hold a story (#4219)
- 🟡 **Government**
  - ✅ Who governs this place *(added)*
  - ✅ Boards and councils `/bodies/…` *(added)*
  - ✅ Officials heard most recently *(added)*
  - ✅ Decisions and votes *(added)*
  - ✅ Local laws `/ordinances/…` *(added)*: the Government tab lists the newest, each with its own page
  - ✅ Money and talk *(added)*: what the town spends on each subject beside how often its meetings decide on it, where both are on record (#4226)
  - ✅ Does the city or county govern where I live? By ZIP or location, never a street address (#4340). `/who-governs` *(added)*: linked from each town's front page and its Government section (#4255)
- ✅ **Schools** `/jurisdiction/…/schools` *(added)*: the districts with their recorded board meetings, and the public schools; shown only when we hold schools (#4221)
- ⬜ **Public safety**
- 🟡 **Community**
  - ✅ Find local help *(added)*: shelter, food, health care, women, pets allowed
  - ⬜ Obituaries `/obituaries/submit` *(added)*: the form is built but closed, and the page says so, until there is a page to read them (#3244)
  - ✅ Page for a community with no website `/community/…` *(added)*: linked from the front page and Government section of a place with no website on record (#4255)
- 🟡 **Events** `/events`: upcoming events from the calendars we read (#4223), then topics with real public meetings
- ⬜ **Public notices**
- ✅ **Meetings**
  - ✅ Coming up *(added)*: the town's next posted meetings and hearings, soonest first, each with Add to calendar; canceled ones marked; a town with none says so (#4400)
  - ✅ Latest meetings
  - ✅ Disputed decisions
  - ✅ Meetings worth a closer look: keeps "Manual human review recommended"
  - ✅ Agendas and minutes, by year *(added)*
  - ✅ AI summary beside the official minutes *(added)*
  - ✅ Meetings from Open Publica *(added)*
  - 🟡 Moving Fast and Watch Next *(added)*: in the old home page's code
- ✅ **Government spending** *(added)*
  - ✅ Government budget *(added)*
  - ✅ Public spending *(added)*
  - ✅ Grants *(added)*
  - ✅ Nonprofit economy *(added)*
- ✅ **Where your taxes go**: opens as a pop-up, with a link to the town's own money page, which has an address to share (#4254)
  - ✅ Where's home?
  - ✅ Your bill
  - ✅ The guessing game
  - ✅ The grandkids forecast
- ✅ **Our Town Weekly** `/this-week/…`
  - ✅ Subscribe: with an email address, no account needed (#4251), or by following a place
  - ✅ Latest edition
  - ✅ Previous editions, by year
  - ✅ Manage alerts

#### Filters in Your town

**Meetings**

| Filter | Choices | Status |
|---|---|---|
| **Time** | Past month, past 3 months, past year, all time | ✅ |

**Money, in Where your taxes go**

| Filter | Choices | Status |
|---|---|---|
| **Your bill** | Own or rent, home value, spending, fees | ✅ |
| **Guessing game** | Combined, city, county, state, school | ✅ |
| **Grandkids forecast** | Parent income, child race, child gender | ✅ |

**Local News**

| Filter | Choices | Status |
|---|---|---|
| **Local news** | Section and date | ⬜ |

**Community**

| Filter | Choices | Status |
|---|---|---|
| **Find local help** | Shelter, food, health care, women, pets allowed | ✅ |

**Events**

| Filter | Choices | Status |
|---|---|---|
| **Events** | Kind (entertainment, school, community), date, venue, free or paid. Public meetings stay under Meetings | 🟡 |

**Public Notices**

| Filter | Choices | Status |
|---|---|---|
| **Public notices** | Kind, government, deadline | ⬜ |

**Our Town Weekly**

| Filter | Choices | Status |
|---|---|---|
| **Past newsletters** | Year, month and week (#4412) | ✅ |

### Search

Search and browse the records.

- ✅ **Search box** `/search`
  - ✅ Search in: result type
  - ✅ Location level
  - ✅ Advanced filters
  - ✅ Reads a place typed in the search, such as "budget Tuscaloosa" *(added)*
  - ✅ Starts on the topic and place of the page it was opened from (#5252)
  - ✅ Finds public help and upcoming events ([how](./search-help-and-events.md), #5252)
- ✅ **Browse**
  - ✅ All topics `/browse-topics`, reached from Data stories (#4588)
  - ✅ All topics, this year against last `/browse-topics/all` *(added)*
  - ✅ Compare communities `/where-towns-stand` *(added)*
  - ✅ Causes `/browse-causes`
  - ✅ Questions `/policy-questions`
  - ✅ Places `/jurisdictions`
  - ✅ Decisions map `/decisions-map` *(added)*: popups link to `/jurisdiction/{geoid}/meetings` when an exact source key matches in `event_meeting_jurisdiction` (#1158)
  - ✅ Public comment by decision `/decision-stance` *(added)*
  - ✅ Nonprofits `/nonprofits` *(added)*: a search by city or state (`?state=GA&city=Athens`), first 25 results, no keyword or category (#4353). A result we hold links to its page here, where its record and any give button are; others keep only their website (#4409)
  - ✅ People `/people` *(added)*: officials only, each with the government they serve (#4353)
- ✅ **Result types**
  - ✅ Meetings
  - ✅ Videos
  - ✅ Meeting documents
  - ✅ Decisions
  - ✅ Bills
  - ✅ Legislation *(added)*
  - ✅ Topics
  - ✅ Questions
  - ✅ Causes
  - ✅ Leaders
  - ✅ People *(added)*
  - ✅ Organizations
  - ✅ Places
  - ✅ Grants
  - ✅ Grant opportunities
  - 🟡 Local news articles: "News" is already a result type
  - ⬜ Community events
  - ⬜ Public notices
  - ✅ Archived newsletters: past Our Town Weekly editions, found by their words (#4415)
- ✅ **Record pages**
  - ✅ Meeting `/meetings/…`
  - ✅ Recording not yet analyzed `/meetings/video/…` *(added)*
  - ✅ Decision `/decisions/…`
  - ✅ Organization `/organizations/…`
  - ✅ Individual `/person/…`
  - ✅ Board or council `/bodies/…` *(added)*
  - ✅ Jurisdiction `/jurisdiction/…/meetings`
  - ✅ Document
  - ✅ Legislative record `/bill/…`
  - ✅ Local legislation `/bills/…` *(added)*
  - ✅ Ordinance `/ordinances/…` *(added)*
  - ✅ Policy question `/policy-question/…` *(added)*
  - ✅ Grant `/grants/…` *(added)*
  - ✅ Nonprofit tax return (990) `/efile990/…` *(added)*
  - ⬜ Local news article, event and public notice *(added)*: needed if they become results

#### Filters in Search

**For every result**

| Filter | Choices | Status |
|---|---|---|
| **Result types** | Any mix of 17 types, with Select all and Clear | ✅ |
| **State** | All 50 states and DC | ✅ |
| **City and board or council** | Boards listed once a place is chosen | ✅ |
| **Sort** | Relevance; newest; oldest; theme; outcome; name; revenue; assets | ✅ |
| **Date range** | From and to (#4268) | ✅ |
| **Full text** | Include bills, transcripts and summaries | ✅ |

**Meetings, documents and decisions**

| Filter | Choices | Status |
|---|---|---|
| **Document type** | Agenda, notes (minutes), attachments | ✅ |
| **Topic** | Type to find a topic | ✅ Follow, on the story pages and, for a curated topic, on the topic browse page |
| **Cause** | 17 causes, animals to youth | 🟡 "Find nonprofits" for the cause (#4252). Giving in one step needs a link between causes and nonprofits we don't have |
| **Question** | Any policy question | ✅ |

**Organizations**

| Filter | Choices | Status |
|---|---|---|
| **Organization type** | Nonprofits, foundations, places of worship, government bodies, companies, healthcare, schools, political groups | ✅ |
| **Nonprofit category** | 25 IRS categories, arts to mutual benefit | ✅ |

**Bills and laws**

| Filter | Choices | Status |
|---|---|---|
| **Legislation type and subtype** | Lists come from the data | ✅ |

**News, events and notices**

| Filter | Choices | Status |
|---|---|---|
| **News section, event date and venue, notice type** | For the new result types | ⬜ |

**Places**

| Filter | Choices | Status |
|---|---|---|
| **Level** | City, county, state, school district, special district, town, village | ✅ |
| **What the district does** | List of district functions | ✅ |
| **State, county, city** | Any | ✅ |
| **Has a website** | Yes or any. The map is not narrowed by it yet | ✅ |
| **Minimum population** | 10,000 up to 1,000,000. Towns have no population on record, and the map is not narrowed by it yet | ✅ |

**Topics**

| Filter | Choices | Status |
|---|---|---|
| **Show** | All major topics, not yet a story, live stories | ✅ |
| **Measure** | Share of meetings, meeting count | ✅ |
| **Sort** | Biggest rise, most discussed, most heated | ✅ |
| **Compare communities** | Place size (large, mid-size, small), state, topic | ✅ Follow the topic; a picked place offers its weekly email (#4252) |

**Questions and decisions**

| Filter | Choices | Status |
|---|---|---|
| **Questions: outcome** | Approved, denied, moratorium, deferred, other | ✅ |
| **Decisions map** | State, theme | ✅ |
| **Public comment by decision** | State; sort by net support or most speakers | ✅ |

**People and nonprofits**

| Filter | Choices | Status |
|---|---|---|
| **People** | Keyword, city | ✅ |
| **Nonprofits** | City, keyword, category | ✅ |

### Header and home

On every page, and the front door.

- ✅ **Header**
  - ✅ CommunityOne Navigator (the logo): home, keeping the chosen place
  - ✅ Place or National
    - ✅ Find your town, by ZIP, city or county *(added)*
    - ✅ Saved places *(added)*
    - ✅ A question when a ZIP is split between towns *(added)*
  - ✅ Home, Reels, My Town and Maps: tabs, or a bar at the bottom of a phone
  - ✅ Search box, with types in its panel *(added)*
  - ✅ Sign in / Register, or profile
  - ✅ Saved decisions *(added)*
  - ✅ Row of topics under the header *(added)*
- ✅ **Home** `/`: a picture card with the question, or the reader's feed when they are signed in with a town (#5532)
  - ✅ Search: a town, ZIP, topic or decision (#5484)
  - ✅ The town's weekly email
  - ✅ What people say at meetings *(added)*: one speaker for and one against, by topic (#5492). Its heading opens the page below (#5567)
  - ✅ Three tiles: Reels, Maps, Weekly email
  - ✅ Meetings: My town, or National (with decisions, latest, disputed, minutes compared)
  - ✅ A strip of Reels in the list
  - ✅ My Town, topics to follow, Where your taxes go and Government spending, beside the list
  - ✅ How it works, and the sources
- ✅ **What people are talking about** `/what-people-say` *(added)*: one topic and one state or town, from Home, the footer and the account menu (#5567)
  - ✅ Counts of speakers, meetings and local governments
  - ✅ What people bring up, and the companies they name: data centers only
  - ✅ Which side speakers took, meeting by meeting
  - ✅ Quotes, both sides, each at its moment in the recording
- ✅ **Meetings** `/meetings` *(added)*: one state or all of them, from the footer (#5596, [Meetings page](meetings-page.md))
  - ✅ State picker, starting on the saved town's state
  - ✅ Coming up: the next five meetings, then more
  - ✅ Past meetings with a decision, newest first, with one folded filter: topic, who met, when, split vote
  - ✅ A link to Search for every recorded meeting
- ✅ **Footer** *(added)*
  - ✅ Explore links *(added)*: Data stories stands for every topic; there is no separate Topics link (#4588)
  - ✅ How it works
  - ✅ Chat, About, Corrections, Partners, Our impact *(added)*
  - ✅ Privacy, terms and data provider terms *(added)*
  - ✅ Social links *(added)*

#### Filters in Header and home

**Place picker, on every page**

| Filter | Choices | Status |
|---|---|---|
| **Place** | National, state, or city, by ZIP or name | ✅ |

**Home search box**

| Filter | Choices | Status |
|---|---|---|
| **Search in** | All, each result type, 8 kinds of organization | ✅ |
| **Location level** | City, state, national | ✅ |

### Profile

Account, newsletters and alerts.

- ✅ **My account**
  - ✅ Personal information
  - ✅ My locations
  - 🟡 Saved content: saved places, and meetings pinned in Maps (the map explorer)
  - ✅ Followed topics
  - ✅ Followed places, leaders, charities and tags *(added)*
  - ✅ Claim your own profile *(added)*: from a person's page
- 🟡 **Newsletters and alerts**: settings, and links in the account menu (#4130)
  - ✅ Weekly newsletter, on or off: one edition a week, the same for every reader of a place
  - ⬜ Newsletter customization *(added)*: later, not in the first release
  - ✅ Newsletter archive: `/this-week/…/archive`
    - 🟡 Choose a community
    - ✅ By year
    - ✅ By month: inside each year (#4412)
    - ✅ Read a past edition
  - 🟡 Alert subscriptions: the part readers can customize at launch
    - ⬜ Breaking news
    - ⬜ Local news sections
    - 🟡 Government meetings: in the weekly email
    - ⬜ Public notices
    - ✅ Data story topics
    - ⬜ Issues being decided
  - ✅ Alert delivery: in the weekly email, or daily
  - 🟡 Text alerts *(added)*: built; appears once texting is switched on
  - ✅ Unsubscribe without signing in `/unsubscribe` *(added)*
- ✅ **Maps** (the map explorer)
- ✅ **Chat and contact** `/chat`
- ✅ **Documentation** *(added)*
- ✅ **Account settings** `/settings`
- ✅ **Sign-in choices** *(added)*
- ✅ **Sign out**

#### Filters in Profile

**Alerts**

| Filter | Choices | Status |
|---|---|---|
| **Alerts** | Followed topics; in the weekly email or a daily one; each can be turned off | ✅ |

### Maps (the map explorer)

Census maps and comparisons, and maps of what local governments talked about. It was named "Explore community
data" until the Maps tab began to open it
([#5510](https://github.com/getcommunityone/open-navigator/issues/5510)).

- ✅ **Map view** `/data-explorer/map/us/2024/median_household_income`
  - ✅ Address search *(added)*
  - ✅ Pinned meetings *(added)*
  - ✅ The places in order beside the map: states, counties, cities and towns, ZIP codes (#5538) *(added)*
- ✅ **Analysis** `/data-explorer/matrix`
  - ✅ Where things stand *(added)*
  - ✅ What changed *(added)*
  - ✅ What goes with it *(added)*
  - ✅ Over time *(added)*
  - ✅ Go further *(added)*
- ✅ **Scorecard** `/data-explorer/scorecard`

#### Filters in Maps (the map explorer)

**Maps** (the map explorer)

| Filter | Choices | Status |
|---|---|---|
| **Map** | Measure (22), state, county, year; under More map options: the figure, its change or how it compares with the U.S., filled map or bubbles, color spread; ZIP outlines | ✅ |
| **Analysis** | Theme, measure, year, sort, region, minimum %, columns | ✅ |
| **Scorecard** | State; county or city; compare with country, region or state; 1, 3 or 5 year trend | ✅ |

### How it works

Explain, earn trust and invite people in.

- ✅ **About CommunityOne Navigator** `/how-it-works`: linked from the footer and the foot of home
- ✅ **About CommunityOne** `/about`
  - ✅ Sponsors *(added)*
- ✅ **How to use Data stories** `/how-it-works/data-stories` (#4239)
- ✅ **How to use My Town** `/how-it-works/your-town`
- ✅ **How to search public records** `/how-it-works/search`
- ✅ **Where our information comes from** `/how-it-works/sources`
- ✅ **How we count and classify decisions** `/how-it-works/counting`, and behind the ⓘ beside each claim
- ✅ **How we use AI** `/how-it-works/ai`
- ✅ **Editorial standards** `/how-it-works/editorial-standards`
- ✅ **Data coverage and limitations** `/how-it-works/coverage`
- ✅ **Corrections and feedback** `/corrections`: not on staging yet. "Report a mistake" is on summaries, transcripts, decisions, chat answers and every footer (#4284)
- ✅ **Partners** `/partners`: footer only, sitemap route, offers for researchers, local officials and legislatures plus signed-in hashed data-access API key creation (#4768); signed-in partners send feedback for moderator triage and see its status on `/profile` (#4770)
- ✅ **Frequently asked questions** `/how-it-works/questions`
- ✅ **Contact us** `/chat`
- ✅ **Take action** `/explore` *(added)*
- ✅ **Our impact** *(added)*
- ✅ **Developers** `/developers` *(added)*
- ✅ **Open source** `/opensource` *(added)*: moving to the docs in agile-navigator

### Admin

For authorized users only.

- ✅ **Existing tools** `/admin`
  - ✅ Batch jobs and their failures *(added)*
  - ✅ Meeting reads *(added)*
  - ✅ Meeting kinds *(added)*
  - ✅ Websites *(added)*
  - ✅ Facebook meetings *(added)*
  - ✅ News *(added)*
  - ✅ Job links *(added)*
  - ✅ Website scores *(added)*
  - ✅ Data requests *(added)*
- ✅ **Data quality**: admin only
  - ✅ Jurisdiction coverage
  - ✅ Missing records
  - 🟡 Data completeness
  - ⬜ Source monitoring
- ✅ **Story quality**: admin only
  - ✅ Select story
  - ✅ Select geography
  - ✅ Omitted screens
  - ✅ Reasons for omission
- ⬜ **Geographic management**
  - ⬜ States, counties and cities
  - ⬜ Nicknames and taglines
  - 🟡 Wikimedia banners: photos have a data feed, no admin page
  - ⬜ Open-license photo search
  - 🟡 Image attribution: credit line built
- 🟡 **Editorial management**
  - 🟡 Local news: paste and save news results
  - ⬜ Community submissions
  - ⬜ Events
  - ⬜ Public notices
  - 🟡 Human review queue: meeting reads only
- 🟡 **Newsletter management**
  - 🟡 Generate weekly edition: built without an admin page
  - ⬜ Review and approve
  - ⬜ Schedule delivery
  - ✅ Archive editions
  - ⬜ Manage subscriptions

#### Filters in Admin

**Admin**

| Filter | Choices | Status |
|---|---|---|
| **Story quality** | Story, state, city | ✅ |
| **Batch jobs** | State, group, stage, status | ✅ |

## How a topic is built

A topic is a problem, a question is a proposed solution, and the arguments are what people said for and against it. Design:
[Frame analysis](./frame-analysis.md).

| Step | In plain words | Example: license plate cameras | Status |
|---|---|---|---|
| **Topic** | The problem | Police want to solve more crimes; cameras record every car that passes | 🟡 |
| **Harms** | Who or what gets hurt, on each side | To be written for each topic | ⬜ |
| **Question** | The proposed solution | Should the city keep its cameras? | ✅ |
| **Arguments** | Who argued for and against, and why | A list of reasons for each question | 🟡 Lists written; no comments sorted into them yet |
| **Moral arguments** | The same judgment, heard across topics and towns | For example, that recording everyone who drives through town is wrong | 🟡 Designed; no comments sorted yet |

## Locations for each topic

| Topic | Locations on the map | Status |
|---|---|---|
| **Data centers** | Data center sites | ✅ |
| **License plate readers** | Cameras | ✅ |
| **Traffic safety** | Deadly crashes | ✅ |
| **Homelessness** | Shelters, food, housing help | ✅ |
| **Entertainment** | Music venues, arenas, stadiums, parks | ✅ |
| **Jobs** | Job centers | ✅ |
| **Access to health care** | Health centers | ✅ |
| **Access to health care** | Hospitals | 🟡 Emergency room times held; no map layer (#2623) |
| **Short-term rentals** | Where they are allowed | 🟡 |

What a reader can do at a location:

- 🟡 Call or open its website: Where we hold its number
- 🟡 Get directions: On data center and help cards today
- ⬜ See opening hours
- 🟡 See emergency room times
- ⬜ Get a ride (Uber, Lyft)
- ⬜ Send it to someone: From every location card

A shelter that keeps its address private never shows one. Crashes and cameras get no visit or contact buttons.

## What's happening near my home

- 🟡 Use your location to see what is within a mile, or enter a ZIP `/near-home`: decisions, food, shelter, health care, job centers and data centers (#4216). Meetings and most projects have no exact location yet, and the page says so. The location is used, not saved
- 🟡 Follow my neighborhood `/near-home`: after a location answer, a signed-in reader saves its Census block group, an area of about 600 to 3,000 people, and sees it again without sharing a location (#4216). No email or alert yet
- ⬜ Your council district and its member
- ⬜ Fire and police stations on the map
- ⬜ Schools on the map
- ⬜ Then follow the town, or turn on alerts

## Every drill-down, and the action it should end in

The plan is for no path to stop at a record. "Has it today" says whether the action is there now.

| From | Path | Should end in | Has it today |
|---|---|---|---|
| **Topic map** ✅ | U.S. map → State → County → Meeting pop-up → Summary, transcript or video. The state and the county are both in the address, so a county view can be shared (#4254). | Follow the topic, contact a leader | 🟡 The pop-up opens the meeting, whose page has the action (#4252). The pop-up itself keeps its three buttons |
| **Story** ✅ | National story → State story → City filter → Number on a screen → Records behind it → Meeting. The available screens change with the place. | Contact a leader, add a meeting, donate, follow | ✅ On the "What you can do" screen |
| **Question** ✅ | All questions → One question → Outcome → Decision → Moment in the meeting | Contact a leader, follow the topic | 🟡 The meeting and decision pages offer "Contact your officials" for a city or town. The question page offers "Follow the topic" when its topic is a curated one; the bill page has no topic to follow |
| **Topic** ✅ | All topics → One topic → Its meetings → Decision | Follow the topic and get alerts | 🟡 Follow is on the story pages and, for a curated topic, on the topic browse page |
| **Cause** ✅ | All causes → One cause → Its meetings | Donate to a nonprofit in that cause | 🟡 "Find nonprofits" opens the nonprofits search for the cause; giving is on each nonprofit's page (#4252) |
| **Nonprofit** ✅ | All nonprofits → Category → Organization page | Donate | 🟡 "Give to [name]" through Every.org, for a nonprofit with a 9-digit EIN, once giving is switched on |
| **Place** ✅ | All places → State → Place page → Board or council → Official | Subscribe, follow, call or email the official | ✅ Place, official and board pages have it (the board page: contact the officials of a city or town, and follow the place) |
| **Search** ✅ | Search → Result type → Filters → Record | The action that fits the record | ✅ Each record page ends in its action, where the record has what it needs (#4252) |
| **Compare communities** ✅ | Topic → Place size → Place → What was said there | Ask the city, contact a leader | 🟡 A chosen place offers its weekly email, and a topic offers Follow (#4252) |
| **Money** ✅ | Home location → Your bill → Guess by government → Grandkids forecast. On home a pop-up; the town's own money page has an address to share (#4254). | Contact a leader, subscribe | 🟡 The town's money page has the town's weekly email in its header |
| **Newsletter** ✅ | Place → Year → Week → Decision → Moment in the meeting | Subscribe | ✅ An address box on the edition and the archive (#4251) |
| **Community data map** ✅ | United States → State → County → ZIP codes, or cities and towns → Address | Subscribe to the place's newsletter | ✅ "Get its weekly email" on a chosen place (#4252) |
| **Your town news** 🟡 | Place → Local News → Story (#4219) → Meeting or decision it reports. Linking news to meetings is planned (#3038). | Subscribe, contact a leader | 🟡 The tab ends in Follow |
| **Your town events** 🟡 | Place → Date → Event → Venue. Arts and entertainment events sit under Entertainment, public meetings under Meetings and school events under Education. Where the rest go is still open. | Add to calendar, subscribe | ⬜ No page yet; one venue is collected |

### The same paths on a phone

No path needs the whole record scrolled: the action sits in a bar at the bottom of the screen until the reader reaches it (#4252).

| From | First screen | Taps to the action |
|---|---|---|
| **Topic map** | The map, then a sheet with the meeting tapped | 3: the state, the meeting, the bar |
| **Story** | One screen at a time, with Next | 1 from any screen: Take action, in the row of shortcuts (#4256) |
| **Question, topic, cause** | The record's title and first lines, with the bar | 1 |
| **Meeting, decision, board, bill, ordinance** | Title, place and date, with the bar | 1 to reach the contacts, 2 to call or email |
| **Nonprofit** | Name and numbers, with the bar | 1, once giving is switched on |
| **Place** | Photo, name and tabs, then the main action | 1 |
| **Person** | Name, then Call or Email | 1 |
| **Newsletter** | The edition | The sign-up is below the stories |
| **Search** | Results | 2: the record, then its bar |
| **Community data map** | The map, with the place's details in a sheet opened by Details | 2 |

## Decisions

- **Decided: one weekly newsletter.** Decided December 16: every reader of a place gets the same weekly edition. Readers can customize alerts only; newsletter customization comes later. The email is already built for Mondays, so this plan uses Monday instead of the proposal's Friday.
- **City photos: search open licenses first.** **Decided December 16:** before any image is created for a place, search for an openly licensed photo, well beyond the one Wikipedia uses. Most towns should have something. Until one is found, the place gets a plain colored banner with its name.
- **Where the new admin pages live.** **Decided December 16:** newsletter, editorial and geographic management go in the private agile-navigator repository. Admin pages that work on the data warehouse stay here.
- **Data quality and Story quality.** **Done in the code:** both are admin only, with the data they load. communityone.com changes at its next update.
- **Eight empty sections, or only the full ones?** Public safety and Public notices have nothing behind them yet, and Events has one venue. **Recommend showing a section only when the place has records for it**, the way story screens already work.
- **One name for the newsletter.** **Decided December 16:** Our Town Weekly everywhere, with the place at the end ("Our Town Weekly · Tuscaloosa") and the same /this-week addresses (#4213). A nickname line ("Around T-Town") goes under it whenever Wikidata has one, with no approval (#4212; owner, 2026-12-17, #4425). The header item stays "Your town".

## Old pages the proposal doesn't mention

Each old address gets a home in the new map, or a redirect. Decided December 16, 2026: do all of these.
✅ is done in the code (#4211).

| Page | What it is now | Recommendation |
|---|---|---|
| `/events` | Lists the upcoming events we hold for a town, a state or everywhere (#4223) | Read more calendars (#4329) |
| `/services` | "Coming soon" page | ✅ Opens Find help on Explore, until Find local help has an address without a place |
| `/hackathons` | "Coming soon" page | Move to the docs in agile-navigator |
| `/home-original` | The previous home page | ✅ Retired; opens the home page |
| `/opensource` | Open source and contributing | Move to the docs in agile-navigator |
| `/design-lab` | Design experiments | ✅ Retired; opens the home page |
| `/nonprofits-hf` | Second nonprofit list | ✅ Opens Nonprofits |
| `/dashboard`, `/analytics`, `/heatmap` | Early overview pages | ✅ Open Maps (the map explorer) |
| `/policy-map`, `/opportunities`, `/advocacy-topics` | State policy and advocacy pages | ✅ `/opportunities` opens the state bills map; the other two stay |
| `/documents` | Older minutes search | ✅ Opens Search with Meeting documents chosen |
| `/fact-checking`, `/debate-grader` | Early tools | ✅ Open Explore, which is Take action |
| `/money-and-talk` | Budgets beside what meetings discuss | ✅ Opens the town's Government tab, which shows Money and talk (#4226) |
| `/feed-setup` | Choose what your feed shows | ✅ Opens Settings, Following, which has places, topics and email alerts. The feed it set up was on no page any more; saved choices stay in the database |
| `/support` | Contact page | ✅ Opens Chat and contact |

## Which site has what

Checked December 16, 2026, by comparing the page addresses in each build.

| Site | Topic stories | Not there yet |
|---|---|---|
| **Current code** | 8 active in the local database | — |
| **Staging** | Data centers, license plate readers, short-term rentals | Corrections page and obituary form |
| **communityone.com** | Those three, plus guns, pickleball and water fluoridation | Weekly editions, community pages, ordinance pages, unsubscribe, public comment by decision, state names in story addresses, and "Your town" in the header |
