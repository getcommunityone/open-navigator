---
title: Ballot measure locations
description: How we find where each state and county posts its ballot measures, and the known-answer test (past measures) a location must pass before we watch it.
---

# Ballot measure locations

Issue: [#2110](https://github.com/getcommunityone/open-navigator/issues/2110). Upcoming ballot measures (#2105, #2109)
need to know where each state and county posts them. A finder that guesses these locations can't be trusted unless it
is tested, so past measures are the test.

## The known-answer test

Each past measure is a test case: its title, its election year and, where known, its label ("Amendment 1",
"Question 3", "Proposition 118", "Measure A"). Statewide cases come from NCSL (`bronze.bronze_ballot_measures_powerbi`:
105 decided measures in 27 states in 2024, 100 in 24 states in 2022). Local cases come from the measures extracted from
meeting transcripts (#2109).

A candidate page **passes** a case when the election year is on the page or in its URL, and either:

- the measure's label appears with its type word ("Amendment No. 1" matches "Amendment 1"; "Question 1" doesn't match
  "Amendment 1"), or
- at least 80% of the title's significant words (not stop words; at least 3 of them) appear within one 60-word
  stretch of the page.

The matched passage and URL are kept as evidence.

**Scores:** recall is the share of a jurisdiction's cases matched on the chosen page. Precision is the share of
candidate pages that list any measure.

**The bar, fixed before any result is seen:** statewide, at least **90%** of the 2022 and 2024 measures must be found
on the chosen page. Below the bar, or with no cases, the location is "not found", never guessed.

## Built so far

- `packages/ingestion/src/ingestion/ballot_locations/matching.py`: `match_case`, `score`, `passes_bar`. Pure
  functions, no network.
- Tests: `packages/ingestion/tests/test_ballot_location_matching_2110.py`.
- `packages/ingestion/src/ingestion/ballot_locations/find.py` (2026-12-16): `python -m ingestion.ballot_locations.find
  --scope state:AL --seed <official URL>` (or `county:AL:<name>`). A best-first crawl from the seeds: it follows only
  links on the seed hosts and their subdomains whose anchor text or path reads like a ballot-measure page ("ballot
  measures", "constitutional amendments", "sample ballot", "propositions", "elections"; weights in `KEYWORDS`), scores
  each page by those words and the measure labels on it ("Amendment 1"), and writes the top 10 to
  `data/cache/ballot_locations/candidates/<scope>.json` (`scope`, `url`, `rank`, `score`, `page_score`, `link_score`,
  `depth`, `found_at`). Budget: 25 pages, depth 3. Logins and other files are never followed; PDFs are read (below).
  - **Scraping rules:** `PoliteFetcher` names `open-navigator`, makes one request at a time per host at least 2
    seconds apart (or the host's Crawl-delay, if longer). A government host (`.gov`, `.mil`, a state or local `.us`
    such as `state.nj.us`) isn't stopped by robots.txt Disallow; on any other host a disallowed path is skipped. The
    robots.txt request is paced like any other. A 403 or 429, on a page or on robots.txt, stops every request to that
    site for the run. Redirects are followed by hand, and a hop that leaves the official hosts is never requested.
  - The crawl runs on the owner's machine; the tests drive it with a fake fetcher
    (`packages/ingestion/tests/test_ballot_location_find_2110.py`).
  - **PDF measure lists** (16 Dec 2026, cloud worker 4; `ballot_locations/pdf.py`): a link to a `.pdf` whose anchor
    text or path reads like a ballot-measure page is followed, at most 5 a run (`MAX_PDFS`). `PoliteFetcher` fetches it under the same rules and, when the answer is a PDF (`application/pdf`, or an
    octet-stream whose path or first bytes say PDF), extracts its text with `pypdf` (a dependency of `packages/ingestion`): at most 15 MB, never read past that even while downloading, and 60 pages. The 5 PDFs fetched are the best-scoring links, since the crawl takes links in score order. A
    PDF is a leaf (its links aren't followed). It is scored like a page, and `validate` matches past measures in its
    text. A PDF too big, encrypted, broken or scanned with no text layer reads as empty: a page with no measures, never
    a guess. Tests: `packages/ingestion/tests/test_ballot_location_pdf_2110.py` (PDFs built in the test).

## Validate

`packages/ingestion/src/ingestion/ballot_locations/validate.py` (tests:
`packages/ingestion/tests/test_ballot_location_validate_2110.py`).

```bash
python -m ingestion.ballot_locations.validate --scope state:AL --cases-file cases.json
python -m ingestion.ballot_locations.validate --scope state:AL --from-warehouse --dry-run
```

- **Input:** the scope's candidates (`candidates/<scope>.json` from `find`) and the known cases: a `--cases-file` JSON
  list of `{"title", "year", "label" (optional), "key" (optional)}`, or `--from-warehouse` (NCSL measures from
  `staging.stg_powerbi__ballot_measure`, `DATABASE_URL`, state from `state_code` only because the raw state text is
  unreliable, #2105). `--dry-run` lists the cases and pages and fetches nothing.
- **Run:** each candidate page is fetched once through `PoliteFetcher` (same rules as `find`), each case is run through
  `match_case`, and the page naming the most cases (ties: best rank) is the chosen page.
- **Output:** `data/cache/ballot_locations/validation/<scope>.json`: `status` ("found" or "not found"), `location`
  (the chosen page, or null), `passes_bar`, `bar`, `cases`, `matched`, `recall`, `precision`, and per-case `results`
  (`matched`, `url`, `how`, `passage` as evidence) and `pages_checked`.
- **Bar:** statewide recall of at least 90% (`passes_bar`). Below it the location is "not found", never guessed, and
  the command exits 1.

## Bronze and `ballot_measure_location`

`python -m ingestion.ballot_locations.load_bronze` (`--dry-run` counts the files, `--bootstrap` creates the empty
tables) lands what `find` and `validate` wrote, typed, one scope at a time. A rerun replaces the rows of the scopes
in the files and leaves the others.

| Table | Grain (primary key) | Columns |
|---|---|---|
| `bronze.bronze_ballot_location_candidate` | (scope, url) | rank, score, page_score, link_score, depth, found_at |
| `bronze.bronze_ballot_location_validation` | (scope, measure_key) | title, label, election_year, matched, url and passage (evidence), and the run's chosen_url, passes_bar, bar, checked_at |

dbt reads the validation rows through `stg_ballot_location__validation` (scope parsed into `scope_level`,
`state_code`, `county_name`) into **`ballot_measure_location`**: one row per state or county whose chosen page passed
the bar. PK `ballot_measure_location_id` (md5 of the scope), FK `jurisdiction_id` → `jurisdictions`; `state_code`,
`state`, `url`, `recall` (matched_cases / cases), `cases`, `matched_cases`, `validated_at`. A scope below the bar has
no row ("not found"). A county scope joins to its county by state and name ("Jefferson", "Jefferson County",
"Jefferson Parish" or "Jefferson Borough"); one that matches no county is left out. The `on-run-start` hook
`ensure_ballot_location_tables` creates the bronze tables empty, so the models build before the first load.

**Decision (cloud worker 3, 2026-12-16):** the model keeps only scopes that passed, so `url` is never null. It isn't
in `public` yet: it is published when "On the ballot" reads it.

## Watch for upcoming measures

`python -m ingestion.ballot_locations.watch` rechecks every location that passed the bar (`--scope` for one,
`--dry-run` to list them and fetch nothing). It fetches the chosen page again through the same polite fetcher and
lists the measures the page names that are **upcoming**:

- a measure label ("Amendment 3", "Question 1", "Prop 50", "Measure A"): a number that isn't a year, or one or two
  capital letters as written, so prose ("this measure to fund", "the issue is") and the plural ("ballot measures")
  are not labels;
- whose nearest election year, within 160 characters, is this year or later; that year is its `election_year`. A
  year counts only with an election word or a month within 40 characters ("November 3, 2026", "2026 general
  election"), so a page date ("© 2026", "Updated 2026") is not an election;
- that isn't one of the scope's known past measures (the labelled validation cases).

A label with no year near it, or a past year nearest it, is not listed: nothing is guessed. Each measure keeps its
`url` and `passage` as evidence. The run writes `data/cache/ballot_locations/upcoming/<scope>.json` (`scope`,
`location`, `checked_at`, `measures`); a measure keeps its `first_seen` from the earlier run, and `new` marks one the
earlier run didn't list. A page that can't be read (403, 429, a robots rule, a timeout or other error, any status but
200, or no readable text) leaves the earlier file as it was, the other scopes go on, and the run exits 1. After a 403
or 429 the run asks that site nothing more. Files are written whole (a temporary file, then renamed).

**Decision (cloud worker 1, 2026-12-16):** the year nearest the label decides, not any year on the page, so a past
measure listed beside next year's calendar ("Amendment 1 (2024)") is not read as upcoming. The watch reads only the
chosen page, not its PDFs or links.

## Not built yet

- The seed list: each state's Secretary of State (or elections) site and each county's `website_url` from
  `jurisdictions`, and a first run of the finder for the 27 states with 2024 answers (owner's machine).
- Scanned PDFs (no text layer) read as empty; reading them would need OCR.
- A schedule for `watch`, landing its files in bronze, and "On the ballot" reading them (with the source link).
- Results, per state, once the harness runs.
