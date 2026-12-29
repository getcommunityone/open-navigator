---
title: New layout, step by step
description: The six steps that move the site to its new layout, the choices made on the way, and what caused the bugs fixed first.
---

# New layout, step by step

The owner asked for the site to move to a new layout in six steps, each with its own issue and pull request (2026-12-23,
#5243). Existing pages are edited, not rewritten, and nothing that works today is removed: search, filters, browse, maps
and the town tabs all stay.

## Rules for every step

- **Top menu:** Home, Reels, Your Town and Maps, with How it works, Search and Sign in (#5385, built in #5451; the three
  prototypes of 2026-12-28 use the same four). This replaces the menu first written here on 2026-12-23 (your town and
  National, with Data stories under National) and the one in the [design system decisions](design-system-decisions.md)
  section 3.
- **Home's top:** a picture band with the headline, one search box and the town's weekly email, as the three prototypes
  have it (#5484; [Top navigation decision](./top-navigation-decision.md)).
- **Town pages:** news and meetings come first.
- **Real data only.** A page with no real source is left out and listed in the pull request. No job listings.
- **Private addresses:** an address a shelter keeps private is never shown.

## The keep-list: what a new design may not drop

A new design changes how pages look. It must not remove a page, the way into the admin pages, or a map behaviour that
already works. Three tests and one command hold that line (#5467). Run them before a design change and again after.

| What it protects | Where | It fails when |
| --- | --- | --- |
| Every page address | `web_app/src/App.routes.test.ts` | A route leaves `App.tsx` with no redirect in `oldPageRedirects.ts` and no entry in the test's `RETIRED` list, or a new route isn't added to the list |
| Every admin page | the same test | A page in `adminPaths.ts` has no route under `/admin` |
| The way into admin | `web_app/src/pages/Settings.admin.test.tsx` | An admin loses the Admin section of Settings or one of its cards, or a reader who isn't an admin can see it |
| The header's account menu | `web_app/src/components/SiteHeader.admin.test.ts` | The menu loses its Settings link, or shows the Databricks links to someone who isn't an admin |
| Map, story and page behaviour | `npm run check:browser` in `web_app` | One of the browser checks in `web_app/e2e/*.check.mjs` fails |

The three tests run in GitHub with every pull request. The browser checks don't: they need a running site.

**Running the browser checks.** Start the site (`./start-all.sh`), then in `web_app`:

```bash
npm run check:browser -- http://localhost:5173
```

It runs each check in turn, at low priority, and prints `PASS`, `FAIL` or `TIMEOUT` with the seconds it took, then the
totals. `--only <part of a name>` runs some of them, `--timeout <seconds>` changes the limit for each (180 by default),
`--json <file>` saves the results and `--list` names the checks without running any. It exits with 1 when any check
didn't pass.

**Reading the result.** Compare with the run before your change. A check that passed before and fails after is something
the change broke. A check that failed both times was already out of date: fix the check or open an issue for it, as #5450
did. The first run, on GitHub main of 2026-12-28, is recorded on #5467: 8 of the 48 passed, 28 failed and 12 ran past
120 seconds. Most had fallen behind the site because nothing ran them together before. Until #5473 brings them back in
line, a browser check counts for a new design only if it passed on main first; the three unit tests in the table count
now.

**When you remove a page on purpose.** Add a row to `OLD_PAGE_REDIRECTS` so old links still open. If the page has no
successor, add its path to `RETIRED` in `App.routes.test.ts` with the reason and the issue.

## Steps

1. Bugs (#5243, below).
2. Town pages: what the town said on each topic, then local help; each tab ends with a short "More for [town]".
3. National: Data Maps Explorer first, then one simple tile per topic.
4. Search opens on the topic and place it was opened from, and gains Public help and Events.
5. Data centers gets its own front page and menu, behind a switch that is off by default.
6. The other seven topics, one at a time, the same way.

## Step 1: what caused each data bug

| What a reader saw | Cause | Fix |
| --- | --- | --- |
| Our Town Weekly said "0 decisions found" beside 17 meetings | The count covers only meetings we have read; all 17 were still waiting | The line says "decisions not read yet" when no meeting in the week has been read |
| Browse causes was empty under a count of 5,052 | The list read `bronze` and `gold` tables that production doesn't have; the count read served tables | The list falls back to `public.tag` and the same `browse_*` counts, so the two agree |
| Every Policy map topic showed 0 bills | `rpt_bill_map_aggregate` was rebuilt for trending topics and lost the map's columns | The map counts `public.bills` with the same rules as the bill list, so a state's figure is its list's total. Served bills hold no status or type, so the map shows neither |
| Tuscaloosa's scorecard was blank | The page read only FIPS numbers, and the site links `?state=AL&city=Tuscaloosa` | It reads both. When the bundle has no figures for a place, it says so and shows the state |
| A Florida crime story showed under Atlanta | Every story from an Atlanta news site was linked to Atlanta | A story whose headline names another state, and not the town, is no longer linked (`headline_names_other_state`) |

**What the last fix can't catch.** A headline that names only a city elsewhere ("Miami police…") still counts as local,
because a city name alone doesn't say which state it is in.

**Questions and causes are nationwide.** The menu's question list is a pinned national list, and both endpoints
(`/api/browse/summary` and `/api/browse/top-items`) now return `scope`, so a count under a chosen state reads "meetings
nationwide".
