---
pr: 3066
branch: fix/3014-story-map-lighter-key
title: "fix(map): story county map key drops the \"Lighter\" row it never draws"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (independent agent review, Claude Opus 5.5)
head_sha: a0755b5c08adff6e1be53b04fe4d343a811c0477
verdict: approve-with-nits
---

# PR Review: fix(map): story county map key drops the "Lighter" row it never draws

## Summary
The story county map's key listed "Lighter: fewer than 5 meetings took a side", but its county fill never draws that
colour. `colorFor` in `StoryCountyMap.tsx` fills a sided county with `countyShade(side, n, restrict)`, and `countyShade`
(`web_app/src/components/home/shapeMeasure.ts:47`) ignores its `_meetings` argument and always returns
`readingColor(side, false, restrict)`, the full colour. The PR adds a `lighter` option to `countyReadingKey` (default on,
so the home map's `countySolid` key, which does draw the light colour, is unchanged) and passes `lighter: false` from both
of `StoryCountyMap`'s key builders. A new render test catches the legend handed to `ChartFrame` in speaker and reading
mode and checks that every row's colour fills at least one drawn county. I traced the fill path and ran the tests. The new
tests fail on `main`'s `StoryCountyMap.tsx` and pass with the fix. Both Done-when lines are met. One minor nit, nothing
blocking: approve-with-nits.

## Scope of Change
- Files changed: 5 (+127 / -5, no generated files)
- Areas touched: web_app, web_docs
- Commits:
  - cfb3c9e08 fix(map): story county map key drops the "Lighter" row it never draws
  - a0755b5c0 docs(web_docs): legend rule names the story county map key test (#3014)
  - (6853ca89e docs(pr-3066): auto-write rubric review [skip review], the CI bot's earlier review file, replaced by this one)
- Range reviewed: `4998551d0..a0755b5c0`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending at review time (re-queued after the bot's review commit) |
| Documentation Build (Docusaurus) | pending |
| Backend Tests (Python) | pending (no Python changed) |
| API Types (OpenAPI -> TypeScript) | pending (no API changed) |
| PR conventions / Write pull_requests/pr-N-review.md | pending |
| CodeQL (actions, javascript-typescript, python) | pending |

The required checks must go green on the head commit before merge. Local equivalents passed (see Test Coverage).

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens, credentialed URLs or `.env` content.
- **Fabricated data in a served path:** clean. The served change only removes a legend row. The county names, FIPS codes
  and counts in `StoryCountyMap.legend.test.tsx` are test stand-ins inside a test file and are labelled as such.
- **Personal data / privacy and data ethics:** clean. No people, no scraping, no contact, no logging.
- **Destructive or bulky data changes:** clean. No data files, no `data/cache/`, no warehouse changes.

## Strengths
- The root cause is traced exactly: `countyShade` ignores the count. The fix changes the key to match the fill rather
  than adding a new shade to the map, which keeps to the owner's #2449 "green if for and red if against" design.
- The option defaults to the old behaviour, so `HomeShapeMap` (`countyReadingKey(...)` at `HomeShapeMap.tsx:647-648`),
  whose `countySolid` fill does draw the light colour, keeps its row without any change.
- The render test checks the invariant behind the chart rule (#1409), that every key row is a drawn fill, not just that
  `lighter` is gone. So it also guards against other rows drifting from the fill later. Ramp rows are handled (any step).
- The reading-mode case uses a county resting on 2 meetings, below `POSITION_FLOOR`, which is exactly where a reader
  would have looked for the light shade.
- The governed doc (`chart-title-and-legend-rule.md`) names the new test and says which county maps show the row.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/home/readingKey.test.ts:195`: the source-text check
  `match(/countyReadingKey\(\{[^)]*\}\)/g)` stops at the first `)`. Today neither call in `StoryCountyMap.tsx` has a
  nested call, so it matches both. If someone later adds an argument like `question: q(x)` the match is cut short (or
  missed) and the test fails for a reason that has nothing to do with the Lighter row. The render test in
  `StoryCountyMap.legend.test.tsx` already proves the behaviour, so this string check could be dropped, or kept as a
  plain `toContain('lighter: false')` count. Verified by reading the regex against lines 766 and 771 of
  `StoryCountyMap.tsx`. Not worth a new commit on its own.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/3014-story-map-lighter-key`; body says `Closes #3014`; #3014 has Problem, Done when, Contract, Read first |
| Conventional Commits | Yes | Both commits typed and scoped, with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | N/A | No Python |
| dbt for transformations | N/A | No SQL or dbt |
| Naming | N/A | No data models |
| Keys | N/A | No served models |
| Calendar years | N/A | None touched |
| Scope label matches filter | N/A | Title, scope and filters unchanged |
| Match evidence on filtered tiles | N/A | Not touched |
| Docs | Yes | `web_docs/docs/development/chart-title-and-legend-rule.md` updated in the same PR; no new root `.md` |
| Telemetry and logging | N/A | No API or script change |
| Tests | Yes | New render test and unit test; both fail on `main`'s `StoryCountyMap.tsx` (verified) |
| Shared libraries | N/A | No `packages/` change |

## Test Coverage
- **Tested:** `countyReadingKey({ lighter: false })` with and without divergence (unit); the story county map in speaker
  mode (for, against and no-side counties) and reading mode (one thin county), each checking no Lighter row and every
  row colour drawn (render, via the caught `ChartFrame` legend).
- **Not tested:** the restrict-topic colours (`restrict: true`) and the divergence row on the story map. They are outside
  this bug, and the "every row drawn" check would cover them if a case were added.
- **Run locally (worktree `on-3014`, at `a0755b5c0`):**
  - `npx vitest run StoryCountyMap.legend.test.tsx readingKey.test.ts StoryCountyMap.shapes.test.ts countyMapKey.test.ts
    shapeMeasure.test.ts ChartFrame.test.tsx mapNoStoryDrill.test.ts --reporter=json`: 112 passed, 0 failed.
  - With only `StoryCountyMap.tsx` reverted to `origin/main`: all 3 new tests fail
    (`expected [ 'for', 'against', 'lighter', … ] to not include 'lighter'`). Restored afterwards.
  - `npx tsc --noEmit`: clean. `npx eslint` on the 4 changed TS/TSX files: clean.
  - No database, dbt or Python checks needed. The live site was not opened.

## Verdict
**approve-with-nits.** The change does what #3014 asks, both Done-when lines are met and proven by tests that fail
without the fix, and the docs moved with it. The nit is optional. Merge once the required CI checks are green on the
head commit. The PR body already notes the overlap with draft #3016, whose `countsAre === 'comments'` filter becomes
redundant after this, so whichever lands second needs a small rebase.
