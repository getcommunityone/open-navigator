---
pr: 4833
branch: feat/4756-loc-name-heading
title: "feat(places): Library of Congress name heading for each place (#4756)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: coordinator (Claude Code, /create-pr flow)
verdict: approve-with-nits
---

# PR Review: feat(places): Library of Congress name heading for each place (#4756)

## Summary

Adds a loader (`python -m ingestion.wikidata.place_loc_names`) that reads each cached place's Library of Congress name
authority ID from Wikidata (P244) and the ID's heading from id.loc.gov, into three upsert-only bronze tables. Two staging
views and the `place_loc_name` mart give one heading per jurisdiction, with its PK and FK declared and an ODCS contract.
A live run on the 200 largest places landed 184 records, all resolving as geographic headings ("Fort Bend County
(Tex.)", "Queens (New York, N.Y.)"). Review found one real problem, a served table missing from the Neon sync lists,
fixed on the branch (aaab218a5). Approve with nits.

## Scope of Change

- Files changed: 13 (+1,271 / -1, excluding this review file)
- Areas touched: packages (ingestion, hosting), dbt_project, web_docs
- Commits:
  - b028ee9f9 feat(places): Library of Congress name heading for each place (#4756)
  - 0d63003dc docs(pr-4833): auto-write rubric review [skip review]
  - c2bc2fe35 fix(places): say whether Wikidata gave a wait time when the loader stops (#4756)
  - aaab218a5 fix(places): hold place_loc_name back from the Neon sync (#4756)
  - (plus one merge commit bringing in the bot's review commit)
- Range reviewed: `a45d1542f..aaab218a5`

## CI Status

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pass (on c2bc2fe35) |
| PR conventions (linked issue) | pass |
| Trusted author | pass |
| CodeQL | pass |
| Frontend Build | skipped (no frontend change) |
| Backend Tests (Python) | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The loader uses the shared `core_lib.http.user_agent.USER_AGENT`; no keys or credentialed URLs.
- Fabricated data in a served path: clean. Every heading is read from id.loc.gov; nothing is filled in or defaulted.
  The docs page's figures (183 of 200, 184 records, 39% in Alabama) are measured values from 2026-12-19.
- Personal data: clean. Place names and public catalogue IDs only.
- Privacy and data ethics: clean. Identifies as open-navigator, one request at a time with waits, waits out one timed
  429 and stops on a second, on a 403 or on an untimed 429. Wikidata is CC0; id.loc.gov is a U.S. government work.
- Nonprofit and neutral: not applicable (no legislation, candidates, worship or giving).
- Destructive or bulky data changes: clean. Checked by reading the diff: the only database statements are
  `CREATE SCHEMA/TABLE IF NOT EXISTS` and `INSERT ... ON CONFLICT DO UPDATE`; nothing is removed. No data files committed.

## Strengths

- Mirrors the reviewed `place_nickname` design (check table, "current answer" staging view, geoid match), so the
  matching rules are shared rather than reinvented.
- Resumable: items and IDs answered in the last 30 days are skipped, and IDs a stopped run landed but didn't read are
  read first next time.
- Largest places first, using our own population (the Wikidata cache has none), so a stopped run has done the places
  that matter.
- A 404 or 410 is stored with its status, so a dead ID isn't asked again every run, and staging drops it.

## Findings

### 🔴 Blocking (Critical)

None open.

Fixed on the branch: `dbt_project/macros/publish_public_serving.sql:353` added `place_loc_name` to the served list,
but every served relation must sit on one of the sync lists in `hosting.neon.sync_public_to_neon`. Verified:
`packages/hosting/tests/test_publish_lists_4337.py::test_every_relation_the_macro_publishes_is_on_a_list` failed on
c2bc2fe35. Fix in aaab218a5 adds it to `NON_SERVING` (held back from Neon until the owner chooses to publish);
`pytest packages/hosting/tests` then passed, 300 tests.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `packages/ingestion/src/ingestion/wikidata/place_loc_names.py` (`_get_json`, `main`): an HTTP error other than
  403/429 (a Wikidata 500 or 502), or a network error, propagates past `except Blocked` and ends the run with a
  traceback instead of a one-line stop. Verified by reading: `_get_json` re-raises every other `HTTPError`, and `main`
  catches only `Blocked`. Harmless because the run is resumable; a later change could catch `urllib.error.URLError`
  and stop with a message.
- The branch carries one merge commit with a non-Conventional subject ("Merge remote-tracking branch ..."); the
  squash merge replaces it with the PR title.
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py` has 41 ruff findings that predate this PR (typing
  aliases, an unused `io` import); this PR adds two lines there and none of the findings.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/4756-loc-name-heading`; `Closes #4756`; issue has the four parts and Story CORE-4.2 (Jira SCRUM-2822). Follow-up #4839 (SCRUM-2865) for the full load. |
| Conventional Commits | ✅ | All authored commits conventional with the co-author trailer; one merge commit (nit). |
| No fabricated data | ✅ | Scan above. |
| New Python in `packages/` | ✅ | `ingestion.wikidata.place_loc_names`, a `python -m` CLI; nothing in `scripts/`. |
| dbt for transformations | ✅ | Python only fetches and lands raw answers; filtering and matching are in staging and the mart. |
| Naming | ✅ | No `dim_`/`fact_`; `place_loc_name` follows `place_nickname`. Keyed by `jurisdiction_id`, like `place_nickname`, so it carries no state columns. |
| Keys | ✅ | PK `jurisdiction_id`, FK to `jurisdictions` in `_schema_place_loc_name.yml`, enforced contract. |
| Calendar years | n/a | No year columns. |
| Scope label / match evidence | n/a | No UI. |
| Docs | ✅ | `web_docs/docs/data-sources/library-of-congress-place-names.md` (frontmatter, kebab-case) and a citations entry. |
| Telemetry and logging | ✅ | `loguru` throughout. |
| Tests | ✅ | 10 tests for the loader: queries, parsing, ordering, waits and stops, saves. |
| Shared libraries | ✅ | Ingestion wikidata tests, `packages/hosting/tests` (300) and `packages/datamodels` ODCS/ODPS tests run locally. |

## Test Coverage

- `packages/ingestion/tests/test_wikidata_place_loc_names_4756.py` (10 tests): the place order by our own population,
  the SPARQL query (P244, P1810, deprecated rank), parsing both answers, a 404 kept with its status, waits between
  queries, a timed 429 waited out once and a second one stopping, the upserts (nothing removed), records read once each.
- Run locally: those tests with the nickname and place photo loader tests and `packages/datamodels/tests/test_odcs.py`
  and `test_odps.py` (68 passed); `pytest packages/hosting/tests` (300 passed); `ruff check` and `ruff format --check`
  on the new Python; `python -m models.odcs --check`; `dbt ls --select stg_wikidata__place_loc_id+
  stg_loc__name_authority+` (only the three new models).
- Not covered by tests: the dbt models' own data tests run in the local `dbt build`, which was queued behind another
  session's build through `hosting.dbt_guard` at review time.

## Verdict

**approve-with-nits.** The one blocking problem was fixed on the branch. Merge once Backend Tests and API Types are
green on the latest commit.
