---
pr: 3828
branch: fix/3376-ga-contact-rosters
title: "fix(scrapers): keep Georgia commissioner rosters the extractor dropped"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(scrapers): keep Georgia commissioner rosters the extractor dropped

## Summary

The contact extractor again keeps the Georgia rosters #3376 named. Appling's seven officials come from the committed photo-caption page. Berrien's image-box district stays the role, and a `/commissioners/` index is no longer one shared profile, so the five commissioners survive dedupe. Bulloch's flip-box mailto is paired with the name on the front of the card. The CivicPlus board-page filter moved into `packages/scrapers` and keeps a named chair (Taylor Griffith, Anne Moon, and Barrow's Pat Graham) while still dropping the office card. Goldens for those three counties were re-recorded and reviewed. Verdict: approve with nits.

## Scope of Change

- Files changed: 9 (+458 / -142)
- Areas touched: packages, scripts (the bundler now calls the package), tests, web_docs
- Commits: `8ea4a20d9` fix(scrapers): keep Georgia commissioner rosters the extractor dropped
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | not read yet (review written as CI starts) |
| Documentation Build | not read yet |
| Backend Tests | not read yet |
| API Types | not read yet |
| PR conventions | not read yet |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens, or credentialed URLs in the diff.
- Fabricated data: clean. No served numbers. Golden emails stay sha256 prefixes.
- Personal data: clean. The new rows are public officials' names and official county addresses already on the government pages. Goldens do not store the addresses.
- Destructive data: clean. Nothing deletes `data/cache/` or rewrites a warehouse table. The crawl cache was only read.

## Strengths

- The bundler rule lives in `packages/scrapers`, and `scripts/discovery/contacts_bundle.py` calls it.
- Unit tests cover the four shapes without the Drive cache, so CI sees them. The cache tests still pass locally for Berrien, Bulloch, and Banks.
- The golden diff is three counties and the added names are the people the pages name.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `test_appling_cache_proves_commissioners_page_was_crawled_and_extracted` no longer reads the crawl cache. The name still says it does. The docstring says the fixture is the proof. The missing crawl is #3829.
- `infer_profile_url_from_source_page` now requires a path segment after `commissioner(s)` or `official(s)`. A profile whose URL is exactly `/commissioner` with no further segment would not be copied. The roster index was the bug; a one-segment profile URL was not in the tests.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/3376-ga-contact-rosters`. PR says `Closes #3376`. Issue has the four parts. Follow-up #3829. |
| Conventional Commits | Pass | `fix(scrapers): keep Georgia commissioner rosters the extractor dropped` |
| No fabricated data | Pass | |
| New Python in `packages/` | Pass | `scrapers.discovery.contacts_bundle`. The script module only delegates. |
| dbt for transformations | Pass | No SQL. |
| Naming | Pass | No new served columns. |
| Keys | Pass | No new public model. |
| Calendar years | Pass | Not touched. |
| Scope label matches filter | Pass | Not a browse surface. |
| Match evidence on filtered tiles | Pass | Not a filtered tile. |
| Docs | Pass | `web_docs/docs/development/official-contacts.md` |
| Telemetry and logging | Pass | No new logs. |
| Tests | Pass | `tests/test_ga_roster_3376.py` plus the three cache tests and the re-recorded goldens. |
| Shared libraries | Pass | `packages/scrapers/tests/test_contact_non_person_rows.py` 22 passed. Contact extractor tests that share normalize and infer also passed. |

## Test Coverage

Local, worktree, `PYTHONPATH` pointed at this tree:

- `tests/test_ga_roster_3376.py`, Appling fixture, Berrien, Bulloch, Banks, Infomedia, CivicPlus, Hostinger, wp-caption: 12 passed.
- First 10 Georgia goldens and the qualifying-county count: 11 passed (about 5 min, cache at `~/backups/restore_1746`).
- `packages/scrapers/tests/test_contact_non_person_rows.py`: 22 passed.

CI skips the cache tests. The fixture and unit tests run there.

## Verdict

approve-with-nits. Nothing blocking. The Appling crawl gap is #3829, not this PR.
