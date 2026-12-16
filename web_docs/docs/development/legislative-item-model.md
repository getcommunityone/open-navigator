---
title: One legislative item model
description: How bills, resolutions, ordinances and ballot measures share one table, keep their own details, and get one status list (#2829).
---

# One legislative item model

Issue: [#2829](https://github.com/getcommunityone/open-navigator/issues/2829). Epic: [CORE #235](https://github.com/getcommunityone/open-navigator/issues/235).
Decided by the owner on 2026-12-09.

## The question

A person should be able to pick "legislation" and narrow it by type and subtype: a joint resolution in the state
legislature, an ordinance their city council passed, an initiative on the ballot. These four kinds differ in how
binding they are, how they move (readings, signature, an election) and who brings them. Before this decision they
lived apart, and some not at all:

| Kind | Where it was (2026-12-09, local warehouse) | Rows |
|---|---|---|
| State bills and resolutions | `bills` (OpenStates), typed by `classification` | 1.26M bills, 260,347 resolutions (simple 188,956, joint 42,985, concurrent 28,406), 18,484 proposed bills, 1,726 constitutional amendments |
| State ballot measures | `ballot_measure_result`, typed by `measure_type` | 5,906 (legislative referendum 3,390, initiative 2,196, popular referendum 200) |
| Local ordinances and resolutions, from our meeting analysis | `event_bill` (`leg_type`, `official_number`) | 5,788 resolutions, 3,867 ordinances, most numbered |
| Local ordinances and resolutions, from Open Publica | vote items in `openpublica_meeting_vote` (#2772) | 15,892 items name an ordinance (5,995 with a number), 21,268 name a resolution |
| Ordinances with text and amendments | `ordinances`, `ordinance_amendments` (#237, #256) | never filled: the loader was not built |

## The decision

**One shared table for what every kind has, and a detail table per kind for what only it has.** This is the
subtype pattern: no wide table full of empty columns, and no JSON bag of attributes that nothing checks.

### `legislative_item` (shared)

One row per legislative item per government per source. Columns:

- `legislative_item_id` (PK), `item_type`, `item_subtype`, `level` (`state` or `local`);
- `jurisdiction_id` (FK to `jurisdictions`), `state_code`, `state`;
- `identifier`, `title`, `summary`;
- `status`, `status_raw` (the source's own words);
- `introduced_date`, `final_action_date`, `effective_date`;
- `source`, `source_url`;
- exactly one detail key, matching `item_type`: `bill_uid` (FK to `bills`), `local_legislation_id` (FK to
  `local_legislation`) or `ballot_measure_result_id` (FK to `ballot_measure_result`). A CHECK constraint holds the
  match, so a ballot measure can't point at a bill.

**Types and subtypes.**

| `item_type` | `item_subtype` | Level |
|---|---|---|
| `bill` | `bill`, `proposed_bill`, `constitutional_amendment` | state |
| `resolution` | `simple`, `joint`, `concurrent` (state); `resolution` (local) | state, local |
| `ordinance` | `ordinance`, `ordinance_amendment`, `rezoning` | local |
| `ballot_measure` | `legislative_referendum`, `initiative`, `popular_referendum`, `other` | state |

Appointments, nominations, proclamations and memorials in OpenStates, and motions, contracts and "articles" in
`event_bill`, are not legislation and are left out.

### Detail tables (one per kind)

- `bills`: state session, chamber, actions. Already built.
- `ballot_measure_result`: election date, yes share, passed. Already built.
- `local_legislation` (new): ordinances and resolutions passed by a city, county or other local body. One row per item
  per government, keyed by the government and the normalized number. Carries the body that passed it (from
  `meeting_body_type`, #2821), codification and full text when a source has them.
- `local_legislation_action` (new): one row per time a local item came up at a meeting: introduced, first or second
  reading, adopted, failed, postponed, referred, with the tally. Linked to the meeting, so a reader can watch the debate
  (#239).

`local_legislation` replaces `ordinances` and `ordinance_amendments` from #237. Those were never filled and nothing
reads them, so folding them in costs nothing. An amendment becomes an `ordinance_amendment` item that points at the
item it amends.

### One status list, checked per type

| `status` | Means | Allowed for |
|---|---|---|
| `introduced` | filed or first read | bill, resolution, ordinance |
| `pending` | in committee or awaiting a later reading | bill, resolution, ordinance |
| `passed` | the body voted yes | bill, resolution, ordinance |
| `enacted` | signed or in effect | bill, ordinance |
| `failed` | voted down, withdrawn or died | bill, resolution, ordinance |
| `vetoed` | the executive vetoed it | bill, ordinance |
| `qualified` | certified for the ballot | ballot_measure |
| `approved_by_voters` | passed at the election | ballot_measure |
| `rejected_by_voters` | failed at the election | ballot_measure |

A CHECK constraint rejects any other pairing (no vetoed resolution, no enacted ballot measure).

**`passed` means only that the body voted yes.** That settles #237's worry that "adopted" means final in some cities
and awaiting signature in others: adopted is `passed`, and `enacted` needs a source that says signed or in effect.
When a source's words don't map without guessing, `status` stays null and `status_raw` keeps them.

### Federal, Puerto Rico and DC bills, and "sine die" (#2898)

Decision (cloud worker 3, 2026-12-15, a default the owner can reverse; [#2898](https://github.com/getcommunityone/open-navigator/issues/2898)):

- **Federal bills stay out for now.** The 106,657 bills with no `state_code` include about 69k from Congress. A
  `federal` level is a new reader-facing surface (whose bills a place sees, which topics they join, how a vote by a
  state's delegation shows). That is a product choice for its own issue, not a mapping fix. `level` keeps two values,
  `state` and `local`, and the CHECK in `_schema_legislative_item.yml` is unchanged.
- **Puerto Rico (about 22k) and DC (about 14k) stay out for now too.** `jurisdiction_id` is a foreign key to
  `jurisdictions`. Serving them as states needs their rows there, with `state_code` `PR` and `DC` and a `state` name,
  and checks on every map and state list that assumes 50 states. That is its own change.
- **"Session sine die" is `failed` only for a bill that never passed a chamber.** When the last action is the session
  ending (`sine die`) and OpenStates records no passage vote (`stg_openstates__bill.latest_passage_date` is null), the
  item died in its session: `failed`, with that action's date as `final_action_date`. When a passage vote is on record,
  `status` stays null and `status_raw` keeps the words. A simple resolution adopted by one chamber is complete, so it
  isn't `failed`. A bill that passed one chamber and then died isn't `passed` either (the other chamber never voted).
  We don't guess between the two. `topic_legislation_bill` shows that case as `passed_chamber`.
- Tested in the `legislative_item_from_bills` unit test: one sine-die bill with no passage gives `failed`, and one with
  a passage date stays null. The null share before and after needs the local warehouse; it is recorded on #2898 after
  the next build.

### Where each local item comes from

- Open Publica vote items: a numbered ordinance or resolution in the item becomes an item, and the vote item becomes an
  action. Open Publica's summaries are AI-written, so each row keeps its meeting and summary link.
- `event_bill`: our own meeting analysis, with `leg_type` and `official_number`.
- The same number in the same government from both sources is one item, with both meetings as actions.
- Unnumbered mentions ("an ordinance amending chapter 5") aren't items: there's nothing to tell two of them apart. Each
  build reports how many were left out.
- A plural list is one item per number ("Ordinances 4343 and 4344"). A suffix on the number stays (`2026-04.13-7B`).
  A short letter-and-digit code (`SR1`, `R1`) is not an item unless the text says "No." or "Number", because those
  codes repeat every meeting and collapse unrelated items. Titles drop markdown, a break onto the next bullet, and a
  `)` glued to the number.
- Second reading stays pending, except where `local_legislation_final_reading` says it is the final adoption and the
  text is an adoption on that reading. The first row is New Jersey ordinances (N.J.S.A. 40:49-2: the ordinance is
  read a second time at the public hearing and may then be passed). A city row wins over the state row. Blank
  `jurisdiction_id` means the whole state; blank `item_type` means ordinances and resolutions.
- The same state, name, type and number from both sources is one item when exactly one of them knows the
  `jurisdiction_id`. Two different ids for the same name stay apart.

### From the government's own list pages (#3054, in progress)

Governments also list ordinances and resolutions on their own sites, and link to their codified code. #3051 saves those
`legislation` and `code` links. #3054 reads them, by rules in code only: no paid model per page (owner, 2026-12-10).

- `scrapers.legislation.code_link.code_publisher(url)` names the code publisher (`municode`, `american_legal`,
  `ecode360`, `code_publishing`, `open_law_library`, `quality_code`, `sterling`, `elaws`, or `self` for a government's
  own `.gov`/`.us` host). It reads the URL only. Under "Public laws", no chapter text is fetched here.
- `scrapers.legislation.actions.parse_legislation_page(html, source_url)` gives one action per item on a list page:
  `action_type` (`ordinance` | `resolution`), `number`, `title`, `action_date`, `status` and `document_url`. It reads
  table rows (the title is the longest cell that is more than a number, date, status or link label), list items, and
  document links whose text names the item. Every value is copied from the page. Status words become `adopted`
  (adopted, approved, passed, enacted), `introduced` (introduced, first or second reading, pending), `tabled`,
  `failed`, `withdrawn`, `vetoed` or `repealed`. A PDF link is preferred for `document_url`. The first appearance of a
  type and number wins. A page with no readable items gives an empty list, which the caller counts as unread.
- Tests: `packages/scrapers/tests/test_legislation_actions_3054.py` on a synthetic fixture.

Not built yet: the run that fetches the saved links (identified as `open-navigator`, one request at a time, at least
2 seconds apart on publishers, stopping on a bot check, 403 or 429), the bronze tables `bronze_jurisdiction_code_link`
and `bronze_legislation_page_action`, and the dbt step that de-duplicates against meeting-found items and reports
counts before and after.

## Counts

`gold.legislative_item` (#2892), local warehouse, 2026-12-09: 1,468,650 items, built in about 2.5 minutes.

| `item_type` | `item_subtype` | Items |
|---|---|---|
| bill | bill | 1,184,817 |
| bill | proposed_bill | 18,484 |
| bill | constitutional_amendment | 1,726 |
| resolution | simple | 161,729 |
| resolution | joint | 42,985 |
| resolution | concurrent | 28,406 |
| resolution | resolution (local) | 15,487 |
| ordinance | ordinance | 7,789 |
| ordinance | ordinance_amendment | 920 |
| ordinance | rezoning | 401 |
| ballot_measure | initiative | 2,196 |
| ballot_measure | legislative_referendum | 3,390 |
| ballot_measure | popular_referendum | 200 |
| ballot_measure | other | 120 |

| `status` | bill | resolution | ordinance | ballot_measure |
|---|---|---|---|---|
| introduced | 11,753 | 3,965 | 863 | |
| pending | 534,761 | 35,860 | 918 | |
| passed | 25,190 | 175,438 | 6,718 | |
| enacted | 134,663 | | 51 | |
| failed | 113,200 | 4,537 | 246 | |
| vetoed | 6,498 | | | |
| qualified | | | | 651 |
| approved_by_voters | | | | 3,155 |
| rejected_by_voters | | | | 2,096 |
| null | 378,962 | 28,807 | 314 | 4 |

Status is null for 28.3% of state bills and resolutions, 2.0% of local items and 0.1% of ballot measures. The bill
share is mostly "Session sine die" (about 100,000), which could mean the bill died or passed a house before the
session ended, so the map leaves it null. Bills with no state (Congress, DC, territories: 106,657) are not in the
list, because `level` is `state` or `local`. Bill statuses come from ordered patterns on the last action's
words (seed `legislative_item_status_map`); a signed resolution is `passed`, and a vetoed resolution keeps a null
status.

## API and site

- `GET /api/legislation?type=&subtype=&status=&state=&city=&body=` lists items.
- `GET /api/legislation/facets` takes the same parameters and returns the types and subtypes present in that scope, with
  counts.
- Search: the "Bills" tab becomes "Legislation", with a **Type** dropdown and a **Subtype** dropdown that depends on
  it. Both list only what exists in the chosen place, and the subtype resets when the type or place changes. URL
  parameters: `type`, `subtype`. A place page gets the same list.

## Order of work

1. This page (#2829).
2. `meeting_body_type` (#2821), so local items can name the body that passed them.
3. `local_legislation` and `local_legislation_action` from Open Publica and `event_bill` (#2827).
4. `legislative_item`, its status map and checks.
5. `/api/legislation` and `/api/legislation/facets`.
6. The Legislation tab and the place list.

Steps 4 to 6 get their own issues when they start.

## Legislation tab on /search (2026-12-15, #2894)

The **Legislation** tab on `/search?tab=legislation` browses `legislative_item` through `/api/legislation` with
dependent Type and Subtype dropdowns.

### How it works

- The tab is always visible in the sidebar and horizontal tab bar; it does not need keyword-search results to appear.
- **Type** (`?type=`) selects the `item_type` (Bills, Resolutions, Ordinances, Ballot measures).  Options come from
  `/api/legislation/facets`, each showing its count.
- **Subtype** (`?subtype=`) selects the `item_subtype`.  It only appears when the chosen type has more than one
  subtype.  Changing the type resets the subtype.
- **State and city** are shared with the rest of the search page (`?state=&city=`).  When set, facet counts and
  results reflect only that place.
- The tab label (`tabLabel('legislation', …)`) names the active scope: "Joint resolution in Alabama", "Ordinances
  in Tuscaloosa, Alabama", or "Legislation" when nothing is selected.
- Pagination: 20 items per page; `?page=` resets on every filter change.

### Files

| Path | Role |
|---|---|
| `web_app/src/api/legislation.ts` | Types (`LegislationItem`, `LegislationFacets`), fetch helpers, `legislationScopeLabel` |
| `web_app/src/api/legislation.test.ts` | Unit tests for `legislationScopeLabel` |
| `web_app/src/pages/UnifiedSearch.tsx` | Tab definition, queries, `LegislationCard`, rendering |
| `web_app/src/pages/UnifiedSearch.legislation.test.tsx` | Vitest: dependent filter + scope-label rule |

### URL contract

`/search?tab=legislation[&type=bill][&subtype=bill][&state=AL][&city=Birmingham]`

The `type` and `subtype` params only apply to the Legislation tab; they are ignored by the other tabs.  Setting
`type` from the Legislation tab clears `subtype` and resets `page`.
