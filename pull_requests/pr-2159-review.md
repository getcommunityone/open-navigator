---
pr: 2159
branch: refactor/1165-dedupe-story-helpers
title: "refactor(stories): one hand-count sentence, drop dead scope screen kind"
author: claude (agent session)
reviewed_at: 2026-12-06
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: refactor(stories): one hand-count sentence, drop dead scope screen kind

## Summary
Two near-identical hand-count formatters (`speakerBasis`, `handCountLine`) become one `handCountSentence` in `utils/clauses.ts`, and the unused `scope` screen kind is removed while the `?screen=scope` alias for old links is kept. The other duplicates the issue lists had already gone from `main`. The output wording is unchanged and the tests moved with the code. The API-side parity test the issue asks for is out of reach here and left as a follow-up.

## Scope of Change
- Files changed: 9 (+81 / -58)
- Areas touched: web_app / web_docs
- Commits: 1bd9e7f refactor(stories): one hand-count sentence, drop dead scope screen kind (#1165)
- Range reviewed: `61324da..1bd9e7f`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data in a served path: clean (wording only; no figures added, and nulls still yield no sentence). Personal data: clean. Destructive data changes: none.

## Strengths
- The shared formatter returns null for no speakers, so nothing is stated for none (No Fabricated Data).
- It keeps `overviewLean` / `speakersHeadline` / `positionsCaption`, which are still rendered, instead of deleting them as "duplicates".

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The issue also asks for an API pytest that caption-facts and positions count the same confident-against meetings, plus an owner decision on the unused `public_for/mixed/spoke_meetings` fields. Neither is done here (no API data or warehouse); they should be a follow-up issue.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `refactor/1165-dedupe-story-helpers`, `Closes #1165` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| Scope label matches filter | Yes | |
| Docs | Yes | Updated in the same PR |
| Tests | Yes | See below |
| Others | n/a | No api/, dbt, packages/ change |

## Test Coverage
`tsc --noEmit` clean; `vitest run` 1698 passed; `npm run build` OK. `clauses.handCount.test.ts` covers the shared sentence (zero sides, larger side first, null with none).

## Verdict
approve-with-nits. Merge once the required CI is green.
