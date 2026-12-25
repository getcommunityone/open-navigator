---
title: Topic sites
description: A topic's own small site, with a front page and a menu, built from the screens its story already has. How to turn one on, what each page shows, and how old links keep working.
---

# Topic sites

Issue: [#5254](https://github.com/getcommunityone/open-navigator/issues/5254). Part of the owner's new layout.

A topic site gives one topic a front page and a menu, at the address its story has today. Data centers is the first, at
`/stories/data-centers`; the others follow one at a time. Its pages show the story's own screens, so a number is the same in both.

## Turn one on or off

Every site is **off by default**. While it is off, the topic opens its story, as before.

- **To try it:** build or start the web app with `VITE_TOPIC_SITES=data-centers`. Use commas for several topics, or `all`.
- **For everyone:** add the topic's slug to `ON_BY_DEFAULT` in `web_app/src/topicSites/topicSites.ts`.

The setting is read when the app is built, so changing it takes a new build.

## Addresses

| Address | What opens when the site is on |
|---|---|
| `/stories/data-centers` | The front page, for the whole country |
| `/stories/data-centers/alabama?city=Tuscaloosa` | The front page, for that town |
| `…?section=decisions` | One page of the menu |
| `…?screen=sites` | The story, on that screen |

**Old links keep working.** Every link to a story's screen carries `?screen=`, and that always opens the story. An old link
with only a place opens the front page for that place. An unknown `?section=` opens the front page. Every page also links to
the story, which holds the screens no page shows, such as the vote and the nonprofits.

## The data centers menu

| Page | `section` | What it shows |
|---|---|---|
| Decisions | `decisions` | Decisions, then agenda items |
| The reader's town | `town` | What the town's own meetings said, and what is coming up there |
| Latest | `latest` | News, then the newest meetings |
| Map | `map` | The map and its counts |
| The sites | `sites` | Sites, sites over time, projects, and jobs promised |
| What happened | `outcomes` | What happened after the meetings |
| What people say | `voices` | Who spoke for and against, then concerns |
| Calendar | `calendar` | Meetings and hearings coming up, then company meetings |
| Who decides | `who-decides` | The town's bodies and members |

- **The town in the menu** is the one in the address, or else the reader's saved town. With neither, it says "Your town" and
  the page asks for one. Town sections (`town`, `who-decides`, and sections with `town` set) open on the saved town when
  the address has no city (and no conflicting state), matching the menu without rewriting the URL (#5303).
- **When a place has too few records,** a page steps up to its county or state, says so, and changes its label. The town page
  and Who decides never step up: they show the town asked for, or say we hold nothing.
- **News shows in one place.** A site with a Latest page shows "In the news" there and not on its front page (#5357). A site
  without one shows it on the front page.
- **Who decides** lists every body on file for the town. Our records don't say which one handles a topic, and the page says so.

## The license plate cameras menu

At `/stories/license-plate-readers` ([#5257](https://github.com/getcommunityone/open-navigator/issues/5257)).

| Page | `section` | What it shows |
|---|---|---|
| Check your state | `state` | One state's cameras, meetings, local votes and state bills, then a list of the other states |
| The reader's town | `town` | What the town's own meetings said, and what is coming up there |
| Ask your town | `ask` | The next meetings, the officials to contact, and the nonprofits |
| Votes | `votes` | Votes read from transcripts, then decisions |
| Camera map | `map` | The map, open on the cameras (`layer=cameras`) |
| What happened | `outcomes` | What happened after the meetings |
| State laws | `laws` | State bills, then statewide ballot measures |
| One town's file | `file` | One town over the years: how often it came up, what was said, what was decided |

- **Check your state** asks for the same data as the pages it links to, so the figures match. A figure we can't load says "No
  data available".
- **One town's file** needs at least 5 meetings in the town where the topic came up, as the story does. Below that it says so
  and asks for another town. We don't pick a town for the reader.

## The short-term rentals menu

At `/stories/short-term-rentals` ([#5259](https://github.com/getcommunityone/open-navigator/issues/5259)).

| Page | `section` | What it shows |
|---|---|---|
| The rules | `rules` | What each town law we have read in the state says, on the map and then in words, with its section and a link |
| The reader's town | `town` | What the town's own meetings said, and what is coming up there |
| Your state | `state` | One state's meetings, local votes and state bills, then a list of the other states |
| Other states | `others` | The national map of where it came up (always drops any state, county, or city from the address, #5303) |
| What happened | `outcomes` | What happened after the meetings, votes read from transcripts, then decisions |
| State laws | `laws` | State bills, then statewide ballot measures |
| Hosts and neighbors | `voices` | Who spoke for and against, their words, then the platforms named |

**The rules** come from `place_law_area_rule`, one state at a time. Only Tuscaloosa, Alabama has been read so far. Any other
place says that we haven't read its law yet. The page says it is our reading and not legal advice.

## The traffic safety menu

At `/stories/traffic-safety` ([#5260](https://github.com/getcommunityone/open-navigator/issues/5260)).

| Page | `section` | What it shows |
|---|---|---|
| How safe is it? | `safe` | Deadly crashes and people who died, for the country or a state, then every state by name |
| The reader's town | `town` | What the town's own meetings said, and what is coming up there |
| Crash map | `map` | The map, open on deadly crashes (`layer=crashes`) |
| Fixes | `fixes` | Votes read from transcripts, then decisions |
| One street | `street` | A town's deadly crashes by road, then one road's crashes (`road=<name>`) |
| Your state | `state` | One state's deadly crashes, meetings, local votes and state bills |
| Raise a concern | `concern` | The next meetings, the officials to contact, and the nonprofits |

- **What works** is left out: we have no source for it.
- **How safe is it?** gives counts, never a rate or a ranking, and says that they don't show which state is safer.
- **One street** never gives a crash's day, hour or anything about who was in it. See
  [Deadly crashes layer](deadly-crashes-layer.md).

## The homelessness menu

At `/stories/homelessness-and-shelters` ([#5262](https://github.com/getcommunityone/open-navigator/issues/5262)).

| Page | `section` | What it shows |
|---|---|---|
| Shelter tonight | `shelter` | 211 first, then the town's shelters |
| Shelters | `shelters` | The map, open on shelters (`layer=shelters`) |
| Food | `food` | 211 first, then the town's food pantries |
| Housing | `housing` | 211 first, the local office for homelessness help, then transitional housing |
| How to help | `help` | The nonprofits that work on it |
| The reader's town | `town` | What the town's own meetings said, and what is coming up there |
| Local decisions | `decisions` | Decisions, then votes read from transcripts |
| Your state | `state` | One state's shelters, meetings, local votes and state bills |
| Conferences | `conferences` | Conferences on the topic |

- **Rent** is left out: we have no source for rent help.
- The help pages draw the town page's own list (`GetHelpView`), so an address a shelter keeps private stays hidden: no address,
  no pin, and none in the words to send. Never draw these listings any other way.
- They never say a shelter has room. We don't know that.
- The one count at the top of a state page (cameras, crashes, shelters) comes from `web_app/src/topicSites/mappedCounts.ts`.

## The entertainment menu

At `/stories/entertainment` ([#5264](https://github.com/getcommunityone/open-navigator/issues/5264)).

| Page | `section` | What it shows |
|---|---|---|
| The reader's town | `town` | What the town's own meetings said, and what is coming up there |
| Places to go | `go` | The town's own Events list |
| Parks and places | `places` | The map, open on venues and parks (`layer=venues`) |
| Funding | `funding` | What people said on spending public money, then ballot measures |
| Your state | `state` | One state's venues and parks, meetings, local votes and state bills |
| Festival decisions | `festivals` | Local decisions that name a festival, newest first |

- **Park passes** is left out: we have no source for it.
- **Funding** uses the topic's own questions, which are all about public money (ballparks, pickleball courts, events).
- **Festival decisions** is a `decision-search` page: the site's own Search for `search.q`, in the place asked. Each row shows
  the words that matched. A row without them is left out, and so is anything found under a guessed spelling.

## The health care menu

At `/stories/access-to-health-care` ([#5266](https://github.com/getcommunityone/open-navigator/issues/5266)).

| Page | `section` | What it shows |
|---|---|---|
| Care map | `map` | The map, open on care locations (`layer=health`) |
| Other ways to get care | `care` | The health centers nearest a ZIP code, to call |
| Paying for care | `paying` | How health centers set fees, and free medicine programs for the state |
| Before you go | `before` | A town's links to check a wait or book a visit, and what to ask |
| Public meetings | `meetings` | What was said, then what is coming up |

- **Upcoming clinics** is left out: it has no source yet.
- The 911 line comes first on every page that sends a reader to care, and the pages say they aren't medical advice.
- The ZIP code stays in the page's memory only: never in the address, storage or analytics.

## The jobs menu

At `/stories/jobs-and-workforce` ([#5267](https://github.com/getcommunityone/open-navigator/issues/5267)).

| Page | `section` | What it shows |
|---|---|---|
| Job services | `services` | What a job center does, then the ones nearest the town |
| Job centers | `centers` | The map, open on job centers (`layer=jobs`) |
| After a layoff | `layoff` | Where the state takes unemployment claims, and the way to a job center |
| The reader's town | `town` | What the town's own meetings said, and what is coming up there |
| Tax incentives | `incentives` | Local decisions that name a tax incentive or abatement, newest first |
| More decisions | `decisions` | Decisions on the topic, then votes read from transcripts |
| State laws | `laws` | State bills, then ballot measures |

- **We list no job openings.** `GET /api/jobs` gives job centers, not jobs.
- **Layoff notices** is left out: it has no source yet.

## Add a topic

1. Add the topic to `TOPIC_SITES`, with its menu. Each page names the story screens it shows.
2. Leave out a page that has no real source yet, and list it in the pull request.
3. Say what else the page needs: `extra` (a town, state or news part), `town` (it needs a town), `names` (the menu shows the
   reader's town or state), `layer` (the map layer it opens on), and `line` (its tile's words on the front page).

`DataStory.tsx` and `TopicStory.tsx` draw their sites through one component, `components/topic-site/TopicSitePage.tsx`.
