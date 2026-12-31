---
title: Data contracts for the public API
sidebar_label: Data contracts
---

# Data contracts for the public API

Decision record for [#270](https://github.com/getcommunityone/open-navigator/issues/270): every table the public API
serves gets a data contract, generated from dbt and checked in CI. The contracts are gathered into one data product by
[#274](https://github.com/getcommunityone/open-navigator/issues/274) (see [The data product](#the-data-product-odps)).
[#276](https://github.com/getcommunityone/open-navigator/issues/276) made their foreign keys resolve and vendored the
schemas from their release tags.

A data contract is a file that says what a table holds and what a reader can rely on: its columns and their types, its
keys, and the data-quality rules it passes. Ours follow the
[Open Data Contract Standard](https://github.com/bitol-io/open-data-contract-standard) (ODCS), so tools other than ours
can read them.

## What we chose

| Choice | Why |
|---|---|
| **ODCS v3.1.0** (`apiVersion: v3.1.0`) | An open standard from Bitol (a Linux Foundation AI & Data project, Apache-2.0) with an official JSON Schema. [Ontos](https://github.com/databrickslabs/ontos), a catalog we may use later, reads v3.1.0. Version 3.2.0 exists; moving to it is a later upgrade: vendor the schema at its release tag, update the `NOTICE`, change `API_VERSION` in `models.odcs`, regenerate. |
| **Generated from dbt, never written by hand** | dbt's `schema.yml` files stay the one place a table's structure is declared. A contract can't drift from its model, because CI regenerates it and compares. |
| **One file per table, in `dbt_project/contracts/`** | Beside the dbt project the contracts come from, so a `schema.yml` change and its contract land in the same diff. dbt reads only its own paths (`models/`, `macros/` and so on), so the folder doesn't affect dbt. |
| **The official schemas vendored from their release tags** | `dbt_project/contracts/_schema/odcs-json-schema-v3.1.0.json` is the copy at Bitol's `v3.1.0` tag, unchanged, so validation works offline in CI. It is byte for byte the copy Ontos bundles. The copy on Bitol's `main` branch differs from it in five places, the `id` and reference patterns among them, and can change again under the same file name. The `NOTICE` gives each file's release-tag URL, licence and SHA-256, and a test fails when a file's SHA-256 isn't the one stated or its source isn't the release tag in its name. |
| **Code in `packages/datamodels`** | `models.odcs` in the `communityone-datamodels` package, run with `python -m models.odcs`: new Python goes in `packages/`, never `scripts/`. |
| **ODPS v1.0.0 for the data product** (`apiVersion: v1.0.0`) | The Open Data Product Standard is Bitol's companion to ODCS (Apache-2.0). Ontos bundles the ODPS v1.0.0 JSON Schema, the copy at Bitol's `v1.0.0` tag, so we use v1.0.0, not v1.1.0. That copy is vendored beside the ODCS one, with the same `NOTICE` details. |
| **Fully qualified references for foreign keys** | ODCS v3.1.0's [references page](https://github.com/bitol-io/open-data-contract-standard/blob/v3.1.0/docs/references.md) leaves out the file part only for a reference within the same contract, and recommends fully qualified references across contracts. Each of our contracts holds one table, so the shorthand `<model>.<column>` would name a table that isn't in the file. A foreign key whose parent has no contract holding the column is left out, because there is nothing to point at (see [Foreign keys left out](#foreign-keys-left-out)). |

## Which tables

The public API reads only what `publish_public_serving` (`dbt_project/macros/publish_public_serving.sql`) puts in
`public`. A served relation gets a contract when its `schema.yml` enforces a dbt contract (`contract: enforced: true`)
and gives every column a type. When this was written, 45 of the 55 served relations did; their contracts are in
`dbt_project/contracts/`.

### Served without a contract

[#271](https://github.com/getcommunityone/open-navigator/issues/271) typed and enforced contracts for the eight
served dbt models that were missing them (`event_meeting`, `event_decision`, `event_financial_item`, `event_bill`,
`event_topic`, `event_place_geocoded`, `jurisdiction_state_aggregate`, `jurisdiction_mapping_analysis`). A test fails
when a served relation has no contract and isn't listed here.

**2026-11-19 choice (#271):** `meeting_document` and `civic_jurisdiction` stayed on the `served` list (Neon and the API
still need them) while they were not dbt models. [#619](https://github.com/getcommunityone/open-navigator/issues/619)
wraps both as contracted dbt models. The Python loader writes `bronze.bronze_meeting_document`; a dbt pre-hook copies
existing gold rows into bronze (and fills any gold rows bronze lacks) so the served grain does not change.

| Relation | Why it has no contract |
|---|---|
| `grants_workforce_keyword` | a dbt seed (one row per keyword, primary key `keyword`), not a model; the `/api/funding/grants` workforce match reads it (#2835) |
| `event_document_lexicon` | no enforced contract on the model yet; one row per word in our transcripts (primary key `word`), read by search to correct a misspelled query (#4179) |

### Foreign keys left out

A foreign key points at a column in its parent's contract. These are left out because the target is a source, an
unserved model, or a seed without a served contract. `python -m models.odcs --write` lists them, and a test fails when
one is left out but isn't listed here.

| Column | Points at | Comes back when |
|---|---|---|
| `event_meeting.legacy_event_id` | `source('civic_core', 'civic_event').legacy_id` | `civic_event` is served with a contract, or the FK is dropped |
| `event_decision.c1_event_id` | `source('civic_core', 'civic_event').id` | the same |
| `event_financial_item.c1_event_id` | `source('civic_core', 'civic_event').id` | the same |
| `event_bill.c1_event_id` | `source('civic_core', 'civic_event').id` | the same |
| `event_topic.c1_event_id` | `source('civic_core', 'civic_event').id` | the same |
| `event_decision_place.place_id` | `event_place.place_id` | `event_place` (unserved) is published with a contract |
| `canonical_argument.frame_id` | `policy_frame.frame_id` | seed `policy_frame` is published with a contract |
| `topic_question_reason.family_slug` | `reason_family.family_slug` | seed `reason_family` is published with a contract (#3566) |
| `topic_question_reason.policy_frame_id` | `policy_frame.frame_id` | seed `policy_frame` is published with a contract (#3595) |
| `policy_question.topic_code` | `cap_topic.code` | seed `cap_topic` is published with a contract |
| `topic_money_and_talk.canonical_theme` | `policy_theme_cofog.primary_theme` | seed `policy_theme_cofog` is published with a contract |
| `data_center_public_comment.public_comment_id` | `public_comment.public_comment_id` | `public_comment` (unserved) is published with a contract |
| `data_center_hearing_verified.data_center_hearing_id` | `data_center_hearing.data_center_hearing_id` | never on purpose: `data_center_hearing` holds unverified research leads and stays in gold (#955) |
| `data_center_comment.county_fips` | `county_political_context.county_fips` | `county_political_context` (unserved) is published with a contract; no page shows it yet (#1260) |
| `meeting_passage_speaker.meeting_speaker_intro_id` | `meeting_speaker_intro.meeting_speaker_intro_id` | never on purpose: `meeting_speaker_intro` keeps every introduction, including suppressed ones, and stays in gold; the served row already carries the display form (#1231) |
| `topic_upcoming.platform_meeting_id` | `platform_meeting.platform_meeting_id` | `platform_meeting` (unserved) is published with a contract (#1302) |
| `place_platform_meeting.platform_meeting_id` | `platform_meeting.platform_meeting_id` | `platform_meeting` (unserved) is published with a contract (#1302) |
| `topic_upcoming.data_center_hearing_id` | `data_center_hearing.data_center_hearing_id` | never on purpose: as above, only verified hearings reach `topic_upcoming` and `data_center_hearing` stays in gold (#1302) |
| `upcoming_meeting.platform_meeting_id` | `platform_meeting.platform_meeting_id` | `platform_meeting` (unserved) is published with a contract (#4571) |
| `meeting_body.platform_meeting_id` | `platform_meeting.platform_meeting_id` | `platform_meeting` (unserved) is published with a contract (#1445) |
| `body_membership.legislator_person_uid` | `legislator.person_uid` | `legislator` (unserved) is published with a contract (#1445) |
| `legislative_district_member.legislator_person_uid` | `legislator.person_uid` | `legislator` (unserved) is published with a contract (#1445); the member table names each seat holder (#4404) |
| `news_story.news_item_id` | `news_item.news_item_id` | `news_item` (gold only until its own serving step) is published with a contract (#1834) |
| `place_local_news.news_item_id` | `news_item.news_item_id` | `news_item` (gold only until its own serving step) is published with a contract (#1834) |
| `news_story.topic_slug` | `curated_topics.query_id` | never on purpose: `curated_topics` is a seed, kept in gold (#1834) |
| `news_story.paste_story_id` | `stg_news_paste_story.paste_story_id` | never on purpose: `stg_news_paste_story` is a staging view of pasted Google News stories, which Postgres can't reference; checked by a dbt relationships test instead (#3199) |
| `organization_meeting_mention.event_person_id` | `event_person.event_person_id` | never as a constraint: `event_person` is partitioned and keyed with `extracted_at`, so Postgres can't reference `event_person_id` alone; checked by a dbt relationships test instead (#1063) |
| `meeting_headline.video_id` | `event_youtube_with_jurisdiction.video_id` | `event_youtube_with_jurisdiction` is a view, which Postgres can't reference; checked by a dbt relationships test instead (#1846) |
| `entertainment_location.venue_id` | `public_venue.venue_id` | `public_venue` is built in gold but not published to `public`; enforced in gold and checked by a dbt relationships test (#4135) |
| `meeting_openpublica.government_id` | `openpublica_jurisdiction_crosswalk.government_id` | never on purpose: the crosswalk is matching machinery and stays in gold; the served row already carries `jurisdiction_id` (#2190) |
| `local_action_index_flock_alpr.alpr_decision_id` | `alpr_decision.alpr_decision_id` | never on purpose: `alpr_decision` holds leads nobody has checked, so it stays in gold; the release row carries the government's own link (#5968) |
| `local_action_index_health.health_decision_id` | `health_decision.health_decision_id` | never on purpose: `health_decision` holds leads nobody has checked, so it stays in gold; the release row carries the government's own link (#5968) |

## What a contract holds

The ids, status and names here are those of the public API's contracts. The six open data contracts differ, as
[The open data product](#the-open-data-product-5968) says.

- **The table:** `id` `open-navigator-public-<model>`, `version` `1.0.0`, `status` `active`, `dataProduct`
  `open-navigator-public-api`, and one schema object with `physicalName` `public.<model>`, the model's description, and
  its grain (its "one row per" sentence) as `dataGranularityDescription`.
- **Columns:** each column's Postgres type as dbt declares it (`physicalType`) and its ODCS type (`logicalType`:
  `string`, `integer`, `number`, `boolean`, `date`, `timestamp`, `time`, `object` for `json` and `jsonb`, `array` for
  types such as `text[]`).
- **Ids:** the schema object's `id` is the model's name, and each property's `id` is its column's name. References
  point at these ids.
- **Keys:** the primary key (`primaryKey`, with `primaryKeyPosition` for a composite key). Foreign keys from dbt
  constraints and `relationships` tests become `relationships`. Each `to` is a fully qualified reference into the
  parent's contract, relative to the contract file, such as
  `to: jurisdictions.odcs.yaml#/schema/jurisdictions/properties/jurisdiction_id`. Within the same contract the file
  part is left out: `tag`'s `parent_tag_id` has `to: schema/tag/properties/tag_id`. A composite key is a schema-level
  relationship with lists for `from` and `to`. A target that only a warn-level test asserts carries
  `dbtTestSeverity: warn` in the relationship's `customProperties`, because nothing guarantees it. A foreign key whose
  parent has no contract holding the column is left out ([Foreign keys left out](#foreign-keys-left-out)).
- **Guarantees:** `required` and `unique` appear only when something enforces them. That is either a Postgres
  constraint or a dbt test that fails the build on every row. Every primary-key column is `required`, but only a
  one-column key makes its column `unique`: in a composite key, only the combination is unique. A test with
  `severity: warn` or a `where:` filter reports problems but guarantees nothing.
- **Quality rules**, each with its dbt test's severity: `error`, or `warning` for `severity: warn`.
  - `not_null`, `unique` and `accepted_values` become ODCS library rules (`nullValues`, `duplicateValues`, and
    `invalidValues` with the accepted values), each with `mustBe: 0`.
  - Range tests (`dbt_utils.accepted_range`, `dbt_expectations.expect_column_values_to_be_between`), filtered tests and
    Postgres CHECK constraints become text rules.
- **Redaction:** columns that `publish_public_serving` redacts in `public` (the officials' `email` and `phone`, published
  as `null::text`) are marked `redactedInPublic: true` and carry no quality rules. Columns its projection leaves out
  don't appear.

A contract never holds rows, example values, row counts, server or host names, credentials or personal data. The ODCS
sections for servers, service levels, teams and pricing are left out on purpose: they describe hosting and people, not
structure.

### Which build the contracts describe

`publish_public_serving` has two modes. The contracts describe the default, view mode, where each relation is a view over
`gold`. That is also what `sync_public_to_neon` copies to the hosted database, for the relations on its allow-list.
With the `public_serving_launch_scope` var on, rows may be limited to the launch jurisdictions; the columns stay the
same.

The macro's materialize mode (`--vars '{public_serving_mode: materialize}'`) builds standalone tables, slimmed to the
Neon serving scope. Each affected contract says so in `description.limitations`:

- `event`, `grant`, `mdm_organization`, `mdm_organization_nonprofit` and `mdm_bridge_org_jurisdiction` keep their
  columns but fewer rows.
- `bills` and `event_documents` keep fewer rows, and drop or null some columns.

## The data product (ODPS)

Every contract names the data product it belongs to. Each product gets a file,
`dbt_project/contracts/products/<product>.odps.yaml`, generated from the contracts by the same command. There are two:
`open-navigator-public-api`, described here, and `open-navigator-open-data`, below.

- **The product:** `apiVersion: v1.0.0`, `kind: DataProduct`, `id` (the contracts' `dataProduct`), `name`,
  `version: 1.0.0`, `status: active`, `domain: civic`, a `description` with `purpose`, `usage` and `limitations`, and
  `tags`. The name, domain and description come from `PRODUCTS` in `models.odps`.
- **One output port per contract:** `name` (the table), `version` (the contract's version), `contractId` (exactly the
  contract's `id`), `type: table`, and `description` (the first sentence of the table's dbt description).
- **No input ports:** the tables' sources have no contracts to point at.

`--check` fails when a product file is stale, missing, extra or not valid ODPS v1.0.0, or when one of its ports names a
`contractId` that matches no contract file. `packages/datamodels/tests/test_odps.py` covers it.

### The open data product (#5968)

`products/open-navigator-open-data.odps.yaml` lists the six tables of an [open data release](open-data-release.md), one
output port each. Their contracts come from `_schema_open_data.yml`, the same file a release is built and checked from.

- `physicalName` is `gold.<table>`: the public API doesn't serve them.
- The product and its contracts say `draft` until the first release.
- `alpr_decision` and `health_decision` have no contract. They hold leads nobody has checked yet.

## What we reuse from Ontos, and what we don't

[Ontos](https://github.com/databrickslabs/ontos) is a catalog for data contracts and data products (owner, 2026-12-31:
reuse as much of it as we can, and nothing specific to Databricks).

| Part | License | Do we use it? |
|---|---|---|
| Open Data Contract Standard and its JSON Schema | Apache-2.0, from Bitol | Yes, every contract |
| Open Data Product Standard and its JSON Schema | Apache-2.0, from Bitol | Yes, both data products |
| Ontos's own code, screens and docs | [Databricks License](https://github.com/databrickslabs/ontos/blob/development/LICENSE.txt), checked 2026-12-31 | No. It allows use only with Databricks services, so never copy it here |
| Testing data against a contract, finding breaking changes, contract web pages | Not taken from Ontos | Not yet. [datacontract-cli](https://github.com/datacontract/datacontract-cli) (MIT) works from ODCS files and on Postgres. Testing data would also need connection details, which we leave out of the committed contracts |

## Regenerate and check

Regenerate after you change a served model's `schema.yml`, or the macro's `served` list or `projections`:

```bash
pip install -e packages/datamodels   # once (or set PYTHONPATH=packages/datamodels)
python -m models.odcs --write        # regenerate dbt_project/contracts/ and its products/
python -m models.odcs --check        # what CI runs
```

Commit the contracts and the product file with the change. The CI job **Backend Tests (Python)** runs `--check`. It
fails, naming each problem, when a contract is:

- stale;
- missing;
- extra (its relation is no longer served with an enforced contract);
- not valid ODCS v3.1.0.

`packages/datamodels/tests/test_odcs.py` covers the mapping. It also resolves every foreign key in the committed
contracts to a property in a committed contract file, and checks each vendored schema against the SHA-256 and release
tag in `_schema/NOTICE`.

Every contract's `version` is `1.0.0`. While the contracts live only in this repository, git history is their change
record. A version policy, such as bumping the major version on a breaking column change, comes when they are published
to a catalog.

## Later: Ontos and DQX

Both are Databricks Labs projects, which Databricks provides for exploration without formal support. CommunityOne Navigator
runs on Postgres, so neither is in use, and nothing here depends on them.

- **[Ontos](https://github.com/databrickslabs/ontos)** ("a business catalog for Unity Catalog") reads ODCS v3.1.0 and
  bundles the ODCS v3.1.0 and ODPS v1.0.0 schemas: the release-tag copies vendored here, byte for byte. The contracts
  and the product file could be imported unchanged, to catalog the public API's tables as one data product
  (`open-navigator-public-api`).
- **[DQX](https://github.com/databrickslabs/dqx)** validates the data quality of PySpark DataFrames and tables. If these
  tables were ever processed on Databricks, DQX checks could be generated from the contracts' quality rules (not-null,
  uniqueness, accepted-value and range checks), with each rule's `severity` as the check's criticality.
