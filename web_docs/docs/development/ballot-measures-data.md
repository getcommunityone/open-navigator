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

## On the site: the "Voters decided" screen

Added 2026-12-06 (#2105). Each topic story has a **Voters decided** screen after **State bills**. It lists
the statewide measures that `ballot_measure_topic_link` ties to the topic, read from
`GET /api/topics/{topic}/ballot-measures?state=&limit=` (`api/routes/topic_ballot_measures.py`).

- **Two signals, kept apart.** The meeting map's teal and red mean "said at public meetings". A ballot
  result is a whole electorate's vote. A few speakers and a statewide vote are not the same evidence,
  so the measures get their own screen and never change the map's colours. Pass and fail are written
  in words and ink, not in teal and red, so they cannot be read as the map's for and against.
- **Status comes from the date, not `is_upcoming`.** The API derives `status` (`passed`, `failed`,
  `upcoming`, `result_not_loaded`) from the result and the election date. A measure with no result
  whose election has passed is "Result not loaded", never upcoming and never a pass or a fail.
  The mart's own flag is wrong for 627 past rows (#2172).
- **Match evidence.** Each measure shows the curated term that tied it to the topic
  (web_app/CLAUDE.md, "show the match evidence").
- **Source.** The export has no per-measure URL, so each measure links the NCSL Statewide Ballot
  Measures Database.
- **Empty scopes drop the screen.** Data centers, short-term rentals and Flock have no linked
  measure, so their stories have no Voters decided screen, and the story quality report says why.
  Measures are statewide, so a city story shows its state's measures.
- **Not built yet:** the meeting-vs-ballot disagreement list (#2173) and the November 2026 results
  and freshness date (#2172).
