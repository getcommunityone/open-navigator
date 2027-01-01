---
title: Open data releases
sidebar_label: Open data releases
description: The tables we plan to publish on GitHub, Hugging Face and Kaggle, how they are built and checked, and what must be settled first.
---

# Open data releases

**The first release holds places and public bodies only, with no transcripts.** Officials and local decisions follow once
they have been checked: see [Before the other tables](#before-the-first-release). Nothing has been uploaded. Issue: [#5964](https://github.com/getcommunityone/open-navigator/issues/5964).

| | |
|---|---|
| **Tables** | Four datasets in six tables, joined on `jurisdiction_id`. The first release has two of them |
| **License** | Data CC BY 4.0; code and schemas MIT |
| **Versions** | By month, `v2026.12`. A published version never changes; a fix is `v2026.12.1` |
| **Code** | `packages/hosting/src/hosting/open_data/` |

## The tables

**Each table is a narrower copy of a gold table, built in dbt with the same keys and column names.** Gold itself isn't
changed.

[![Open data tables and the gold tables they copy](pathname:///img/erd/open_data_from_gold_entity.png)](pathname:///img/erd/open_data_from_gold_entity.png)

Every column: [open data and gold](pathname:///img/erd/open_data_from_gold_full.png) ([draw.io](/img/erd/open_data_from_gold_full.drawio)),
or [open data only](pathname:///img/erd/marts_open_data_full.png) ([draw.io](/img/erd/marts_open_data_full.drawio)). Every
other gold table: [Marts ERD](../data-sources/marts-erd.md).

<details>
<summary>Redraw these with row counts</summary>

```bash
PYTHONPATH=packages/erd/src python -m erd --models dbt_project/models/marts --out web_docs/static/img/erd \
  --name open_data_from_gold --one-canvas --sources-of "Open data" --dsn "$DATABASE_URL" --select \
  jurisdictions governing_body body_membership data_center_decision alpr_decision health_decision \
  us_local_jurisdictions_portals us_local_governing_bodies us_local_officials_roster \
  local_action_index_flock_alpr local_action_index_data_centers local_action_index_health
SCALE=2 node packages/erd/src/erd/drawio_render.js web_docs/static/img/erd/open_data_from_gold_*.drawio
```

For `marts_open_data_*`, use `--name marts`, drop `--one-canvas` and `--sources-of`, and select only the last six tables.
"rows not measured yet" means nobody has counted that table.

</details>

| Table | One row per | Primary key | Copied from |
|---|---|---|---|
| `us_local_jurisdictions_portals` | government with a working link | `jurisdiction_id` | `jurisdictions`, `jurisdiction_county`, `jurisdiction_meeting_source` |
| `us_local_governing_bodies` | council, commission or board | `governing_body_id` | `governing_body` |
| `us_local_officials_roster` | body, current member and role | `body_membership_id` | `body_membership`, `contact_official` |
| `local_action_index_flock_alpr` | checked decision | `alpr_decision_id` | `alpr_decision` (new) |
| `local_action_index_data_centers` | checked decision | `data_center_decision_id` | `data_center_decision` |
| `local_action_index_health` | checked decision | `health_decision_id` | `health_decision` (new) |

Every table also carries `ocd_id`, `geoid`, `fips`, `state_code` and `state`, so one file can be mapped by itself. The
check fails when a copy differs from the jurisdictions table.

**Where the definitions live.** Columns, types, keys and allowed labels are in
`dbt_project/models/marts/_schema_open_data.yml`. `python -m hosting.open_data.tables --write` turns that file into
`tables.json`, which the build, the check and the card read. A test fails when the two differ.

**A decision is released only after a person checks it.** `alpr_decision`, `health_decision` and `data_center_decision`
are leads. The person opens the government's own record and adds a row to the seed
`dbt_project/seeds/decision_review.csv` with the stage, outcome, link and date. The seed is empty today, so the three
topic tables are too.

<details>
<summary>Choices we made, and why</summary>

- **One name differs from gold.** The county code is `fips` here and `county_geoid` in gold, because `fips` is the name
  people outside look for. After the first release no name changes.
- **`fips` is always the 5-digit county code.** The warehouse's `fips_code` mostly repeats the GEOID. A state row has no `fips`.
- **`verified_date` on a place is its oldest link check**, so a row never looks fresher than its stalest link. A link
  that failed its last check is left out. A website counts only when we checked that exact address: a check of another
  address says nothing about it.
- **A website is left out when it isn't the government's own main site**: a directory, encyclopedia, league, chamber of
  commerce, visitor site, job form or payment page, or the site of one office such as the police, sheriff or clerk. The
  same goes for the page the address leads to, and for one that ended on a sign-in, parked or "not found" page.
- **A government's own website address is a public fact** (owner, 2026-12-31). It goes in whoever's list we found it in,
  Wikipedia, NACo and the state leagues included. What counts is whether the address is right. We take only the address
  from those lists, never their text or other fields.
- **A government name that turns automated visits away counts as up.** A `.gov` site that answers 403 is running, and nobody
  else can hold that name. Any other address has to open and name its place.
- **A site that won't answer us is looked up on archive.org.** After `check --read-page` and `check --read-page --home-line`, run
  `python -m ingestion.jurisdiction_urls.archive_copy`. A copy from the last six months that names the place counts, and
  `verified_date` is the day of the copy.
- **A doubtful match is left out.** That is an address without the place's name that only one list gives and whose page
  doesn't name the place either, a county's site on a city or town, a town's site on the village inside it,
  a town's front page on its school district, and an address two towns of one state
  both have, unless it is plainly one's: the other town is merged with it in the Census, the address holds its full name, or it
  says `township` or `city of`.
- **A website somebody else took over is left out.** Before a release, run
  `python -m ingestion.jurisdiction_urls.check --read-page`: it opens every site that isn't on a government domain, and every site we have never checked, and
  asks the page for proof that it is the right one ([details](../data-sources/jurisdiction-url-checks.md)). A page that
  doesn't name the place, or that we couldn't read (a bot check, no answer), leaves the place out.
- **A Bureau of Indian Education school shows its real state.** The federal list files these schools under `BI`, which isn't a
  state, so we take the state in the school's own address (`public_school`). Its `geoid` is the federal number, which starts with 59 in every state.
- **What a review finds wrong goes on a list.** The seed `open_data_left_out` names each website or body that no rule can
  catch, with the reason. It only ever takes rows out. On 2026-12-31 a review of all 2,861 websites outside government
  domains found 17 to leave out, and a review of 1,509 body names found 38. On 2027-01-01 a check of the 20,015 places added
  since then (the state and the owner each page names, then a read of the unclear titles) found 18 more.
- **A government address can be empty too.** `--read-page` doesn't open `.gov`, `.mil` and state `.us` addresses. All 5,333
  in the release were opened once on 2026-12-31. 79 came out: 75 were parked, empty, hacked, one office's or only a login,
  three were another government's, and one more was parked. Open them again before each release (#5964). About 1 in 10
  refuse the connection from our network, so an address that only fails to answer stays when an earlier check got through.
- **Term dates only when the source gives the day.** Writing January 1 for a bare year would be a made-up day.
- **Two date columns for data centers.** One `effective_or_expiration_date` column couldn't say which date it held.
- **`approved` and `denied` stages are for one project's application.** Every other data center stage is about the rules.
- **No headline or summary column.** Ours are written by AI from transcripts, and they are prose. `record_number` and the
  link say which item it was.
- **No party, phone, photo or biography for officials.** A release doesn't need them.
- **Bodies with only a default name are left out**, because no record names them. So are bodies whose name was only
  guessed from video titles, because such a title can hold a resident's full name.
- **A body needs a body's name.** Vendor calendars also list meetings ("Work Session"), staff offices ("City Clerk") and
  test entries ("DO NOT USE"). The rule is the macro `is_public_body_name`, and the release check has the same one.
- **Student and youth members are left out**, because they may be minors.

</details>

## Before the first release

Places and public bodies are ready. These hold back officials and the three topic tables, or leave a column empty.

| What | Why it blocks | What to do |
|---|---|---|
| No decision has been checked | The seed `decision_review` is empty, so the topic tables are empty | Check the leads against each government's own agenda or minutes, best first, and add a row for each |
| No official can be shown | No current official has both a government page and a check date | Check the pages; don't loosen the rule |
| No meeting portal has been checked | So the agenda, platform and video columns are empty | Run the meeting source check, then rebuild |
| Outcomes and stages are free text in gold | AI wrote them | The person checking picks the allowed label; anything unclear is `not_recorded` |
| Dollar amounts are heard, not read | `meeting_decision_item.amount_usd` is the largest amount spoken near the item | Don't use it. Fill amounts only from the linked record |
| OCD IDs are partial | They come from the Open States jurisdiction ID, which many places lack | Load the [Open Civic Data list](https://github.com/opencivicdata/ocd-division-ids) and join on its Census GEOIDs |
| Officials without a government page or a check date | They are left out, and most come from a feed with neither | Check more pages; don't loosen the rule |

### What we may license as CC BY 4.0

We can only license what is ours to share. A row built from another project's list keeps that project's terms.

| Source | License on record | In a release? |
|---|---|---|
| Census Bureau | Public domain | Yes |
| Governments' own pages, state directories | Public record | Yes, as facts and a link |
| .gov domain registry, Wikidata | CC0 | Yes |
| Federal schools directory (NCES) | Public domain | Yes |
| Open States people, CivicPatch, LocalView | CC0 | Yes, with credit |
| Siting Radar's upcoming CSV, datacentertracker.org | CC BY 4.0 | As a lead. If a row is copied, credit them in the card |
| Open Publica | Free API, no license named | Lead only, unless they agree |
| CivicSearch | Usage limits, no data license | No |
| DeFlock and OpenStreetMap cameras | ODbL (share-alike) | No. Never fill `camera_count` from them |
| State municipal leagues, U.S. Conference of Mayors, National Association of Counties (NACo) | None on record; the Conference of Mayors refuses automated reading | Only a government's own website address, which is a public fact. Nothing else from their lists |
| Wikipedia | CC BY-SA (share-alike) | Only a government's own website address, which is a public fact. None of its text |

Licenses are as recorded in [Data and Citations](../data-sources/citations.md) and each source's page. Confirm each one
again on the day of the release.

## Build and check

```bash
python -m hosting.open_data.build_release --source data --out releases/v2027.01 --version v2027.01 \
  --tables us_local_jurisdictions_portals us_local_governing_bodies
python -m hosting.open_data.validate_release releases/v2027.01
```

`--tables` names what goes in; without it, all six do. Each set of tables has its own card and notebook, so a page never
describes a table that isn't there: the two-table ones are in `templates/places/`. The check warns which tables are left out.

Export each dbt table to `data/<table>.csv` first. The build reads those files, writes the release and runs the check. A bad row stops it before anything is
written. The check exits 1 when it finds any of these:

- a transcript, caption, `raw_text` or `body_text` column, or any column that isn't in the schema
- text over 200 characters, a phone number, a street address, or an email that isn't on a government domain
- a bad or mismatched FIPS, GEOID or OCD ID
- a missing source or date, or a source on a site that only describes the record
- a repeated primary key, or a `jurisdiction_id` or `governing_body_id` that isn't in its table
- CSV and Parquet that differ, or a file the manifest doesn't list
- a website of one office, or one given to two towns of a state
- a body name that is a meeting, a staff office or a test entry

A link on a host we don't know is a warning: open it and look. The check doesn't open links itself, and it can't tell
whether a record says what the row says. A person has to check that.

:::caution Don't use the older uploader
`hosting.huggingface.datasets` has a "meetings" group that includes `meetings_transcripts.parquet`. Never use it for these
releases.
:::

## Where each part goes

**GitHub is where people fix the data, Hugging Face is where code reads it, and Kaggle is where people try it.**

<details>
<summary>GitHub: a new public repository</summary>

```text
us-local-government-actions/
├── README.md, CONTRIBUTING.md, requirements.txt    from templates/github/ (or templates/places/github/)
├── LICENSE                                         MIT, for code
├── LICENSE-DATA                                    the full CC BY 4.0 text
├── data/<table>.csv                                one file per table; the only ones people edit
├── open_data/                                      a copy of this package folder
└── .github/
    ├── PULL_REQUEST_TEMPLATE.md
    ├── ISSUE_TEMPLATE/{broken-link,action}.yml
    └── workflows/check-data.yml                    builds and checks every pull request
```

A separate repository keeps volunteers away from the app's rules and checks. Built files are attached to the GitHub
release, not committed. A fix made there has to be loaded back into the warehouse, or the next export undoes it.

</details>

<details>
<summary>Hugging Face: one dataset repository, one config per table</summary>

```text
CommunityOne/us-local-government-actions/
├── README.md                                       the card, written by the build
├── us_local_jurisdictions_portals/us_local_jurisdictions_portals-00000-of-00001.parquet
├── us_local_governing_bodies/…
├── us_local_officials_roster/…
├── local_action_index_flock_alpr/…
├── local_action_index_data_centers/…
└── local_action_index_health/…
```

One repository, not four, so the tables always share a version. A shard holds up to 250,000 rows, so expect one file per
table. The card's counts and column lists come from the release itself.

</details>

<details>
<summary>Kaggle: the CSV files and a starter notebook</summary>

`dataset-metadata.json` holds the description. The two-table notebook joins bodies to
places. The full one joins the three topics to places and officials and draws a county map that shows where we have an
action on file. Set the owner name in `dataset-metadata.json` first.

</details>

### Publishing steps

Each upload needs the owner's yes (`AGENTS.md`).

1. Build and check. Open at least 20 random source links per topic, and 20 websites, and compare each row with its page.
2. Attach the release folder to a GitHub release named for the version.
3. Upload to Hugging Face as private, look at it, then make it public:

   ```python
   from huggingface_hub import HfApi

   api, repo = HfApi(), "CommunityOne/us-local-government-actions"
   api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)
   # delete_patterns clears the last version's shards, in case this one has fewer
   api.upload_folder(repo_id=repo, repo_type="dataset", folder_path="releases/v2027.01/parquet", delete_patterns="*.parquet")
   api.upload_file(repo_id=repo, repo_type="dataset", path_or_fileobj="releases/v2027.01/huggingface/README.md", path_in_repo="README.md")
   api.create_tag(repo, tag="v2027.01", repo_type="dataset")
   ```

4. Copy the `csv` files and `dataset-metadata.json` into a new folder and run `kaggle datasets create -p <folder>`. It
   starts private. Add the notebook, run it there, then make both public.
5. If something private or wrong got out, take it down everywhere first, then publish a corrected version. A tag keeps the
   old files, so delete the tag too.
