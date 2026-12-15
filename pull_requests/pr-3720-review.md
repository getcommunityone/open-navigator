---
pr: 3720
branch: feat/2267-census-national-figure
title: "feat(census): store the official United States figure per metric in state_trends.json"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(census): store the official United States figure per metric in state_trends.json

## Summary
The Census map export now writes a `national` block into `state_trends.json`, read from the Census `us:1` parquets that `--fetch` already saves. Two readers now use it for medians and rates: the scorecard's U.S. benchmark and the design lab's place explorer. Counts keep the summed value. With no national row, every reader falls back exactly as before, and the explorer's copy names its basis. Nothing is filled in or invented. The live JSON needs the owner to re-run the export, because the Census API host is blocked from the cloud session. That is stated in the PR body.

## Scope of Change
- Files changed: 8 (about +300 / -15)
- Areas touched: packages (ingestion), web_app, web_docs, pull_requests
- Commits: feat(census): store the official United States figure per metric in state_trends.json; review file
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Fabricated data: clean.
  - The national figure comes only from the Census response, and a missing one stays missing.
  - The fixture numbers live in test files and are labelled as fixtures.
  - The UI's fallback copy says "middle value across the areas", so it isn't presented as a national figure.
- Secrets, personal data, destructive changes: clean.

## Strengths
- A Python test proves the national row is the `us:1` value, not a state composite. A TS test proves the scorecard prefers it.
- The 51-area sum leaves out territories and refuses a partial sum, so a missing state never under-reports the U.S. total.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The scorecard still labels its country benchmark "U.S. avg" / "the U.S. average", but for a median it is now the U.S. median. The wording could say "U.S. figure". This is left alone to keep the change small.
- The design lab's count path prefers the sum of the states over the official total. The two agree when all 51 are present, and the issue asked for the summed value.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/2267-…`, `Closes #2267` |
| Conventional Commits | Yes | |
| No fabricated data | Yes | See the scan |
| Calendar years | Yes | String year keys on the wire, as in `by_state` |
| New Python in `packages/` | Yes | |
| Scope label matches filter | Yes | The national-level copy names the figure's basis |
| Docs | Yes | `data-explorer-matrix-map.md` |
| Tests | Yes | Python and vitest |
| Shared libraries | Yes | The ingestion census tests ran |

## Test Coverage
`pytest packages/ingestion/tests/test_census_national_trends_2267.py test_census_manifest_vintages.py`: 6 passed. `vitest run src/utils`: 1,352 passed. `tsc --noEmit` and eslint are clean on the changed files.

## Verdict
approve-with-nits. Merge once the required checks are green. After the merge, the owner re-runs the export to publish the national block.
