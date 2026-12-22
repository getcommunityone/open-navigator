---
title: "USAGov state and local government directories"
description: "Index of the state directories USAGov links to (local governments, governors, election offices, state agencies), loaded to bronze as the starting point for each state's crawl."
tags: [officials, municipal, county, directories, usagov]
---

# USAGov state and local government directories

**Source:** [USAGov, Local governments](https://www.usa.gov/local-governments) and its sibling pages under
"State and local governments". Published by USAGov, U.S. General Services Administration. **License:** public domain
(U.S. Government work). Cite as: *USAGov, "Local governments," https://www.usa.gov/local-governments, retrieved
2026-12-08.*

Each page lists one link per state to that state's own directory. We index the links so every state crawl starts from
a cited source, and so the table below shows which states are done.

## How it loads

| Step | Where |
| --- | --- |
| Loader | `python -m ingestion.usagov.directories [--pages <slug> ...] [--dry-run]` |
| Politeness | identifies as `open-navigator`; one request every 10 seconds (usa.gov robots.txt `Crawl-delay: 10`); stops on 403 or 429 |
| Bronze | `bronze.bronze_usagov_directory_link`, one row per (USAGov page, state link), primary key (`page_slug`, `link_url`), upserted |

## Pages indexed (2026-12-08)

`/elected-officials` has no per-state list (it points to federal, state and local lookup pages), so it adds no rows.

| Page | State links |
| --- | --- |
| `local-governments` | 50 |
| `state-attorney-general` | 55 |
| `state-consumer` | 55 |
| `state-corrections` | 53 |
| `state-election-office` | 58 |
| `state-emergency-management` | 55 |
| `state-governments` | 59 |
| `state-governor` | 59 |
| `state-health` | 56 |
| `state-motor-vehicle-services` | 54 |
| `state-social-services` | 56 |

## Phase 1 crawl: every state's directory, URLs first (#2538)

The 50 `local-governments` links above are the seeds. For each one we cache the directory pages and keep every
outbound link with its anchor text, so county and city website URLs can be matched to `jurisdictions`.

| Step | Where |
| --- | --- |
| Crawl | `python -m scrapers.state_directories.crawl [--states AL TX] [--depth 2] [--max-pages 400] [--dry-run]` |
| Politeness | States run in parallel; each host gets one request at a time, at least 2 seconds apart (or its robots.txt `Crawl-delay`). Honours robots.txt on non-government hosts; on a government host (`.gov`, `.mil`, state or local `.us`) its Disallow rules and a refused robots.txt don't stop the crawl (owner rule, 2026-12-09, #2736). Identifies as `open-navigator`, stops a host on 403, 429 or a bot-check page. No headless browser. Minnesota uses a 5 s gap, 60 s timeout, and one timeout retry (#2555). |
| Overrides | `dbt_project/seeds/usagov_directory_overrides.csv` (#2555): hand-checked directory URLs that replace dead USAGov seeds (CO, ID, MD, OH, PA, WV, WY) or add a missing state (NM). The crawler applies this CSV on top of the bronze USAGov rows before fetching. |
| Scope | Stays on the seed's host (and its www twin), depth 2, 400 pages per state, following only links that look like a county or city list (`county`, `city`, `town`, `municipal`, `directory`, `parish`, A to Z index pages) |
| Cache | `data/cache/state_directories/<ST>/<sha1-of-url>.html` plus `index.jsonl` (url, status, fetched_at, depth); re-runs resume from the cache |
| Bronze | `python -m ingestion.state_directories.links` loads `bronze.bronze_state_directory_link` (PK `state_code, page_url, link_url`; off-site links only) |
| Match | dbt `int_state_directory_jurisdiction_url`: normalizes "Baldwin County", "County of Baldwin", "City of Foley", "Town of X", "X Parish", "X Borough", joins on state plus name, keeps only unambiguous matches, drops links to the directory's own host, social media and portal hosts. Output is a website candidate (`source = 'state_directory'`) for #2537. |

Some states cannot be crawled this way: a 403 on robots.txt or the page stops the host, and several USAGov seed links
are stale (404) or script-built (Texas TML). Dead USAGov seeds are overridden by the CSV above; blocked hosts use
another official list (see [Other official lists](#other-official-lists-for-states-the-crawl-cant-read-2739)).

**Off the VPN when blocked (#2555).** This machine's traffic goes through a VPN, and many government sites refuse
data-center addresses. A host that answers a 403, shows a bot check, or drops the connection over the VPN gets one plain
request from the home line, still as `open-navigator`. If that works, the host stays on the home line for the run. If
the home line is refused too, the crawl stops for that host: no browser identity and no headless browser. Google,
YouTube and Gemini hosts never use the home line.

Re-run on 8 December 2026:

| State | VPN | Home line | Result |
|---|---|---|---|
| OR | connection dropped | 200 | 88 pages |
| AK | connection dropped | 200 | 5 pages |
| MA, NH, TN, IL, MI, SD | 403 on robots.txt | 403 | stopped; use another official source |
| MS, NY, SC | 403 on the page | 403 | stopped |
| CT, NE | connection failed | failed | stopped |

## Phase 2: directories that list officials

Where a directory lists the officeholders, a per-site reader loads them. Alabama is done:
[Alabama SOS city-county lookup](alabama-sos-city-county-lookup.md). Texas TML is done in #2520.

## Local-government directories by state

Each state's directory is its own site, so each needs its own crawler, and each gets its own issue. "League directory
loaded" means we already have that state's cities from its municipal league (`bronze.bronze_jurisdictions_municipalities_league`),
not from the USAGov link.

| State | Directory (from USAGov) | Our status |
| --- | --- | --- |
| AK | [Alaska](https://alaska.gov/communit.html) | League directory loaded (165 rows); not crawled from this link |
| AL | [Alabama](https://www.sos.alabama.gov/index.php/city-county-lookup) | League directory loaded (456 rows); county offices and officeholders read from this directory ([page](alabama-sos-city-county-lookup.md)) |
| AR | [Arkansas](https://portal.arkansas.gov/) | League directory loaded (2 rows); not crawled from this link |
| AZ | [Arizona](https://www.azcounties.org) | League directory loaded (53 rows); not crawled from this link |
| CA | [California](https://www.counties.org/county-websites-profile-information) | League directory loaded (483 rows); not crawled from this link |
| CO | [Colorado LGIS](https://dola.colorado.gov/dlg_lgis_ui_pu/) | Override seed (#2555; USAGov `lgActiveAlpha.jsf` 404). League directory loaded (48 rows). Re-crawled 2026-12-21: 11 pages, no links to local governments' own websites |
| CT | [Connecticut](https://portal.ct.gov/en/Government/Cities-and-Towns) | League directory loaded (291 rows); not crawled from this link |
| DC | [District of Columbia](https://dccouncil.gov/the-council/) | Not crawled |
| DE | [Delaware](https://delaware.gov/guides/municipalities/) | Not crawled |
| FL | [Florida](https://dos.myflorida.com/library-archives/research/florida-information/government/local-resources/fl-cities/) | League directory loaded (6 rows); not crawled from this link |
| GA | [Georgia](https://www.gacities.com/Directories/Member-Cities.aspx) | League directory loaded (30 rows); not crawled from this link |
| HI | [Hawaii](https://portal.ehawaii.gov/government/county-governments/) | League directory loaded (146 rows); not crawled from this link |
| IA | [Iowa](https://www.iowa.gov/local-government) | League directory loaded (957 rows); not crawled from this link |
| ID | [Idaho counties](https://www.idcounties.org/counties) | Override seed (#2555; USAGov `idaho.gov/counties` 404). Re-crawled 2026-12-21: 150 pages (the cap), no links that name one county |
| IL | [Illinois](https://apps.ilsos.gov/isa/localgovnameindexsrch.jsp) | League directory loaded (2 rows); not crawled from this link |
| IN | [Indiana](https://www.in.gov/counties/) | League directory loaded (176 rows); not crawled from this link |
| KS | [Kansas](https://portal.kansas.gov/government/county-list/) | Not crawled |
| KY | [Kentucky](https://www.kentucky.gov/government/Pages/local.aspx) | Not crawled |
| LA | [Louisiana](https://www.louisiana.gov/local-louisiana/) | Not crawled |
| MA | [Massachusetts](https://www.mass.gov/lists/massachusetts-city-and-town-websites) | League directory loaded (39 rows); not crawled from this link |
| MD | [Maryland counties](https://www.mdcounties.org/27/Find-a-County) | Override seed (#2555; USAGov nearme.aspx 404). League directory loaded (167 rows). Re-crawled 2026-12-21: 48 pages, then a 403 on both lines; stopped. No links that name one county |
| ME | [Maine](https://aroostook.me.us/maine-counties/) | League directory loaded (151 rows); not crawled from this link |
| MI | [Michigan](https://www.michigan.gov/som/about-michigan/michigan-counties) | Not crawled |
| MN | [Minnesota](https://mn.gov/portal/government/local/) | League directory loaded (102 rows). Crawl uses a 5 s gap, 60 s timeout, and one timeout retry (#2555); also covered by alt_sources. Tried again 2026-12-21: bot check on both lines; stopped |
| MO | [Missouri](https://www.mo.gov/government/city-county-government/) | League directory loaded (8 rows); not crawled from this link |
| MS | [Mississippi](https://sos.ms.gov/communications-publications/2020-2024-mississippi-blue-book) | Not crawled |
| MT | [Montana](https://www.mtcounties.org/counties/contact-a-county/) | League directory loaded (122 rows); not crawled from this link |
| NC | [North Carolina](https://www.sog.unc.edu/resources/microsites/knapp-library/counties-north-carolina) | Not crawled |
| ND | [North Dakota](https://www.nd.gov/government/local-government) | Not crawled |
| NE | [Nebraska](https://www.nebraska.gov/attractions/city-county/) | League directory loaded (498 rows); not crawled from this link |
| NH | [New Hampshire](https://www.nh.gov/government/cities-towns) | League directory loaded (15 rows); not crawled from this link |
| NJ | [New Jersey](https://www.nj.gov/nj/gov/county/localgov.shtml) | League directory loaded (113 rows); not crawled from this link |
| NM | [New Mexico counties](https://www.nmcounties.org/counties/) | Override seed (#2555; USAGov has no NM local-governments link). Crawled 2026-12-21: 15 pages, no links that name one county |
| NV | [Nevada](https://ce.naco.org/?find=true) | Not crawled |
| NY | [New York](https://www.ny.gov/counties) | Not crawled |
| OH | [Ohio county EMA list](https://webeoctraining.dps.ohio.gov/ohiocountyEMADirectorList/countyemalist_web.aspx) | Override seed (#2555; USAGov topic-hubs local-government 404). League directory loaded (7 rows). Re-crawled 2026-12-21: 1 page, 176 links. The link text is the address, not the county, so none match by name |
| OK | [Oklahoma](https://www.travelok.com/cities-and-regions) | League directory loaded (12 rows); not crawled from this link |
| OR | [Oregon](https://sos.oregon.gov/blue-book/Pages/local.aspx) | League directory loaded (22 rows); not crawled from this link |
| PA | [Pennsylvania counties by class](https://www.pacounties.org/county-resources/counties-by-class/) | Override seed (#2555; USAGov who-we-are path 404). League directory loaded (31 rows). Re-crawled 2026-12-21: 150 pages (the cap), links for 4 counties |
| RI | [Rhode Island](https://opengov.sos.ri.gov/GOVDirectoryPublic/OfficialSearch?topmenuId=104&page=IdxMuni) | Not crawled |
| SC | [South Carolina](https://sc.gov/government) | League directory loaded (205 rows); not crawled from this link |
| SD | [South Dakota](https://www.sdcounties.org/counties/) | Not crawled |
| TN | [Tennessee](https://www.tn.gov/directory/county-city-web-sites.html) | League directory loaded (11 rows); not crawled from this link |
| TX | [Texas](https://directory.tml.org/) | Crawling the TML directory, city profiles and officials ([TML directory](./tml-directory.md), #2520) |
| UT | [Utah](https://www.utah.gov/government/cityCounty.html) | League directory loaded (7 rows); not crawled from this link |
| VA | [Virginia](https://www.virginia.gov/local-government/) | Not crawled |
| VT | [Vermont](https://www.vermont.gov/towns-and-Cities#gsc.tab=0) | Not crawled |
| WA | [Washington](https://wa.gov/your-government) | League directory loaded (445 rows); not crawled from this link |
| WI | [Wisconsin](https://www.wicounties.org/the-counties/) | League directory loaded (2 rows); not crawled from this link |
| WV | [West Virginia member cities](https://www.wvml.org/about/member-cities) | Override seed (#2555; USAGov wv.gov/local 404). League directory loaded (87 rows). Re-crawled 2026-12-21: 3 pages, websites for 82 cities and towns |
| WY | [Wyoming WCCA](https://www.wyo-wcca.org/) | Override seed (#2555; USAGov county-information path 404). Re-crawled 2026-12-21: 29 pages. The link text ("Goshen County Website") isn't read as a name; every Wyoming county it names already had a website on file |

## Other official lists for states the crawl can't read (#2739)

Some states' USAGov-linked directories refuse us (IL, MI, NH, NY, MS, TN return 403 on both lines; MN shows a bot
check; CA rate-limits), or the seed link was dead (MD, OH, CO, PA, WV, ID, WY — now overridden in
`usagov_directory_overrides.csv`, #2555; also CT, NE, FL, WA). Where another official
list names each government's website, `python -m ingestion.state_directories.alt_sources` loads it into the same
`bronze.bronze_state_directory_link` table, so the existing match picks it up. Raw files are cached in
`data/cache/state_directories_alt/`.

| State | Source | Format | Links | Matched to a jurisdiction (2026-12-09) |
|---|---|---|---|---|
| NY | NYS Locality Hierarchy with Websites, data.ny.gov `55k6-h6qq` | CSV | 1,343 | 1,227 (on GNIS id, #2747) |
| MN | State of Minnesota portal, city websites | HTML | 450 | 409 |
| MN | State of Minnesota portal, township websites | HTML | 102 | 68 (after #2747) |
| MN | State of Minnesota portal, county websites (#2751) | HTML | 97 | 87 (every MN county already had a website) |
| MN | State of Minnesota portal, special districts (#2751) | HTML | 24 | 0 (watershed and conservation districts are not in `jurisdictions`) |
| MN | State of Minnesota portal, local government associations (#2751) | HTML | 23 | 0 (not governments) |
| ND | State of North Dakota, city website list | HTML | 150 | 130 |

With the re-crawl (#2736), state directory websites rose from 2,221 to 3,868 jurisdictions. New York towns went from
201 to 558 of 928 with a website. Not yet usable: Illinois Comptroller's unit list (8,515 units, townships included)
has official email domains but no website column; PA, OH, MI, WI, IN, KS and SD have no readable statewide list with
websites (association directories are behind logins or scripts).

The MN portal pages for counties, special districts and associations (#2751) were saved by the owner and read from
the cache. The portal's township page lists 102 of Minnesota's 1,776 townships; it can't close that gap.

**Matching on GNIS id, and townships (#2747).** The NY list carries each place's GNIS id, which is our `ansicode`, so
its rows match exactly (column `source_gnis_id` on the link table). The name match used to send "Town of Ossining" to
the Village of Ossining, which shares the name. Anchors ending in "Township" (or "Township of X") now match only a
county subdivision, never the same-named city. After both, 2026-12-09: state directory websites 4,459 (from 3,868),
active townships with a website 358 of 14,062 (from 192), NY towns 742 of 928 (from 558), NY villages 494 of 533
(8 fewer: those had been given their town's website).
