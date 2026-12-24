---
title: Bronze schema rebuild plan (2026-11-30)
description: Table-by-table plan to rebuild the local warehouse bronze schema after the accidental DROP SCHEMA bronze CASCADE, using on-disk sources, gold/intermediate back-fills and free network re-fetches. Billed APIs are never re-run.
---

# Bronze schema rebuild plan (2026-11-30)

Status: PLAN ONLY. Nothing here has been executed. Authored from a read-only inspection.

> **Correction 2026-12-02 (#1620):** the cold-cache trees were NOT all on Google Drive. A server-side check of the work
> account's `open-navigator-backups/data-cache-cold` found only `nccs` (complete) and an empty `tpc`. `localview` and the
> `openstates` pg_dump never uploaded and their local copies were deleted on 2026-11-27, so they are gone. `fec_data` was
> never deleted and is intact on disk. Rows below that said "restore from GDrive" are corrected. The only database dump is
> `open_navigator_20261130_postdrop` on the personal account's Drive (`2026-11-30-recovery/`), taken after the drop: it
> holds gold, intermediate, seeds and public, not bronze.
>
> **Update 2026-12-21 (#1620):** all of these have since been recovered or replaced. The table in
> [Moving cold files to Google Drive](data-size-and-storage.md#moving-cold-files-to-google-drive) says where each one is
> now. Rows below keep the state of 2026-12-02.

## What happened

About 07:05 on 2026-11-30 a test fixture ran `DROP SCHEMA bronze CASCADE` against the live local warehouse
(`localhost:5433/open_navigator`). No WAL archive or dump exists. Survivors: `gold` (282 tables), `intermediate`
(75), `seeds` (45 dbt seeds, untouched), `public` (views over gold). `staging` lost most views. Nine bronze tables
were re-created by running processes with minimal schemas: `bronze_event_youtube` (4 rows), `bronze_event_youtube_transcript` (0),
`bronze_events_channels` (0), `youtube_batch_job_runs`, and 5 `bronze_data_center_*` tables.

Scope: the 127 `schema: bronze` dbt sources (manifest) plus `youtube_batch_job_runs` = 128 objects.
The 18 dbt-built models that also live in schema `bronze` (`bronze_*_from_ai` x 12, `bronze_ballot_measures_nist`,
plus the passthrough models `bronze_bls_cpi`, `bronze_bls_qcew_industry`, `bronze_census_finance_variables`,
`bronze_jurisdiction_tpc`, `bronze_event_youtube`) are rebuilt by dbt after their sources are back (step 9).

## Safety rules (read before running anything)

1. **DSN guard.** `.env` has `NEON_DATABASE_URL_DEV=localhost` (good) but `NEON_DATABASE_URL` points at a remote Neon host and
   `NEON_DATABASE_URL_PROD` aliases it. Several loaders (`openstates.*`, `core_lib.db.resolve_target_database_url`) fall through a
   priority list. Run every loader as
   `env -u NEON_DATABASE_URL -u NEON_DATABASE_URL_PROD -u DATABASE_URL <cmd>` and confirm the host in the first log line is localhost.
2. **No `dbt run` / `dbt build` until step 9.** 174 gold marts are `materialized: table` (full refresh); a run over empty bronze
   replaces surviving gold data with empty tables. The 4 passthrough models `bronze_event_youtube`, `bronze_bls_cpi`,
   `bronze_jurisdiction_tpc`, `bronze_census_finance_variables` are `table` models that `CREATE TABLE AS` over their own source: never `dbt run --select tag:bronze` before the loaders have filled them.
3. **Do not run test suites with `TEST_PG_DSN` set** and do not run loaders' `--truncate` on tables already restored.
4. **Billed APIs are not re-run** (Gemini, DeepSeek, OpenAI, Anthropic, priorlabs/Jev, paid GPU). Only cache replays.
   Avoid flags `--llm`, `--use-llm`, `--only analyze`, `analyze_backlog`, `screen_*`, `topic_lean`, `speaker_stance`. The backlog supervisor is disabled (do not relaunch).
5. Snapshot the 4 existing `bronze_event_youtube` rows and the 5 `bronze_data_center_*` tables to `scratch_np` before dropping/recreating
   them (they may hold real fresh rows from the last 12 hours). Then recreate with the canonical DDL
   (`ingestion/youtube/events.py` line 257 and the `hosting/scripts/neon/migrations/*` bronze DDL, e.g. 002, 005, 007, 008, 009, 014, 018, 020, 102, 107).
6. All loaders log with loguru; run long ones with `run_in_background` and per-state sharding where offered.

## Inputs on disk (checked with `ls`/`du`, nothing read wholesale)

| Path | Size | Notes |
|---|---|---|
| `data/cache/census/{gazetteer,shapefiles,tiger_funcstat,school_districts,acs,govsstatefin_variables}`, `census_relationships/` | 2.6G | all present |
| `data/cache/{gsa,irs_bmf,hud,naco,uscm,leagueofcities,nces,hifld,data.gov,epoch,osf,opportunity_atlas,bls,ballotpedia,ncls,fec_data,giving_tuesday,openaddresses,platform_meetings,data_center_survey}` | present | CSV/parquet/JSON |
| `data/cache/gemini_transcript_policy/<ST>/<type>/<jur>/<UC..>/{01_transcripts,02_analysis,04_runs}` | 21G, 135,775 files (47,702 transcripts, 19,589 analysis JSON) | the key recovery asset |
| `data/cache/scraped_meetings/` | 22G | `_manifest.json` per jurisdiction |
| `data/cache/civicsearch/{cities,schools,logs}` | 1.3G | present |
| `data/logs/llm_usage/llm_calls_*.jsonl` | 13 files | for `bronze_llm_call` |
| `data/cache/wikidata/` | 95G | `latest-all.json.bz2` is a PARTIAL download (`.aria2` file). Usable: `sparql_*.json`, `geography_qid_mapping_v1.json`, `fips_gnis_map.parquet`, `bronze_jurisdictions.json` |
| `data/cache/{localview,nccs,tpc,openstates}` | 8K each (stubs) | `nccs`: on the work Drive, `open-navigator-backups/data-cache-cold/nccs` (3 files, verified on server 2026-12-02), restore by copying back. `localview`, `openstates` (May pg_dump), `tpc`: **LOST** in the 11/27 move (#1620); see each row for the re-creation route |
| Local `openstates` database (localhost:5433) | 102 tables, 1.55M bills | survived; source for 4 loaders |
| `data/gold/jurisdictions_*.parquet` (May 2026), `data/bronze/{contacts_scraped,youtube_channels}` (MA pilot only) | small | fallbacks only |

## Group 1 - reload from disk, free (58 tables)

Effort: S under 15 min, M up to 2 h, L multi-hour. All commands run from the repo root in the main `.venv`, with the DSN guard from rule 1.

| Table | Recovery | Command | Input exists? | Billed? | Effort |
|---|---|---|---|---|---|
| bronze_jurisdictions_states | disk | `python -m ingestion.census.gazetteer` (one run lands all six below) | yes `census/gazetteer/states.csv` | no | S |
| bronze_jurisdictions_counties | disk | same run; then `python -m ingestion.census.load_tiger_funcstat` | yes | no | S |
| bronze_jurisdictions_municipalities | disk | same run | yes | no | S |
| bronze_jurisdictions_school_districts | disk | same run; then `load_tiger_funcstat` | yes | no | S |
| bronze_jurisdictions_townships | disk | same run | yes | no | S |
| bronze_jurisdictions_zcta | disk | same run | yes | no | S |
| bronze_jurisdictions_county_fips_enriched | disk | `python -m ingestion.census.enrich_jurisdictions_county_fips` (needs shapefiles + counties/municipalities/school_districts first) | yes `census/shapefiles` | no | M |
| bronze_jurisdictions_place_county | disk | `python -m ingestion.census.place_crosswalks --only place_county` (cache `census_relationships/`) | yes (may fall back to census.gov download) | no | S |
| bronze_jurisdictions_zip_county | disk | `python -m ingestion.hud.zip_county --file data/cache/hud/ZIP_COUNTY_122025.xlsx` | yes | no | S |
| bronze_gov_domains | disk | `python packages/ingestion/src/ingestion/gsa/domains.py --file data/cache/gsa/dotgov_domains_20260515.csv` | yes | no | S |
| bronze_jurisdictions_counties_naco | disk | `python -m ingestion.naco.counties` | yes `naco/naco_counties_*_20260510.json` | no | S |
| bronze_jurisdictions_officials_naco | disk | same run as above | yes | no | S |
| bronze_jurisdictions_municipalities_uscm | disk | `python -m ingestion.uscm.mayors --file data/cache/uscm/meet_the_mayors_us_20260510.json` | yes | no | S |
| bronze_jurisdictions_municipalities_league | disk | `python -m ingestion.leagueofcities.directories` | yes | no | S |
| bronze_jurisdictions_school_districts_nces_directory | disk | `python -m ingestion.nces.school_districts --datasets directory` | yes `nces/` | no | S |
| bronze_jurisdictions_school_districts_nces_membership | disk | `python -m ingestion.nces.school_districts --datasets membership` | yes | no | M |
| bronze_jurisdictions_school_districts_nces_staff | disk | `python -m ingestion.nces.school_districts --datasets staff` | yes | no | M |
| bronze_schools_nces | disk | `python -m ingestion.nces.schools` | yes | no | M |
| bronze_locations | disk | `python -m ingestion.hifld.locations` | yes `hifld/*.parquet` | no | M |
| bronze_organizations_gov | disk | `python -m ingestion.data_gov.organizations` | yes `data.gov/organizations_20260524.json` | no | S |
| bronze_ntee_codes | disk (vendored seed fallback) | `python -m ingestion.ntee.codes --no-download` | cache dir empty; vendored seed used | no | S |
| bronze_everyorg_causes | disk (vendored seed fallback) | `python -m ingestion.everyorg.causes --no-download` | cache empty; vendored seed used | no | S |
| bronze_ballot_measures_ballotpedia | disk | `python -m ingestion.ballotpedia.measures --cache-dir data/cache/ballotpedia` | yes | no | S |
| bronze_ballot_measures_powerbi | disk | `python -m ingestion.ncls.ballot_measures --file <newest data/cache/ncls/ballot_measures_*.csv>` | yes | no | S |
| bronze_bls_cpi | disk | `python -m ingestion.bls.cpi --no-fetch` | yes `bls/CUUR0000SA0__*.json` | no | S |
| bronze_bls_qcew_industry | disk | `python -m ingestion.bls.qcew --no-fetch` | yes `bls/qcew` | no | S |
| bronze_census_finance_variables | disk | `python -m ingestion.census.govsstatefin_variables --no-fetch` | yes | no | S |
| bronze_campaigns_contributions | disk | `python -m ingestion.fec.contributions` | yes 31G `fec_data/bulk-downloads` | no | L |
| bronze_organizations_990_financials | disk | `python -m ingestion.givingtuesday.load --datamart financials` | yes `giving_tuesday/*990CN120Fields.csv` | no | L |
| bronze_organizations_990_missions | disk | `... --datamart missions` | yes | no | M |
| bronze_organizations_990_officers | disk | `... --datamart officers` | yes | no | L |
| bronze_organizations_990_schedule_j | disk | `... --datamart schedule_j` | yes | no | M |
| bronze_grants_gt990_schedule_i | disk | `... --datamart schedule_i` (confirm key in `_DATAMARTS`) | yes `*ScheduleIPart2Grants.csv` | no | L |
| bronze_organizations_nonprofits_irs | disk | `python -m ingestion.irs.bmf --file data/cache/irs_bmf/all_regions_combined.parquet` | yes | no | M |
| bronze_persons_osf_ledb | disk | `python -m ingestion.osf.rds --data-dir data/cache/osf/osf/Replication` | yes | no | S |
| bronze_opportunity_atlas_cz | disk | `python -m ingestion.opportunity_atlas.load` | yes `cz_outcomes.csv` | no | S |
| bronze_epoch_data_centers | disk | `python -m ingestion.data_centers.epoch_sites --no-download` | yes `epoch/data_centers.csv` | no | S |
| bronze_epoch_data_center_timelines | disk | same run | yes | no | S |
| bronze_bills_openstates | local openstates DB | `python -m ingestion.openstates.bills` (all states; reads `openstates` DB) | yes (DB alive) | no | L |
| bronze_officials_openstates | local openstates DB | `python -m ingestion.openstates.officials` | yes | no | M |
| bronze_jurisdiction_openstates | local openstates DB | `python -m ingestion.openstates.sync_persons_to_bronze --all` (persons, 22,631) | yes | no | M |
| bronze_jurisdictions_openstates | local openstates DB | `python -m ingestion.openstates.map_openstates_jurisdiction_ids` (after jurisdictions + DDL migration 014) | yes | no | S |
| bronze_events_meetings_counties_scraped | disk | `python scripts/discovery/load_scraped_meetings_manifests_to_bronze.py --apply-ddl` (all states; one run lands the three) | yes `scraped_meetings/**/_manifest.json` | no | M |
| bronze_events_meetings_municipalities_scraped | disk | same run | yes | no | M |
| bronze_events_meetings_school_districts_scraped | disk | same run | yes (`school/`) | no | M |
| bronze_meeting_document_text | disk (local PDF/HTML text extraction; OCR is local tesseract, not billed) | `python -m scrapers.meetings.doctext --state <ST>` per state; `scrapers.suiteone.doctext` for SuiteOne | yes | no | L |
| bronze_events_analysis_ai | **analysis cache replay, no Gemini** | `python -m llm.enrichment.load_analysis_cache_to_bronze` (needs `bronze_event_youtube` restored first for event_id) | yes 19,589 `02_analysis` JSON + `04_runs` meta | no (reads cache) | M |
| bronze_events_civicsearch | disk | `python -m ingestion.civicsearch.events` then `python -m scrapers.youtube.enrich_civicsearch_jurisdictions` | yes `civicsearch/cities` | no | M |
| bronze_events_civicsearch_schools | disk | `python -m ingestion.civicsearch.events --schools` (check flag) | yes `civicsearch/schools` | no | M |
| bronze_events_civicsearch_topic | disk | `python -m ingestion.civicsearch.topics` and `... --schools` | yes | no | M |
| bronze_jurisdiction_document | repo registry | `python -m ingestion.jurisdiction_documents.bronze` | yes (registry.py) | no | S |
| bronze_jurisdiction_wikidata_enrichment | disk cache | `python -m ingestion.wikidata.enrichment --cache-dir data/cache/wikidata` | partial: sparql JSON caches yes; 95G dump incomplete | no | M |
| bronze_gpu_run | disk logs | `python -m llm.usage.load_bronze` | `data/logs/llm_usage` has llm_calls_* only; gpu_run_* files not seen (may load 0) | no | S |
| bronze_llm_call | disk logs | same run | yes 13 files (2026-11-17 on) | no | S |
| bronze_meeting_comment_segment | local rule-based over transcripts | `python -m ingestion.meetings.comment_segments` (after transcripts) | depends on bronze_event_youtube_transcript | no | M |
| bronze_meeting_speaker_intro | local rule-based | `python -m ingestion.youtube.speaker_intros` | depends on transcripts | no | M |
| bronze_meeting_official_mention | local rule-based | `python -m ingestion.youtube.official_mentions` | depends on transcripts + roster | no | M |
| bronze_youtube_channel_classification | rules (default; do NOT pass `--llm`) | `python packages/scrapers/src/scrapers/youtube/classify_channel_purpose.py` | depends on bronze_event_youtube | no | S |

Note: `bronze_jurisdictions_*_wikidata` (4) and `bronze_jurisdiction_wikidata_enrichment` read a `jurisdictions_wikidata` table that is not in the warehouse; see Group 3.

## Group 2 - back-fill from gold / intermediate (29 tables)

These have no complete on-disk source (or a partial one), but a surviving gold/intermediate table holds the same rows. Back-fill
is a one-time `INSERT INTO bronze.<t> SELECT ... FROM gold.<x>` run in `scratch_np`-style review first, with column names taken from
the matching `stg_*` model (`dbt_project/models/staging`). Each needs a column-mapping check against the `stg_` SQL before running (M effort
unless noted). Lossy back-fills are flagged.

| Table | Recovery | Source of truth that survived | Command | Input exists? | Billed? | Effort |
|---|---|---|---|---|---|---|
| bronze_event_youtube_transcript | SELECT copy + disk | `gold.event_documents` (138,558: video_id, content, segments, event_id) plus 47,702 `01_transcripts/*.json` | SELECT copy, then `python -m scrapers.youtube.recover_misplaced_transcripts --apply` (reuses `upsert_bronze_transcript`) for any not in gold | yes | no | M-L |
| bronze_event_youtube | SELECT copy | `intermediate.int_event_youtube__jurisdiction_resolved` (12,859), `gold.civic_event`/`gold.event` (video_id), `gold.event_documents`, `04_runs/*.meta.json` | SELECT copy; must precede `load_analysis_cache_to_bronze`. Lossy: ingest-state columns (`transcript_*`, `policy_*_error`) reset | yes | no | M |
| bronze_events_channels | SELECT copy | `gold.events_channels_search` (1,549), `intermediate.int_events_channels_registry` (1,552), `int_youtube_channel_metadata` (1,214) | SELECT copy (drop 0-row recreated table first, keep canonical DDL migration 002) | yes | no | S |
| bronze_events_localview | SELECT copy | `gold.localview_events` (153,235) and `intermediate.int_events_localview_enriched` (153,235) | SELECT copy (only route today); full fidelity needs LocalView re-downloaded from its public source (Harvard Dataverse, not yet checked) into `data/cache/localview`, then `python -m ingestion.localview.events` + `ingestion.localview.channel_map` | gold yes; disk LOST (#1620) | no | M |
| bronze_platform_meeting | SELECT copy + replay | `gold.platform_meeting` (3,838); JSON snapshots `data/cache/platform_meetings/*.json` | SELECT copy; refresh via Group 3 platform run | yes | no | S |
| bronze_platform_meeting_caption | SELECT copy | `gold.event_documents` rows with platform captions | SELECT copy (column check) | partial | no | M |
| bronze_policy_decisions | SELECT copy | `gold.event_policy_decision` (13,656) | SELECT copy (`persist_policy_analysis_bronze` is not standalone) | yes | no | M |
| bronze_bills | SELECT copy | `gold.event_policy_bill` (10,282) | SELECT copy | yes | no | M |
| bronze_policy_question | SELECT copy | `gold.policy_question` (94) + seeds `curated_policy_questions` | SELECT copy (or `python -m llm.policy_questions.cluster_questions` without `--use-llm`, local embeddings) | yes | no | S |
| bronze_question_instance | SELECT copy | `gold.question_instance` (7,517) | SELECT copy | yes | no | S |
| bronze_question_relation | SELECT copy | `gold.policy_question_relation` (31) | SELECT copy | yes | no | S |
| bronze_canonical_argument | SELECT copy | `gold.canonical_argument` (132) | SELECT copy | yes | no | S |
| bronze_instance_argument | SELECT copy | `gold.instance_argument` (675) | SELECT copy | yes | no | S |
| bronze_hud_cdbg_activity | SELECT copy | `gold.cdbg_activity` (400,690) | SELECT copy; alternative `python -m ingestion.hud.load_cdbg` (network, free) | yes | no | M |
| bronze_usaspending_award | SELECT copy | `gold.federal_award` (154,347) | SELECT copy; alternative `python -m ingestion.usaspending.load_awards --fy-start 2019 --fy-end 2026` (network, hours) | yes | no | M |
| bronze_opioid_settlement_spending | SELECT copy | `gold.opioid_settlement_spending` (221) | SELECT copy; alt `python -m ingestion.opioid_settlement.michigan` | yes | no | S |
| bronze_officials_scraped | SELECT copy | `gold.contact_official` (34,322), `gold.person_government` | SELECT copy; alt `python -m ingestion.municipal.load_council_officials --city <c> --live` per city (network) | yes | no | M |
| bronze_persons_scraped | SELECT copy | `gold.mdm_person_source_link` (12,937), `intermediate.int_persons__unioned`; `data/bronze/jurisdiction_pilot_progress/*.jsonl` | SELECT copy (lossy) | partial | no | M |
| bronze_elections_scraped | SELECT copy | `gold.civic_election` (2,512), `civic_electionsource` | SELECT copy; alt `ingestion.openstates.sync_elections_to_c1 --all` | yes | no | S |
| place_geocode_cache | SELECT copy | `gold.event_place`, `gold.decision_place_label` (lat/lon) | SELECT copy; alt `python -m ingestion.geocode.backfill_places --source census` (network, free) | yes | no | M |
| entity_person_clusters | SELECT copy | `intermediate.int_persons__clustered` (14.1M) | needed only when re-running `mdm.linker`; do not rebuild `mdm_person` | partial | no | M |
| entity_person_predictions | SELECT copy | `gold.pending_mdm_person` (127,295) | same caveat | partial | no | M |
| bronze_addresses | SELECT copy | `gold.mdm_address` (376,337), `int_addresses__unioned` (442,579) | SELECT copy (lossy; source `openaddresses`/parcels AL only) | partial | no | M |
| bronze_jurisdictions_states_scraped | DDL + SELECT copy | `intermediate.int_jurisdictions_scraped_discoveries` (46,442) | apply `scripts/discovery/sql/bronze_jurisdictions_scraped.sql`, then SELECT copy (lossy); fresh discovery is network (Group 3 method) | yes | no | M |
| bronze_jurisdictions_counties_scraped | same | same | same | yes | no | M |
| bronze_jurisdictions_municipalities_scraped | same | same | same | yes | no | M |
| bronze_jurisdictions_school_districts_scraped | same | same | same | yes | no | M |
| bronze_organizations_nonprofits_nccs | partial SELECT or GDrive | `intermediate.int_nccs__current_orgs` (3.44M), `gold.mdm_organization_nonprofit` (3.6M) | prefer restoring `data-cache-cold/nccs` from the work Drive (on server) then `python packages/ingestion/src/ingestion/nccs/bulk.py --base-dir <dir>`; else lossy SELECT copy | GDrive | no | L |
| bronze_organization_event | SELECT copy | `gold.organization_event` (157) | SELECT copy (alt Group 3 `org_events` scrape) | yes | no | S |

## Group 3 - needs a free network re-fetch (26 tables)

No complete disk copy and gold holds no usable copy (or only derived rows). Needs network (no VPN identified as required; some sites
may need the usual egress; YouTube transcripts must use direct egress with cookies, not Webshare, per project notes).
Honor robots.txt, identify as `open-navigator`, back off on 403/429.

| Table | Command | Input exists? | Billed? | Effort |
|---|---|---|---|---|
| bronze_acs_property_tax | `python -m ingestion.census.property_tax` (Census ACS API; `acs/` parquets are other tables) | no cache | no (free key optional) | M |
| bronze_aspep_employment | `python -m ingestion.census.load_aspep --years 2019 2021 2023 2024` (downloads zips to `census/aspep/`, dir absent) | no | no | M |
| bronze_aspep_unit | same run | no | no | M |
| bronze_jurisdictions_postal_codes | `python -m ingestion.census.postal_codes` (one census.gov zip; or derive from `census/gazetteer/zcta.csv`) | cache partial | no | S |
| bronze_grants_gov_opportunity | `python -m ingestion.grants_gov.bronze` (back-fill source: `gold.grant_opportunity` 1,905 is an incremental mart and survives) | no | no | S |
| bronze_jurisdiction_tpc | `python -m ingestion.tpc.finance --fetch` (downloads the public bundle; needs `gdown`). The Drive copy is empty (#1620) | network | no | M |
| bronze_jurisdiction_datacommons | `python -m ingestion.google_data_commons.bronze` (needs `DATA_COMMONS_API_KEY`; was EMPTY before) | no | no (free key) | S |
| bronze_jurisdictions_states_wikidata | rebuild `jurisdictions_wikidata` (`python -m scrapers.wikidata.load_jurisdictions_wikidata`, replays cached SPARQL; archived loader), then `python -m scrapers.wikidata.materialize_bronze_jurisdictions_wikidata_tables` | partial (sparql caches, qid map, fips_gnis parquet; dump incomplete) | no | L |
| bronze_jurisdictions_counties_wikidata | same; plus `hydrate_county_websites_from_wikidata` | partial | no | L |
| bronze_jurisdictions_municipalities_wikidata | same; plus `hydrate_municipality_websites_from_wikidata` | partial | no | L |
| bronze_jurisdictions_school_districts_wikidata | same | partial | no | L |
| bronze_data_center_facility_registry | `python -m ingestion.data_centers.facility_inventories --source registry` (gold fallback: `gold.data_center_site` 2,379) | no (table recreated empty) | no | S |
| bronze_data_center_facility_public_evidence | `... --source evidence` (gold fallback: `data_center_public_record` 253) | no | no | S |
| bronze_data_center_state_count_greencalculus | `... --source greencalculus` | no | no | S |
| bronze_data_center_hearing_source | `python -m ingestion.data_centers.fetch_hearing_sources --all` (gold: `data_center_hearing` 169) | seeds `data_center_hearing_lead` | no | S |
| bronze_data_center_hearing_tracker_lead | `python -m ingestion.data_centers.load_hearing_tracker_leads` (gold: int hearing_lead 182) | no | no | S |
| bronze_data_center_news_item | `python -m ingestion.data_centers.community_events --source rss` (keyed NewsAPI/Guardian/Brave only if keys set; free tiers) | seeds `local_news_feeds` | no | M |
| bronze_data_center_event_recording_candidate | `python -m ingestion.data_centers.recording_candidates` (YouTube search quota) | no | no (free quota) | M |
| bronze_data_center_video_search_log | `python -m ingestion.data_centers.video_search` (log only; history unrecoverable, fine) | no | no | S |
| bronze_jurisdiction_meeting_source | `python -m scrapers.discovery.survey_meeting_sources --data-center-sites --apply` (CSV/JSON in `data/cache/data_center_survey/` are outputs, not a loader input) | partial | no (`--youtube-search` uses quota) | M |
| bronze_legistar_body | `python -m scrapers.platforms.legistar_people --portals-from-warehouse --apply` (needs bronze_platform_portal) | no | no | M |
| bronze_legistar_office_record | same run | no | no | M |
| bronze_legistar_people_portal | same run | no | no | M |
| bronze_platform_portal | `python -m scrapers.platforms.run --data-center --apply` (and `--legistar-client <c> --apply`) | snapshots in `platform_meetings/` | no | M |
| bronze_organization_website | `python -m ingestion.org_events.websites` family (scrape of org sites) | no | no | M |
| bronze_organizations_nonprofits_nccs_history | restore `data-cache-cold/nccs` from the work Drive (on server), then `nccs/bulk.py` | GDrive (verified) | no | L |

(`bronze_organizations_nonprofits_nccs_history` is listed here; the current-orgs table is in Group 2.)

## Group 4 - billed, unrecoverable, or empty-by-design (15 tables, list only)

| Table | Why | Partial salvage |
|---|---|---|
| bronze_transcript_screen_jev | priorlabs/Jev billed; no on-disk cache (data/cache `jev_*` files are validation samples) | `gold.meeting_policy_question_jev` (2,603), `gold.meeting_video_kind` (6,264), `gold.data_center_meeting_lean` (1,828) hold outputs; reverse-map only if needed |
| bronze_video_meta_screen_jev | billed | `gold.meeting_video_kind` |
| bronze_speaker_topic_stance_jev | billed | `gold.meeting_speaker_topic_side` (12,895) |
| bronze_transcript_topic_lean_jev | billed | `gold.topic_meeting_lean` (16,894) |
| bronze_transcript_proposition_jev | billed, unrecoverable once the v4 screener has run (#1794). Protected: never drop, never rebuild from scratch. Created empty by `llm.typesafe.proposition_store.create_table` (CREATE IF NOT EXISTS) | `gold.proposition_meeting_reading` holds outputs; reverse-map only if needed |
| bronze_events_cdp | CDP backend sunset; was structural-only | create empty table |
| bronze_ordinances | loader (CORE-1.1.2) never written; stg builds empty | create empty from `_staging.yml` columns |
| bronze_ordinance_amendments | same | create empty |
| bronze_vip_ballot_measures | placeholder, never populated | create empty |
| bronze_causes | no dbt children (AI causes flow via `bronze_causes_from_ai`) | skip or create empty |
| bronze_topics | same | skip or create empty |
| bronze_contacts | `merge_bronze_to_production` staging table, no children | skip |
| bronze_financial_items | same | skip |
| bronze_organizations_meetings | same | skip |
| bronze_jurisdictions | legacy generic table; children `int_jurisdictions_clean/linked` are not materialized | skip |
| youtube_batch_job_runs | operational history table (already recreated by the API); old history lost | none needed |

## Ordered run list

0. Preflight: rule 1 DSN guard; snapshot the 9 recreated tables to `scratch_np`; confirm `psql -c "\dn"` and that no job is running dbt or
   `load_*` against bronze (`pg_stat_activity`). Create schema/DDL for tables whose loaders do not self-create: apply bronze migrations
   (002, 005, 007, 008, 009, 014, 018, 020, 102, 107) and `scripts/discovery/sql/bronze_jurisdictions_scraped.sql`.
1. Jurisdictions spine (free, disk): `ingestion.census.gazetteer` -> `load_tiger_funcstat` -> `place_crosswalks` -> `hud.zip_county` ->
   `enrich_jurisdictions_county_fips`; then `gsa.domains`, `naco.counties`, `uscm.mayors`, `leagueofcities.directories`, `nces.*`,
   `census.postal_codes` (tiny network). Validate row counts against `gold.jurisdictions` (82,921).
2. Reference and economics (disk): ntee, everyorg, bls x2, census finance variables, opportunity atlas, epoch, hifld, data_gov, ballot measures x2, irs bmf, osf, then the large
   loads in the background: givingtuesday x5, fec contributions.
3. OpenStates (local DB): `bills`, `officials`, `sync_persons_to_bronze --all`, `map_openstates_jurisdiction_ids`. Run with DSN guard.
4. YouTube spine (back-fill): `bronze_events_channels`, `bronze_events_localview` (gold copy; disk copy lost, #1620), `bronze_event_youtube`
   (gold/intermediate copy), `bronze_event_youtube_transcript` (gold.event_documents copy, then `recover_misplaced_transcripts --apply`).
5. Cache replays (free): `load_analysis_cache_to_bronze` (needs step 4), then `bronze_policy_decisions` / `bronze_bills` copies and policy-question tables.
6. Meetings: `load_scraped_meetings_manifests_to_bronze.py`, `scrapers.meetings.doctext` per state, civicsearch (events, enrich, topics), platform meeting copies.
7. Transcript-derived rule-based tables: comment_segments, speaker_intros, official_mentions, `classify_channel_purpose` (no `--llm`).
8. Network re-fetches (Group 3), lowest priority first: data-center tables, legistar/platform portals, ACS/ASPEP, wikidata chain, TPC via `--fetch`, NCCS after restoring it from the work Drive. Then Group 2 tail (grants, cdbg, usaspending, scraped officials/persons, geocode, mdm entity tables) as needed.
9. Only now: `dbt seed` is not needed (schema `seeds` survived). Rebuild bronze dbt models and downstream with a targeted selector, e.g.
   `dbt run --select +bronze_decisions_from_ai` family, then staging views (`dbt run --select staging`), compare each gold mart row count with the
   pre-drop counts captured below, and only then run the full build. Run `dbt run-operation bootstrap_<model>` first for the partitioned `event_*` marts.
10. Verify: every `schema: bronze` source exists (`dbt source freshness`/`dbt ls --resource-type source`), row counts within tolerance of gold, no loader wrote to Neon.

## Reference counts to verify against (gold, pre-rebuild)

gold.jurisdictions 82,921; event_documents 138,558; localview_events 153,235; event_decision 8,886; event_meeting 7,091; bills 1,555,830;
mdm_person 13.78M; mdm_organization 4.15M; cdbg_activity 400,690; federal_award 154,347; contact_official 34,322; grant 6.70M.

## Top risks

1. **dbt run before restore** wipes surviving gold (174 `table` marts, 4 self-referencing bronze passthrough models).
2. **Neon prod exposure**: `NEON_DATABASE_URL` is a live remote host; loaders with fall-through DSN resolution may target it.
3. **Transcripts/analysis are the crown jewels**: only 47,702 transcript files on disk vs 138,558 in `gold.event_documents`; gold must be copied before any dbt run touches `event_documents`. Never re-run Gemini or Jev.
4. **Cold data** (#1620): only `nccs` is on Google Drive and needs a manual restore (NCCS history can't be re-created otherwise). `localview` and the `openstates` pg_dump are lost (the live `openstates` DB survives); `tpc` is re-fetched with `--fetch`.
5. **Wikidata chain**: `jurisdictions_wikidata` is gone, the 95G dump is a partial download, and its loader is archived; highest-effort item.
6. **Lossy back-fills**: scraped-discovery tables, persons_scraped, addresses, Jev tables lose raw columns; downstream gold is still correct because it was built from the originals.
7. **Recreated tables with wrong schemas** (9) can silently accept inserts with missing columns; recreate from canonical DDL.
8. Column mapping for each Group 2 copy must be checked against `stg_*` SQL; a wrong mapping would corrupt the next gold rebuild.

## Revision 2026-12-02: gold is the source of truth; no broad dbt runs

Groups 1 and 2 are restored (see `/home/developer/backups/rebuild_logs/group1_report.md` and `group2_report.md`).
Several restored bronze tables were reverse-copied from gold and are **lossy** (LocalView, USAspending, scraped persons,
addresses, NCCS, platform meetings, the scraped-jurisdiction tables, geocode cache, Splink entity tables), and
`bronze_elections_scraped` and parcel `owner_name` were deliberately not restored. Consequences:

1. **Do not run `dbt run` / `dbt build` without a selector.** Tracing the manifest DAG, **315 of 397 models** sit
   downstream of a lossy or still-empty bronze source. A broad run would replace intact gold tables with thinner ones,
   empty the election/civic marts and drop ~439k parcel-owner persons from `mdm_person`. The protected list is below.
2. **Rebuild only models whose bronze inputs are complete**, with an explicit selector, a pre/post row-count check and
   a fresh backup first.
3. **Lossy tables heal from fresh source data, not from gold.** When a source is re-fetched (Group 3, or the
   data-source refresh in #1623), that bronze table becomes complete again and only then is its gold model rebuilt.
4. Parcel `owner_name` stays unrestored (AGENTS.md privacy rules).

**2026-12-18 (#4582):** `int_transcript_keyword_topic`, `int_transcript_keyword_scan` and `topic_transcript_link` are
released from protection (owner, option 1). All three are incremental: a run adds, re-tags or merges rows for the
transcripts it scans, so it can't empty them the way a table swap can. `hosting.topic_nightly` builds them by name each
morning. The list below is kept as written.

**2026-12-23 (#2049):** `event_policy_decision` can be rebuilt by name again. A video with no date in the video catalog
now takes the date on its own transcript (`event_documents`), so a rebuild no longer loses dates: 13,346 dated decisions
became RESULT_2049. It stays on the list below because its decisions come from paid reads: compare the row count before and
after.

**2026-12-18 (#4589):** `platform_meeting` is released from protection and rebuilt every night. Its one input,
`bronze_platform_meeting`, is written by the platform readers and only grows: it held 398,272 rows against gold's 37,889
that day. The list below is kept as written.

**2026-12-16 (#237):** `ordinances`, `ordinance_amendments`, `stg_ordinances` and `stg_ordinance_amendments` were later removed from the project (`local_legislation` replaced them). The list below is kept as written.

<details>
<summary>The 316 protected models (do not rebuild until their bronze inputs are complete)</summary>

- `area_concern`
- `ballot_measures`
- `bill_sponsorship`
- `bills`
- `body_membership`
- `body_recent_speaker`
- `bronze_ballot_measures_nist`
- `bronze_bills_from_ai`
- `bronze_causes_from_ai`
- `bronze_decisions_from_ai`
- `bronze_event_youtube`
- `bronze_financial_items_from_ai`
- `bronze_jurisdiction_tpc`
- `bronze_meetings_from_ai`
- `bronze_organizations_from_ai`
- `bronze_persons_from_ai`
- `bronze_places_from_ai`
- `bronze_public_participation_from_ai`
- `bronze_topics_from_ai`
- `bronze_uncontested_items_from_ai`
- `browse_directory_summary`
- `browse_entity_place_transcript_count`
- `browse_entity_state_transcript_count`
- `browse_transcript_count`
- `business`
- `business_mention`
- `cdbg_activity`
- `cdbg_activity_summary`
- `cdbg_allocation`
- `company_grant`
- `contact_official`
- `data_center_agenda_item`
- `data_center_comment`
- `data_center_comment_place`
- `data_center_community_event`
- `data_center_community_event_recording`
- `data_center_community_event_source`
- `data_center_decision`
- `data_center_hearing`
- `data_center_hearing_verified`
- `data_center_meeting_lean`
- `data_center_meeting_mention`
- `data_center_meeting_position`
- `data_center_project`
- `data_center_project_company`
- `data_center_project_figure`
- `data_center_project_jurisdiction`
- `data_center_project_mention`
- `data_center_public_comment`
- `data_center_public_record`
- `data_center_site`
- `data_center_site_source`
- `data_center_site_timeline`
- `decision_company_mention`
- `decision_nearby_data_center_site`
- `decision_place_label`
- `decision_public_stance`
- `decision_speakers`
- `dim_candidate_contests`
- `dim_election_divisions`
- `dq_jurisdiction_mapping_summary`
- `dq_jurisdiction_mapping_summary_by_acs_income_level`
- `dq_jurisdiction_mapping_summary_by_acs_population_tier`
- `dq_jurisdiction_mapping_summary_municipality_places`
- `event`
- `event_analysis_provenance`
- `event_bill`
- `event_decision`
- `event_decision_place`
- `event_document_lexicon`
- `event_documents`
- `event_financial_item`
- `event_meeting`
- `event_meeting_document`
- `event_organization`
- `event_person`
- `event_place`
- `event_place_geocoded`
- `event_policy_bill`
- `event_policy_decision`
- `event_topic`
- `event_uncontested_item`
- `event_youtube_with_jurisdiction`
- `events_channels_search`
- `events_text_search`
- `fct_ballot_measures_civic`
- `fct_candidacies`
- `fct_elections`
- `federal_award`
- `governing_body`
- `grant`
- `grant_opportunity`
- `int_990_officers__org_linked`
- `int_addresses__clustered`
- `int_addresses__unioned`
- `int_aspep_unit__jurisdiction_match`
- `int_bills__sponsor_person_linked`
- `int_body_member__candidate`
- `int_browse_entity_transcripts`
- `int_business_mention__source`
- `int_civic__item_signal_norms`
- `int_civic__item_signals`
- `int_data_center__public_comment`
- `int_data_center_community_event__item`
- `int_data_center_community_event__recording`
- `int_data_center_facility_registry__site`
- `int_data_center_hearing_lead`
- `int_data_center_news_item__match`
- `int_data_center_project__base`
- `int_data_center_project__figure`
- `int_data_center_project__jurisdiction`
- `int_data_center_site__jurisdiction`
- `int_decision_cause`
- `int_decision_topic`
- `int_event_decision__jurisdiction`
- `int_event_youtube__jurisdiction_resolved`
- `int_events_channels_enriched`
- `int_events_channels_registry`
- `int_events_civicsearch__localview_xref`
- `int_events_localview`
- `int_events_localview_enriched`
- `int_events_union`
- `int_google_civic__election_ids`
- `int_hud_cdbg_grantee__jurisdiction_match`
- `int_jurisdiction_homepage_youtube_channels`
- `int_jurisdiction_websites`
- `int_jurisdictions__datacommons_enriched`
- `int_jurisdictions_clean`
- `int_jurisdictions_linked`
- `int_jurisdictions_scraped_discoveries`
- `int_localview_channel_geography`
- `int_localview_jurisdiction_geography`
- `int_meeting_body__matched`
- `int_meeting_cause`
- `int_meeting_comment__flags`
- `int_meeting_comment__stance_shape`
- `int_meeting_comment__turns`
- `int_meeting_speaker__heat`
- `int_meeting_speaker__stance_shape`
- `int_meeting_topic_civicsearch`
- `int_nccs__current_orgs`
- `int_nonprofits_combined`
- `int_nonprofits_unified`
- `int_nonprofits_with_county_fips`
- `int_organizations__clustered`
- `int_organizations__unioned`
- `int_persons__clustered`
- `int_persons__unioned`
- `int_persons_scraped`
- `int_policy_question_rollup`
- `int_preferred_event_analysis`
- `int_question_transcript_link__evidence`
- `int_question_transcript_link__match`
- `int_topic_organization__named_in_meeting`
- `int_topic_organization__rule_match`
- `int_transcript_keyword_cause`
- `int_transcript_keyword_scan`
- `int_transcript_keyword_topic`
- `int_trending_causes_by_jurisdiction`
- `int_trending_term__candidate`
- `int_trending_term__hot`
- `int_trending_term__jurisdiction_year`
- `int_trending_term__meeting`
- `int_trending_term__name_lexicon`
- `int_trending_term__official_name`
- `int_trending_term__sample_term`
- `int_usaspending_recipient__jurisdiction_match`
- `int_wikidata__jurisdictions_enriched`
- `int_youtube__attribution_override`
- `int_youtube__events`
- `item_flags`
- `item_interestingness`
- `job_claim`
- `jurisdiction_county_crosswalk`
- `jurisdiction_document`
- `jurisdiction_federal_funding`
- `jurisdiction_finance`
- `jurisdiction_finance_category`
- `jurisdiction_mapping_analysis`
- `jurisdiction_mapping_analysis_sources`
- `jurisdiction_property_tax_rate`
- `jurisdiction_public_payroll`
- `jurisdiction_public_payroll_latest`
- `jurisdiction_state_aggregate`
- `jurisdictions`
- `legislator`
- `llm_usage_daily`
- `mdm_address`
- `mdm_bridge_address_county`
- `mdm_bridge_address_xref`
- `mdm_bridge_event_analysis`
- `mdm_bridge_event_source`
- `mdm_bridge_org_address`
- `mdm_bridge_org_jurisdiction`
- `mdm_bridge_person_address` (retired #4190 — never rebuild; private owners must not link to home addresses)
- `mdm_bridge_person_jurisdiction`
- `mdm_bridge_person_organization`
- `mdm_organization`
- `mdm_organization_data_center`
- `mdm_organization_government`
- `mdm_organization_nonprofit`
- `mdm_organization_short_term_rental`
- `mdm_person`
- `mdm_person_source_link`
- `meeting_bill_link`
- `meeting_body`
- `meeting_browse`
- `meeting_cause_link`
- `meeting_comment`
- `meeting_passage_speaker`
- `meeting_policy_question_jev`
- `meeting_question_link`
- `meeting_speaker_intro`
- `meeting_speaker_position`
- `meeting_speaker_topic_side`
- `meeting_speaker_turn`
- `meeting_topic_link`
- `meeting_video_kind`
- `nonprofit_sector_revenue`
- `opioid_settlement_spending`
- `ordinance_amendments`
- `ordinances`
- `organization_event`
- `organization_nonprofit_compensation`
- `organizations_nonprofits`
- `pending_mdm_person`
- `person_government`
- `person_government_term`
- `platform_meeting`
- `policy_question`
- `policy_question_trend`
- `public_comment`
- `question_instance`
- `question_transcript_link`
- `recent_transcribed_meeting`
- `recorded_meeting_year`
- `rpt_bill_map_aggregate`
- `segmented_meeting`
- `serving_grant`
- `serving_mdm_bridge_org_jurisdiction`
- `serving_mdm_organization`
- `serving_mdm_organization_nonprofit`
- `short_term_rental_company_mention`
- `stg_acs_property_tax`
- `stg_aspep__employment`
- `stg_aspep__unit`
- `stg_bronze_event_youtube_transcript`
- `stg_bronze_events_cdp`
- `stg_bronze_meeting_speaker_intro`
- `stg_bronze_persons_scraped`
- `stg_bronze_platform_meeting`
- `stg_bronze_platform_meeting_caption`
- `stg_contributions__person`
- `stg_data_center_facility_registry`
- `stg_data_center_hearing_tracker_lead`
- `stg_data_center_news_item`
- `stg_data_center_public_record`
- `stg_data_center_state_count`
- `stg_data_commons__jurisdiction`
- `stg_google_civic__election_record`
- `stg_grants_gov__opportunity`
- `stg_hifld__location`
- `stg_hud_cdbg__activity`
- `stg_irs__org`
- `stg_jev__speaker_topic_stance`
- `stg_jev__transcript_screen`
- `stg_jev__transcript_topic_lean`
- `stg_jev__video_meeting_kind`
- `stg_job_claim_ai`
- `stg_jurisdiction_document`
- `stg_jurisdiction_finance`
- `stg_legistar__office_record`
- `stg_llm__call`
- `stg_llm__gpu_run`
- `stg_locations__address`
- `stg_locations__org`
- `stg_meeting_comment_segment`
- `stg_nccs__org`
- `stg_nccs__organization`
- `stg_openstates__person`
- `stg_ordinance_amendments`
- `stg_ordinances`
- `stg_org_events__website`
- `stg_orgs_ai__org`
- `stg_osf_ledb__person`
- `stg_parcels__address`
- `stg_parcels__org`
- `stg_parcels__person`
- `stg_persons_ai__person`
- `stg_places__address`
- `stg_platform_meeting__whisper_queue`
- `stg_platform_meeting_documents`
- `stg_question_instance`
- `stg_scraped__official`
- `stg_scraped_official__person`
- `stg_usaspending__award`
- `stg_wikidata__enrichment`
- `stg_youtube__event`
- `tag_organization`
- `topic_company`
- `topic_company_mention`
- `topic_heat_year`
- `topic_legislation_bill`
- `topic_meeting_lean`
- `topic_meeting_year`
- `topic_money_and_talk`
- `topic_organization`
- `topic_organization_count`
- `topic_organization_serving`
- `topic_place_meeting`
- `topic_place_ranking`
- `topic_top_concern`
- `topic_transcript_link`
- `topic_upcoming`
- `trending_term`
- `trending_term_evidence`
</details>

## Revision 2026-12-05: views lost to CASCADE, and how to put them back (#1884)

On December 4, 2026, 102 of the 119 dbt `view` models were missing from the local warehouse, while the tables built from
them were intact. Any `dbt run` that read one failed (`topic_place_meeting` failed on
`gold.event_youtube_with_jurisdiction`). The cause: when dbt replaces a view, it drops the old one with `CASCADE`, which
also drops every view built on it that isn't in the same run. Dropping or recreating a bronze table with `CASCADE` does
the same. On December 5 the same view vanished again, mid-run, while another session's run replaced it.

**Rule.** After any run that replaces views, or any bronze drop or recreate:

1. List the enabled `view` models in `dbt_project/target/manifest.json` (`config.materialized == 'view'`) as
   `schema name`, and the warehouse's views (`select table_schema||' '||table_name from information_schema.views`), then
   compare the two lists.
2. Recreate **only the missing ones**: `dbt run --select <the missing view names>`. Never select views that exist: a
   replace drops their children again.
3. Hold back `stg_jev__*` while `bronze_transcript_screen_jev` is short of the rows behind the gold Jev marts (60 rows
   on December 5). Otherwise a later normal run can rebuild `data_center_meeting_lean`, `meeting_video_kind` and
   `meeting_policy_question_jev` smaller.
4. A view that fails because its bronze source is missing waits for that source's load (Group 3). Recreating a view never
   changes data, so it needs no backup.

The December 5 run recreated 83 views. Nineteen are still missing: the 4 Jev views held back, and 15 whose sources are
missing or have changed (the list is in #1884).

**2026-12-21 (#1884):** after a missing-only recreate, 17 views were absent. Eight came back (`int_youtube__events`,
`stg_ballot_location__validation`, `stg_jurisdictions__org`, `stg_deflock__group_site`, `stg_orgs_ai__org`,
`stg_places__address`, `stg_question_instance`, `stg_persons_ai__person`). Nine still fail because a source is gone or
the source table no longer has the columns the model reads:

| View | Blocker |
|---|---|
| `stg_bronze_events_cdp` | `bronze.bronze_events_cdp` missing |
| `int_nonprofits_with_county_fips` | `bronze.bronze_jurisdictions` missing |
| `stg_data_commons__jurisdiction` | `bronze.bronze_jurisdiction_datacommons` missing |
| `stg_deflock__group` | `bronze.bronze_deflock_group` missing |
| `stg_locations__address` | source column `address` missing |
| `stg_locations__org` | source column `name` missing |
| `stg_mdm__jurisdiction` | `public.jurisdiction` missing |
| `stg_mdm__jurisdictions_wikidata` | `public.jurisdictions_wikidata` missing |
| `stg_mdm__organization_location` | `public.organization_location` missing |

`bronze.bronze_transcript_screen_jev` holds 13,035 rows (not 60), and the nine `staging.stg_jev__*` views exist. Jev
marts may be rebuilt under `guard_no_shrink`. The nine blocked views wait for their sources (step 4 above).

## Revision 2026-12-05 (b): the Jev marts refuse to shrink (#1956)

On December 5, 2026 another session ran `dbt run --select stg_jev__transcript_screen+ stg_jev__video_meeting_kind+` while
`bronze_transcript_screen_jev` held 545 rows. That rebuilt `data_center_meeting_lean` (1,813 to 14 rows),
`meeting_video_kind` (6,264 to 367) and `meeting_policy_question_jev` (2,603 to 13), and then `governing_body` and
`body_recent_speaker` from the shrunk `meeting_video_kind`. The run was stopped. The three marts were restored from Neon
prod's served copies (insert-only, `data_center_meeting_lean` without its 28 no-state rows, #1772), and the body marts were
rebuilt from the restored `meeting_video_kind`.

Those four Jev marts (and `topic_meeting_lean`) now carry the post-hook `guard_no_shrink` (`dbt_project/macros/guard_no_shrink.sql`).
It runs inside the build's transaction and raises if the new table has fewer than 80% of the rows of the table it replaces
(for tables of 50 rows or more). The raise rolls back the swap, so the old table stays. A deliberate shrink passes
`--vars '{allow_shrink: true}'`. The rule above still stands: don't select the Jev views or these marts while their bronze
input is short.

**2026-12-05 (#1925):** `meeting_video_jurisdiction` (one row per `video_id`, with `jurisdiction_id` and `state_code`, built from `event_youtube_with_jurisdiction`) is a new, small projection and is **not** on the protected list: it is safe to rebuild at any time, and nothing else is built from it. `topic_transcript_link` is left as it was, so no protected table is rebuilt for this change.

**2026-12-13 (#3472):** `meeting_video_jurisdiction` is no longer a leaf: `int_civic__decision_place` reads it, because a decision now takes its government from its meeting's video first. It is still safe to rebuild; rebuild `int_civic__item_signals+` after it so `item_interestingness.jurisdiction_id` follows.
