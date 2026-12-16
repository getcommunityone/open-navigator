---
pr: 3692
branch: test/2336-map-taps-drill
title: "test(e2e): expect a state tap to drill the map in place"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: test(e2e): expect a state tap to drill the map in place

## Summary

The manual map-taps check was still asserting that a state tap opens a story. It now asserts the in-place drill from #2304 and #2332: `map_state` is added, the path and `state`/`city` stay, `[data-map-drill]` shows, and the bar's Back button clears the drill. A county press on a topic story's own state shows `[data-testid="county-places"]` without changing `city`. The check was run against the local app and API at Pixel 7, iPhone 13 and 1440×900, and a browser click on the home map did the same drill and left the numbers-card rows in place. Approve with nits.

## Scope of Change

- Files changed: 1 (+199 / -396, excluding generated files)
- Areas touched: web_app
- Commits: `4ce6391d9` test(e2e): expect a state tap to drill the map in place
- Range reviewed: `3c9e79abd..4ce6391d9`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending at review |
| Documentation Build (Docusaurus) | pending at review |
| Backend Tests (Python) | pending at review |
| API Types (OpenAPI -> TypeScript) | pending at review |
| PR conventions | pending at review |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens, cookies or credentialed URLs.
- Fabricated data in a served path: clean. The script is a manual check. It does not hard-code a civic figure. The place-list assertion prints a slice of the live page.
- Personal data: clean.
- Destructive or bulky data changes: clean. No cache, warehouse or data files.

## Strengths

- The assertions match the issue's selectors (`[data-map-drill]`, `[data-map-story-link]`, `[data-testid="county-places"]`) and do not add names.
- The home pass checks that the numbers-card row labels are still there while the map is drilled, and it does not read the figures.
- The story link is observed and not followed, so the check does not navigate into a story.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `web_app/e2e/map-taps.check.mjs`: the #1690 layout group is opt-in and, run on the current home page, fails the count-paragraph and document-order items (the small-state toggle is not in the card order it expects). That is outside this contract. Left as a note so a later run of `--only phone1690` is not a surprise.
- The 8 Dec note on this issue asked for a hybrid `hasTouch` context that still matches `(hover: hover)`. Not in this check. The product behavior is already #1252.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `test/2336-map-taps-drill`. PR says `Closes #2336`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | Pass | `test(e2e): ...` |
| No fabricated data | Pass | No served figures. |
| New Python in `packages/` | Pass | No Python. |
| dbt for transformations | Pass | No dbt. |
| Naming | Pass | Not a model change. |
| Keys | Pass | Not a model change. |
| Calendar years | Pass | No year column. |
| Scope label matches filter | Pass | The check asserts `state` and `city` do not change on a map press. |
| Match evidence on filtered tiles | Pass | No filtered tiles. |
| Docs | Pass | No reader-visible behavior change. The guide's 7 Dec note already describes the in-place drill. |
| Telemetry and logging | Pass | No service change. |
| Tests | Pass | This is the check. It failed on the old story-opening assertions and passed on the drill. |
| Shared libraries | Pass | No package change. |
| Home numbers card | Pass | Row labels stay through the drill. No row was removed. |

## Test Coverage

Ran `node web_app/e2e/map-taps.check.mjs --only home` and `--only topic,county,datacenters` against `http://localhost:5173` with the local API. Both exited 0 at Pixel 7, iPhone 13 and 1440×900. A browser click on Texas on the home map set `/?map_state=TX`, the numbers-card rows stayed, and Back returned to `/`. `node --check` passed. No `tsc`, docs build, pytest or dbt: those trees are untouched.

## Verdict

approve-with-nits. Nothing blocking. The nits are the untouched #1690 layout group and the hybrid-device note, both outside the contract.
