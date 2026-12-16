---
pr: 3986
branch: feat/2110-ballot-location-validate
title: "feat(ingestion): known-answer validate harness for ballot measure locations"
author: claude (cloud worker 4, round 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(ingestion): known-answer validate harness for ballot measure locations

## Summary
Adds `python -m ingestion.ballot_locations.validate`, the known-answer harness for #2110. It reads `find`'s candidate pages, fetches them through the existing `PoliteFetcher` (injectable), matches each past measure with `match_case`, and writes `data/cache/ballot_locations/validation/<scope>.json` with evidence, recall, precision and the 90% bar. Below the bar the location is `null` / "not found", never guessed. No crawl was run and nothing is served, so there is no user-facing risk. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 3 (+417 / -2)
- Areas touched: packages/ingestion, web_docs
- Commits: 8fab70e feat(ingestion): known-answer validate harness for ballot measure locations

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see the PR checks (no frontend change) |
| Documentation Build | see the PR checks |
| Backend Tests | see the PR checks |
| API Types | see the PR checks (no API change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. `DATABASE_URL` is read from the environment only.
- Fabricated data in a served path: clean. Nothing served; below the bar the result is "not found".
- Personal data / privacy: clean. Ballot measure titles only.
- Destructive data changes: clean. Writes one cache JSON per scope.

## Strengths
- Fetching reuses `PoliteFetcher` (identifies as `open-navigator`, robots, 403/429 stop), so the scraping rules hold.
- A blocked page lowers recall rather than aborting, and the output records which pages were fetched.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `--min-year` defaults to 2010, while the issue's bar is set on the 2022 and 2024 measures. Pass `--min-year 2022` for the bar run, or change the default when the first run is planned.
- `--from-warehouse` with a `county:` scope loads that state's statewide cases. Local cases come from #2109 in a later slice.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch name | Yes | #2110, `feat/2110-…` |
| Conventional Commits | Yes | |
| New Python in packages/ | Yes | `ingestion.ballot_locations.validate`, argparse `main()` |
| Loguru | Yes | |
| No fabricated data | Yes | |
| Docs with the change | Yes | `ballot-measure-locations.md` |
| No paid compute / crawl | Yes | none run |

## Test Coverage
- `packages/ingestion/tests/test_ballot_location_validate_2110.py`: pass case, miss case, bar decision, output shape, `row_to_case`. 33 ballot-location tests pass locally.
- Not run: the warehouse loader against Postgres (no warehouse here).

## Verdict
approve-with-nits. Merge once the required checks are green.
