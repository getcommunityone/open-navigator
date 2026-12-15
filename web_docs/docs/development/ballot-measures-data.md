---
sidebar_position: 50
title: Statewide ballot measures data
---

# Statewide ballot measures data

**Issue:** [#2105](https://github.com/getcommunityone/open-navigator/issues/2105)

## Sources

- **NCSL Ballot Measures Database export** (CSV, scraped 2026-05-24) lands in
  `bronze.bronze_ballot_measures_powerbi` as `raw_row` JSONB, and is read by
  `stg_powerbi__ballot_measure`. It covers 31 states and territories, 1902 to 2026.
  The export carries no source URL and no election date.
- **Ballotpedia** (`stg_ballotpedia__measure`) is **not usable**: 1,638 rows from 3 states
  (GA, AL, MA), no election dates, and titles such as "LRCA" or "Amendment 6". The scrape
  captured table cells, not measures. It needs a fixed loader before it can supply local
  measures.
- The older `ballot_measures` and `fct_ballot_measures_civic` marts come from a different
  source (NIST/Ballotpedia) and are untouched.

## Raw keys

`StateName`, `Year`, `Election` (General/Primary), `Title`, `Summary`, `IRTypeDefinition`,
`BallotTypeCombined`, `TOPICDESCRIPTION`, `PassFailCalculation` (Pass/Fail, blank when
undecided), and `PercentageVote)` (the yes fraction, with a stray closing parenthesis in the
header). `ID` is the ballot label ("Proposition 319", "Amendment 4"), not a unique id; it is
`ballot_label` (#3320). `BallotTypeCombined` is the kind of measure (Amendment, Statutory).
`PassFailCalculation)` is an unrelated counter.

**Parsing (#3320, 2026-12-13).** Each column of the Power BI response names its own value
dictionary (`DN` in the row schema). The downloader used to guess `D<position>`, which is wrong
after any numeric column (`PercentageVote)` has no dictionary), so the ballot label and kind came
out of the wrong lists on most pages; pages also list columns in different orders, so rows are now
merged by column name. Pass/fail and the vote share sat before the numeric column and were right.
Both exports were re-parsed from their saved raw pages (`*_reparsed-3320.csv`) and loaded as new
batches; nothing was deleted from bronze.

## The StateName bug

The export has only `StateName`, never a 2-letter code, so `state_code` was NULL for every
staging row and the downstream jurisdiction join could not use it. Staging now derives
`state_code` from the state name through the `state_code_to_name` macro (plus American Samoa).
Distinct staging states equal distinct `StateName` values (31).

## Models

- `ballot_measure_result`: one row per statewide measure per election
  (`state_code`, `election_year`, `measure_title`, `ballot_label`). The raw rows repeat once per
  NCSL topic, so topics are collapsed into `ncsl_topics text[]`. `passed` is NULL while there is
  no result. `ballot_status` (`passed`, `failed`, `upcoming`, `result_not_loaded`) says why;
  `is_upcoming` is `ballot_status = 'upcoming'`. `source_scraped_at` is when the export was
  scraped: the UTC stamp in its file name (`ballot_measures_20260524T190605Z.csv` → 2026-05-24 19:06 UTC),
  else the bronze `scraped_at`. The load time alone would say 2026-12-02 for a May export. `yes_share` is a 0-1 fraction.
  `election_date` is derived only for General elections (first Tuesday after the first Monday
  in November). American Samoa is dropped because it has no `jurisdictions` row (FK).
- `ballot_measure_topic_link`: curated topic to measure, matched on the `curated_topics` seed
  keywords (word-start match) against title, summary and NCSL topics, the same rule as
  `topic_transcript_link`, plus a few ballot-wording phrases in the `ballot_measure_topic_term` seed (e.g. "illegal camping"). `matched_term` keeps the evidence.

## Status rule (#2172)

`ballot_status` is `passed` / `failed` when the export carries a result. With no result it is
`upcoming` only when `election_date >= current_date`, or when there is no date and the
`election_year` is this year or later. Otherwise it is `result_not_loaded`: the election has
happened and our copy has no result. The mart is a table, so the status is as of the last
`dbt build`; the dbt test fails if any row is upcoming with a past `election_date`.

## Refreshing the export (#3320)

`python -m scrapers.powerbi_ballot_measures.download_powerbi_ballot_measures` opens the public
NCSL dashboard in a headless browser that names `open-navigator` in its user agent (AGENTS.md,
"Scraping", #3455) and saves every raw page under `data/cache/ncls/raw/`. Since late 2026 the
dashboard opens on the current year only, so a refresh brings that year (212 measures for 2026 on
2026-12-13, with the November 3 results). Load it with `python -m ingestion.ncls.ballot_measures
--file <csv> --expected-count <rows>` (appends a batch), then `dbt build --select
stg_powerbi__ballot_measure int_powerbi__measure_with_jurisdiction ballot_measure_result
ballot_measure_topic_link legislative_item`.

Bronze keeps every load. `stg_powerbi__ballot_measure` reads each election year from the newest
load that holds it (the UTC stamp in the file name, then the load time), so a current-year refresh
replaces that year and leaves earlier years on the full export.
`source_scraped_at` and the API's `last_updated` move with that load.

## On the site: the "Voters decided" screen

Added 2026-12-06 (#2105). Each topic story has a **Voters decided** screen after **State bills**. It lists
the statewide measures that `ballot_measure_topic_link` ties to the topic, read from
`GET /api/topics/{topic}/ballot-measures?state=&limit=` (`api/routes/topic_ballot_measures.py`).

- **Two signals, kept apart.** The meeting map's teal and red mean "said at public meetings". A ballot
  result is a whole electorate's vote. A few speakers and a statewide vote are not the same evidence,
  so the measures get their own screen and never change the map's colours. Pass and fail are written
  in words and ink, not in teal and red, so they cannot be read as the map's for and against.
- **Status comes from the mart's `ballot_status`.** The API returns it as `status` (`passed`,
  `failed`, `upcoming`, `result_not_loaded`). A measure with no result whose election has passed
  is "Result not loaded", never upcoming and never a pass or a fail. Until a database has the
  column, the API falls back to deriving it from the result and the election date.
- **Freshness.** The response carries `last_updated`, the newest `source_scraped_at` of the
  returned scope as an ISO string, or null when unknown.
- **Match evidence.** Each measure shows the curated term that tied it to the topic
  (web_app/CLAUDE.md, "show the match evidence").
- **Source.** The export has no per-measure URL, so each measure links the NCSL Statewide Ballot
  Measures Database.
- **Empty scopes drop the screen.** Data centers, short-term rentals and Flock have no linked
  measure, so their stories have no Voters decided screen, and the story quality report says why.
  Measures are statewide, so a city story shows its state's measures.
- **Meetings vs voters, for review (#2173).** `gold.ballot_meeting_lean_compare` (not served) lists every state,
  topic and decided measure where both signals exist: the measure's result (`passed`, `yes_share`) beside the state's
  meeting lean from Jev's `public_presence` readings (`proposition_area_summary`, state rows, summed over the topic's
  propositions: `public_for` and `public_against` are the meetings where only supporters or only opponents spoke).
  - `meeting_lean` is `for`, `against` or `split`, and null below 5 meetings with enough evidence, so a thin reading is
    never compared.
  - `disagrees` is true when the meetings lean for and the measure failed, or lean against and it passed.
  - Decision (cloud worker 1, 2026-12-15): a yes vote is taken to go the same way as "for" on the topic's propositions.
    A repeal or a measure worded against the topic flips that, so each flagged row is checked by a person against
    `propositions` and `measure_title`. Nothing is corrected from the list, and the story never shows it.
  - Find the rows to review: `select * from gold.ballot_meeting_lean_compare where disagrees order by state_code;`
  The November 2026 results are loaded (#3320).
