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
header). `ID` is a ballot number, not a unique id. `PassFailCalculation)` is an unrelated
counter.

## The StateName bug

The export has only `StateName`, never a 2-letter code, so `state_code` was NULL for every
staging row and the downstream jurisdiction join could not use it. Staging now derives
`state_code` from the state name through the `state_code_to_name` macro (plus American Samoa).
Distinct staging states equal distinct `StateName` values (31).

## Models

- `ballot_measure_result`: one row per statewide measure per election
  (`state_code`, `election_year`, `measure_title`, `ballot_label`). The raw rows repeat once per
  NCSL topic, so topics are collapsed into `ncsl_topics text[]`. `passed` is NULL and
  `is_upcoming` true while there is no result. `yes_share` is a 0-1 fraction.
  `election_date` is derived only for General elections (first Tuesday after the first Monday
  in November). American Samoa is dropped because it has no `jurisdictions` row (FK).
- `ballot_measure_topic_link`: curated topic to measure, matched on the `curated_topics` seed
  keywords (word-start match) against title, summary and NCSL topics, the same rule as
  `topic_transcript_link`, plus a few ballot-wording phrases in the `ballot_measure_topic_term` seed (e.g. "illegal camping"). `matched_term` keeps the evidence.

## Caveat: stale snapshot

The snapshot predates the 2026-11-03 election, so 2026 measures still show as upcoming.
Re-scrape the NCSL export (public download, per AGENTS.md scraping rules) to pick up results.
