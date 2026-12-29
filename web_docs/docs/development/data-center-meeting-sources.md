---
sidebar_position: 32
title: Data center meeting sources
description: Where the governments around each US data center publish their meetings, from the survey run on November 16, 2026.
---

# Data center meeting sources

Most towns near a US data center have no meetings in our data. This survey asks where those governments publish
their meetings, so we know which readers to build. Logged in [#460](https://github.com/getcommunityone/open-navigator/issues/460).

All numbers below come from one run on November 16, 2026:

```bash
python -m scrapers.discovery.survey_meeting_sources --data-center-sites --apply --youtube-search 40
```

The results are in `bronze.bronze_jurisdiction_meeting_source` (local warehouse) and in the report files under
`data/cache/data_center_survey/`.

## How it works

1. For each US site in `public.data_center_site`, it reads the city from the address. It matches the city in
   `intermediate.int_jurisdictions` and the county through `public.jurisdiction_county_crosswalk`.
2. It picks the government's website from `intermediate.int_jurisdiction_websites`.
3. It reads the homepage and up to 10 pages on the same site about agendas, meetings, minutes, video or the council.
4. It records every meeting platform those pages link to, embed or load scripts from.
5. For sites it can't read, it checks the vendors' own hosts (for example `<name>.legistar.com`). It can also run a
   capped YouTube channel search.

### We don't get around bot protection

If a site answers 403, 429 or a challenge page, the survey records it as **blocked** and leaves it alone. There is no
browser fallback and no second user agent. Two retries happen outside the VPN, on the home line: one for a connection
failure like DNS or a timeout, and, since #3561, one per host for a 403 or a challenge page (the owner's rule of
2026-12-08 in AGENTS.md). A host that answers there is read from the home line for the rest of the run; a 403, 429 or
challenge there too is recorded as blocked. A 429 is never retried from another address. A browser is used only when a page loads
fine but builds its links with JavaScript. In this run no page needed it.

A vendor page or YouTube channel counts only when it names the government and its state. A YouTube channel title
must be the government's name and nothing else, apart from the state and words like "TV" or "Government". That
rule keeps out channels like a county's Humane Society or a city's animal shelter.

## Who was surveyed

- **62** US data center sites.
- **92** governments: 44 cities and towns, 48 counties.
- The city matched for 51 sites.
- 6 sites are in census-designated places with no city government: Sandston (3 sites), Chester and Sterling in
  Virginia, and Marble in North Carolina. Only their county is surveyed.
- 5 sites have a city we couldn't match: Afton TX, Bristow VA, Pryor OK, Toney AL and Holly Ridge LA. For 4 of them
  the county came from the ZIP code instead. Toney AL has no ZIP in its address, so it has no county either.
- Manassas VA is an independent city, so the city and the "county" are one government. It is counted once.

## Website status

| Status | Governments |
|---|---|
| ok | 54 |
| blocked | 29 |
| unreachable | 6 |
| missing | 3 |

- **Blocked:** 28 answered 403 and 1 answered 429 (Bexar County TX).
- **Unreachable:** 2 sites have a TLS certificate for the wrong host (Mount Pleasant WI, Clark County IN). 3 closed
  the connection (Sumner County TN, Edgefield County SC, Ellendale ND). 1 listed site returns 404 (St. Joseph
  County IN).
- **Missing:** we have no website for New Carlisle IN or Claude TX. Richland Parish LA's only website on file is
  another county's (see [#461](https://github.com/getcommunityone/open-navigator/issues/461)), so we didn't use it.

## Meeting sources found

130 sources across 60 governments. Counted once per government:

| Platform | Governments | Media | We read it today |
|---|---|---|---|
| YouTube | 50 | video | yes |
| Granicus | 9 | video and documents | no |
| CivicPlus Agenda Center | 8 | documents | no |
| CivicClerk | 7 | documents | no |
| Legistar | 4 | documents | yes |
| CivicWeb | 3 | documents | no |
| Swagit | 3 | video | no |
| Vimeo | 2 | video | no |
| eScribe | 2 | documents | no |
| PrimeGov | 1 | documents | no |
| Cablecast | 1 | video | no |
| Facebook video | 1 | video | no |
| SuiteOne | 1 | video and documents | yes |

None were found for BoxCast, Municode Meetings, IQM2, BoardDocs or Zoom recordings.

- 56 governments have at least one video source. 4 have documents only.
- 112 sources came from the governments' own pages. 13 came from the YouTube search and 5 from vendor hosts.
- A YouTube link on a city page is not always a meeting channel. Some are a single promo video. Check before you
  build a catalog from it.

### Found without touching a blocked site

14 of the 29 blocked governments still have a source:

- **Vendor hosts:** Atlanta GA (`atlantaga.legistar.com`, `atlantaga.granicus.com`), Goodyear AZ
  (`goodyear.legistar.com`) and Laramie County WY (`laramiecounty.granicus.com`). Clark County IN, whose site is
  unreachable, has `pub-clarkcounty.escribemeetings.com`.
- **YouTube search:** Bexar County TX, Linn County IA, Pottawattamie County IA, New Albany OH, Eagle Mountain UT,
  Cheyenne WY, Montgomery AL, Montgomery County AL, Lancaster County NE, Douglas County NE and Fayetteville GA.
  Mount Pleasant WI and Cumberland County NJ also got a channel this way.

### YouTube search

The run checked 40 governments with no video source. 35 searches were answered. 5 were refused with HTTP 429
because the key had hit its daily quota: Berwick PA, Columbia County PA, Cumming IA, Claude TX and Richland Parish
LA. Search results are cached in `data/cache/data_center_survey/youtube_search_cache.json`, so a rerun only spends
quota on new searches.

## Governments with no source found (32)

- **Blocked (15):** San Antonio TX, Henrico County VA, Racine County WI, Columbus OH, Franklin County OH, Denton TX,
  Memphis TN, Shelby County TN, Lincoln NE, Trenton SC, Hillsboro OR, Council Bluffs IA, Omaha NE, Fort Wayne IN,
  Allen County IN.
- **Site read, nothing found (10):** Dickens County TX, Berwick PA, Columbia County PA, Barker NY, Wood County OH,
  Cumming IA, Valencia County NM, Dickey County ND, Mayes County OK, Armstrong County TX.
- **Unreachable (4):** Sumner County TN, St. Joseph County IN, Edgefield County SC, Ellendale ND.
- **Missing website (3):** New Carlisle IN, Claude TX, Richland Parish LA.

## All 29 blocked governments

San Antonio TX, Bexar County TX, Henrico County VA, Racine County WI, Linn County IA, Columbus OH, Franklin County
OH, Denton TX, New Albany OH, Eagle Mountain UT, Memphis TN, Shelby County TN, Cheyenne WY, Laramie County WY,
Goodyear AZ, Montgomery AL, Montgomery County AL, Atlanta GA, Lincoln NE, Lancaster County NE, Trenton SC, Hillsboro
OR, Council Bluffs IA, Pottawattamie County IA, Omaha NE, Douglas County NE, Fort Wayne IN, Allen County IN,
Fayetteville GA.

The owner decides how to get these. Options: ask the government, file a public records request, or use an RSS or
calendar feed the government publishes.

## Readers to build

Ranked by how many of these governments use a platform we don't read yet:

1. **Granicus** (9 governments): video and agendas, often on one page.
2. **CivicPlus Agenda Center** (8): agendas and minutes.
3. **CivicClerk** (7): agendas and minutes.
4. **CivicWeb** and **Swagit** (3 each).

YouTube is the biggest source (50 governments), and we already read it. Many of those channels may not be in our
catalog yet. Comparing them with the catalog is a follow-up.

## Rerun

```bash
# dry run: prints the table and writes the report, no database writes
python -m scrapers.discovery.survey_meeting_sources --data-center-sites
# one government
python -m scrapers.discovery.survey_meeting_sources --jurisdiction-id abilene_4801000
```

`--apply` replaces the rows of each government in the run. A government with nothing found gets one row with
`platform = 'none'`, so its website status stays on record.

## Survey everyone (#3046)

The same survey runs over every city, town, county and school district that has a website (read from
`intermediate.int_jurisdiction_websites`), not only the governments around data centers:

```bash
# dry run on a few: prints who was selected and what was found, writes only the report
python -m scrapers.discovery.survey_meeting_sources --types municipality,county,school_district --states AL --limit 3
# the full run, home connection, no YouTube calls, saved every 200 governments
python -m scrapers.discovery.survey_meeting_sources --types municipality,township,county,school_district --batch 200 --apply
# some states, or read governments again that were already surveyed
python -m scrapers.discovery.survey_meeting_sources --types school_district --states AL,GA --resurvey --apply
```

- `--types` takes `municipality`, `county`, `school_district` and `township` (towns are `township`). `--states` narrows it by state code.
- `--batch N` saves every N governments. Without it, a run saves once at the end, so a run over thousands of sites
  that stops part way loses everything; use `--batch 200` for big runs.
- A government that already has a row in `bronze.bronze_jurisdiction_meeting_source` is skipped, so a stopped run is
  restarted by running the same command. A government surveyed with nothing found has a `none` row, so it counts as
  surveyed. `--resurvey` includes them again. `--retry-failed` reads again only the ones whose site timed out or had
  no address last time. It never re-reads a blocked site (403, 429, bot check), because that means stop.
- History is saved before the batch's rows, so a run that stops between the two reads those governments again rather
  than losing their history.
- School district names are checked as "X Schools", "X School District" or "Board of Education of X", and the
  district's own full name always counts ("Independent School District 625"). "Marshall County School District"
  accepts "Marshall Schools" but never "Marshall City Schools", so a city district and a county district of the same
  place never take each other's pages. A city or county check still rejects school pages.
- School districts skip the vendor-host probes (`<slug>.legistar.com` ...). Those slugs come from the place name, so
  for a district they reach the city's portal.
- Scraping rules (#3048): the survey reads each host's robots.txt as `open-navigator` before any other request.
  - Every request says who we are, with the shared `core_lib.http.USER_AGENT`: `open-navigator/1.0 (communityone.com/about)`, never a browser's identity (#3561). Until 14 Dec 2026 it sent `open-navigator/1.0 (+https://github.com/getcommunityone/open-navigator; public meeting index)`: Legistar's API answers that with 403 and the short form with 200, and 4,365 sites blocked the survey under it.
  - Vendor-host probes (`<slug>.legistar.com` ...) are guesses, so they get a 6 s timeout and no direct-egress retry.
  - Results are saved in the order governments finish (`--batch N` at a time), so one slow site never holds up the others.
  - Measured 2026-12-10 (100 RI and DE governments, `--concurrency 32 --no-browser`, dry run): about 2,000 to 2,500 governments an hour once running, so about 16 hours for all ~36,000. 15 of the 100 were blocked (403, 429 or bot check) and left alone.
  - A **non-government host** (`.org`, `.com`, `.net`, `k12` ...) is not fetched where robots.txt disallows it. A
    disallowed homepage records `website_status = 'robots_disallowed'` and the government's other addresses are not
    tried; a disallowed sub-page is skipped. `--retry-failed` never re-reads `robots_disallowed` (nor `blocked`).
    A robots.txt that can't be fetched is not a disallow, but nothing is read from that host this run (`unreachable`).
  - A **government host** (`.gov`, `.mil`, state or local `.us`; `is_government_host`) skips the Disallow check
    (AGENTS.md, #2736) but its Crawl-delay is still honoured.
  - A **public meeting vendor** (`*.legistar.com`, Granicus ...) whose robots.txt admits only named search engines
    is read the same way as in `scrapers.platforms.http` (`robots_allows`). The vendor-host probes use the same fetcher,
    so they are robots-checked and paced too.
  - **One request at a time per host**, across every government in the run, at least 2 s apart or the host's
    Crawl-delay when longer (robots.txt, the page and any browser render all count). Two governments on one host
    queue behind each other. A 403 or bot check gets one home-line retry per host (#3561), after the host's gap; if that
    is blocked too, or the answer is a 429, the host stops. A connection failure gets the one direct-egress retry. No
    retry for a vendor-host probe, and Google and YouTube hosts never use the home line
    (`scrapers.net.direct.EXCLUDED_HOST_SUFFIXES`). There is no YouTube search unless `--youtube-search N` is given.
  - **Throughput.** Pacing is per host, so different hosts run in parallel: a request waits for its host's gap before
    it takes a concurrency slot. `--concurrency` defaults to 32 governments at once (the HTTP client allows 64
    connections; the browser stays at 2). Each saved batch logs governments done, the rate per hour and an ETA.
- It records, per government, each meeting platform its site links to (`jurisdiction_id`, `jurisdiction_type`,
  `platform`, `url`, `media`, `found_on`) in the existing table.

## Officials, boards and legislation links (#3051)

The survey already reads each government's homepage and meeting pages, so in the same visit it also keeps the links
that lead to the government's officials, staff directory, boards, local laws and municipal code. That avoids a second
crawl of ~36,000 sites. No extra page is read, and no model is called: the kind comes from the link text and the URL
(`scrapers.discovery.page_links`).

| Kind | What it leads to | Examples |
|---|---|---|
| `officials` | mayor, council, commissioners, elected officials, board of education members | "City Council", "Elected Officials", `/mayor` |
| `directory` | staff or department directory | "Staff Directory", CivicPlus `Directory.aspx` |
| `bodies` | boards and commissions, committees | "Boards & Commissions", "Planning Commission" |
| `legislation` | ordinances, resolutions, legislation search | "Ordinances", Legistar `Legislation.aspx` |
| `code` | municipal or county code | Municode, American Legal, eCode360, Code Publishing, `*.elaws.us`, "Code of Ordinances" |
| `public_comment` | how a resident takes part in a meeting (#2278): the public-comment page, a request-to-speak or speaker-card form, an eComment portal | "Public Comment", "Request to Speak", "eComment", `/public-comment` |
| `meeting_documents` | agendas, minutes or packets on an outside site we have no reader for (#4371) | PowerDMS, Google Drive, GMD Solutions |
| `agenda_page` | the page on the government's own site that holds its agenda or minutes files (#4379) | `/government/agendas-minutes` |
| `permits`, `business_license`, `trash`, `short_term_rental` | the government's own general page for that service (#5588) | "Building Permits", "Business Licenses", "Garbage & Trash", "Short-Term Rentals" |

- **Not saved:** news, jobs, "contact us" forms, paying a bill, applications, calendars, and agendas and minutes on a known meeting platform
  (already meeting sources). The government's own agendas page is kept once, as `agenda_page`, meeting videos, social media, and PDF or image files (an agenda PDF on an
  outside site is kept, as `meeting_documents`).
- **At most 10 links per kind per government**, the government's own site first and shorter paths first. `code`
  links are usually off-site (Municode, American Legal), so they are not pushed behind same-site links.
- **Table `bronze.bronze_jurisdiction_page_link`**, one row per government x kind x url: `jurisdiction_id`,
  `jurisdiction_type`, `state_code`, `kind` (check: `officials`, `directory`, `bodies`, `legislation`, `code`, `public_comment`, `meeting_documents`, `agenda_page`, `permits`, `business_license`, `trash`, `short_term_rental`), `url`,
  `link_text`, `found_on`, `surveyed_at`. Primary key `(jurisdiction_id, kind, url)`.
- `--apply` writes the links in the same transaction as the meeting-source rows, and a government's earlier links are
  replaced when it is surveyed again (also when the new survey finds none).
- The kind check is rebuilt from `page_links.KINDS` on every `--apply` (drop and add the constraint), so a table made
  before `public_comment` takes it without a manual migration. No rows change.
- **`public_comment` (#2278).** A link counts only when its text says how to take part ("Public Comment", "Request to
  Speak", "Speaker Card", "eComment", "How to speak at a meeting", "Addressing the Council") or its path is one of those
  words. Words that make it a record or a single consultation rather than how to speak ("comment period", "draft",
  "proposed", "received", "minutes", "news") leave it out. Where a site publishes no such link, nothing is recorded.
  This is the first slice of #2278: the dbt model `meeting_body_public_comment`, the `public_comment_url` field on the
  upcoming-meetings API and the homepage link are the next ones.
- **Service pages (#5588, 29 December 2026).** The four service kinds are read apart from the others, so the kinds above
  give the same results as before. How a page is picked, and what is left out:
  [Public service links](../data-sources/public-services.md). `--links-only` renews just these four from each home page.
- The summary, the printed report, each batch's progress line and `survey_<stamp>_links.csv` in the report directory
  give link counts by kind. The rules are rules, not a judgement: a few links will be misfiled (for example a
  "Council" link that is a youth council), so treat the table as a list of candidate pages to read next.

## Outside document sites we don't know yet (#4371)

Some governments keep their agendas on a site that is neither their own nor a meeting platform we know. Tuscaloosa
County, Alabama keeps them on PowerDMS. Until #4371 the survey dropped such a link and recorded the government as `none`,
so nobody could say which sites these are or how many governments use each.

The survey now saves the link as kind `meeting_documents`. It counts when the link's words or address say agenda, minutes
or packet, or when it leads to a document store (PowerDMS, Laserfiche, Google Drive, Dropbox, SharePoint and similar) from
the government's own agendas page. Policies and other papers on the same store are left out, and so are share buttons,
website-editor logins, social media and other government sites. The outside site itself is never fetched.

```bash
# read again the governments whose site answered but gave no source, saved every 200
python -m scrapers.discovery.survey_meeting_sources --types county --reread-none-before 2026-12-18 --batch 200 --apply
# which outside sites, and how many governments use each (reads the warehouse only)
python -m scrapers.discovery.document_hosts --types county --csv data/cache/data_center_survey/document_hosts.csv
```

With `--reread-none-before`, a site that fails this time keeps its earlier rows, and a run that stops can be started again
with the same date. Use `--batch` to run it in parts, not `--limit`: a site that keeps failing would stay at the front.

**A site on this list isn't cleared to read.** Check its robots.txt and terms first (`AGENTS.md`, Scraping). PowerDMS is the
first example: its robots.txt allows the public pages, but its API terms forbid undocumented APIs and permanent copies, so
its reader waits for the owner (#538).

## Agendas on the government's own website (#4379)

This is the larger gap. We read again a random sample of 290 governments recorded as `none` whose site had answered,
with the rules described after the table (dry run, 2026-12-18):

| | Sample | Site answered | Own agendas page | Agendas on an outside site |
|---|---|---|---|---|
| Counties | 80 | 80 | 36 | 4 |
| Cities and towns | 100 | 99 | 34 | 6 |
| Townships | 55 | 55 | 23 | 11 |
| School districts | 55 | 55 | 6 | 11 |

Scaled by type to the 15,508 governments in that group (1,123 counties, 7,616 cities and towns, 3,858 townships and 2,911
school districts), that is roughly 5,000 with their own agendas page and 1,900 with agendas on an outside site. The sample is
small, so these are rough. The outside sites were mostly Google Docs and Drive, ParentSquare,
website builders' file stores and TownCloud. None used PowerDMS.

The survey now saves the page itself as kind `agenda_page`, from pages it already reads. A page counts when it links agenda or
minutes files, or dated agenda pages, on the government's own site: one is enough on a page whose address says agendas or
minutes, any other page needs two. Calendar items, request forms, templates and news are left out. `link_text` is the newest dated file's, so a page that
stopped years ago shows. Reading the files is separate work.
