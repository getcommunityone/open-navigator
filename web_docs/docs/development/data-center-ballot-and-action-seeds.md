---
title: Data center ballot measures and community actions
sidebar_label: Data center ballot and action seeds
description: Two owner-supplied datasets on local data center action, how they are seeded, cited and monitored.
---

# Data center ballot measures and community actions

Issues #2146 (ballot measures) and #2136 (community actions). Both datasets arrive as files the owner supplied and
are loaded as dbt seeds, then served as marts. Nothing here fetches a web page.

## Datasets

| Dataset | Seed | Mart (`public`) | Grain |
| --- | --- | --- | --- |
| Ballotpedia's 2026 data center ballot measures (56) plus 16 proposals that did not make the ballot | `ballot_measure_data_center_seed` | `ballot_measure_data_center` | one row per measure (`measure_key`) |
| datacentertracker.org community actions (1,486) | `data_center_community_action_seed` | `data_center_community_action` | one row per action (`action_key`, md5 of date, jurisdiction, state, objective) |
| URLs cited by each action | `data_center_community_action_source_seed` | `data_center_community_action_source` | one row per (action, URL) |

The seeds are built by `python -m ingestion.data_centers.build_action_seeds` from `data/cache/ballot_measures/` and
`data/cache/data_center_tracker/`. Seeds carry a `_seed` suffix because dbt resource names must be unique and the
marts keep the entity name.

Votes are integers and null while a measure is pending. Status is lowercase (`approved`, `defeated`, `pending`,
`did_not_qualify`). `jurisdiction_id` links to `jurisdictions` only when exactly one place matches by name in the
state (a city beats a town of the same name); otherwise it is null. Dates and years are stored as `date` and
`integer`; years become text only at the API boundary.

## Citation rule (required)

- Ballot measures: cite Ballotpedia, `https://ballotpedia.org/Data_center-related_ballot_measures,_2026`
  (`source_dataset`, `source_url` on every row).
- Community actions: cite datacentertracker.org, `https://datacentertracker.org/`, licence CC BY 4.0
  (`source_dataset`, `citation_url`, `license` on every row). The owner requires this citation everywhere the data
  appears: any page, API response or map layer that shows these rows must show it.

## Privacy

Private people named in the tracker's text (residents, organizers, plaintiffs, landowners, founders of local groups)
are shortened to "First L." by a reviewed list in the builder. Officials, candidates, company executives and staff of
organizations speaking in role stay as named. Add a name to `PRIVATE_NAMES` when a new export names a private person.

## Monitoring (planned)

A future monitor, `ingestion.data_centers.action_monitor`, will re-check the primary sources of pending items (election
office results, legislature bill pages, council minutes, local news). It will not read Ballotpedia pages, which answer
bots with a challenge, and it never bypasses one. Until it exists, `primary_source_url` is null and no URL is invented.
