---
title: Nightly build inventory
description: Every model the nightly dbt selector rebuilds, how it is materialized, the bronze sources it reads and each source's change column, generated from dbt's manifest.
---

# Nightly build inventory

Issue [#2341](https://github.com/getcommunityone/open-navigator/issues/2341), the "Measure" step: before more models
become incremental, list what the nightly rebuild selects, what each model reads, and whether each bronze source has a
change column an incremental model can filter on. The pattern the incremental models follow is in
[Incremental nightly build](./incremental-nightly-build.md).

## How it is made

The tables below are generated, not typed. `hosting.nightly_inventory` reads dbt's own `manifest.json`, walks every
model the nightly selector reaches (step 4 of [`/nightly-crawl`](./nightly-crawl.md): `+meeting_browse +event_decision
+event_meeting_document +job_claim +data_center_site +data_center_agenda_item +area_concern`, each `+` meaning the model
and everything upstream of it) and prints Markdown. It reads files only: no warehouse connection, no dbt run.

```bash
# after any dbt parse, compile or build in dbt_project
.venv/bin/python -m hosting.nightly_inventory --out /tmp/nightly-inventory.md
# after a nightly build, add each model's last build time and rows (dbt's run_results.json)
.venv/bin/python -m hosting.nightly_inventory --run-results dbt_project/target/run_results.json
```

- **Change column:** the source's freshness column (`loaded_at_field` in its `sources` YAML) when it declares one, else
  the first timestamp column its YAML lists (`ingested_at`, then `loaded_at`, `fetched_at`, `updated_at`, `scraped_at`,
  `last_seen_at`, `created_at`). **None declared** means the YAML names no such column. The loader may still set one, so
  check the warehouse table before a model reads it incrementally, and declare the column in the YAML when it exists.
- **Build time and rows** come from `run_results.json` and so need a real nightly build. With `--run-results` the models
  table gains *Last build (s)*, *Rows* and *Status* columns and lists the slowest models first: those are the next ones
  to make incremental. The snapshot below was generated in a cloud session with no warehouse, so it has none yet.
- *Sources read* lists only the sources a model reads directly; a model that reads other models shows `—`.

## What this snapshot shows (2026-12-15)

- The selector reaches **86 models**: 37 full `table` rebuilds, 36 views and 13 incremental models
  (`event_documents`, `events_text_search`, the `event_*` decision and meeting marts and the six `bronze_*_from_ai`
  extractions).
- They read **48 sources**. **30 declare no change column** in their YAML, among them every Open Publica table
  (`bronze_openpublica_meeting`, `_transcript`, `_government`), `bronze_meeting_document_text`,
  `bronze_platform_meeting_caption` and the jurisdiction lists. These are the sources to check, and to give an
  `ingested_at` where the loader sets none, before the models that read them become incremental.
- The topic links (`int_transcript_keyword_topic`, `topic_transcript_link`) are already incremental but sit outside this
  selector; the nightly builds them as their own step.

## Snapshot

86 models (37 table, 36 view, 13 incremental) read 48 sources; 30 sources declare no change column.

### Models

| Model | Materialized | Strategy | Unique key | Sources read |
|---|---|---|---|---|
| `area_concern` | table | — | — | — |
| `bronze_decisions_from_ai` | incremental | default | `source_event_id_decision_id` | `bronze.bronze_events_analysis_ai` |
| `bronze_financial_items_from_ai` | incremental | default | `source_event_id_financial_item_id` | `bronze.bronze_events_analysis_ai` |
| `bronze_meetings_from_ai` | incremental | default | `source_event_id` | `bronze.bronze_events_analysis_ai` |
| `bronze_places_from_ai` | incremental | default | `source_event_id_place_id` | `bronze.bronze_events_analysis_ai` |
| `bronze_public_participation_from_ai` | incremental | default | `source_event_id_speaker_id` | `bronze.bronze_events_analysis_ai` |
| `bronze_topics_from_ai` | incremental | default | `source_event_id_decision_id` | `bronze.bronze_events_analysis_ai` |
| `civicsearch_topic` | table | — | — | — |
| `data_center_agenda_item` | table | — | — | — |
| `data_center_site` | table | — | — | — |
| `event` | table | — | — | — |
| `event_decision` | incremental | append | `id` | `gold.civic_event` |
| `event_decision_place` | table | — | — | — |
| `event_documents` | incremental | delete+insert | `video_id` | — |
| `event_financial_item` | incremental | append | `id` | `bronze.bronze_events_analysis_ai`, `gold.civic_event` |
| `event_meeting` | incremental | append | `id` | `bronze.bronze_events_analysis_ai`, `gold.civic_event` |
| `event_meeting_document` | table | — | — | `bronze.bronze_meeting_document_text`, `bronze.bronze_suiteone_document_snapshot_20261206` |
| `event_place` | incremental | append | `id` | `bronze.bronze_events_analysis_ai`, `gold.civic_event` |
| `event_place_geocoded` | view | — | — | `bronze.place_geocode_cache` |
| `event_topic` | incremental | append | `id` | `bronze.bronze_events_analysis_ai`, `gold.civic_event` |
| `event_youtube_with_jurisdiction` | view | — | — | `bronze.bronze_event_youtube` |
| `events_text_search` | incremental | delete+insert | `video_id` | `bronze.bronze_event_youtube`, `bronze.bronze_event_youtube_transcript` |
| `int_civic__decision_place` | table | — | — | — |
| `int_civic__item_signal_norms` | table | — | — | — |
| `int_civic__item_signals` | table | — | — | — |
| `int_data_center_facility_registry__site` | table | — | — | — |
| `int_decision_topic` | table | — | — | — |
| `int_event_documents__meta` | table | — | — | — |
| `int_event_documents__source` | view | — | — | `bronze.bronze_event_youtube`, `bronze.bronze_events_localview` |
| `int_event_meeting_key` | view | — | — | `bronze.bronze_events_analysis_ai` |
| `int_event_video_keys` | view | — | — | — |
| `int_event_youtube__jurisdiction_resolved` | table | — | — | `bronze.bronze_event_youtube`, `bronze.bronze_events_channels`, `bronze.bronze_jurisdictions_counties_scraped`, `bronze.bronze_jurisdictions_municipalities_scraped` |
| `int_events_localview` | view | — | — | `bronze.bronze_event_youtube`, `bronze.bronze_events_localview` |
| `int_events_localview_enriched` | table | — | — | — |
| `int_jurisdiction_governing_body` | table | — | — | — |
| `int_jurisdiction_websites` | table | — | — | `bronze.bronze_gov_domains`, `bronze.bronze_jurisdictions_municipalities_league`, `bronze.bronze_jurisdictions_municipalities_uscm`, `bronze.bronze_jurisdictions_school_districts_nces_directory`, `bronze.bronze_tml_city`, `bronze.bronze_wikipedia_jurisdiction_website` |
| `int_jurisdictions` | table | — | — | `bronze.bronze_jurisdictions_counties`, `bronze.bronze_jurisdictions_municipalities`, `bronze.bronze_jurisdictions_openstates`, `bronze.bronze_jurisdictions_school_districts`, `bronze.bronze_jurisdictions_states`, `bronze.bronze_jurisdictions_townships` |
| `int_localview_jurisdiction_geography` | view | — | — | `bronze.bronze_events_localview`, `bronze.bronze_jurisdictions_counties`, `bronze.bronze_jurisdictions_municipalities`, `bronze.bronze_jurisdictions_place_county`, `bronze.bronze_jurisdictions_school_districts`, `bronze.bronze_jurisdictions_townships` |
| `int_meeting_topic_civicsearch` | table | — | — | — |
| `int_openpublica_meeting__spoken_date` | table | — | — | `bronze.bronze_openpublica_transcript` |
| `int_openpublica_meeting__title_date` | table | — | — | — |
| `int_openpublica_meeting__platform_date` | table | — | — | — |
| `int_policy_question_rollup` | table | — | — | — |
| `int_preferred_event_analysis` | view | — | — | `bronze.bronze_events_analysis_ai` |
| `int_state_directory_jurisdiction_url` | table | — | — | `bronze.bronze_state_directory_link` |
| `int_wikidata__jurisdictions_enriched` | table | — | — | — |
| `int_youtube__attribution_override` | table | — | — | `bronze.bronze_event_youtube` |
| `int_youtube_gated_channel` | view | — | — | `bronze.bronze_youtube_channel_classification` |
| `int_youtube_gated_video` | view | — | — | `bronze.bronze_event_youtube` |
| `item_interestingness` | table | — | — | — |
| `job_claim` | table | — | — | — |
| `jurisdiction_county_crosswalk` | table | — | — | `bronze.bronze_jurisdictions_county_fips_enriched` |
| `jurisdictions` | table | — | — | `gold.jurisdiction_acs` |
| `meeting_browse` | table | — | — | `bronze.bronze_events_analysis_ai` |
| `meeting_openpublica` | table | — | — | — |
| `meeting_question_link` | table | — | — | — |
| `meeting_topic_link` | table | — | — | — |
| `meeting_video_jurisdiction` | table | — | — | — |
| `openpublica_jurisdiction_crosswalk` | table | — | — | — |
| `policy_question` | table | — | — | — |
| `question_instance` | table | — | — | — |
| `stg_bronze_event_youtube_transcript` | view | — | — | `bronze.bronze_event_youtube`, `bronze.bronze_event_youtube_transcript` |
| `stg_bronze_events_cdp` | view | — | — | `bronze.bronze_events_cdp` |
| `stg_bronze_platform_meeting` | view | — | — | `bronze.bronze_platform_meeting` |
| `stg_bronze_platform_meeting_caption` | view | — | — | `bronze.bronze_platform_meeting_caption` |
| `stg_census__government_unit` | view | — | — | `bronze.bronze_census_government_unit` |
| `stg_census_boundary` | table | — | — | `bronze.bronze_census_boundary` |
| `stg_civicsearch__event` | view | — | — | `bronze.bronze_events_civicsearch` |
| `stg_civicsearch__snippet` | view | — | — | `bronze.bronze_events_civicsearch` |
| `stg_civicsearch__topic` | view | — | — | `bronze.bronze_events_civicsearch_topic` |
| `stg_data_center_facility_registry` | view | — | — | `bronze.bronze_data_center_facility_registry` |
| `stg_data_center_site_address` | view | — | — | `bronze.bronze_data_center_site_address` |
| `stg_epoch_data_center` | view | — | — | `bronze.bronze_epoch_data_centers` |
| `stg_epoch_data_center_timeline` | view | — | — | `bronze.bronze_epoch_data_center_timelines` |
| `stg_job_claim_ai` | view | — | — | `bronze.bronze_events_analysis_ai` |
| `stg_naco__county` | view | — | — | `bronze.bronze_jurisdictions_counties_naco` |
| `stg_openpublica__governments` | view | — | — | `bronze.bronze_openpublica_government` |
| `stg_openpublica__meetings` | view | — | — | `bronze.bronze_openpublica_meeting` |
| `stg_openpublica__transcript` | view | — | — | `bronze.bronze_openpublica_transcript` |
| `stg_platform_meeting_documents` | view | — | — | — |
| `stg_policy_question` | view | — | — | `bronze.bronze_policy_question` |
| `stg_question_instance` | view | — | — | `bronze.bronze_question_instance` |
| `stg_scraped_meeting_documents` | view | — | — | `bronze.bronze_events_meetings_counties_scraped`, `bronze.bronze_events_meetings_municipalities_scraped`, `bronze.bronze_events_meetings_school_districts_scraped` |
| `stg_suiteone_meeting_documents` | view | — | — | `bronze.bronze_events_meetings_municipalities_scraped` |
| `stg_wikidata__enrichment` | view | — | — | `bronze.bronze_jurisdiction_wikidata_enrichment` |
| `stg_wikidata__jurisdiction_counties` | view | — | — | `bronze.bronze_jurisdictions_counties` |
| `stg_wikidata__jurisdiction_municipalities` | view | — | — | `bronze.bronze_jurisdictions_municipalities` |
| `stg_wikidata__jurisdiction_school_districts` | view | — | — | `bronze.bronze_jurisdictions_school_districts` |

### Sources

| Source | Change column | From | Other timestamp columns | Models reading it |
|---|---|---|---|---:|
| `bronze.bronze_census_boundary` | `loaded_at` | declared column | — | 1 |
| `bronze.bronze_census_government_unit` | none declared | — | — | 1 |
| `bronze.bronze_data_center_facility_registry` | `last_seen_at` | freshness (`loaded_at_field`) | — | 1 |
| `bronze.bronze_data_center_site_address` | `fetched_at` | freshness (`loaded_at_field`) | — | 1 |
| `bronze.bronze_epoch_data_center_timelines` | none declared | — | — | 1 |
| `bronze.bronze_epoch_data_centers` | `loaded_at` | freshness (`loaded_at_field`) | — | 1 |
| `bronze.bronze_event_youtube` | `last_updated` | freshness (`loaded_at_field`) | `loaded_at` | 8 |
| `bronze.bronze_event_youtube_transcript` | `last_updated` | freshness (`loaded_at_field`) | `created_at` | 2 |
| `bronze.bronze_events_analysis_ai` | `updated_at` | freshness (`loaded_at_field`) | `created_at` | 14 |
| `bronze.bronze_events_cdp` | `loaded_at` | declared column | — | 1 |
| `bronze.bronze_events_channels` | `loaded_at` | declared column | `channel_external_links_fetched_at`, `last_updated` | 1 |
| `bronze.bronze_events_civicsearch` | `loaded_at` | declared column | `last_updated`, `scraped_at` | 2 |
| `bronze.bronze_events_civicsearch_topic` | `loaded_at` | declared column | `last_updated`, `scraped_at` | 1 |
| `bronze.bronze_events_localview` | `loaded_at` | declared column | — | 3 |
| `bronze.bronze_events_meetings_counties_scraped` | none declared | — | — | 1 |
| `bronze.bronze_events_meetings_municipalities_scraped` | none declared | — | — | 2 |
| `bronze.bronze_gov_domains` | none declared | — | — | 1 |
| `bronze.bronze_jurisdiction_wikidata_enrichment` | `fetched_at` | declared column | — | 1 |
| `bronze.bronze_jurisdictions_counties` | none declared | — | — | 3 |
| `bronze.bronze_jurisdictions_counties_naco` | none declared | — | — | 1 |
| `bronze.bronze_jurisdictions_counties_scraped` | none declared | — | — | 1 |
| `bronze.bronze_jurisdictions_county_fips_enriched` | none declared | — | — | 1 |
| `bronze.bronze_jurisdictions_municipalities` | none declared | — | — | 3 |
| `bronze.bronze_jurisdictions_municipalities_league` | none declared | — | — | 1 |
| `bronze.bronze_jurisdictions_municipalities_scraped` | none declared | — | — | 1 |
| `bronze.bronze_jurisdictions_municipalities_uscm` | `scraped_at` | declared column | — | 1 |
| `bronze.bronze_jurisdictions_openstates` | `loaded_at` | declared column | `updated_at`, `created_at` | 1 |
| `bronze.bronze_jurisdictions_place_county` | none declared | — | — | 1 |
| `bronze.bronze_jurisdictions_school_districts` | none declared | — | — | 3 |
| `bronze.bronze_jurisdictions_school_districts_nces_directory` | none declared | — | — | 1 |
| `bronze.bronze_jurisdictions_states` | none declared | — | — | 1 |
| `bronze.bronze_jurisdictions_townships` | none declared | — | — | 2 |
| `bronze.bronze_meeting_document_text` | none declared | — | — | 1 |
| `bronze.bronze_openpublica_government` | none declared | — | — | 1 |
| `bronze.bronze_openpublica_meeting` | none declared | — | — | 1 |
| `bronze.bronze_openpublica_transcript` | none declared | — | — | 2 |
| `bronze.bronze_platform_meeting` | `fetched_at` | freshness (`loaded_at_field`) | — | 1 |
| `bronze.bronze_platform_meeting_caption` | none declared | — | — | 1 |
| `bronze.bronze_policy_question` | none declared | — | — | 1 |
| `bronze.bronze_question_instance` | none declared | — | — | 1 |
| `bronze.bronze_state_directory_link` | `fetched_at` | declared column | — | 1 |
| `bronze.bronze_suiteone_document_snapshot_20261206` | none declared | — | — | 1 |
| `bronze.bronze_tml_city` | none declared | — | — | 1 |
| `bronze.bronze_wikipedia_jurisdiction_website` | `fetched_at` | declared column | — | 1 |
| `bronze.bronze_youtube_channel_classification` | none declared | — | — | 1 |
| `bronze.place_geocode_cache` | none declared | — | — | 1 |
| `gold.civic_event` | none declared | — | — | 5 |
| `gold.jurisdiction_acs` | none declared | — | — | 1 |
