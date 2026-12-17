---
title: Crawling meetings nationwide
description: How to crawl agendas, minutes and YouTube meeting videos for every jurisdiction, load them into the warehouse, and publish within the Neon budget.
sidebar_position: 7
---

# Crawling meetings nationwide

CommunityOne Navigator collects local meetings in two ways. Both already run for any state with jurisdiction
homepages in the warehouse, not just one city:

1. **Agenda and minutes crawl.** Visits each jurisdiction's official homepage, finds its meeting pages
   (Legistar, Granicus, CivicClerk, CivicPlus, Simbli, SuiteOne, WordPress and plain HTML), and downloads the
   agenda and minutes PDFs.
2. **YouTube meeting crawl.** Lists each jurisdiction's meeting channel, pulls captions, and analyzes new
   videos with Gemini.

The SuiteOne scraper (`scrapers.suiteone`) is a separate, single-portal tool for Tuscaloosa. It is not the
way to cover the country (see [SuiteOne is a special case](#suiteone-is-a-special-case)).

Tracked in [#391](https://github.com/getcommunityone/open-navigator/issues/391).

## What reaches production today

| Crawl | Lands in | Reaches `public` / Neon |
|---|---|---|
| Agenda and minutes crawl, all states | `data/cache/scraped_meetings/` then `bronze.bronze_events_meetings_*_scraped` | Counties and municipalities, from [#392](https://github.com/getcommunityone/open-navigator/issues/392): agendas and minutes with a real meeting day go to `event_meeting_document` (`source = 'scraped_meetings'`). School-district documents stay in bronze. Its YouTube channel links also feed the YouTube crawl |
| SuiteOne (Tuscaloosa) | `bronze.bronze_events_meetings_municipalities_scraped` (`suiteone:` rows) | Yes: `event_meeting_document` and the data center agenda items |
| YouTube crawl, all states | `bronze.bronze_event_youtube*` | Meetings, decisions and job claims: yes. Transcript text: only for the launch states (`LAUNCH_STATES`, default AL, GA, MA, WA) unless you pass `--no-launch-scope` (step 6) |

A crawled PDF is published only if all of these hold:

- It belongs to a **county or municipality**. School-district documents are crawled and loaded, but they stay
  in bronze: a district's 7-digit NCES id can equal a city's 7-digit place geoid, and the mart and the
  `/api/jurisdiction/{id}/meeting-documents` lookup both match on that geoid, so a district's agenda would show
  under a city. They need a type-aware key before they can be published.
- The crawl classified it as an **agenda or minutes**.
- The crawl found a **real meeting day** in its link text, filename or URL.
- It isn't a link into a SuiteOne portal (`*.suiteonemedia.com`). The SuiteOne scraper publishes those.

PDFs dated only by their folder year, unclassified PDFs and school-district PDFs stay in bronze. Text for search
and the data center agenda items comes from step 3b.

## Before you start

Run everything from the repo root, inside WSL on the home laptop. That's where the `.venv`, the warehouse on
`localhost:5433`, and the VPN are. A Claude Code session started in that WSL terminal can run these steps too. The
Claude desktop app's connected folders run in a separate VM that can't reach the warehouse.

```bash
cd ~/path/to/open-navigator
git status --porcelain              # must be empty before a run
pg_isready -h localhost -p 5433
.venv/bin/python -m playwright install chromium   # once; on WSL also: sudo .venv/bin/python -m playwright install-deps
```

dbt runs from the dbt project's own environment, `dbt_project/.venv_dbt` (the commands below call
`.venv_dbt/bin/dbt` from `dbt_project/`).

Optional tools the crawl uses when they are on `PATH`: `ffmpeg` (meeting audio to Opus), `libreoffice`
(Word to PDF), and `poppler-utils` (PDF page images).

Never delete `data/cache/`. The crawl resumes from the manifests stored there.

## Step 1: check the homepage list

Every crawl starts from `intermediate.int_jurisdiction_websites`, the warehouse's list of official homepages
(GSA .gov domains, USCM, state leagues, NCES, NACo, Wikidata and curated overrides). It has one row per website
source, so count distinct jurisdictions. A jurisdiction missing from it is never crawled. Refresh it and see how many
jurisdictions each state has a homepage for:

```bash
(cd dbt_project && .venv_dbt/bin/dbt build --select +int_jurisdiction_websites)
psql -h localhost -p 5433 -U postgres open_navigator -c "
  select state_code, jurisdiction_category, count(distinct jurisdiction_id)
  from intermediate.int_jurisdiction_websites
  group by 1, 2 order by 1, 2;"
```

To fix a wrong or missing homepage, add a row to the `jurisdiction_website_url_overrides` seed and run
`.venv_dbt/bin/dbt seed --select jurisdiction_website_url_overrides` from `dbt_project/`, then rebuild `int_jurisdiction_websites` as above. See
[Jurisdiction website enrichment](./jurisdiction-website-enrichment.md).

## Step 2: crawl agendas and minutes

One state, every jurisdiction type (counties, cities, school districts, townships). School-district documents
are crawled and loaded into bronze, but only county and municipality documents are published (see
[What reaches production today](#what-reaches-production-today)):

```bash
.venv/bin/python -m scripts.discovery.comprehensive_discovery_pipeline_jurisdiction \
    --batch-from-db --state AL --type all --concurrency 6 --timeout 120
```

Every state, one after another (this takes days; run it in `tmux` or over several nights):

```bash
for st in AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY \
          NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY; do
  .venv/bin/python -m scripts.discovery.comprehensive_discovery_pipeline_jurisdiction \
      --batch-from-db --state "$st" --type all --concurrency 6 --timeout 120 \
      2>&1 | tee -a "/tmp/meetings-crawl-$st.log"
done
```

Useful flags:

| Flag | Use |
|---|---|
| `--type county` / `municipality` / `school` / `all` | Limit the batch to one jurisdiction type (default `county`) |
| `--resume --max-pages 500 --max-pdfs 800` | Go deeper on one site, merging with its cached manifest |
| `--state AL --geoid 0177256 --type municipality --from-db` | Crawl a single jurisdiction |
| `--meeting-seed-urls URL,...` | Single-jurisdiction runs only: start from a known meetings page when the homepage hides it |
| `--civicclerk-tenant <slug>` | Single-jurisdiction runs only: also sync a CivicClerk portal through its OData API |

Re-crawl only failed (0 pages) or shallow sites from existing manifests:

```bash
.venv/bin/python -m scripts.discovery.comprehensive_discovery_pipeline_jurisdiction \
  --state AL --type all --from-db --retry-failed-shallow --concurrency 6 --timeout 120
```

Use `--type county` (or `municipality`) to limit one folder tree. Both legacy
`county/county_01001` and current `municipality/tuscaloosa_0177256` layouts are
recognized ([#401](https://github.com/getcommunityone/open-navigator/issues/401)).

Defaults are 80 pages and 80 PDFs per jurisdiction. The crawl writes one folder per jurisdiction, with a
`_manifest.json` plus the PDFs, under
`data/cache/scraped_meetings/{state}/{jurisdiction_type}/{jurisdiction_id}/{year}/`. It doesn't write to the
database. Set `SCRAPED_MEETINGS_ROOT` to put the files somewhere else, and use the same value in step 3.

## Step 3: load the manifests into bronze

```bash
.venv/bin/python scripts/discovery/load_scraped_meetings_manifests_to_bronze.py --state AL --dry-run
.venv/bin/python scripts/discovery/load_scraped_meetings_manifests_to_bronze.py --state AL
```

The loader writes one row per page, link or PDF, and replaces only its own rows for each jurisdiction. Since
[#393](https://github.com/getcommunityone/open-navigator/issues/393) it leaves SuiteOne rows alone, so the order
of the manifest load and the SuiteOne scrape doesn't matter.

`--apply-ddl` creates the three scraped meetings tables (migration 020). The migration drops and recreates them,
SuiteOne rows included, so the loader **refuses** when any of them already holds rows and names the tables and their
counts ([#403](https://github.com/getcommunityone/open-navigator/issues/403)). To rebuild on purpose, add
`--drop-existing`; that deletes the rows. On a populated warehouse, leave both flags off and just load.

### Step 3b: extract the PDF text

```bash
.venv/bin/python -m scrapers.meetings.doctext --state AL --dry-run --limit 20
.venv/bin/python -m scrapers.meetings.doctext --state AL
```

This extracts text for the documents step 6 publishes. It reads each PDF from the crawl cache when the file is
still there and downloads it otherwise. It skips documents that already have text, so it picks up where it
stopped. Scanned PDFs are marked `empty_needs_ocr`. The text is what makes a document searchable and what the
data center agenda items match on. It is also the biggest thing this adds to Neon, so run the Neon dry run
(step 6) after each large state.

## Step 4: add the channels the crawl found

The crawl records the YouTube channels linked from official sites. Promote them into the channel table:

```bash
(cd dbt_project && .venv_dbt/bin/dbt run --select int_jurisdictions int_jurisdiction_meetings_scrape_youtube_channels)
.venv/bin/python scripts/discovery/sync_bronze_jurisdiction_youtube_from_meetings_scrape.py --states AL --dry-run
.venv/bin/python scripts/discovery/sync_bronze_jurisdiction_youtube_from_meetings_scrape.py --states AL
```

Until [#431](https://github.com/getcommunityone/open-navigator/pull/431) merges, the national runner in step 5
doesn't pick these up. It only plans places that already have videos in `bronze.bronze_event_youtube`, so a
channel found for a place with no videos yet is never cataloged
([#402](https://github.com/getcommunityone/open-navigator/issues/402)). Once #431 merges, the runner also plans
cities and counties whose only channel is one linked from their website. That is on by default
(`HOMEPAGE_CHANNELS=1`); set `HOMEPAGE_CHANNELS=0` to plan only places that already have videos.

## Step 5: crawl YouTube for every state

`youtube_run_priority_states_last_n.sh` covers only AL, GA, IN, MA, MT, WA and WI. For the whole country, use
the national runner. It plans the jurisdictions that already have videos in `bronze.bronze_event_youtube` (and,
once #431 merges, those with a channel linked from their website; see step 4), in every state that has any, and
takes a few from each state in turn:

```bash
MAX_JURISDICTIONS=100 ./packages/scrapers/scripts/youtube_run_all_jurisdictions.sh
STATES=AL,GA,TX MAX_JURISDICTIONS=50 ./packages/scrapers/scripts/youtube_run_all_jurisdictions.sh
```

For each jurisdiction it lists the newest videos, pulls captions, then runs the Gemini analysis (`N=10` videos per
place by default). Keep the conservative defaults:

- **Cap each night with `MAX_JURISDICTIONS`.** The order rotates through states, so nightly runs of 50–100
  places spread coverage instead of finishing one state at a time.
- **Keep `DELAY=10` and no caption parallelism.** YouTube throttles by IP. When the log says "Stopping after N
  consecutive blocks", stop. Don't loop. The usual fixes are a fresh `youtube_cookies.txt` (re-export it if it's
  older than a week), the Webshare proxy (`PROXY_USER_NAME` / `PROXY_PASSWORD` in `.env`), or a VPN reachable
  from WSL at the Windows host IP (`ip route | awk '/default/ {print $3}'`). Blocked videos aren't tombstoned, so
  the next night retries them.
- **Gemini is paid.** Each new video takes two analysis calls (the report and its second part), so cost grows
  with jurisdictions × `N`. Record the
  analyzed-video count (and cost, from the `packages/llm` usage rows) in the run's issue.

## Step 6: rebuild and publish

```bash
(cd dbt_project && .venv_dbt/bin/dbt build --select +meeting_browse +event_decision +event_meeting_document+ +job_claim)
.venv/bin/python -m hosting.neon.sync_event_documents_to_neon --dry-run
.venv/bin/python -m hosting.neon.sync_event_documents_to_neon
.venv/bin/python -m hosting.neon.sync_public_to_neon --dry-run
.venv/bin/python -m hosting.neon.sync_public_to_neon
```

The trailing `+` on `event_meeting_document+` also rebuilds `data_center_agenda_item`, which reads the agenda text.
Run the real transcript sync only when its dry run keeps Neon within budget. It loads the launch states
(`LAUNCH_STATES`, default AL, GA, MA, WA). Set `LAUNCH_STATES` or pass `--no-launch-scope` to publish more,
and expect most of the size to come from here.

Production Neon is capped at 512 MB for the whole project, and the sync keeps it under 480 MB. If it exits 4,
nothing has changed. Don't raise `--max-mb`. Slim or drop the largest table in the dry-run listing instead. More
states mean more transcripts, so expect this to become the binding limit before crawl time does. See
[What production serves from Neon](../development/neon-serving-scope.md).

## SuiteOne is a special case

`scrapers.suiteone` reads one SuiteOne Media portal's full meeting index (agenda and minutes PDFs with the real
meeting date from the listing), and `scrapers.suiteone.doctext` extracts their text. It takes one portal per
command, and only Tuscaloosa is set up:

```bash
.venv/bin/python -m scrapers.suiteone.scrape --portal-url https://tuscaloosaal.suiteonemedia.com \
    --jurisdiction-id tuscaloosa_0177256 --state AL --homepage-url https://www.tuscaloosa.com
.venv/bin/python -m scrapers.suiteone.doctext --jurisdiction-id tuscaloosa_0177256 --doc-types agenda,minutes
```

The nationwide crawl in step 2 already recognizes SuiteOne portals on any site and downloads their agendas. Don't
add more cities by copying these commands. Improve the nationwide crawl instead.

**Tuscaloosa's SuiteOne portal is retired.** The city's meetings moved to CivicClerk, which
`scrapers.platforms.run --platform civicclerk` reads ([#2011](https://github.com/getcommunityone/open-navigator/issues/2011),
[#2261](https://github.com/getcommunityone/open-navigator/issues/2261)). Both commands above now stop with a plain error
and exit code `2` when a portal is gone, instead of failing every document
([#394](https://github.com/getcommunityone/open-navigator/issues/394)):

- `scrape` stops when the portal redirects off its own host (the vendor homepage then answers 403) or answers an HTTP
  error, as Tuscaloosa's does (500 on every path, checked 12 Dec 2026).
- `doctext` stops at the first SuiteOne link that redirects off the portal host, or after 5 downloads in a row from one
  host fail (an HTTP error, or a web page where a PDF should be). A PDF that won't parse doesn't count. It writes no row
  for the document that stopped it, and it keeps text already extracted for older documents.

## Suggested nightly order

1. Agenda crawl for one or two states (step 2).
2. Load those states' manifests (step 3) and extract their text (step 3b). Skip the SuiteOne scrape while Tuscaloosa's portal is retired.
3. Promote new channels (step 4).
4. YouTube national runner with `MAX_JURISDICTIONS` (step 5).
5. dbt build, Neon dry run, Neon sync (step 6).

## Where the code lives

The agenda crawl, manifest loader and channel sync are still legacy modules under `scripts/discovery/`, waiting to
be ported into `packages/` (see the [cleanup roadmap](../development/cleanup-roadmap.md)). Run them as shown.
Put new crawl features in `packages/scrapers`, not in `scripts/`.
