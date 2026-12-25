---
sidebar_position: 37
title: Businesses in search
description: How CommunityOne Navigator finds, types and places the businesses that meetings, decisions, bills and ballot measures name, and serves them within the Neon budget (#1088).
---

# Businesses in search

[#1088](https://github.com/getcommunityone/open-navigator/issues/1088) adds a **Businesses** search type in place of
Nonprofits. This page records what the owner decided on 2026-11-26, the tables, and the order of work.

## Why Nonprofits shows 0 today

`search_organizations_pg` (`api/routes/search_postgres.py`) reads `mdm_organization` joined to
`mdm_organization_nonprofit`. Neither is published to Neon: about 4.2 million organizations, roughly 1.7 GB, are on
the `NON_SERVING` list in `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
([what Neon serves](neon-serving-scope.md), #284). On the hosted site the query fails, the error is swallowed, and the
count shows 0.

## Decisions

| Decision | Choice | Why |
|---|---|---|
| Which businesses | Only those named in a meeting, a decision, a bill or a ballot measure | Residents care about the businesses their government deals with; it keeps the served tables to a few MB of the 480 MB budget |
| Subtypes | `nonprofit`, `corporation`, `local_business` | The owner's three; government bodies and political committees aren't businesses and are left out |
| A company with many sites (for example a data-center operator) | Listed under **All locations**, and under each city or state whose records name it | A national company belongs to the national view; a city view shows only what that city's records say |
| The menu | **Businesses** replaces Nonprofits; nonprofit becomes a subtype | One type, one count, no empty entry |
| Release | After bills and ballot measures feed it too, not only meetings and decisions | The owner's choice: the type should cover all three kinds of record from the start |

## Tables

Both are served on Neon (added to `CIVIC_SERVING`), with keys declared in `schema.yml` as `CLAUDE.md` requires.

**`business`: one row per business.**

| Column | Meaning |
|---|---|
| `business_id` (PK) | `master_org_id` where the name matched the organization master, else the md5 of the normalized name plus state |
| `business_name` | the name as the records give it |
| `business_type_code` | `nonprofit`, `corporation` or `local_business` (rules below) |
| `master_org_id` | FK to `mdm_organization`, null when unmatched |
| `state_code`, `state`, `city` | where the business is based, when known |
| `is_all_locations` | true for a company listed under All locations |
| `ein`, `website_url` | when known |
| `mention_count`, `first_mentioned_date`, `last_mentioned_date` | over its mentions |

**`business_mention`: one row per business per record that names it.**

| Column | Meaning |
|---|---|
| `business_mention_id` (PK) | |
| `business_id` | FK to `business` |
| `source_kind_code` | `meeting`, `decision`, `bill` or `ballot_measure` |
| `source_record_id`, `source_url` | the record and its link |
| `mention_date` | the meeting date, decision date, bill action date or election date |
| `state_code`, `jurisdiction_name`, `city` | the place of the record, which decides where the business shows |
| `quote_text` | the verbatim text that names the business, which search shows as the match evidence |

## How a business is typed

Rules, applied in order, with no model guessing:

1. **nonprofit:** its EIN is in `mdm_organization_nonprofit` (IRS exempt organizations), or the extraction typed it as
   a nonprofit or a church.
2. **corporation:** it is in the data-center, short-term-rental or topic company tables, or records from two or
   more states name it.
3. **local_business:** any other business.

## How a business is placed

- **No place picked:** every business.
- **A state or a city:** the businesses with at least one mention in that place. A national company doesn't show in a
  city unless that city's records name it.
- **All locations:** `is_all_locations` is true for every company in the data-center company table, and for a
  corporation named in two or more states. These companies are stored with no single city, as
  `mdm_organization_data_center` already does.

## Where the mentions come from

| Source | Today | Work |
|---|---|---|
| Meetings | Organizations the meeting analysis extracts (`bronze_organizations_from_ai`) | [#1089](https://github.com/getcommunityone/open-navigator/issues/1089) builds the marts |
| Decisions | `decision_company_mention` and the topic company mentions | #1089 |
| Bills | Nothing: `bills` has a title, subject and latest action, no text | [#1090](https://github.com/getcommunityone/open-navigator/issues/1090) extracts names from bills that meetings reference and from current sessions in states with live cities |
| Ballot measures | Nothing: Ballotpedia titles and summaries are loaded; `bronze_ballot_measures_from_ai` is an empty placeholder | #1090 extracts names from the 2025–2026 measures |

Extraction over the real bills and measures uses LLM calls, so it runs on the warehouse machine after the owner's
yes ([AGENTS.md, "GPU and paid compute"](https://github.com/getcommunityone/open-navigator/blob/main/AGENTS.md)).

## Bills and ballot measures (#1090)

First slice: the extraction modules, with no LLM call and no dbt change.

- Modules: `ingestion.organizations.from_bills` and `ingestion.organizations.from_ballot_measures`, sharing
  `ingestion.organizations._common` (name normalizer, verbatim-span check, upsert SQL).
- Run `python -m ingestion.organizations.from_bills --state XX --dry-run` (or `from_ballot_measures`). Dry run is the
  default: it prints the in-scope record count and a rough token estimate, and makes no LLM call.
- Bronze tables: `bronze_organizations_from_bills` (key `bill_uid` + `org_name_normalized`) and
  `bronze_organizations_from_ballot_measures` (key `measure_id` + `org_name_normalized`). Columns in both: `org_name`,
  `org_name_normalized`, `org_type`, `span_text`, `state_code`, `extracted_at`, `model_name`. One row per source
  record and organization, with the verbatim span; a rerun upserts on the same key, so it is idempotent.
- Text sent: for a bill, title + subject + latest action (bills hold no full text); for a measure, title + summary from
  `stg_ballotpedia__measure`. A row whose span is not verbatim in that text, or whose name is not in its span, is dropped.
- Scope: bills a meeting references (`event_bill`) plus bills of 2025 or later in states with such meetings; measures of
  election years 2025 and 2026.
- **The real run awaits the owner.** `--apply` also needs `--yes-paid`, and the LLM wiring is not enabled yet.

**Second slice: dbt (held for a rebuild).**

- **Staging:** `stg_organizations__from_bills` and `stg_organizations__from_ballot_measures` type the bronze rows (one row
  per source key and `org_name_normalized`, tested unique). Each builds empty until the extraction run creates its
  bronze table, so no mention is made up.
- **`business_mention.source_kind_code`** now takes `bill` and `ballot_measure` (accepted values and the ODCS contract):
  - `bill`: `source_record_id` is `bills.bill_uid`, `source_url` the bill page `/bill/<bill_uid>`, `mention_date` the
    latest action date, the place its state;
  - `ballot_measure`: `source_record_id` is the Ballotpedia `measure_id`, `source_url` the measure page (else its
    source link), `mention_date` the election date, the place the measure's state and jurisdiction.
- **Quote:** the extracted verbatim span, whitespace collapsed and cut to about 300 characters, like every mention.
- **Matching:** an organization matches the organization master by `normalize_org_name` and state. Otherwise its
  `business_id` is `md5(name_key | state_code)`, the same key a meeting mention of that name in that state gets, so
  one business collects both. Government and political organizations are left out, as for meetings.
- **Test:** `assert_business_mention_bill_measure_quote_in_source` fails on any bill or measure mention whose quote
  isn't in the record's own text (bill title, subject and latest action; measure title and summary), compared
  lowercased with whitespace collapsed.

Still to do: dry runs on the warehouse to confirm the scope, then the paid extraction run (owner's yes with the budget
figures), which fills the bronze tables.

## Order of work

1. This page (#1088).
2. [#1089](https://github.com/getcommunityone/open-navigator/issues/1089): `business` and `business_mention` from
   meetings and decisions, published, with their size from the publish dry run.
3. [#1090](https://github.com/getcommunityone/open-navigator/issues/1090): bills and ballot measures feed
   `business_mention`.
4. [#1091](https://github.com/getcommunityone/open-navigator/issues/1091): Businesses in the API and on the site,
   merged last.

## Searching a name exactly (#4366, 2026-12-18)

An organization or a public figure asks "were we named in a meeting?". Searching the words anywhere can't answer that:
on 2026-12-17 a two-word name returned about 884 meetings, and only 591 held the name.

**The rule.** Put the name in double quotes (`"delta dental"`) and the meetings, transcripts and meeting documents in
search match those words together, whole and in order. Without quotes nothing changes: every word, in any order.

- The text match uses `websearch_to_tsquery` when the words hold a double quote (`text_tsquery` in
  `api/routes/search_postgres.py`), `plainto_tsquery` otherwise, in each list and in its count, so a tab's total
  matches its list. The title match drops the quote marks.
- `"CareJourney"` is one word and doesn't match "care journey". `"ADA"` alone is the letters ADA, never the American
  Dental Association: search the full name.
- Words are matched after English stemming, as every search here is ("dental" also finds "dentals").
- Counted on the local warehouse, 2026-12-18: `"delta dental"` is in 366 transcripts, against 1,409 that hold both
  words anywhere. The time stamps inside some LocalView transcripts (#4305) still split a name at a line end until those
  rows are cleaned, so a few are missed.

- **A quoted name is never spell-corrected** (2026-12-24). `"CareJourney"` is in no meeting, and search answered with the
  2,335 meetings that say "Carney". It now says there are no mentions.
- **Where the check runs** (2026-12-24). An index knows which transcripts hold the words, not that they are side by side,
  so Postgres checks each one. `phrase_on_stored_tsv` checks the stored `content_tsv` where every transcript has it. On the
  text itself, `"delta dental"` took 61 seconds and every quoted search timed out; now each list and count takes under 4
  seconds. A database without that column still checks the text, so a common quoted name can time out there.

- **A result opens where the name is said** (2026-12-24). `open_at_quoted_name` finds the name in the transcript's timed
  captions and adds `?t=` to the link and `start_seconds` to `metadata`. A name split over two captions is found too. A
  transcript without times in `event_documents.segments` (most LocalView and Open Publica ones) opens at the start. For
  `"delta dental"`, 11 of the first 20 meetings have one.

Still to do here: a dedicated mentions page (a private resident's name gets no mentions page, and results keep the
"First L." rule).

### Zero-mention count (`meetings_searched`, #4366 slice 3, 2026-12-19)

When a quoted exact-name search (for example `"Metopio"` or `"Arcadia Analytics"`) returns `0` matches across meetings
and transcripts (with no timed-out types), `/api/search` attaches an optional `meetings_searched` integer computed from
the 1-hour cached `count_documents(query=None, ...)` for the same place and date scope. `NothingFound` renders
`No mentions found in N meeting transcripts we searched.` It says transcripts, not meetings, because
a meeting on two channels has two. Unquoted searches and non-zero results omit the field.

### Known spellings (`organization_spelling`, #4366 slice 2, 2026-12-19)

Captions mishear organization names. Verified alternate spellings live in
`dbt_project/seeds/organization_spelling.csv` (one row per `(organization_key, spelling)`, each with an `evidence_url`
pointing to a meeting record that shows the spelling — never guessed at search time):

- When a reader searches a single quoted name (`"dentaquest"`, `"dental quest"`, `"denta quest"`, `"dentiquest"`),
  `expand_phrase_spellings` in `api/routes/search_postgres.py` expands the `websearch_to_tsquery` parameter to match all
  verified spellings in that row group, in both rows and tab counts across meetings, transcripts, and meeting documents.
- Title `ILIKE` legs and unquoted searches are unchanged; rows missing `evidence_url` are ignored.
- Initial warehouse-verified entries (DentaQuest):
  - `denta quest` — `https://www.openpublica.com/meetings/6867b890711a856cffbe7c39` (Sacramento County Board of Supervisors, 2025-05-14)
  - `dentiquest` — `https://www.openpublica.com/meetings/6867b890711a856cffbe7c39` (same meeting)
  - `dental quest` — `https://www.youtube.com/watch?v=ifb93PBrLBM` (Health Hospitals & Social Services Committee, 2019-07-16)

## Related

- [#1063](https://github.com/getcommunityone/open-navigator/issues/1063): applicants and petitioners linked to the
  organization master (`organization_meeting_mention`). Its mentions can feed `business_mention` once built.
- [#1076](https://github.com/getcommunityone/open-navigator/issues/1076): organization pages 404 on the hosted site.
  `business` is a served projection of the organizations search links to, so it covers those pages for businesses.
- [Data center companies and projects](data-center-companies-projects.md),
  [decision place and company](decision-place-and-company.md), [topic companies](topic-companies.md).
