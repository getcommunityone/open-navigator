---
title: Codified law storage
description: How we store the codified local law we fetch (codes, sections at any depth, text versions over time, links to legislation and topics, and per-place rules), so a one-chapter fetch today and a whole code later use the same tables (#3104).
---

# Codified law storage

Issue: [#3104](https://github.com/getcommunityone/open-navigator/issues/3104). Owner decision, 2026-12-10 (D15 in the
[topic maps plan](./topic-sentiment-diarization-plan.md)).

## The question

We fetch codified local law (a town's municipal code, a county code, a zoning code) to link meetings to the laws they
change and to read rules such as how a town treats short-term rentals ([#3102](https://github.com/getcommunityone/open-navigator/issues/3102)).
For now we fetch **only the chapters a feature needs**, under AGENTS.md "Public laws". The owner asked that the
storage still support growth: more chapters, whole codes, more places, state law later, the same section changing over
time, and rules for more topics, all without a redesign.

## The decision

**A code is a tree of sections, each section has text versions, and everything else links to a section.** A partial
fetch is a partial tree, and a later fetch fills in more of the same tree. Topic-specific readings (a short-term
rental rule, later a data center zoning rule) are rows in one rule table, typed by a seed, not a new table per topic.
This follows the subtype pattern of the [legislative item model](./legislative-item-model.md): shared tables for what
every code has, and no JSON bag nothing checks.

What we enact and what we codify stay separate: `local_legislation` holds the ordinance that passed; the code tables
hold the law as it reads in the code. `law_code_section_legislation` joins them.

## Tables

### `bronze_law_code_fetch` (bronze): one row per page fetched

`fetch_id` PK, `jurisdiction_id`, `publisher`, `url`, `fetched_at timestamptz`, `http_status`, `content_sha256`,
`law_text` (the law's text only, not the publisher's annotations, editor's notes or tools), `raw_path` (the parsed
heading path). It is the audit trail for "Public laws": what was fetched, from where, when, and that it stopped at a
bot check, 403 or 429.

### `law_code`: one row per code per government

| Column | Type | Notes |
|---|---|---|
| `law_code_id` | text PK | md5(`jurisdiction_id`, `code_kind`, `publisher`) |
| `jurisdiction_id` | FK → `jurisdictions` | |
| `state_code`, `state` | text | Both, per CLAUDE.md |
| `code_kind` | text | `municipal_code`, `county_code`, `zoning_code`, `unified_development_code`; later `state_statute` |
| `title` | text | "Code of Ordinances, City of Athens" |
| `publisher` | text | `government`, `municode`, `american_legal`, `ecode360`, `code_publishing`, `open_law_library` |
| `home_url` | text | The code's front page |
| `current_through` | text | The publisher's "current through" line, as written |

### `law_code_section`: one row per node of the code's tree, at any depth

| Column | Type | Notes |
|---|---|---|
| `law_code_section_id` | text PK | md5(`law_code_id`, `path`), stable across fetches |
| `law_code_id` | FK → `law_code` | |
| `parent_section_id` | FK → `law_code_section` | Null for a top-level title |
| `unit_kind` | text | `title`, `chapter`, `article`, `division`, `section`, `subsection` |
| `number` | text | As printed: "17", "17.04", "17.04.010" |
| `path` | text | The numbers from the top, joined: "17/17.04/17.04.010" |
| `heading` | text | "Short-term rentals" |
| `ordinal` | integer | Order among siblings |
| `source_url` | text | Link back to the section |
| `first_seen_at`, `last_seen_at` | timestamptz | When fetches saw it; a section missing from a later full fetch is marked repealed, never deleted |

Any depth works, because depth is a parent link, not a column per level. A one-chapter fetch stores that chapter and
its parents; a whole-code fetch adds the rest with the same IDs.

### `law_code_section_version`: one row per distinct text of a section

`law_code_section_version_id` PK = md5(`law_code_section_id`, `text_sha256`), `law_code_section_id` FK, `text`,
`text_sha256`, `first_fetched_at`, `last_fetched_at`, `effective_on date` (when the code states it), `history_note`
(the code's own enacting history line, e.g. "Ord. 2024-17, § 2"). A re-fetch with the same text only moves
`last_fetched_at`; changed text adds a version. Nothing is overwritten, so we can show how a law changed.

### Links

- **`law_code_section_legislation`**: one row per (section, `local_legislation_id`, `relation`), with `relation` in
  `enacted_by`, `amended_by`, `repealed_by`, read from the history note and from `amends_identifier` (plan §4d). FKs to
  both. This is how an ordinance amendment in a meeting reaches the code section it changes.
- **`law_code_section_topic`**: one row per (section, `topic_slug`, `proposition_slug`), with `basis` (`keyword`,
  `heading`, `person`). FKs to `law_code_section` and `curated_topics`.

### `place_law_rule`: one row per place and topic

| Column | Type | Notes |
|---|---|---|
| `jurisdiction_id` | FK → `jurisdictions` | PK part |
| `topic_slug` | FK → `curated_topics` | PK part |
| `rule_type` | text | FK (with `topic_slug`) → seed `law_rule_type` |
| `law_code_section_id` | FK → `law_code_section` | The section the rule comes from; null only for `no_rule_found` |
| `effective_on` | date | |
| `decided_by` | text | `code_rule`, `jev`, `person` |
| `checked_at` | timestamptz | |

### `place_law_area`: one row per area inside a place

Some laws treat parts of a town differently, so one rule per place isn't enough. Tuscaloosa's zoning ordinance sets three
sets of short-term rental rules inside the city (#3102). `place_law_area` holds one row per area, with the rule and its
shape.

- **PK** `place_law_area_id`; **FK** `jurisdiction_id` → `jurisdictions`; `rule_type` comes from `law_rule_type`.
- **The rule** comes from the seed `place_law_area_rule`: one row per (`jurisdiction_id`, `topic_slug`, `area_kind`), read
  from the enacted code itself, with `section_cite`, `law_url`, `law_effective_on`, `checked_on` and `decided_by`
  (`agent` means a coding agent read it and no person has confirmed it yet).
- **The shape** comes from the government's own map layers, listed in the seed `law_area_boundary_layer` and landed by
  `python -m ingestion.law_areas.boundaries` in `bronze.bronze_law_area_boundary`. A boundary the government removed stays
  in bronze; dbt uses only each layer's latest read.
- **Areas never overlap.** Historic districts are cut out of the Tourist Overlay, and both out of the city, the order the
  ordinance uses. `area_kind = 'everywhere'` is a rule for the whole place and has no shape.
- **Served** by `GET /api/short-term-rentals/rule-areas?state_code=`, and drawn as the "Where it's allowed" tab
  (`?layer=rules`) on the short-term rentals map. The tab shows only in a state where a place's law has been read.

**What Tuscaloosa's ordinance says** (version effective 2025-01-01, read 2026-12-15):

| Area | Rule | Section |
|---|---|---|
| Historic districts | Every home needs a special exception | 25-101.c.4.iv(b)(1) |
| Tourist Overlay (downtown and campus) | Any home, up to 45 days a year; more needs a special exception | 25-101.c.4.iv(b)(2) |
| Rest of the city | Homes in buildings of five or more units, student housing excluded, up to 45 days a year; every other home needs a special exception | 25-101.c.4.iv(b)(3) |
| Anywhere in the city | An accessory dwelling unit can't be a short-term rental, nor can the main house when its owner lives in the unit | 25-107.a |

The ordinance's word is "multifamily dwelling", which it defines as five or more units and not student-oriented housing. A
unit in one also needs the condo association's or property manager's authorization ((c)(2)).

**Limits.** The ordinance leaves "historic district" to City Code Sec. 20-15.26(f), which we haven't read. The map draws
the city's named historic districts and its Historic Overlay zoning, which agree on about 94% of their land. The rule text is the adopted ordinance PDF on the city's site. Municode, which holds the current codified
version, answered our request with a block page, so it was not read, and a later amendment could be missing. A city staff
report from September 2025 still quotes the same section. The map's ⓘ says this. Land outside the city limits isn't shaded,
because the section covers only the city.

**License caps and counts (#4050).** Two different things, kept apart:

- **The cap** is law: `license_cap` and `license_cap_scope` in `place_law_area_rule`. Tuscaloosa allows 150 licenses for
  homes in buildings of five or more units in the Tourist Overlay, and 100 for them outside both the overlay and the
  historic districts. A home with a special exception can go past either cap.
- **The count** is what the government says is active on a date: the seed `place_license_count`, one row per
  (`jurisdiction_id`, `topic_slug`, `area_kind`, `counted_on`), with its source. `area_kind = 'everywhere'` counts the
  whole place and is served on the place; any other kind must count exactly what that area's cap counts. The mart takes
  the newest row of each. Never work a count out or estimate it.

City staff told a council committee on 2026-11-17 that Tuscaloosa has 429 active short-term rentals. They gave no
breakdown by building type or zone, so the map never sets it against a cap. Checked 2026-12-16, we found no published count for either cap, and the
map says so. When the city gives one, add a `tourist_overlay` and a `rest_of_city` row and rebuild `place_law_area`.

**To add a place:** read its code, add its rows to both seeds, run the loader, then build `place_law_area`. The mart
cuts areas for the kinds in use today (`historic_district`, `tourist_overlay`, `rest_of_city`). A place that divides
its land another way needs a new kind in the mart.

Seed **`law_rule_type`**: one row per (`topic_slug`, `rule_type`) with `label`, `sort_order` and `palette_key`, so the
map legend and colours come from the same rows (ChartFrame rule). Short-term rentals start with `banned`,
`allowed_with_permit`, `allowed_in_some_zones`, `owner_occupied_only`, `capped`, `allowed_no_rule` and
`no_rule_found`; #3102 added `special_exception_only`, `apartments_up_to_days` and `allowed_up_to_days`. A new topic adds seed rows, not a table.

**Built (2026-12-15):** `dbt_project/seeds/law_rule_type.csv`, with tests in `_schema_law_rule_type.yml`. The primary
key is (`topic_slug`, `rule_type`), `sort_order` is unique within a topic, and `topic_slug` is an FK to
`curated_topics.query_id`. The short-term rental rows run from most to least restrictive: banned, owner-occupied
only, zoning board approval, capped, some zones, apartments only for limited days, limited days, permit, no special rule,
then `no_rule_found`. `palette_key` is a colour role, one of
`strict`, `limited`, `partial`, `permit`, `open` or `unknown`. Two rules may share a role (owner-occupied only and
capped are both `limited`), and the frontend maps each role to a palette constant.

## What we fetch, for now

Only the chapters a feature needs (today: short-term rentals, #3102), from the government's own site first and a code
publisher second, one request at a time per host, at least 2 seconds apart, identifying as `open-navigator`, stopping
at a bot check, login, 403 or 429, and never for model training (AGENTS.md "Public laws"). The tables above don't
change when that scope grows.

## Not in this design

- Every zoning district's geometry (a later `law_zoning_district` table keyed to `law_code_section`). `place_law_area`
  holds only the areas where a topic's rule differs.
- State statutes beyond the `code_kind` value reserved for them.
