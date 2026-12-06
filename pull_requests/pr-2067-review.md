---
pr: 2067
branch: chore/2066-remove-unused-census-map-helpers
title: "chore(web): remove unreferenced helpers left behind after retiring CensusMapPage"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: research subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: chore(web): remove unreferenced helpers left behind after retiring CensusMapPage

## Summary
PR #2067 closes #2066 (a follow-up from PR #2065 / #1942) by deleting two unreferenced modules (`web_app/src/components/CensusRaceBarChart.tsx` and `web_app/src/utils/censusMapNarrative.ts`) and removing three unreferenced exports (`GiniIncomeInequalityLetterLegend` from `GiniInequalityReadout.tsx`, its sole helper `GINI_CHOROPLETH_LEGEND_CHIPS` from `giniLetterGrade.ts`, and `censusMapPathPrefix` from `dataExplorerPaths.ts`). Repo-wide `git grep` confirms zero remaining references to any of the removed files or symbols in `web_app/src/`, `web_app/e2e/`, `web_docs/docs/`, or `tests/`, while all remaining exports in the three modified files (`GiniIncomeCurrentCell`, `GINI_LETTER_STRIP`, `giniLetterSuffix`, `mapPathUs`, `mapPathState`, `mapPathPlace`) remain actively used. All four mandatory scans are clean, and local `tsc --noEmit`, `eslint --max-warnings 0`, and `vitest` pass. Only one minor nit was found (`chipClass` on `GiniLetterGrade` in `giniLetterGrade.ts` is now unused). Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 5 (+1 / -871, excluding generated files and `pull_requests/pr-2067-review.md`)
- Areas touched: web_app
- Commits:
  - `a6bdf550` chore(web): remove unreferenced helpers left behind after retiring CensusMapPage
  - `83f6ca15` docs(pr-2067): auto-write rubric review [skip review]
- Range reviewed: `395c6ec0..a6bdf550` (`origin/main..HEAD`, excluding `pull_requests/pr-2067-review.md`)

## CI Status
| Check | Status |
|---|---|
| CI - Build & Test / Frontend Build (TypeScript + Vite) | re-verify green on final head commit (verified locally) |
| CI - Build & Test / Documentation Build (Docusaurus) | pass on `a6bdf550` (re-verify green on final head commit) |
| CI - Build & Test / Backend Tests (Python) | re-verify green on final head commit |
| CI - Build & Test / API Types (OpenAPI -> TypeScript) | re-verify green on final head commit |
| CI - Build & Test / Detect Docker-relevant changes | pass |
| PR conventions / PR conventions (linked issue) | pass |
| PR conventions / Write pull_requests/pr-N-review.md | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. Diff is almost entirely deletions plus a single narrowed import line; no credentials, keys, tokens, `.env` entries, or cookies.
- **Fabricated data in a served path:** clean. No data, fallback constants, or placeholder values added.
- **Personal data / Privacy and data ethics (`AGENTS.md`, #1080):** clean. Pure frontend dead-code removal; no user data stored, logged, or collected.
- **Destructive or bulky data changes:** clean. No `data/cache/` deletions, no warehouse changes outside dbt, and no bulky artifacts committed (net -870 lines).

## Strengths
- Clean, minimal follow-up to PR #2065 that removes 871 lines of dead code without altering any API, data contract, or active UI route.
- Also catches and removes `GINI_CHOROPLETH_LEGEND_CHIPS` in `web_app/src/utils/giniLetterGrade.ts`, which was only referenced by the deleted `GiniIncomeInequalityLetterLegend`.
- Preserves all active exports in the trimmed files (`GiniIncomeCurrentCell` in `GiniInequalityReadout.tsx`, `giniLetterGradeFromValue` / `GINI_LETTER_STRIP` / `giniLetterSuffix` in `giniLetterGrade.ts`, and `mapPath*` / `resolveMapLegacyRedirect` in `dataExplorerPaths.ts`).
- Confirmed via `git grep` that none of the symbols imported by the deleted files became orphaned.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. `web_app/src/utils/giniLetterGrade.ts:13,32,40,48,56,64,72,86,96` — `chipClass` on `GiniLetterGrade` and `BUCKETS` is now unused after removing `GINI_CHOROPLETH_LEGEND_CHIPS` and `GiniIncomeInequalityLetterLegend`; harmless styling metadata.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `chore/2066-remove-unused-census-map-helpers`, PR body says `Closes #2066`; issue #2066 has Problem, Done when, Contract, and Read first |
| Conventional Commits | Yes | `a6bdf550` uses `chore(web): remove unreferenced helpers left behind after retiring CensusMapPage` with `Co-authored-by` trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | Frontend-only cleanup |
| dbt for transformations | n/a | No dbt or SQL changes |
| Naming | n/a | No data model or API contract changes |
| Keys | n/a | No dbt models touched |
| Calendar years | n/a | Unchanged |
| Scope label matches filter | n/a | No filter or scope UI changes |
| Match evidence on filtered tiles | n/a | No search tiles or highlight snippets touched |
| Docs | Yes | Confirmed via `git grep` that `web_docs/docs/` has zero references to any removed file or symbol |
| Telemetry and logging | n/a | No API or package logging paths touched |
| Tests | Yes | Pure dead-code removal with no behavior changes; existing `dataExplorerPaths.test.ts` and full test suite stay green |
| Shared libraries | n/a | `packages/` untouched |

## Test Coverage
- `cd web_app && ./node_modules/.bin/vitest run` -> **192 test files passed**
- `cd web_app && ./node_modules/.bin/eslint src/components/GiniInequalityReadout.tsx src/utils/giniLetterGrade.ts src/utils/dataExplorerPaths.ts --max-warnings 0` -> **pass** (0 errors, 0 warnings)
- `cd web_app && ./node_modules/.bin/tsc --noEmit` -> **pass**
- `cd web_app && npm run build` -> **pass** (5.58s)

## Verdict
**approve-with-nits.** No blocking or should-fix findings. Ready to squash-merge once all required CI checks (`Frontend Build`, `Documentation Build`, `Backend Tests`, `API Types`, `PR conventions`) are green on the final head commit.
