---
title: Open data releases
sidebar_label: Open data releases
description: The tables we plan to publish on GitHub, Hugging Face and Kaggle, how they are built and checked, and what must be settled first.
---

# Open data releases

**We can publish our places, meeting portals, officials and local decisions as open tables, with no transcripts.** The
schemas, build, check and page templates are ready. The data isn't: see [Before the first release](#before-the-first-release).
Nothing has been uploaded. Issue: [#5964](https://github.com/getcommunityone/open-navigator/issues/5964).

| | |
|---|---|
| **Tables** | Four datasets in six tables, joined on `jurisdiction_id` |
| **License** | Data CC BY 4.0; code and schemas MIT |
| **Versions** | By month, `v2026.12`. A published version never changes; a fix is `v2026.12.1` |
| **Code** | `packages/hosting/src/hosting/open_data/` |

## The tables

```mermaid
erDiagram
  us_local_jurisdictions_portals ||--o{ us_local_governing_bodies : jurisdiction_id
  us_local_jurisdictions_portals ||--o{ us_local_officials_roster : jurisdiction_id
  us_local_governing_bodies ||--o{ us_local_officials_roster : body_id
  us_local_jurisdictions_portals ||--o{ local_action_index_flock_alpr : jurisdiction_id
  us_local_jurisdictions_portals ||--o{ local_action_index_data_centers : jurisdiction_id
  us_local_jurisdictions_portals ||--o{ local_action_index_health : jurisdiction_id
  us_local_governing_bodies |o--o{ local_action_index_flock_alpr : body_id
  us_local_governing_bodies |o--o{ local_action_index_data_centers : body_id
  us_local_governing_bodies |o--o{ local_action_index_health : body_id
```

Every table also carries `ocd_id`, `geoid`, `fips`, `state_code` and `state`, so one file can be mapped by itself. The
check fails when a copy differs from the jurisdictions table.

| Table | One row per | Primary key | Its own columns |
|---|---|---|---|
| `us_local_jurisdictions_portals` | government | `jurisdiction_id` | `jurisdiction_name`, `jurisdiction_type`, `website_url`, `agenda_portal_url`, `video_archive_url`, `portal_vendor`, `verified_date` |
| `us_local_governing_bodies` | council, commission or board | `body_id` | `body_name`, `governing_body_type`, `official_source_url`, `verified_date` |
| `us_local_officials_roster` | official, seat and term | `official_term_id` | `body_id`, `governing_body_type`, `official_name`, `role_title`, `district_or_seat`, `term_start`, `term_start_year`, `term_end`, `term_end_year`, `official_profile_url`, `office_email`, `as_of_date` |
| `local_action_index_flock_alpr` | action | `action_id` | shared action columns, `action_stage`, `technology_tag`, `vendor_tag`, `camera_count`, `contract_amount_usd` |
| `local_action_index_data_centers` | action | `action_id` | shared action columns, `action_stage`, `effective_date`, `expiration_date` |
| `local_action_index_health` | action | `action_id` | shared action columns, `health_topic`, `action_stage`, `amount_usd` |

Shared action columns: `body_id`, `record_number`, `outcome`, `meeting_date`, `official_source_url`, `source_type`,
`verified_date`. The types, allowed labels and meaning of each column are in `models.py`, and each release holds them as
JSON Schema.

<details>
<summary>Choices we made, and why</summary>

- **Bodies have their own table.** A council has many officials, so `body_id` repeats in the roster and can't be a key
  there.
- **Two date columns for data centers.** One `effective_or_expiration_date` column couldn't say which date it held.
- **`fips` is always the 5-digit county code.** The warehouse's `fips_code` mostly repeats the GEOID. A state row has no `fips`.
- **Year columns beside term dates.** Many sources give only a year. Writing January 1 would be a made-up day.
- **`approved` and `denied` stages are for one project's application.** Every other data center stage is about the rules.
- **No headline or summary column.** Ours are written by AI from transcripts, and they are prose. `record_number` and the
  link say which item it was.
- **No party, phone, photo or biography for officials.** A release doesn't need them.

</details>

## Before the first release

These need work or an owner decision. Until then the tables can't be filled honestly.

| What | Why it blocks | What to do |
|---|---|---|
| Decisions have no government ID | `data_center_decision` and `event_decision` hold a place name, not a `jurisdiction_id` | Use `event_meeting_jurisdiction`, and leave out rows that don't match one place |
| Decision links aren't always official | They open a video, or a page on Open Publica | Match each to the government's own agenda or minutes (`meeting_official_document`, `is_this_meeting` only), then check it |
| No flat list of camera or health decisions | Only data centers have a decision table | Add dbt models for both |
| Outcomes and stages are free text | AI wrote them | Map them to the allowed labels in dbt; anything unclear is `not_recorded` |
| Dollar amounts are heard, not read | `meeting_decision_item.amount_usd` is the largest amount spoken near the item | Don't use it. Fill amounts only from the linked record |
| No OCD ID for each place | The warehouse has no crosswalk | Load the [Open Civic Data list](https://github.com/opencivicdata/ocd-division-ids) and join on its Census GEOIDs |
| Officials' source pages | Many rows come from a feed, with no page of their own | Release only rows with a government page we checked |

### What we may license as CC BY 4.0

We can only license what is ours to share. A row built from another project's list keeps that project's terms.

| Source | License on record | In a release? |
|---|---|---|
| Census Bureau | Public domain | Yes |
| Governments' own pages | Public record | Yes, as facts and a link |
| Open States people, CivicPatch, LocalView | CC0 | Yes, with credit |
| Siting Radar's upcoming CSV, datacentertracker.org | CC BY 4.0 | As a lead. If a row is copied, credit them in the card |
| Open Publica | Free API, no license named | Lead only, unless they agree |
| CivicSearch | Usage limits, no data license | No |
| DeFlock and OpenStreetMap cameras | ODbL (share-alike) | No. Never fill `camera_count` from them |
| Texas Municipal League, U.S. Conference of Mayors | None on record; the second refuses automated reading | No |

Licenses are as recorded in [Data and Citations](../data-sources/citations.md) and each source's page. Confirm each one
again on the day of the release.

## Build and check

```bash
python -m hosting.open_data.build_release --source data --out releases/v2026.12 --version v2026.12
python -m hosting.open_data.validate_release releases/v2026.12
```

The build reads one reviewed CSV per table, writes the release and runs the check. A bad row stops it before anything is
written. The check exits 1 when it finds any of these:

- a transcript, caption, `raw_text` or `body_text` column, or any column that isn't in the schema
- text over 200 characters, a phone number, a street address, or an email that isn't on a government domain
- a bad or mismatched FIPS, GEOID or OCD ID
- a missing source or date, or a source on a site that only describes the record
- a repeated primary key, or a `jurisdiction_id` or `body_id` that isn't in its table
- CSV and Parquet that differ, or a file the manifest doesn't list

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
├── README.md, CONTRIBUTING.md, requirements.txt    from templates/github/
├── LICENSE                                         MIT, for code
├── LICENSE-DATA                                    the full CC BY 4.0 text
├── data/<table>.csv                                six files; the only ones people edit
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
<summary>Hugging Face: one dataset repository, six configs</summary>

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

`dataset-metadata.json` holds the description. The notebook joins the three topics to places and officials and draws a
county map that shows where we have an action on file. Set the owner name in `dataset-metadata.json` first.

</details>

### Publishing steps

Each upload needs the owner's yes (`AGENTS.md`).

1. Build and check. Open at least 20 random source links per topic and compare each row with its record.
2. Attach the release folder to a GitHub release named for the version.
3. Upload to Hugging Face as private, look at it, then make it public:

   ```python
   from huggingface_hub import HfApi

   api, repo = HfApi(), "CommunityOne/us-local-government-actions"
   api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)
   # delete_patterns clears the last version's shards, in case this one has fewer
   api.upload_folder(repo_id=repo, repo_type="dataset", folder_path="releases/v2026.12/parquet", delete_patterns="*.parquet")
   api.upload_file(repo_id=repo, repo_type="dataset", path_or_fileobj="releases/v2026.12/huggingface/README.md", path_in_repo="README.md")
   api.create_tag(repo, tag="v2026.12", repo_type="dataset")
   ```

4. Copy the `csv` files and `dataset-metadata.json` into a new folder and run `kaggle datasets create -p <folder>`. It
   starts private. Add the notebook, run it there, then make both public.
5. If something private or wrong got out, take it down everywhere first, then publish a corrected version. A tag keeps the
   old files, so delete the tag too.
